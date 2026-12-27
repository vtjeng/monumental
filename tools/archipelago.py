"""Build coasts.js, river-links.js and river-banks.js for Indonesia with pyshp, Shapely 2.1, Rasterio, Node and curl.
python tools/archipelago.py DIRECTORY [--cached-alternatives]
Use --cached-alternatives to compare only locally available supplemental SRTM shores.
Supply Natural Earth 1:10m admin_0_countries, rivers_lake_centerlines, roads.
The first run caches Natural Earth coastline, BIG coasts, SRTM tiles, World Bank hydrology, HydroRIVERS and Bina Marga roads next to the shapefiles.
"""
from collections import defaultdict
import base64, json, math, subprocess
from pathlib import Path
import sys
from urllib.request import urlopen

import shapefile
from shore import shorelines
from town_links import archive_path
import survey
import roads
import border_roads
import shared_islands
import coastal_roads
import water_edges
import named_lakes
import big_rivers
import big_coast
import broad_rivers
import estuaries
import river_gaps
import river_courses
import river_seams
import confluences
from river_order import reaches, simplify_course, main_stems, river_links, regional_scales, bank_zoom, final_reveals
from shapely import LineString, MultiLineString, MultiPoint, Point, box, line_merge, prepare, STRtree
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
surveyed = set()

def parts(g):
    if g.is_empty: return
    if hasattr(g,'geoms'):
        for member in g.geoms: yield from parts(member)
    else: yield g

def vertices(line):
    points = []
    for x,y,*_ in line.coords:
        pt = round(x*100000),round(y*100000)
        if not points or points[-1] != pt:
            points.append(pt)
    return points

def add(group, path, tolerance=0):
    # One grid unit is 0.05 CSS pixels at the closest view. Never run an
    # overview simplification on a boundary that readers can zoom into.
    if tolerance:
        path = path.simplify(tolerance, preserve_topology=False)
    for piece in parts(path):
        line = piece.exterior if group < 2 else piece
        points = vertices(line)
        if len(points) >= (4 if group < 2 else 2):
            out[group].append(points)

regional_roads,neighbouring_land = [],[]
river_numbers = []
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
                    if not home:
                        neighbouring_land.append(part)
                    if part.area > (.00004 if local.intersects(part) else .00055):
                        coast = replace_shore(part) if home else part
                        if coast is not part:
                            surveyed.add(len(out[1]))
                        # Thin only the dense radar shoreline. Keep every
                        # source vertex on Natural Earth's shared borders.
                        add(home,coast,.00028 if coast is not part else 0)
                elif name == 'roads':
                    regional_roads.append((3 if record.record['scalerank']<=6 else 5,part))
                elif part.length > .32 and not indonesia.contains(part.representative_point()):
                    line = vertices(part)
                    if not confluences.retrace(line):
                        out[2].append(line)
                        river_numbers.append(record.record['rivernum'])

# The regional rivers come from the same survey as India's. Join
# numbered sections before assigning a reveal scale to each reach.
regional_rivers = out[2].copy()
regional_starts = [0]*len(regional_rivers)
confluences.connect_sections(regional_rivers,river_numbers,regional_starts,root,units=100)

road_lines, arterial, ramps = roads.network(root)
# Rank the approaches together. A short connector at the frontier
# must appear with the through road on either side.
adjacent = list(border_roads.neighbours(root/'roads',regional_roads,indonesia,
                                        STRtree(neighbouring_land),road_lines))
major = arterial+[rank==3 for rank,_ in adjacent]
roads.through_roads(road_lines+[line for _,line in adjacent],major)
arterial = major[:len(road_lines)]
for main,(_,line) in zip(major[len(road_lines):],adjacent):
    add(3 if main else 5,line)
# Keep unsimplified domestic roads for the final shoreline checks.
routes = STRtree([*road_lines,*ramps,*river_gaps.drawing(out[3]+out[5]).geometries])
road_sections = {}
for group,source,road in roads.trace(road_lines,arterial,ramps,local):
    index = len(out[group])
    add(group,road)
    if len(out[group])>index:
        road_sections[group,index] = source,road

