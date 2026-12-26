"""Check village samples and apply reviewed GeoNames positions."""
from enum import Enum, auto
from math import dist
import re
import unicodedata

from shapely import Point, STRtree, get_parts, set_precision, union_all

from global_water import occurrence
import openstreetmap
import survey
import worldcover


MARGIN = .0005  # About five WorldCover pixels at the equator.


def radar_water(folder, cells):
    lakes,open_water = [],[]
    tiles = survey.tiles(folder,cells,False)
    for name in tiles:
        lakes.extend(get_parts(survey.tile(folder,name,'BH080')))
        open_water.extend(get_parts(survey.tile(folder,name,'BH140')))
        # survey.tile returns the land left after subtracting the sea.
        coast = survey.tile(folder,name,'BA040')
        open_water.extend(get_parts(survey.tile_bounds(name).difference(coast)))
    return lakes,open_water,{name[:-1] for name in tiles}


class WaterSurvey:
    def __init__(self, folder, sites):
        folder.mkdir(exist_ok=True)
        self.folder = folder
        cells = survey.radar_cells(p.buffer(MARGIN,cap_style='square') for p in sites)
        lakes,open_water,self.cells = radar_water(folder,cells)
        self.lakes = STRtree(lakes)
        self.open_water = STRtree(open_water)

    def submerged(self, x, y, *, for_search=False):
        point = Point(x,y)
        in_open_water = len(self.open_water.query(point,predicate='covered_by'))>0
        radar = self.open_water if in_open_water else self.lakes
        if not in_open_water and not len(radar.query(point,predicate='covered_by')):
            return False
        # Require roughly five WorldCover pixels of open water all
        # around the position, joining any neighbouring survey tiles.
        area = point.buffer(MARGIN)
        if not union_all(radar.geometries[radar.query(area)]).covers(area):
            return False
        if in_open_water:
            # A tidal flat or a moving channel can look wet in both
            # snapshots. Check the entire Landsat neighbourhood too.
            pixels = occurrence(self.folder,x,y)
            # Look for a named replacement if the whole neighbourhood
            # averages 90% and no pixel is predominantly dry. Dropping
            # an unmatched sample still requires 90% in every pixel.
            if len(pixels)!=25 or not all(50<v<=100 for v in pixels):
                return False
            if (sum(pixels)/25 if for_search else min(pixels))<90:
                return False
        bounds,water = worldcover.coverage(self.folder,area)
        if not set_precision(bounds,1e-7).covers(area):
            return False
        if set_precision(water,1e-7).covers(area):
            return True
        if in_open_water:
            return False
        # A seasonal reservoir can look dry in a single year. Accept
        # the radar evidence if every pixel in a five-by-five Landsat
        # neighbourhood was water in most observations. Exclude no-data.
        pixels = occurrence(self.folder,x,y)
        return len(pixels)==25 and all(50<v<=100 for v in pixels)

    def dry(self, x, y):
        area = Point(x,y).buffer(MARGIN)
        if any(len(layer.query(area,predicate='intersects')) for layer in (self.lakes,self.open_water)):
            return False
        # A proposed replacement can fall outside the original sample.
        # Absence of a radar tile cannot establish dry ground.
        missing = survey.radar_cells([area])-self.cells
        if missing:
            lakes,channels,covered = radar_water(self.folder,missing)
            if covered!=missing or any(area.intersects(p) for p in lakes+channels):
                return False
        bounds,water = worldcover.coverage(self.folder,area)
        return set_precision(bounds,1e-7).covers(area) and water.disjoint(area)


class Role(Enum):
    FIXED = auto()
    SEAT = auto()
    POPULATED = auto()
    OPTIONAL = auto()


def position_role(row):
    if int(row[0]) in anchors:
        return Role.FIXED
    if row[7]!='PPL':
        return Role.SEAT
    # Zero in GeoNames means that no population was supplied.
    return Role.POPULATED if int(row[14]) else Role.OPTIONAL


