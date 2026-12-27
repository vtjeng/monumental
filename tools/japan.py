"""Build with python tools/japan.py DIRECTORY (pyshp, shapely 2, Pillow).

Extract gm-jpn-all_u_2_2.zip and GeoNames JP.zip there. Extract CODH
edo-road/shape.zip into roads/ and save edo/post/post.geojson as post.json.
Save the zoom 10 Terrarium elevation tiles from elevation-tiles-prod on AWS
to dem/{x}-{y}.png for x=897..899, y=404..407, plus 909-399 (Nikkō).
Also save MLIT's lake and Nagasaki river archives in DIRECTORY:
https://nlftp.mlit.go.jp/ksj/gml/data/W09/W09-05/W09-05_GML.zip
https://nlftp.mlit.go.jp/ksj/jpgis/data/W05/W05-07/W05-07_42.zip
See the Japan reader for dataset links and credits.
"""
import json
import math
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import shapefile
from PIL import Image
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, nearest_points

import river_order
import survey

root = Path(sys.argv[1])


def lines(layer):
    with shapefile.Reader(root / 'gm-jpn-all_u_2_2' / (layer + '_jpn.shp')) as src:
        for shape in src.iterShapes():
            for a, b in zip(shape.parts, [*shape.parts[1:], len(shape.points)]):
                yield shape.points[a:b]


def points(path):
    return [round(v, 5) for p in path for v in p[:2]]


def simplify(paths, tolerance):
    for line in paths:
        coords = line.simplify(tolerance).coords
        if len(coords) >= 2:
            yield points(coords)


def chikubu():
    # Global Map fills Lake Biwa across Hōgon-ji. Restore the inner ring
    # containing the temple from the more detailed lake survey.
    temple = Point(136.143786, 35.420567)
    with shapefile.Reader(str(root / 'W09-05_GML.zip'), encoding='cp932') as src:
        for lake in src.iterShapes():
            left, bottom, right, top = lake.bbox
            if not (left < temple.x < right and bottom < temple.y < top):
                continue
            for a, b in zip(lake.parts[1:], [*lake.parts[2:], len(lake.points)]):
                island = Polygon(lake.points[a:b])
                if island.contains(temple):
                    return points(island.simplify(.00003).exterior.coords)
    raise ValueError('Chikubu Island missing from lake survey')


def nagasaki_river(coast):
    # The 中島川 under Megane Bridge is absent from the national sheet.
    # JPGIS stores the ends of each reach as references to shared nodes.
    with ZipFile(root / 'W05-07_42.zip') as archive:
        xml = ET.parse(archive.open('W05-07_42.xml'))
    nodes = {p.get('id'): p.findtext('.//DirectPosition.coordinate')
             for p in xml.iterfind('.//{*}GM_Point')}
    ids = {r.find('{*}LOC').get('idref') for r in xml.iterfind('.//{*}GB02')
           if r.findtext('{*}RIC') == '4200720001'}
    reaches = []
    for curve in xml.iterfind('.//{*}GM_Curve'):
        if curve.get('id') in ids:
            coords = [nodes[p.get('idref')] if p.tag == 'GM_PointRef.point' else p.text
                      for p in curve.iter() if p.tag in ('GM_PointRef.point', 'DirectPosition.coordinate')]
            reaches.append(LineString([tuple(map(float, s.split()))[::-1] for s in coords]))
    river = linemerge(reaches).simplify(.00004)
    # Close the 90 m gap between the two surveys at Nagasaki harbour.
    mouth = Point(river.coords[-1])
    bank = nearest_points(mouth, coast)[1]
    assert mouth.distance(bank) < .001
    return points([*river.coords, bank.coords[0]])


def nagasaki_bay(shores):
    # Trace the harbour in two strokes meeting at the Nakashima mouth.
    # The national sheet reduces the head of the bay to sharp sawteeth
    # and the east bank to a single straight line over a kilometre long.
    start, mouth, end = (129.854, 32.72987), (129.86949, 32.745), (129.8577, 32.72713)
    shore = next(line for line in shores if start in zip(line[::2], line[1::2]))
    coast = list(zip(shore[::2], shore[1::2]))
    west = [start, (129.8569, 32.7332), (129.8567, 32.7345), (129.8552, 32.7352),
            (129.8586, 32.7367), (129.8579, 32.7385), (129.8561, 32.7404),
            (129.8563, 32.7411), (129.8587, 32.7417), (129.8602, 32.7438),
            (129.8598, 32.7453), (129.8617, 32.7451), (129.8626, 32.7478),
            (129.8645, 32.7492), (129.8655, 32.7515), (129.8667, 32.7507),
            (129.8671, 32.7487), (129.8684, 32.7498), (129.8699, 32.7492),
            (129.8693, 32.7481), (129.8701, 32.7462), (129.8674, 32.7459),
            (129.8671, 32.7453), mouth]
    east = [mouth, (129.8692, 32.7434), (129.8705, 32.7411), (129.8701, 32.7393),
            (129.8672, 32.7373), (129.8664, 32.7352), (129.8632, 32.7335),
            (129.8635, 32.7324), (129.8614, 32.7318), (129.8605, 32.7293),
            (129.8585, 32.7286), end]

    def round_bends(stroke):
        for _ in range(3):
            rounded = [stroke[0]]
            for a, b in zip(stroke, stroke[1:]):
                for t in (.25, .75):
                    rounded.append(tuple(x + t*(y-x) for x, y in zip(a, b)))
            stroke = rounded + [stroke[-1]]
        return LineString(stroke).simplify(.000025).coords[:]

    coast[coast.index(start):coast.index(end)+1] = round_bends(west)[:-1] + round_bends(east)
    assert LineString(coast).is_ring
    shore[:] = points(coast)


