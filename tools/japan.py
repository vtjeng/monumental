"""Build with python tools/japan.py DIRECTORY (pyshp, shapely 2, Pillow, NumPy, rasterio).

Extract gm-jpn-all_u_2_2.zip and GeoNames JP.zip there. Extract CODH
edo-road/shape.zip into roads/ and save edo/post/post.geojson as post.json.
Also save MLIT's lake and Nagasaki river archives in DIRECTORY:
https://nlftp.mlit.go.jp/ksj/gml/data/W09/W09-05/W09-05_GML.zip
https://nlftp.mlit.go.jp/ksj/jpgis/data/W05/W05-07/W05-07_42.zip
See the Japan reader for dataset links and credits.
"""
import ast
import json
import math
import random
import sys
from pathlib import Path
from zipfile import ZipFile

import shapefile
from shapely import STRtree, get_parts
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import linemerge, nearest_points

import coastal_roads
import directed_forks
import japan_rivers
import lake_rivers
import lake_roads
import named_lakes
import river_order
import summits
import survey
from town_links import archive_path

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


def surveyed_peaks():
    url = 'https://www.gsi.go.jp/KOKUJYOHO/MOUNTAIN/1003zan20260331.zip'
    with ZipFile(archive_path(root, url)) as archive:
        records = json.loads(archive.read('1003zan20260331.geojson'))
    # Several mountains have more than one surveyed summit.
    return [(*points([f['geometry']['coordinates']]), f['properties']['標高値(m)'])
            for f in records['features']]


def paths(data, key):
    return [LineString(zip(p[::2], p[1::2])) for p in data[key]]


def draw_lakes(data, sites, towns, lookup):
    with shapefile.Reader(str(root / 'W09-05_GML.zip'), encoding='cp932') as src:
        bodies = [shape(item) for item in src.iterShapes()]

    lakes = data['lakes']
    rings = [Polygon(zip(row[::2], row[1::2])) for row in lakes]
    roads = paths(data, 'roads')
    protected = paths(data, 'shores')
    protected.extend(sites.values())
    for layer in (towns,data['posts'],data['villages'],data['peaks']):
        protected.extend(Point(x,y) for x,y,*_ in layer)

    channels = paths(data, 'rivers')

    def apply(i,body,changes):
        for j,line in changes.items():
            channels[j] = line
            data['rivers'][j] = points(line.coords)
        rings[i] = body
        lakes[i] = points(body.exterior.coords)
        lakes.extend(points(island.coords) for island in body.interiors)

    barriers = protected+roads
    proposals = named_lakes.refine(root,rings,bodies,barriers)
    for revision in lake_rivers.connected(proposals,rings,channels,barriers,lookup):
        apply(*revision)
    for i,body in named_lakes.unlisted(root,rings,bodies,protected+channels,roads):
        apply(i,body,{})
    for revision in lake_roads.recover(root,rings,bodies,roads,channels,lookup):
        apply(*revision)

    # The artist enlarges the island around Hōgon-ji at smaller scales.
    # Find its surveyed outline using the same anchor as the drawing.
    temple = sites['Hōgon-ji']
    island, = [Polygon(r) for lake in bodies for p in get_parts(lake)
               for r in p.interiors if Polygon(r).contains(temple)]
    data['chikubu'] = len(lakes)
    lakes.append(points(island.simplify(.00003).exterior.coords))


def nagasaki_river(coast):
    # The 中島川 under Megane Bridge is absent from the national sheet.
    reaches = [line for line, code, _ in japan_rivers.read(root / 'W05-07_42.zip')
               if code == '4200720001']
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


def draw_water(data, structures):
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
    for site in structures:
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