def nearby(folder, conflicts):
    # Batch the searches and look beyond the acceptance radius so a
    # second nearby village of the same name can veto a match.
    kinds = ('town','village','hamlet','suburb')
    pattern = '|'.join(kinds)
    areas = union_all([Point(x,y).buffer(.08) for _,x,y in conflicts])
    queries = []
    for part in sorted(get_parts(areas),key=lambda p:p.bounds):
        x,y,u,v = part.bounds
        queries.append(f'node["place"~"^({pattern})$"]({y:.4f},{x:.4f},{v:.4f},{u:.4f});')
    # Bound the encoded query length on long coastlines.
    nodes = []
    for i in range(0,len(queries),32):
        nodes.extend(openstreetmap.fetch(folder,'villages','('+''.join(queries[i:i+32])+');'))
    for node in nodes:
        tags = node['tags']
        if tags.get('place') not in kinds or 'abandoned:place' in tags:
            continue
        if tags.get('name'):
            yield tags['name'],round(node['lon'],4),round(node['lat'],4),tags.get('alt_name','')


def compact_name(label):
    return ''.join((label or '').casefold().split())


def indonesian_names(label):
    # Check the full spelling too. An administrative prefix in one
    # record may be written as part of the name in another.
    stem = re.sub(r'^(kota|desa|kelurahan) | (city|kota)$', '', label.casefold())
    return {compact_name(label),compact_name(stem)}


def local_names(town, aliases, candidates):
    name,x,y = town
    # An older spelling can link two records even when neither uses it
    # as the principal name. Match whole aliases, never fuzzy fragments.
    keys = {compact_name(n) for n in [name,*aliases.split(',')] if n.strip()}
    for label,u,v,others in candidates:
        if max(abs(u-x),abs(v-y))>=.08:
            continue
        if any(compact_name(n) in keys for n in [label,*others.split(';')]):
            yield label,u,v


def local_spelling(name, label):
    # A plain alias can identify a town without superseding its accents.
    def letters(text):
        return ''.join(c for c in unicodedata.normalize('NFD',compact_name(text))
                       if not unicodedata.combining(c))
    if compact_name(name)==compact_name(label):
        return label if ' ' in label and ' ' not in name else name
    if letters(name)==letters(label) and letters(label)==compact_name(label):
        return name
    return unicodedata.normalize('NFC',label)


def replacement(town, candidates, regional, *, require_both=False):
    name,x,y = town
    local = {(u,v) for _,u,v in candidates}
    names = {compact_name(name),*(compact_name(label) for label,_,_ in candidates)}
    official = {(u,v) for other,u,v in regional
                if max(abs(u-x),abs(v-y))<.08 and compact_name(other) in names}
    if require_both and not (local and official):
        return
    choices = local or official
    radius,agreement = .04,.009
    if len(choices)==1:
        point, = choices
        if dist(point,(x,y))<radius and all(dist(point,p)<agreement for p in official):
            return point
    elif not local and len(official)>=3:
        # Several surveyed seats may describe the same settlement. Allow
        # one more cluster width only if all markers agree within 1 km.
        # Choose the most central actual marker, never an invented mean.
        if any(dist(p,q)>=agreement for p in official for q in official):
            return
        ranked = sorted((sum(dist(p,q) for q in official),p) for p in official)
        score,point = ranked[0]
        if score<ranked[1][0] and dist(point,(x,y))<radius+agreement:
            return point


def check_positions(folder, samples, national_places=None):
    # Check after sampling so a rejected point cannot promote another
    # uncertain name in the same stretch of water.
    # A seat can move only when the national survey and the local
    # settlement agree. Never move a reviewed or monument position.
    eligible = {i:town for i,(town,role,aliases) in enumerate(samples)
                if role!=Role.FIXED and (role!=Role.SEAT or national_places is not None)}
    water = WaterSurvey(folder,[Point(x,y) for _,x,y in eligible.values()])
    conflicts = {i:town for i,town in eligible.items() if water.submerged(*town[1:],for_search=True)}
    candidates = list(nearby(folder,conflicts.values())) if conflicts else []
    regional = []
    if conflicts and national_places:
        regional = list(national_places(folder,[(x,y) for name,x,y in conflicts.values()]))
    result = []
    for i,(town,role,aliases) in enumerate(samples):
        if i in conflicts:
            local = list(local_names(town,aliases,candidates))
            point = replacement(town,local,regional,require_both=role==Role.SEAT)
            if point and water.dry(*point):
                name = town[0]
                labels = {label for label,u,v in local if (u,v)==point}
                if len(labels)==1:
                    name = local_spelling(name,labels.pop())
                result.append([name,*point])
                continue
            if role==Role.OPTIONAL and water.submerged(*town[1:]):
                continue
            print('Review settlement in water:',town)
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