def draw_water(data):
    # Inuyama records the diversion into the Kiso beside the castle
    # in 1886. Keep the upper Gōse instead, using the bends from MLIT
    # W05-08_23 (c-4851/53/55/57 and c-4863) up to the national sheet.
    # https://www.city.inuyama.aichi.jp/_res/projects/default_project/_page_/001/001/076/kasenyousui1.pdf
    gose = next(line for line in data['rivers']
                if line[:4] == [136.93782, 35.39047, 136.94561, 35.38528])
    gose[:4] = [136.98490, 35.39094, 136.98342, 35.39102, 136.97935, 35.38833,
                136.96014, 35.37975]

    # Give riverside monuments a strip of paper at district scale.
    # Sketch the bends once, so the ink follows the map even when a
    # building, its cartouche or a whole category comes and goes.
    east = .82
    # Blend each bend back into the surveyed course over about 2 km.
    reach = .02
    edges = [line for key in ('rivers', 'shores', 'lakes') for line in data[key]]
    courses = [LineString([(x * east, y) for x, y in zip(line[::2], line[1::2])]) for line in edges]
    tree = STRtree(courses)
    shifts = {}
    source = Path('japan/monuments.js').read_text()
    rows = source.split('const structures=[', 1)[1].split('];', 1)[0]
    for site in json.loads('[' + rows.rstrip().rstrip(',') + ']'):
        if site[0] in ('Megane Bridge', 'Hōgon-ji'):
            continue
        _, _, lat, lon = site[-1][0]
        centre = Point(lon * east, lat)
        bank = nearest_points(centre, courses[tree.nearest(centre)])[1]
        distance = centre.distance(bank)
        if not 0 < distance < .005:
            continue
        # The Nikkō inset opens much closer than Kyoto. Preserve the
        # nearby channel there. Ishiyama-dera needs room for its pagoda.
        margin = .007  # 70 px at 10,000 px/degree
        if site[4] == 'Nikkō':
            margin = .0048
        elif site[0] == 'Ishiyama-dera':
            margin = .0087
        if distance >= margin:
            continue
        amount = margin / distance - 1
        dx, dy = (bank.x - centre.x) * amount, (bank.y - lat) * amount
        for i in tree.query(centre, predicate='dwithin', distance=reach):
            shifts.setdefault(i, []).append((centre.x, lat, dx, dy))

    # One smooth displacement for both banks and every incoming reach.
    # Limit the combined shift where several sites share the same bank.
    def bend(x, y, local):
        u = v = weight = 0
        for a, b, dx, dy in local:
            t = max(0, 1 - math.hypot(x-a, y-b) / reach)
            w = t*t*(3-2*t)
            u += w*dx
            v += w*dy
            weight += w
        return ((x + u/max(1, weight)) / east, y + v/max(1, weight))

    for i, local in shifts.items():
        result = []
        coords = list(courses[i].coords)
        for (x, y), (a, b) in zip(coords, coords[1:]):
            result.append(bend(x, y, local))
            if any(min(x, a)-reach < u < max(x, a)+reach and min(y, b)-reach < v < max(y, b)+reach
                   for u, v, _, _ in local):
                n = math.ceil(math.hypot(a-x, b-y) / .0009)
                result.extend(bend(x+(a-x)*j/n, y+(b-y)*j/n, local) for j in range(1, n))
        result.append(bend(*coords[-1], local))
        edges[i][:] = points(result)


def road_scale(code, length):
    # CODH R001–R005 are the five highways from Edo. Keep the Tōkaidō
    # on the opening sheet, followed by the other four, then rank regional
    # roads and their numbered spurs by the length of the whole route.
    if code == 'R001':
        return 0
    if code in ('R002', 'R003', 'R004', 'R005'):
        return round(17 + 52 / length)
    if '-' in code:
        return round(900 + 390 / (length + .08))
    return round(55 + 310 / (length + .07))


def anchor_mouths(data):
    # On the district map even a single grid step can leave a gap.
    # Share an actual vertex before choosing the main stem and its scale.
    def grid(key):
        return [list(map(survey.vertex, zip(line[::2], line[1::2]))) for line in data[key]]

    shores, rivers = grid('shores'), grid('rivers')
    survey.complete_outlets(shores, grid('lakes'), rivers, set(), coast_tolerance=0)
    for key, paths in [('shores', shores), ('rivers', rivers)]:
        data[key] = [[v / 100000 for xy in line for v in xy] for line in paths]