for island in additions:
    surveyed.add(len(out[1]))
    add(1,island,.00028)

# World Bank / ESMAP, Indonesia Small Hydro GIS Database (2017), Rivers.shp.
# https://datacatalog.worldbank.org/search/dataset/0042082, CC BY 4.0
service = ('https://services.arcgis.com/ue9rwulIoeLEI9bj/ArcGIS/rest/services/'
           'Indonesia_Hydrology_WFL1/FeatureServer')

def water_batch(layer, fields, offset, path):
    if path.exists():
        return json.loads(path.read_text())
    url = (f'{service}/{layer}/query?where=1%3D1&outFields={fields}'
           '&returnGeometry=true&outSR=4326&geometryPrecision=5&f=json&orderByFields=FID'
           f'&resultOffset={offset}&resultRecordCount=2000')
    with urlopen(url, timeout=90) as response:
        batch = json.load(response)
    if 'features' not in batch:
        raise RuntimeError(batch)
    path.write_text(json.dumps(batch))
    return batch

water = water_batch(3,'*',0,root/'water-bodies.json')['features']
if [row['attributes']['FID'] for row in water] != list(range(1,1519)):
    raise ValueError('Incomplete World Bank water bodies')

records = []
for offset in range(0,12264,2000):
    batch = water_batch(1,'FID,Nama,Orde,NAME_0',offset,root/f'rivers{offset}.json')
    ids = [row['attributes']['FID'] for row in batch['features']]
    if ids != list(range(offset+1,min(offset+2000,12264)+1)):
        raise ValueError(f'Unexpected river batch at {offset}')
    for feature in batch['features']:
        name = feature['attributes']['Nama'].strip()
        for line in feature['geometry']['paths']:
            # Numeric values in Nama are codes, not river names.
            records.append(('' if name.isdigit() else name,list(map(tuple,line))))

# Repair survey breaks before selecting channels, assigning pens or
# simplifying. Count only existing connections to a bank or the coast.
outlets = {tuple(p) for row in water for ring in row['geometry']['rings'] for p in ring}
coast = indonesia.boundary
prepare(coast)
tips = {p for _,line in records for p in (line[0],line[-1])}
outlets.update(p for p in tips if coast.dwithin(Point(p),.005))

def flows(tips):
    return confluences.network(root,tips,'au',1,.03)

joins = river_seams.joins(records,outlets,flows,sheet=.5)
print('Surveyed river joins:',len(joins))
rivers = defaultdict(list)
for name,line in records:
    river_seams.connect(line,joins)
    rivers[name].append(line)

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
# Use the same precision as for courses recovered later in river_gaps.
# Keep the bends on both approaches to a repaired junction.
repaired = set(joins.values())
def add_river(group, line):
    fine = line.coords[0] in repaired or line.coords[-1] in repaired or local.intersects(line)
    tolerance = .00035 if fine else .0007 if java.intersects(line) else .001
    add(group,simplify_course(line,tolerance))

# Keep the short connectors too, all the way to the mouth.
for i in sorted(visible | trunks):
    _,part = channels[i]
    add_river(2 if i in trunks else 4,part)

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
# Refine the drawing after ranking the rivers on their original coastline.
survey.chart(root, out[0], 'neighbours')

# Extra reaches and the Water_bodies layer from the same World Bank atlas.
# Broad channels appear there as banks, with no centreline in Rivers.shp.
selected = visible | trunks
major, starts, bodies = river_links(channels,shores,java,local,water,selected,trunks)

# Captions belong to a particular reach. Repeated river names across
# different catchments can have very different reveal scales.
by_name = defaultdict(list)
for i in starts:
    by_name[channels[i][0]].append(i)
name_scales = []
for name,x,y,_ in captions:
    label = Point(x,y)
    nearest = min(by_name[name], key=lambda i: (label.distance(channels[i][1]),i))
    name_scales.append(starts[nearest])

