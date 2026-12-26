"""Check village samples and apply reviewed GeoNames positions."""
from math import floor

from shapely import Point, STRtree, get_parts, set_precision, union_all

import named_lakes
import openstreetmap
import survey
import worldcover


def occurrence(folder, x, y):
    """Global Surface Water v1.5 occurrence around a village, 1984–2024."""
    import rasterio
    from rasterio.windows import Window

    west,south = floor(x/10)*10,floor(y/10)*10
    north = south+10
    tile = f'{abs(west)}{"E" if west>=0 else "W"}_{abs(north)}{"N" if north>=0 else "S"}'
    url = ('https://s3.waw4-1.cloudferro.com/swift/v1/global-surface-water/'
           f'download2024/Aggregated/VER1-5/occurrence/occurrence_{tile}_v1_5_2024.tif')
    cache = folder/'occurrence-2024'
    cache.mkdir(exist_ok=True)
    file = cache/f'{x:.4f}_{y:.4f}.bin'
    if file.exists():
        return file.read_bytes()
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='60',
                      GDAL_HTTP_MAX_RETRY='2',GDAL_HTTP_RETRY_DELAY='2'):
        with rasterio.open(url) as src:
            row,col = src.index(x,y)
            # A truncated window at a tile edge cannot establish open water.
            if row<2 or col<2 or row+2>=src.height or col+2>=src.width:
                return b''
            pixels = src.read(1,window=Window(col-2,row-2,5,5)).tobytes()
    file.write_bytes(pixels)
    return pixels


def lake_tiles(folder, sites):
    # A settlement can fall in a reservoir with no name in GeoNames.
    for name in named_lakes.tiles(folder,survey.radar_cells(sites),False):
        yield from get_parts(survey.tile(folder,name,'BH080'))


class LakeSurvey:
    def __init__(self, folder, sites):
        folder.mkdir(exist_ok=True)
        self.folder = folder
        self.lakes = STRtree(list(lake_tiles(folder,sites)))

    def submerged(self, x, y):
        point = Point(x,y)
        if not len(self.lakes.query(point,predicate='covered_by')):
            return False
        # Require roughly five WorldCover pixels of open water all
        # around the position, joining any neighbouring survey tiles.
        area = point.buffer(.0005)
        nearby = self.lakes.geometries[self.lakes.query(area)]
        if not union_all(nearby).covers(area):
            return False
        bounds,water = worldcover.coverage(self.folder,area)
        if not set_precision(bounds,1e-7).covers(area):
            return False
        if set_precision(water,1e-7).covers(area):
            return True
        # A seasonal reservoir can look dry in a single year. Accept
        # the radar evidence if every pixel in a five-by-five Landsat
        # neighbourhood was water in most observations. Exclude no-data.
        pixels = occurrence(self.folder,x,y)
        return len(pixels)==25 and all(50<v<=100 for v in pixels)

    def dry(self, x, y):
        area = Point(x,y).buffer(.0005)
        if len(self.lakes.query(area,predicate='intersects')):
            return False
        bounds,water = worldcover.coverage(self.folder,area)
        return set_precision(bounds,1e-7).covers(area) and water.disjoint(area)


def village_population(row):
    # None protects administrative seats and reviewed positions.
    # Zero in GeoNames means that no population was supplied.
    if row[7]=='PPL' and int(row[0]) not in anchors:
        return int(row[14])


def nearby(folder, conflicts):
    # Batch the searches and look beyond the acceptance radius so a
    # second nearby village of the same name can veto a match.
    areas = union_all([Point(x,y).buffer(.08) for _,x,y in conflicts])
    queries = []
    for part in sorted(get_parts(areas),key=lambda p:p.bounds):
        x,y,u,v = part.bounds
        queries.append(f'node["place"~"^(town|village|hamlet)$"]({y:.4f},{x:.4f},{v:.4f},{u:.4f});')
    nodes = openstreetmap.fetch(folder,'villages','('+''.join(queries)+');')
    for node in nodes:
        tags = node['tags']
        if tags.get('place') not in ('town','village','hamlet') or 'abandoned:place' in tags:
            continue
        yield tags.get('name'),round(node['lon'],4),round(node['lat'],4)


def check_positions(folder, samples):
    # Check after sampling so a rejected point cannot promote another
    # uncertain name in the same stretch of water.
    water = LakeSurvey(folder,[Point(x,y) for (_,x,y),pop in samples if pop is not None])
    conflicts = {i:town for i,(town,pop) in enumerate(samples)
                 if pop is not None and water.submerged(*town[1:])}
    candidates = list(nearby(folder,conflicts.values())) if conflicts else []
    result = []
    for i,(town,pop) in enumerate(samples):
        if i in conflicts:
            name,x,y = town
            matches = [(u,v) for other,u,v in candidates if other==name
                       and max(abs(u-x),abs(v-y))<.08]
            if len(matches)==1:
                u,v = matches[0]
                if (u-x)**2+(v-y)**2<.04**2 and water.dry(u,v):
                    result.append([name,u,v])
                    continue
            if not pop:
                continue
            print('Review populated place in lake:',town)
        result.append(town)
    return result


