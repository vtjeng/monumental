"""Build with python tools/japan.py DIRECTORY (pyshp, shapely, Pillow).

Extract gm-jpn-all_u_2_2.zip and GeoNames JP.zip there. Extract CODH
edo-road/shape.zip into roads/ and save edo/post/post.geojson as post.json.
Save the zoom 10 Terrarium elevation tiles from elevation-tiles-prod on AWS
to dem/{x}-{y}.png for x=897..899, y=404..407, plus 909-399 (Nikkō).
See the Japan reader for dataset links and credits.
"""
import json
import math
import random

from PIL import Image
import sys
from pathlib import Path

import shapefile
from shapely.geometry import LineString
from shapely.ops import linemerge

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


# Join the split shores before filling. Never close an open path across land.
coast = linemerge(list(lines('coastl')))
assert all(line.is_closed for line in coast.geoms)
roads = []
with shapefile.Reader(next((root / 'roads').rglob('edo-road*.shp'))) as src:
    for road in src.iterShapes():
        for a, b in zip(road.parts, [*road.parts[1:], len(road.points)]):
            roads.append(LineString(road.points[a:b]))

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
    roads=list(simplify(roads, .00018)),
    peaks=sorted((p for p in peaks if p[2] > 0), key=lambda p: -p[2]),
    posts=list(posts.values()),
)
Path('japan/geography.js').write_text(
    'const geography=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
)