# Keep the base file and path order intact. A negative scale moves an
# existing course to the other pen when a newly mapped bank changes its
# outlet. The magnitude is always its actual reveal scale.
counts = {k: len(out[k]) for k in (2,4)}
scales = {2: [], 4: [], 6: []}
for group, ids in [(2, sorted(trunks)), (4, sorted(selected-trunks))]:
    prefix = counts[group]-len(ids)
    scales[group].extend(regional_scales(out[group][:prefix],root))
    scales[group].extend(starts[i] if (i in major) == (group == 2) else -starts[i] for i in ids)
for i in sorted(starts.keys()-selected):
    line = channels[i][1]
    group = 2 if i in major else 4
    add_river(group,line)
    scales[group].append(starts[i])
out.append([])
for border, scale in bodies:
    add(6,border)
    scales[6].append(scale)
if any(len(out[k]) != len(scales[k]) for k in scales):
    raise ValueError('River scale missing a matching path')
bank_islands = survey.bank_islands(water,out[6])
reaches_drawn = out[2]+out[4]
drawing = [LineString([(x/100000,y/100000) for x,y in q]) for q in out[3]+out[5]]
islands, sections = survey.refine_coasts(
    root, out[1], out[0], surveyed, road_lines, sites, reaches_drawn, out[6], fixed,
    drawing, cached_only='--cached-alternatives' in sys.argv)
mouths, bank_islands = survey.waterways(root, out[1], out[6], bank_islands, reaches_drawn)
survey.river_mouths(out[1], reaches_drawn, fixed, sections)
survey.trim_outlets(islands, reaches_drawn, fixed)
survey.trim_outlets(out[1], reaches_drawn, fixed, sections)
fixed.update(mouths)
shown = [line for k in (2,4) for line,z in zip(out[k],scales[k]) if z]
survey.complete_outlets(out[1],out[6],shown,fixed)
anchors = survey.chart_points(sites)
water_edges.refine_banks(root,out[6],bank_islands,road_lines+drawing,
                         anchors[0],fixed,'--cached-alternatives' in sys.argv,reaches_drawn,scales[6],out[1])
# Independent rounding of a common mouth can leave the coastal vertex
# one grid step away. Keep the pen from rounding off that contact.
near_tips = {(x+dx,y+dy) for x,y in survey.endpoints(shown)
             for dx in range(-2,3) for dy in range(-2,3) if dx*dx+dy*dy<=4}
for ring in out[0]+out[1]:
    fixed.update(near_tips.intersection(ring))
drawn = {i for i,z in starts.items() if z}
links = river_gaps.restore(root,out,scales,channels,drawn,water,sites,road_lines,
                           fixed,'--cached-alternatives' in sys.argv)
fixed.update(links)
recovered,changes,network = big_rivers.recover(root,out,scales,fixed,anchors,routes,
                                              '--cached-alternatives' in sys.argv)
print('Outlets traced along BIG rivers:',recovered)
# A surveyed bend may be needed only after restoring a river mouth.
land = STRtree(list(map(survey.polygon,out[1])))
inland = STRtree(list(water_edges.water_bodies(out[6],bank_islands)))
shores_at_risk = STRtree([*changes.geometries,*inland.geometries])
aligned = roads.align_crossings(root,road_sections,land,inland)
highways = list(aligned.values())
coastal_roads.follow_banks(root,highways,land,inland)
for (group,index),refined in zip(aligned,highways):
    if refined is not road_sections[group,index][1]:
        points = survey.grid(refined)
        out[group][index] = [p for j,p in enumerate(points) if not j or p!=points[j-1]]
    if len(shores_at_risk.query(refined,predicate='dwithin',distance=.002)):
        fixed.update(roads.shore_bends(out[group][index],shores_at_risk))