def river_scales(data):
    # Use the same rounded paths the map draws. A lake as well as the
    # coast can receive a channel. File direction does not indicate flow.
    def paths(key):
        return [LineString(zip(p[::2], p[1::2])) for p in data[key]]

    banks = STRtree(paths('shores') + paths('lakes'))
    channels = [('', line) for line in paths('rivers')]
    starts = {}
    trunks = set()
    for nodes, graph, lengths in river_order.networks(channels):
        ends = [v for v in nodes if len(graph[v]) == 1]
        gap, mouth = min((river_order.ocean_distance(banks, v), v) for v in ends or nodes)
        reaches = {i for u in nodes for _, i in graph[u]}
        stem = set()
        if ends and gap <= 1/115000:
            stem.update(river_order.trace_stem(mouth, graph, channels, lengths, river_order.OVERVIEW_LIMIT))
        trunks.update(stem)
        downstream, distance = river_order.drainage(mouth, graph, lengths)
        sources = sorted(downstream, key=distance.get, reverse=True)
        starts.update(river_order.branch_scales(sources, downstream, distance, lengths, reaches, stem, gap))

    # In braided rivers a bypass can be longer than its connection.
    # Bring the missing link forward before the bypass starts to show.
    river_order.coastal_reveals([line for _, line in channels], starts, [], banks, trunks, (1/115000,))

    # Japan zooms closer than the archipelago chart. Spread the shortest
    # headwaters out across the district views without changing their order.
    ordered = [starts[i] for i in range(len(channels))]
    return [round(z + z*z/600) for z in ordered]


# Join the split shores before filling. Never close an open path across land.
coast = linemerge(list(lines('coastl')))
assert all(line.is_closed for line in coast.geoms)
roads = []
road_starts = []
with shapefile.Reader(next((root / 'roads').rglob('edo-road*.shp'))) as src:
    for item in src.iterShapeRecords():
        road = item.shape
        for a, b in zip(road.parts, [*road.parts[1:], len(road.points)]):
            roads.append(LineString(road.points[a:b]))
            road_starts.append(road_scale(item.record.numbering, roads[-1].length))

posts = {}
for feature in json.loads((root / 'post.json').read_text())['features']:
    props = feature['properties']
    posts[props['shukuba_id']] = [*points([feature['geometry']['coordinates']]), props['name']]

villages = []
peaks = []
for row in (root / 'JP.txt').read_text().splitlines():
    fields = row.split('\t')
    if fields[7] in ('PPL', 'PPLA2', 'PPLA3'):
        villages.append([float(fields[5]), float(fields[4])])
    if fields[7] in ('MT', 'VLC'):
        peaks.append([float(fields[5]), float(fields[4]), int(fields[15] or fields[16])])

# Sample high ground for the ink and wash profiles. Use local relief
# to avoid painting flat plains and the surface of Lake Biwa.
ridges = []
for path in sorted((root / 'dem').glob('*.png')):
    x, y = map(int, path.stem.split('-'))
    with Image.open(path) as tile:
        # Vary the point within each patch before sampling. A regular
        # lattice of profiles is especially visible at the Nikkō scale.
        sample = random.Random(path.stem)
        for top in range(3, 250, 4):
            for left in range(3, 250, 4):
                i = left + sample.randrange(4)
                j = top + sample.randrange(4)
                heights = []
                for u in (i-3, i, i+3):
                    for v in (j-3, j, j+3):
                        r, g, _ = tile.getpixel((u, v))
                        heights.append(r*256 + g - 32768)
                relief = max(heights) - min(heights)
                if relief < 65 or heights[4] < 100:
                    continue
                lon = (x + i/256)/1024*360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi*(1-(y+j/256)/512))))
                ridges.append([round(lon, 5), round(lat, 5), relief])

data = dict(
    ridges=sorted(ridges, key=lambda p: -p[2]),
    villages=villages,
    shores=list(simplify(coast.geoms, 0)),
    lakes=list(simplify(map(LineString, lines('inwatera')), 0)),
    rivers=list(simplify(map(LineString, lines('riverl')), 0)),
    # Keep the smaller turns along straight town streets at close zoom.
    roads=[points(road.coords) for road in roads],
    peaks=sorted((p for p in peaks if p[2] > 0), key=lambda p: -p[2]),
    posts=list(posts.values()),
)
data['chikubu'] = len(data['lakes'])
data['lakes'].append(chikubu())
data['rivers'].append(nagasaki_river(coast))
nagasaki_bay(data['shores'])
draw_water(data)
anchor_mouths(data)
data['roadStarts'] = road_starts
data['riverStarts'] = river_scales(data)
Path('japan/geography.js').write_text(
    'const geography=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
)
