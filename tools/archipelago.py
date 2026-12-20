"""Build indonesia/coasts.js with pyshp, Shapely 2 and curl.
python tools/archipelago.py DIRECTORY
Supply Natural Earth 1:10m admin_0_countries, rivers_lake_centerlines, roads.
The first run caches SRTM tiles and seven World Bank river batches next to the shapefiles.
"""
from collections import defaultdict
import base64, json, math
from pathlib import Path
import sys
from urllib.request import urlopen

import shapefile
from shore import shorelines
from river_order import reaches, main_stems
from shapely import LineString, MultiLineString, MultiPoint, box, line_merge, prepare
from shapely.geometry import shape

root = Path(sys.argv[1])
replace_shore, additions = shorelines(root)
out = [[] for _ in range(6)]  # neighbours, Indonesia, trunk rivers, main roads, tributaries, other roads
extent = box(82,-24,156,21)
archipelago = box(94,-11.5,141.5,6.3)
java = box(105,-9.3,116,-5.8)
records = Path('indonesia/monuments.js').read_text().split('const structures = ')[1]
sites, _ = json.JSONDecoder().raw_decode(records)
local = MultiPoint([(s['lon'],s['lat']) for s in sites]).buffer(.32)
prepare(local)
prepare(java)

def parts(g):
    if g.is_empty: return
    if hasattr(g,'geoms'):
        for member in g.geoms: yield from parts(member)
    else: yield g

def add(group, path, tolerance=0):
    # One grid unit is 0.05 CSS pixels at the closest view. Never run an
    # overview simplification on a boundary that readers can zoom into.
    if tolerance:
        path = path.simplify(tolerance, preserve_topology=False)
    for piece in parts(path):
        line = piece.exterior if group < 2 else piece
        points = []
        for x,y,*_ in line.coords:
            pt = round(x*100000),round(y*100000)
            if not points or points[-1] != pt:
                points.append(pt)
        if len(points) >= (4 if group < 2 else 2):
            out[group].append(points)

for name in ['admin_0_countries','rivers_lake_centerlines','roads']:
    clip = archipelago if name == 'roads' else extent
    with shapefile.Reader(str(root/f'ne_10m_{name}.shp')) as src:
        for record in src.iterShapeRecords(bbox=clip.bounds):
            if name == 'roads' and record.record['featurecla'] != 'Road': continue
            if name == 'rivers_lake_centerlines' and record.record['scalerank'] > 7: continue
            geom = shape(record.shape.__geo_interface__)
            if not geom.is_valid: geom = geom.buffer(0)
            if name == 'admin_0_countries' and record.record['ADM0_A3'] == 'IDN':
                indonesia = geom
                prepare(indonesia)
            for part in parts(geom.intersection(clip)):
                if name == 'admin_0_countries':
                    home = int(record.record['ADM0_A3'] == 'IDN')
                    if part.area > (.00004 if local.intersects(part) else .00055):
                        coast = replace_shore(part) if home else part
                        # Thin only the dense radar shoreline. Keep every
                        # source vertex on Natural Earth's shared borders.
                        add(home,coast,.00028 if coast is not part else 0)
                elif name == 'roads':
                    if part.length > .01:
                        add(3 if record.record['scalerank'] <= 6 else 5,part)
                elif part.length > .32 and not indonesia.contains(part.representative_point()):
                    add(2,part)

for island in additions:
    add(1,island,.00028)

# World Bank / ESMAP, Indonesia Small Hydro GIS Database (2017), Rivers.shp.
# https://datacatalog.worldbank.org/search/dataset/0042082, CC BY 4.0
url = ('https://services.arcgis.com/ue9rwulIoeLEI9bj/ArcGIS/rest/services/'
       'Indonesia_Hydrology_WFL1/FeatureServer/1/query?where=1%3D1&outFields=FID,Nama,Orde,NAME_0'
       '&returnGeometry=true&outSR=4326&geometryPrecision=5&f=json&orderByFields=FID')