def anchor_mouths(data, lookup):
    # On the district map even a single grid step can leave a gap.
    # Share an actual vertex before choosing the main stem and its scale.
    def grid(key):
        return [list(map(survey.vertex, zip(line[::2], line[1::2]))) for line in data[key]]

    shores, rivers = grid('shores'), grid('rivers')
    lakes = grid('lakes')
    protected = [Polygon(r) for r in lakes] + [LineString(r) for r in grid('roads')]
    survey.coastal_tails(shores, rivers, protected)
    survey.complete_outlets(shores, lakes, rivers, set(), coast_tolerance=0)
    routes = STRtree(paths(data, 'roads'))
    japan_rivers.restore(shores, lakes, rivers, routes, lookup)
    directed_forks.restore(shores, lakes, rivers, routes, lookup)
    for key, strokes in [('shores', shores), ('rivers', rivers)]:
        data[key] = [[v / 100000 for xy in line for v in xy] for line in strokes]


def coastal_banks(data, sites):
    islands = [Polygon(p) for p in paths(data, 'shores')]
    protected = paths(data, 'rivers') + [Polygon(p) for p in paths(data, 'lakes')]
    for i,body in coastal_roads.headlands(root,islands,paths(data, 'roads'),protected,sites=sites.values()):
        data['shores'][i] = points(body.exterior.coords)


def river_scales(data):
    # Use the same rounded paths the map draws. A lake as well as the
    # coast can receive a channel. File direction does not indicate flow.
    banks = STRtree(paths(data, 'shores') + paths(data, 'lakes'))
    channels = [('', line) for line in paths(data, 'rivers')]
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
high_ground = []
for row in (root / 'JP.txt').read_text().splitlines():
    fields = row.split('\t')
    if fields[7] in ('PPL', 'PPLA2', 'PPLA3'):
        villages.append([float(fields[5]), float(fields[4])])
    if fields[7] in ('MT', 'VLC') and int(fields[15] or fields[16]) > 0:
        high_ground.append((float(fields[5]), float(fields[4])))

# Sample high ground for the ink and wash profiles. Use local relief
# to avoid painting flat plains and the surface of Lake Biwa.
ridges = []
insets = [(x,y) for x in range(897,900) for y in range(404,408)] + [(909,399)]
for x,y in insets:
    tile = summits.elevations(root,x,y)
    # Vary the point within each patch to avoid a visible grid.
    sample = random.Random(f'{x}-{y}')
    for top in range(3, 250, 4):
        for left in range(3, 250, 4):
            i = left + sample.randrange(4)
            j = top + sample.randrange(4)
            heights = tile[j-3:j+4:3, i-3:i+4:3]
            relief = int(heights.max() - heights.min())
            if relief >= 65 and tile[j,i] >= 100:
                ridges.append([*summits.lonlat(x*256+i,y*256+j), relief])

data = dict(
    ridges=sorted(ridges, key=lambda p: -p[2]),
    villages=villages,
    shores=list(simplify(coast.geoms, 0)),
    lakes=list(simplify(map(LineString, lines('inwatera')), 0)),
    rivers=list(simplify(map(LineString, lines('riverl')), 0)),
    # Keep the smaller turns along straight town streets at close zoom.
    roads=[points(road.coords) for road in roads],
    peaks=summits.profiles(root, high_ground, surveyed_peaks()),
    posts=list(posts.values()),
)
source = Path('japan/monuments.js').read_text()
structures = ast.literal_eval(source.split('const structures=', 1)[1].split('];', 1)[0] + ']')
sites = {s[0]: Point(s[-1][0][3],s[-1][0][2]) for s in structures}
towns = ast.literal_eval(source.split('const towns=', 1)[1].split('];', 1)[0] + ']')
data['rivers'].append(nagasaki_river(coast))
nagasaki_bay(data['shores'])
lookup = japan_rivers.surveys(root)
draw_lakes(data, sites, towns, lookup)
draw_water(data, structures)
anchor_mouths(data, lookup)
coastal_banks(data, sites)
data['roadStarts'] = road_starts
data['riverStarts'] = river_scales(data)
Path('japan/geography.js').write_text(
    'const geography=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
)
