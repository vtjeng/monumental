"""Build indonesia/coasts.js with pyshp and Shapely 2.
python tools/archipelago.py DIRECTORY
Supply Natural Earth 1:10m admin_0_countries, rivers_lake_centerlines, roads.
The first run caches seven World Bank river batches next to the shapefiles.
"""
from collections import defaultdict
import json, math
from pathlib import Path
import sys
from urllib.request import urlopen

import shapefile
from shapely import MultiLineString, MultiPoint, box, line_merge, prepare
from shapely.geometry import shape

root = Path(sys.argv[1])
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

def add(group, path, tolerance):
    for piece in parts(path.simplify(tolerance, preserve_topology=False)):
        line = piece.exterior if group < 2 else piece
        if len(line.coords) > 1:
            out[group].append([round(c*1000) for pt in line.coords for c in pt[:2]])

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
                near = local.intersects(part)
                if name == 'admin_0_countries':
                    home = int(record.record['ADM0_A3'] == 'IDN')
                    if part.area > (.00004 if near else .00055):
                        add(home,part,.003 if near else .005 if java.intersects(part) else .025)
                elif name == 'roads':
                    if part.length > .01:
                        add(3 if record.record['scalerank'] <= 6 else 5,part,.002 if near else .006)
                elif part.length > .32 and not indonesia.contains(part.representative_point()):
                    add(2,part,.025)

# World Bank / ESMAP, Indonesia Small Hydro GIS Database (2017), Rivers.shp.
# https://datacatalog.worldbank.org/search/dataset/0042082, CC BY 4.0
url = ('https://services.arcgis.com/ue9rwulIoeLEI9bj/ArcGIS/rest/services/'
       'Indonesia_Hydrology_WFL1/FeatureServer/1/query?where=1%3D1&outFields=FID,Nama,Orde,NAME_0'
       '&returnGeometry=true&outSR=4326&geometryPrecision=5&f=json&orderByFields=FID')
# Rejoin touching reaches of the same watercourse before thinning.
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
        rivers['' if name.isdigit() else name].extend(feature['geometry']['paths'])
# Keep one legible stretch per named river in the areas around monuments.
# Prefer gentle bends. The name follows the local tangent of the drawn line.
captions = []
for name, lines in rivers.items():
    best = None
    for part in parts(line_merge(MultiLineString(lines))):
        near, detail = local.intersects(part), java.intersects(part)
        if not near and not detail and (not name or part.length < .20): continue
        if part.length < .015: continue
        major = part.length > (.28 if detail else .65)
        add(2 if major else 4,part,.002 if near else .005 if detail else .013)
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
Path('indonesia/coasts.js').write_text(
    '// Natural Earth 1:10m and World Bank / ESMAP (2017, CC BY 4.0), simplified. Coordinates in millidegrees.\n'
    'const coasts='+json.dumps(out,separators=(',',':'))+';\n'
    'const riverNames='+json.dumps(captions,separators=(',',':'))+';\n')