# Keep contacts on the finished coast, including stretches that
# never needed a survey replacement. Leave land borders open.
visible_rivers = [line for k in (2,4) for line,z in zip(out[k],scales[k]) if z]
survey.trim_outlets(out[1],visible_rivers,fixed,neighbours=out[0],banks=out[6])
river_gaps.trim_seams(out,scales,fixed)
places = list(survey.chart_places(sites))
settlements = [point for point,kind in places if kind in ('town','monument')]
road_paths = river_gaps.drawing(out[3]+out[5]).geometries
streams = river_gaps.drawing(out[2]+out[4]).geometries
# Neighbouring roads can also cross a generalised stretch of shore.
protected = [*anchors[1].geometries,*streams,*inland.geometries]
cached = '--cached-alternatives' in sys.argv
ponds = []
water_edges.dry_shores(root,out[0],list(map(survey.polygon,out[1])),settlements,road_paths,
                       protected,fixed,cached,ponds=ponds)
neighbours = list(map(survey.polygon,out[0]))
arcs = water_edges.dry_shores(root,out[1],neighbours,settlements,road_paths,protected,fixed,cached)
big_rivers.restore_bays(root,out[1],neighbours,arcs,STRtree(road_paths),
                         STRtree([*streams,*inland.geometries]),STRtree([p for p,_ in places]),fixed)
land = STRtree(list(map(survey.polygon,out[1])))
labels = [point for point,kind in places if kind=='lake']
obstacles = [point for point,kind in places if kind not in ('lake','marsh')]
strokes = [*road_paths,*streams]
barriers = [*strokes,*labels,*(p.boundary for p in land.geometries)]
water_edges.site_banks(root,out[6],bank_islands,settlements,barriers,fixed,'--cached-alternatives' in sys.argv)
water_edges.restore_bank_bends(water,out[6],bank_islands,settlements,barriers)
obstacles.extend(water_edges.water_bodies(out[6],bank_islands))
obstacles.extend(strokes)
lakes = named_lakes.discover(root,labels,land.geometries,obstacles,cached)
for lake in [*lakes,*(p.simplify(.00004) for p in ponds)]:
    if lake.interiors:
        bank_islands[len(out[6])] = water_edges.island_paths(lake)
    out[6].append(survey.grid(lake.exterior))
    scales[6].append(bank_zoom(lake))
# A river can meet the surveyed shore beyond the generalised coast.
visible = [r for k in (2,4) for r,z in zip(out[k],scales[k]) if z]
barriers = STRtree([*(p for p,_ in places),*water_edges.water_bodies(out[6],bank_islands)])
big_rivers.restore_headlands(root,out[1],list(map(survey.polygon,out[0])),river_gaps.drawing(visible),
                             barriers,STRtree(road_paths),fixed,'--cached-alternatives' in sys.argv)
# Check offshore ends and unfinished branches against the revised shore.
retraced,_,_ = big_rivers.recover(root,out,scales,fixed,anchors,STRtree(road_paths),
                               '--cached-alternatives' in sys.argv,retrace=True)
print('Coastal branches retraced along BIG rivers:',retraced)
# An inland confluence can lie in what the coarse coast treats as sea.
print('Estuaries restored:',estuaries.restore(root,out,scales,fixed,anchors,STRtree(road_paths)))
print('Broad lower courses restored:',broad_rivers.restore(
    root,out,scales,bank_islands,fixed,STRtree([p for p,_ in places]),STRtree(road_paths),network))
visible = [r for k in (2,4) for r,z in zip(out[k],scales[k]) if z]
print('Displaced lower courses restored:',river_courses.restore(
    root,visible,out[1],out[6],network,STRtree(big_coast.coastlines(root)),
    STRtree(road_paths),fixed,captions))
barriers = STRtree([*(p for p,_ in places),*road_paths,*routes.geometries,*river_gaps.drawing(out[2]+out[4]).geometries])
print('Detached banks joined to sea:',estuaries.complete(root,out[1],out[6],bank_islands,fixed,barriers))
contacts = river_gaps.bank_contacts(out[1],out[6])
if estuaries.realign(root,out,bank_islands,contacts,fixed,barriers):
    contacts = river_gaps.bank_contacts(out[1],out[6])
