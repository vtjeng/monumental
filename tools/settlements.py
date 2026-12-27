"""Check village samples and apply reviewed GeoNames positions."""
from enum import Enum, auto
from math import dist
import re
from typing import NamedTuple
import unicodedata
from zipfile import ZipFile

import shapefile
from shapely import Point, STRtree, contains, get_parts, points, prepare, union_all
from shapely.geometry import shape

import openstreetmap
from town_links import archive_path
from water_survey import MARGIN, WaterSurvey


class SurveyPlace(NamedTuple):
    name: str
    lon: float
    lat: float
    seat: bool = False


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


SEARCH_RADIUS = .04
SURVEY_RADIUS = 2*SEARCH_RADIUS
AGREEMENT = .009  # About one kilometre at the equator.


def isolated_abroad(coords, district, home, neighbours):
    # An incomplete coastline can strand an island. Require land belonging
    # to another country as well as a large gap to the home survey. Half a
    # degree leaves ordinary border discrepancies to the review report.
    isolation = .5
    if not any(district):
        return  # No district coverage to establish isolation.
    places = points(coords)
    prepare(home)
    abroad = STRtree(neighbours)
    support = STRtree(places[district])
    for i in (~contains(home,places)).nonzero()[0]:
        p = places[i]
        if home.distance(p)<isolation or not len(abroad.query(p,predicate='dwithin',distance=SEARCH_RADIUS)):
            continue
        # Several distinct district-coded positions can reflect a
        # different account of the frontier. Never discard that cluster.
        nearby = support.query(p,predicate='dwithin',distance=isolation)
        if not any(p!=support.geometries[j] for j in nearby):
            yield i


def country_outliers(source, country):
    # Check the whole country extract before thinning it for the sheet.
    codes,coords,district = [],[],[]
    with ZipFile(source) as archive, archive.open(country+'.txt') as raw:
        for line in raw:
            row = line.split(b'\t',12)
            if row[6]==b'P':
                codes.append(row[0])
                coords.append((float(row[5]),float(row[4])))
                district.append(bool(row[11]))
    path = archive_path(source.parent/'survey',
        'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_countries.zip')
    home,neighbours = [],[]
    with shapefile.Reader(str(path)) as atlas:
        for record in atlas.iterShapeRecords():
            group = home if record.record.ISO_A2_EH==country else neighbours
            group.append(shape(record.shape.__geo_interface__))
    if not home:
        raise ValueError('No country outline for '+country)
    withheld = set()
    for i in isolated_abroad(coords,district,union_all(home),neighbours):
        code = codes[i].decode()
        print('Withheld isolated GeoNames record outside',country,code,coords[i])
        withheld.add(code)
    return withheld


def nearby(folder, conflicts):
    # Batch the searches and look beyond the acceptance radius so a
    # second nearby village of the same name can veto a match.
    kinds = ('town','village','hamlet','suburb')
    pattern = '|'.join(kinds)
    areas = union_all([Point(x,y).buffer(SURVEY_RADIUS) for _,x,y in conflicts])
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
            identity = (tags['wikidata'],tags.get('ref')) if tags.get('wikidata') else None
            yield tags['name'],round(node['lon'],4),round(node['lat'],4),tags.get('alt_name',''),identity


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
    for label,u,v,others,identity in candidates:
        if max(abs(u-x),abs(v-y))>=SURVEY_RADIUS:
            continue
        if any(compact_name(n) in keys for n in [label,*others.split(';')]):
            yield label,u,v,identity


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


def national_matches(town, candidates, regional):
    name,x,y = town
    names = {compact_name(name),*(compact_name(label) for label,_,_,_ in candidates)}
    return [p for p in regional if max(abs(p.lon-x),abs(p.lat-y))<SURVEY_RADIUS
            and compact_name(p.name) in names]