# Keep the original connections until the two pen weights are assigned.
# Numeric values in Nama are codes, not river names.
rivers = defaultdict(list)
for offset in range(0,12264,2000):
    path = root/f'rivers{offset}.json'
    if path.exists():
        batch = json.loads(path.read_text())
    else:
        with urlopen(url+f'&resultOffset={offset}&resultRecordCount=2000',timeout=90) as response:
            batch = json.load(response)
        if 'features' not in batch: raise RuntimeError(batch)
        path.write_text(json.dumps(batch))
    ids = [row['attributes']['FID'] for row in batch['features']]
    if ids != list(range(offset+1,min(offset+2000,12264)+1)):
        raise ValueError(f'Unexpected river batch at {offset}')
    for feature in batch['features']:
        name = feature['attributes']['Nama'].strip()
        for line in feature['geometry']['paths']:
            rivers['' if name.isdigit() else name].append(list(map(tuple,line)))

# Use name-merged lengths for coverage and captions only. Keep all
# endpoints so two unnamed feeders can never count as one long river.
ends = {p for lines in rivers.values() for line in lines for p in (line[0],line[-1])}
channels = []
visible = set()
# Keep one legible stretch per named river in the areas around monuments.
# Prefer gentle bends. The name follows the local tangent of the drawn line.
captions = []
for name, lines in rivers.items():
    best = None
    for part in parts(line_merge(MultiLineString(lines))):
        near, detail = local.intersects(part), java.intersects(part)
        start = len(channels)
        channels.extend((name,reach) for reach in reaches(part,ends))
        if not near and not detail and (not name or part.length < .20): continue
        if part.length < .015: continue
        visible.update(range(start,len(channels)))
        if not (name and (near or detail)) or part.length < .04:
            continue
        for i in range(1,10):
            t = i*part.length/10
            d = min(.04,t,part.length-t)
            a,p,b = (part.interpolate(v) for v in (t-d,t,t+d))
            if not local.intersects(p) and not java.intersects(p): continue
            score = a.distance(b) * (2 if local.intersects(p) else 1)
            if not best or score > best[0]:
                angle = math.atan2(a.y-b.y,b.x-a.x)
                angle = (angle+math.pi/2) % math.pi-math.pi/2
                best = score, [name,round(p.x,4),round(p.y,4),round(angle,3)]
    if best:
        captions.append(best[1])

shores = [LineString([(x/100000,y/100000) for x,y in line]) for line in out[1]]
trunks = main_stems(channels,shores,java)
# Keep the short connectors too, all the way to the mouth.
for i in sorted(visible | trunks):
    _,part = channels[i]
    tolerance = .00035 if local.intersects(part) else .0007 if java.intersects(part) else .001
    add(2 if i in trunks else 4,part,tolerance)

# At a junction the end of one stroke must meet the others exactly.
# A vertex with the same two neighbours on either side of a border can
# take the same bend in both rings, even if the winding is reversed.
def junctions(groups):
    edges = defaultdict(set)
    for group in groups:
        for line in group:
            for a,b in zip(line,line[1:]):
                edges[a].add(b)
                edges[b].add(a)
    return {p for p,near in edges.items() if len(near)!=2}

def encode(group, fixed):
    # Unsigned varints store the vertex count and signed coordinate
    # differences. The low bit of longitude marks a fixed junction.
    data = bytearray()
    def put(n):
        while n >= 128:
            data.append((n & 127) | 128)
            n >>= 7
        data.append(n)
    def signed(d):
        return 2*d if d>=0 else -2*d-1
    for line in group:
        put(len(line))
        x,y = 0,0
        for u,v in line:
            put(2*signed(u-x)+int((u,v) in fixed))
            put(signed(v-y))
            x,y = u,v
    return base64.b64encode(data).decode()

fixed = junctions(out[:2]) | junctions(out[2::2]) | junctions(out[3::2])
encoded = [encode(group,fixed) for group in out]
Path('indonesia/coasts.js').write_text(
    '// Generated by tools/archipelago.py. Natural Earth, SRTM Water Body Data and World Bank / ESMAP (2017, CC BY 4.0).\n'
    'const coasts='+json.dumps(encoded,separators=(',',':'))+';\n'
    'const riverNames='+json.dumps(captions,separators=(',',':'))+';\n')