fixed.update(contacts)
# Check against the physical coast before pinning mouths on neighbouring
# country outlines, which also follow inland borders.
archive = archive_path(root,'https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip')
with shapefile.Reader(str(archive)) as src:
    coastlines = STRtree([LineString([(x*1e5,y*1e5) for x,y in part.coords])
                          for row in src.iterShapes(bbox=extent.bounds)
                          for part in parts(shape(row.__geo_interface__))])
fixed.update(river_gaps.plate_mouths(regional_rivers,out[0],out[0],coastlines,units=100))
final_reveals(out,scales)
# Only the country extract identifies a town as domestic. The main
# gazetteer also includes cities on the other side of the boundary.
domestic = STRtree([Point(x,y) for _,x,y,*_ in survey.chart_rows('detail','detailTowns')])
shared_islands.realign(root,out[1],out[0],domestic,fixed)
pins = junctions(out[2::2]) | mouths | links

encoded = [encode(group[:counts.get(i)],fixed) for i,group in enumerate(out[:6])]
detail = subprocess.check_output(['node','tools/shore-detail.cjs'],input=json.dumps(encoded[:2]),text=True)
Path('indonesia/coasts.js').write_text(
    '// Generated by tools/archipelago.py. Natural Earth, SRTM Water Body Data, BIG Rupabumi Indonesia (coast, land boundary, rivers and arterial roads), USGS Global Islands and World Bank / ESMAP (2017, CC BY 4.0).\n'
    '// Indonesian roads from Ditjen Bina Marga, Road Network National and Jalan Tol Operasi. See tools/roads.py.\n'
    '// Land boundary checks, border roads, city streets, motorway connections, riverside roads, bridge and estuary checks from © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).\n'
    '// River joins and outlets checked against ESA WorldCover 2021, EC JRC/Google Global Surface Water, Copernicus DEM GLO-30 and HydroRIVERS v1.0.\n'
    'const coasts='+json.dumps(encoded,separators=(',',':'))+';\n'
    'const shoreDetail='+detail.strip()+';\n'
    'const riverNames='+json.dumps(captions,separators=(',',':'))+';\n')

def append_lines(group):
    # The last base64 quartet may have padding. Re-encode just that
    # quartet with the new bytes to avoid decoding the map twice.
    tail = base64.b64decode(encoded[group][-4:])
    extra = base64.b64decode(encode(out[group][counts[group]:],pins))
    return base64.b64encode(tail+extra).decode()

def compact(value):
    return json.dumps(value,separators=(',',':'))

# Split the long bank stream across the two assets. Rejoin before
# decoding, so no extra path or bend is introduced at the file edge.
bank_pins = pins | contacts
for ring in out[6]:
    bank_pins.update(water_edges.bank_bends(ring))
bank_data = encode(out[6],bank_pins)
split = max(0,len(bank_data)-140000)
credit = ('// Generated alongside coasts.js by tools/archipelago.py. BIG Rupabumi Indonesia, SRTM Water Body Data, World Bank / ESMAP (2017, CC BY 4.0).\n'
          '// Banks adapted from ESA WorldCover 10 m 2021 v200 (https://doi.org/10.5281/zenodo.7254221, CC BY 4.0).\n'
          '// © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.\n')
Path('indonesia/river-links.js').write_text(credit +
    'const riverZoom='+compact(scales)+';\n'
    'const riverNameZoom='+compact(name_scales)+';\n'
    'coasts[2]=coasts[2].slice(0,-4)+"'+append_lines(2)+'";\n'
    'coasts[4]=coasts[4].slice(0,-4)+"'+append_lines(4)+'";\n'
    'coasts[6]="'+bank_data[:split]+'";\n')
Path('indonesia/river-banks.js').write_text(credit + 'coasts[6]+="'+bank_data[split:]+'";\nconst bankIslands='+compact(bank_islands)+';\n')