def replacement(town, candidates, matches, *, require_both=False):
    _,x,y = town
    local = {(u,v) for _,u,v,_ in candidates}
    official = {(p.lon,p.lat) for p in matches}
    if require_both and not (local and official):
        return
    choices = local or official
    if len(local)>1 and official:
        # Duplicate markers for one administrative area can be kilometres
        # apart. Let the national survey distinguish them only if all the
        # local records identify the same entity and agree on its code.
        identities = {key for _,_,_,key in candidates}
        if len(identities)==1 and None not in identities:
            choices = {p for p in local if all(dist(p,q)<AGREEMENT for q in official)}
    if len(choices)==1:
        point, = choices
        if dist(point,(x,y))<SEARCH_RADIUS and all(dist(point,p)<AGREEMENT for p in official):
            return point
    elif not local and len(official)>=3:
        # Several surveyed seats may describe the same settlement. Allow
        # one more cluster width only if all markers agree within 1 km.
        # Choose the most central actual marker, never an invented mean.
        if any(dist(p,q)>=AGREEMENT for p in official for q in official):
            return
        ranked = sorted((sum(dist(p,q) for q in official),p) for p in official)
        score,point = ranked[0]
        if score<ranked[1][0] and dist(point,(x,y))<SEARCH_RADIUS+AGREEMENT:
            return point


def distant_seat(town, local, matches, originals, water):
    # Look farther only when a single surveyed seat and the local
    # settlement agree on the full name and both positions are dry.
    if len(local)!=1 or len(set(matches))!=1:
        return
    name,x,y = town
    key = compact_name(name)
    label,u,v,_ = local[0]
    place = matches[0]
    if not place.seat or compact_name(label)!=key or compact_name(place.name)!=key:
        return
    seat = place.lon,place.lat
    if (not SEARCH_RADIUS<=dist((x,y),(u,v))<SURVEY_RADIUS
            or dist(seat,(x,y))>=SURVEY_RADIUS or dist(seat,(u,v))>=AGREEMENT):
        return
    # A nearby namesake can lose its place during sampling. Check the
    # original gazetteer before attributing its position to this record.
    nearby = [p for p in originals if dist(p,(x,y))<SURVEY_RADIUS or dist(p,seat)<SEARCH_RADIUS]
    if nearby==[(x,y)] and water.submerged(x,y) and water.dry(u,v):
        return seat


def check_positions(folder, samples, national_places=None, *, source=()):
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
    originals = {compact_name(t[0]):[] for t in conflicts.values()}
    for name,x,y in source:
        key = compact_name(name)
        if key in originals:
            originals[key].append((x,y))
    result = []
    for i,(town,role,aliases) in enumerate(samples):
        if i in conflicts:
            local = list(local_names(town,aliases,candidates))
            matches = national_matches(town,local,regional)
            point = replacement(town,local,matches,require_both=role==Role.SEAT)
            if point is None:
                point = distant_seat(town,local,matches,originals[compact_name(town[0])],water)
            if point and water.dry(*point):
                name = town[0]
                labels = {label for label,u,v,_ in local if (u,v)==point}
                if len(labels)==1:
                    name = local_spelling(name,labels.pop())
                # Once the identity is settled, prefer a single surveyed
                # seat over an outlying hamlet or a general map marker.
                # Keep the local position within the same dry margin.
                seats = {(p.lon,p.lat) for p in matches if p.seat}
                if len(seats)==1:
                    seat, = seats
                    if dist(point,seat)>MARGIN and dist(town[1:],seat)<SEARCH_RADIUS and water.dry(*seat):
                        point = seat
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
    1645315: ((118.7333, -2.85), ('Dungkait', 118.7987, -2.854)),  # 9/356171
    8423677: ((118.0645, 0.9011), ('Tanjungmanis', 118.0657, 0.9092)),  # 9/272846
    1624906: ((107.9667, -3.25), ('Tanjung Kelumpang', 107.9748, -3.2351)),  # 9/3096
    1627636: ((129.0667, -3.3667), ('Sepa', 129.1114, -3.3498)),  # 9/160617
    1622019: ((136.3342, -2.2645), ('Waren', 136.3795, -2.2408)),  # 6/25988
    1628927: ((139.9667, -8.1833), ('Domande', 139.9841, -8.1783)),  # 9/200044
    1651341: ((139.4333, -2.1667), ('Anus', 139.4425, -2.1881)),  # 9/186263
    1628112: ((102.4833, 1.25), ('Sekodi', 102.4529, 1.2994)),  # 9/73757
    8551002: ((116.5947, -2.1732), ('Tanjung Aru', 116.5844, -2.1738)),  # 9/261589
    8776434: ((103.6629, -1.5303), ('Talang Duku', 103.6623, -1.5377)),  # 9/116528
    1634881: ((103.6714, -1.4821), ('Muaro Jambi', 103.6588, -1.4805)),  # 9/144772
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