# Check the original longitude and latitude before applying a correction.
# A future extract may already have moved the place. Apply corrections
# after sampling so a move cannot displace neighbouring towns.
anchors = {
    # GeoNames lists Canacona as an alias for this town. Do not confuse
    # it with the nearby hamlet of Kankon (OSM node 10230482122).
    # https://www.openstreetmap.org/node/3253815062
    1268022: ((74.0462, 15.027), ('Canacona', 74.0571, 15.0069)),

    # Kora also occurs at GeoNames 1266149. This position agrees with
    # sheet 47A10SE in the ISRO Shoreline Change Atlas.
    # https://vedas.sac.gov.in/content/vcms/atlas/slc/Shoreline_Change_Atlas_Vol-II.pdf#page=35
    1332495: ((72.7, 19.55), ('Kora', 72.7305, 19.5333)),

    # Village 7305060007 and the primary school in Batuatas Liwu.
    # https://openadmindata.org/id/districts/galesong-utara-7305060/
    1651870: ((119.3667, -5.25), ('Aeng Batu-batu', 119.385, -5.233)),
    # https://referensi.data.kemendikdasmen.go.id/tabs.php?npsn=40401018
    1637529: ((122.6667, -6.2), ('Batuatas Liwu', 122.6837, -6.2023)),

    # Badan Informasi Geospasial, Rupabumi Indonesia, layer/OBJECTID.
    # https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer/
    # Use the named settlement or administrative seat. For Tanjungmanis,
    # Tanjung Aru and Muara Benangaq the village office locates the settlement.
    # Agam's district register gives the spelling of the jorong at Lake Maninjau.
    # https://www.agamkab.go.id/files/uploads/publikasi/2220206dd8a1433cc86cd99fa1d7f0c8.pdf#page=58
    1649642: ((100.1833, -0.4), ('Batu Nanggai', 100.1786, -0.4001)),  # 9/92265
    # The settlement and seat coincide at Mendawai. GeoNames identifies
    # Pulau Kijang as the district seat, distinct from the village opposite.
    1635577: ((113.262, -2.9936), ('Mendawai', 113.271, -2.9916)),  # 6/15171 and 9/243240
    1630524: ((103.1841, -0.6868), ('Pulau Kijang', 103.2025, -0.695)),  # 9/72181
    1627777: ((108.85, 0.45), ('Semudun', 108.9371, 0.4539)),  # 9/230831
    1625648: ((123.0164, -1.9281), ('Taduno', 123.0637, -1.9239)),  # 9/350892
    1645315: ((118.7333, -2.85), ('Dungkait', 118.7987, -2.854)),  # 9/356171
    1625671: ((123.0462, -1.8222), ('Tabulang', 123.0648, -1.8268)),  # 9/347881
    8423677: ((118.0645, 0.9011), ('Tanjungmanis', 118.0657, 0.9092)),  # 9/272846
    1624906: ((107.9667, -3.25), ('Tanjung Kelumpang', 107.9748, -3.2351)),  # 9/3096
    1627636: ((129.0667, -3.3667), ('Sepa', 129.1114, -3.3498)),  # 9/160617
    1622019: ((136.3342, -2.2645), ('Waren', 136.3795, -2.2408)),  # 6/25988
    1630522: ((109.8333, -1.1), ('Pulau Kumbang', 109.8419, -1.0781)),  # 9/239308
    1628927: ((139.9667, -8.1833), ('Domande', 139.9841, -8.1783)),  # 9/200044
    1651341: ((139.4333, -2.1667), ('Anus', 139.4425, -2.1881)),  # 9/186263
    1628112: ((102.4833, 1.25), ('Sekodi', 102.4529, 1.2994)),  # 9/73757
    1633511: ((120.5833, 0.5), ('Oya', 120.5888, 0.5183)),  # 9/378200
    8551002: ((116.5947, -2.1732), ('Tanjung Aru', 116.5844, -2.1738)),  # 9/261589
    8776434: ((103.6629, -1.5303), ('Talang Duku', 103.6623, -1.5377)),  # 9/116528
    1634881: ((103.6714, -1.4821), ('Muaro Jambi', 103.6588, -1.4805)),  # 9/144772
    1636192: ((114.7687, -3.0136), ('Marabahan', 114.7634, -2.9788)),  # 6/17078
    1899892: ((114.6604, -3.0715), ('Belawang', 114.6027, -3.1138)),  # 6/16964
    8647259: ((114.5667, -3.1973), ('Anjir Muara', 114.5389, -3.1911)),  # 9/244223
    8776432: ((103.6857, -1.4751), ('Kemingking Luar', 103.6877, -1.4726)),  # 9/144771
    # The Kapuas Timur seat is in Anjir Serapat Baru. Use the village centre
    # there, distinct from the other Anjir Serapat villages along the canal.
    # https://ppid.kemendagri.go.id/storage/dokumen/z55VCWT5jmmBd0Z5Cb8rfQTkO4ISjYvrOg3izBtu.pdf#page=29
    8647244: ((114.3845, -3.0391), ('Anjir Serapat', 114.4444, -3.0832)),  # 9/244739
    1637137: ((103.35, -1.5667), ('Lubuk Ruso', 103.3633, -1.5599)),  # 9/116518
    1639580: ((139.3667, -7.0833), ('Korombua', 139.3665, -7.0722)),  # 9/202195
    1649246: ((115.7667, -0.1333), ('Muara Benangaq', 115.7658, -0.1357)),  # 9/269722
}


def reviewed_place(geoname_id, row):
    if geoname_id not in anchors:
        return row
    original, replacement = anchors[geoname_id]
    if tuple(row[1:3]) != original:
        raise ValueError(f'Review changed GeoNames position for {geoname_id} ({row[0]})')
    return list(replacement)
