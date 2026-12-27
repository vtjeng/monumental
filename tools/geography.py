"""Build the offline geographic review with python tools/geography.py [survey cache]."""
import argparse
import csv
import json
from pathlib import Path
import subprocess

from shapely import (LineString, Point, Polygon, STRtree, box, clip_by_rect, get_parts,
                     line_merge, prepare, set_precision, union_all)

import bridges
import confluences
import global_water
import shore
import shapefile
import survey
from survey import distance, length, metres
from transport import LONG_SPAN, surveyed_spans
import town_links
from water_survey import MARGIN
import worldcover

ROUTE_SPANS = ('open water','inland water','survey crossing')
WATER_SPANS = (*ROUTE_SPANS,'offshore span','offshore end')
RESULTS = Path('test-results')
HERE = Path(__file__).parent


def shapes(paths):
    # A rounded pen stroke can cross itself. Repair only the analysis
    # copy, retaining separate rings for islands inside lakes.
    rings = []
    for path in paths:
        if len(path)<3:
            continue
        p = Polygon(path)
        rings.append(p if p.is_valid else p.buffer(0))
    prepare(rings)
    return STRtree(rings)


def nearby(tree,area):
    return tree.geometries[sorted(tree.query(area,predicate='intersects'))]


def mask(line,tree):
    # Toggle on each enclosing ring, just as the atlas does when filling.
    parts = nearby(tree,line)
    if len(parts)==0:
        return Polygon()
    result = parts[0]
    for p in parts[1:]:
        result = result.symmetric_difference(p)
    return result


def crossings(line,land,lakes=None):
    # Clip against polygons directly. Subtracting a clipped copy of the
    # same line can leave long false gaps at floating-point intersections.
    ground = mask(line,land)
    sea = line.difference(ground) if not ground.covers(line) else LineString()
    inland = line.intersection(mask(line,lakes)) if lakes is not None else LineString()
    if not inland.is_empty:
        inland = inland.intersection(ground)
    for kind,wet in [('open water',sea),('inland water',inland)]:
        for segment in get_parts(line_merge(wet)):
            yield kind,list(segment.coords)


def river_focus(group,rivers,water):
    # Use the end nearest another water feature to frame the detail.
    # Source order does not tell us which end is downstream.
    best = float('inf')
    for i in group:
        line = rivers.geometries[i]
        for xy in (line.coords[0],line.coords[-1]):
            p = Point(xy)
            gap = p.distance(water.geometries[water.nearest(p)])
            for j in rivers.query(p,predicate='dwithin',distance=min(gap,.1)):
                if j not in group:
                    gap = min(gap,p.distance(rivers.geometries[j]))
            if gap<best:
                best = gap
                focus = xy
    return focus


def surveyed_river_gaps(folder, layers, tolerance, fetch):
    """Review missing reaches even when the drawing has another way out."""
    for *_,link in confluences.facing_ends(layers['rivers'],tolerance):
        if (len(layers['lakes'].query(link,predicate='dwithin',distance=tolerance))
                or not len(layers['land'].query(link,predicate='within'))):
            continue
        if confluences.covered(folder,link,fetch=fetch):
            local = len(layers['home'].query(link,predicate='intersects'))
            path = list(link.coords)
            yield dict(mode='rivers',kind='river gap',path=path,xy=path[0],
                       metres=round(length(path)),region='home' if local else 'surroundings')


def join_crossings(rows):
    # A bridge can split at a junction over water. Keep measurements for
    # each arm but give connected spans one reference and one local scope.
    ends = {}
    for i,row in enumerate(rows):
        if row['kind'] in ROUTE_SPANS:
            for pt in (row['path'][0],row['path'][-1]):
                ends.setdefault((row['mode'],row['kind'],tuple(pt)),[]).append(i)
    number = 0
    for members in ends.values():
        if 'crossing' in rows[members[0]]:
            continue
        group = set(members)
        pending = list(group)
        while pending:
            r = rows[pending.pop()]
            for pt in (r['path'][0],r['path'][-1]):
                for j in ends[r['mode'],r['kind'],tuple(pt)]:
                    if j not in group:
                        group.add(j)
                        pending.append(j)
        number += 1
        local = any(rows[j]['region']=='home' for j in group)
        for j in group:
            rows[j]['crossing'] = number
            if local:
                rows[j]['region'] = 'home'


def analyse(data):
    layers = {k:shapes(data[k]) for k in ('land','lakes','home')}
    layers['rivers'] = STRtree(list(map(LineString,data['rivers'])))
    water = STRtree([p.boundary for k in ('land','lakes') for p in layers[k].geometries])
    # A river can pass the connectivity check while crossing open sea.
    # Review the actual offshore part at full detail, including reaches
    # that return to land before the final outlet.
    for line in layers['rivers'].geometries:
        if not len(layers['home'].query(line,predicate='intersects')):
            continue
        ends = line.coords[0],line.coords[-1]
        for _,path in crossings(line,layers['land']):
            size = round(length(path))
            if size<50 or not len(layers['home'].query(LineString(path),predicate='dwithin',distance=.001)):
                continue
            kind = 'offshore end' if path[0] in ends or path[-1] in ends else 'offshore span'
            data['issues'].append(dict(mode='rivers',kind=kind,metres=size,path=path,region='home'))
    for mode,paths in data['routes'].items():
        layers[mode] = STRtree(list(map(LineString,paths)))
        if mode not in ('roads','railways'):
            continue
        for line in layers[mode].geometries:
            for kind,path in crossings(line,layers['land'],layers['lakes']):
                # Suppress sub-pixel pen nicks. Longer crossings are
                # evidence to inspect, including real bridges and ferries.
                size = round(length(path))
                if size<100:
                    continue
                local = len(layers['home'].query(LineString(path),predicate='dwithin',distance=.001))
                data['issues'].append(dict(mode=mode,kind=kind,metres=size,path=path,
                                           region='home' if local else 'surroundings'))
    for issue in data['issues']:
        if 'group' in issue:
            group = issue['group']
            issue['path'] = [river_focus(group,layers['rivers'],water)]
            issue['metres'] = round(sum(length(data['rivers'][i]) for i in group))
        if 'metres' not in issue:
            issue['metres'] = round(length(issue['path']))
        path = issue['path']
        if issue['kind'] in WATER_SPANS:
            issue['xy'] = LineString(path).interpolate(.5,normalized=True).coords[0]
        else:
            issue['xy'] = path[0]
    return layers

def priority(issue):
    kind = issue['kind']
    if issue.get('type')=='monument':
        return 4
    if issue['mode']=='places' or kind in ('early','late'):
        return 3
    if kind in WATER_SPANS and issue['metres']>=LONG_SPAN:
        return 2
    return 1


def groups(issues):
    # Bound the radius from the leading finding, rather than chaining
    # a string of neighbouring villages into a single regional case.
    ordered = sorted(issues,key=lambda z:(z['region']!='surroundings',priority(z),z['metres']),reverse=True)
    groups = []
    for issue in ordered:
        for group in groups:
            root = group[0]
            if (root['region']=='surroundings')!=(issue['region']=='surroundings'):
                continue
            if distance(issue['xy'],root['xy'])<=3000:
                group.append(issue)
                break
        else:
            groups.append([issue])
    return groups


def survey_paths(files):
    # Read only the local ArcGIS responses. A missing batch must never
    # trigger a download or imply there are no features in that area.
    for f in sorted(files):
        for row in json.loads(f.read_bytes())['features']:
            for path in (row.get('geometry') or {}).get('paths',[]):
                if len(path)>1:
                    yield LineString(path)


def references(folder):
    layers = {}
    for label,pattern in [('BIG coast','big/[0-9]*.json'),('Bina Marga roads','roads/national*.json'),
                          ('Bina Marga toll roads','roads/toll.json'),('World Bank rivers','rivers[0-9]*.json')]:
        lines = list(survey_paths(folder.glob(pattern)))
        if lines:
            layers[label] = STRtree(lines)
    for mode,name in [('railways','railroads'),('roads','roads'),('rivers','rivers_lake_centerlines')]:
        stem = 'ne_10m_'+name
        file = next((root/(stem+ext) for root in (folder,RESULTS) for ext in ('.shp','.zip')
                     if (root/(stem+ext)).exists()),None)
        if file:
            lines = []
            with shapefile.Reader(str(file)) as source:
                for feature in source.iterShapes():
                    cuts = list(feature.parts)+[len(feature.points)]
                    lines.extend(LineString(feature.points[a:b]) for a,b in zip(cuts,cuts[1:]) if b-a>=2)
            layers['Natural Earth '+mode] = STRtree(lines)
    return layers


def water_tiles(folder):
    files = sorted(folder.glob('[ew][0-9][0-9][0-9][ns][0-9][0-9][a-z].zip'))
    return {f.stem:survey.tile_bounds(f.stem) for f in files}


def missing_tiles(issues, tiles, *, places=(), routes=()):
    shapes = [Point(r['xy']) if r['mode']=='places' else LineString(r['path'])
              for r in issues if r['mode']=='places' or
              (r['region']=='home' and r['kind'] in WATER_SPANS)]
    # Survey the independent samples even when the drawing puts all
    # of them on land. A clean cache must find the same discrepancies.
    shapes.extend(Point(x,y) for _,x,y,_ in places)
    shapes.extend(line for _,line in routes)
    return survey.radar_cells(shapes) - {n[:-1] for n in tiles}


def home_routes(layers):
    # Check the part drawn on dry land. Existing coast and lake
    # crossings already have their own measurements and bridge checks.
    for mode in ('roads','railways'):
        if mode not in layers:
            continue
        for line in layers[mode].geometries:
            if line.length*111195<LONG_SPAN:
                continue
            home = mask(line,layers['home'])
            if home.is_empty:
                continue
            reach = line.intersection(home)
            if reach.is_empty:
                continue
            reach = reach.intersection(mask(reach,layers['land']))
            dry = reach.difference(mask(reach,layers['lakes']))
            for part in get_parts(line_merge(dry)):
                if part.length*111195>=LONG_SPAN:
                    yield mode,part


def surveyed_routes(routes, tiles, folder):
    # Restrict the additional review to long spans. At small streams
    # an ordinary bridge can be longer than the river is wide.
    tree = STRtree([line for _,line in routes])
    for i,part,size,_ in surveyed_spans(tree,tiles,folder):
        mode,_ = routes[i]
        yield dict(mode=mode,kind='survey crossing',metres=size,path=list(part.coords),
                   xy=part.interpolate(.5,normalized=True).coords[0],region='home')


def route_water(row, folder, fetch):
    if row['kind'] not in ROUTE_SPANS:
        return
    line = LineString(row['path'])
    # The map build often has a window centred on the crossing. Use
    # it only if it covers the whole route, including at tile seams.
    centre = line.centroid
    file = worldcover.window_file(folder,round(centre.x,2),round(centre.y,2))
    local = worldcover.water(folder,line) if file.exists() else None
    if local and local[0].covers(line):
        bounds,water = local
    else:
        bounds,water = worldcover.coverage(folder,line,fetch=fetch)
    if bounds.buffer(1e-8).covers(line):
        row['waterMetres'] = round(sum(length(list(p.coords)) for p in
                                       get_parts(line_merge(line.intersection(water)))))


def surveyed_places(places, issues, tiles, folder, *, missing=(), fetch=False):
    """Find places on surveyed water even if drawn on land."""
    reported = {(r['name'],*r['xy'],r['type']) for r in issues if r['mode']=='places'}
    anchors = [p for p in places if tuple(p) not in reported]
    points = STRtree([Point(x,y) for _,x,y,_ in anchors])
    def finding(i,area,source):
        site = points.geometries[i]
        name,x,y,kind = anchors[i]
        edge = area.boundary
        near = edge.interpolate(edge.project(site))
        return dict(mode='places',kind=source,name=name,type=kind,region='sheet',
                    xy=(x,y),path=[(x,y)],metres=round(distance((x,y),near.coords[0])))

    gaps = {i for cell in missing for i in points.query(survey.tile_bounds(cell))}
    for i,area in survey.water_hits(points,tiles,folder):
        if area.contains(points.geometries[i]):
            gaps.discard(i)
            yield finding(i,area,'surveyed water')

    # Missing SWBD coverage says nothing about land. Require a full
    # satellite neighbourhood, joining windows across seams first.
    checked = 0
    for i in sorted(gaps):
        point = points.geometries[i]
        zone = point.buffer(MARGIN)
        bounds,wet = worldcover.coverage(folder,zone,fetch=fetch)
        if not bounds.buffer(1e-8).covers(zone):
            continue
        checked += 1
        water = set_precision(wet,1e-7)
        if water.contains(point):
            yield finding(i,water,'satellite water')
    if gaps:
        print('WorldCover checked',checked,'of',len(gaps),'places with incomplete radar coverage',flush=True)


def compare(issue,tiles,folder):
    # A second shoreline can challenge the drawing or the point. Neither
    # is authority to move a village, close a channel or invent a bridge.
    kind = issue['kind']
    anchor = issue['mode']=='places'
    if not anchor and kind not in WATER_SPANS:
        return
    shape = Point(issue['xy']) if anchor else LineString(issue['path'])
    names = [n for n,tile in tiles.items() if tile.intersects(shape)]
    if not names or not union_all([tiles[n] for n in names]).covers(shape):
        return
    ground = union_all([survey.tile(folder,n,'BA040') for n in names])
    for code in ('BH080','BH140'):
        ground = ground.difference(union_all([survey.tile(folder,n,code) for n in names]))
    if anchor:
        issue['survey'] = 'land' if ground.covers(shape) else 'water'
    else:
        ratio = ground.intersection(shape).length/shape.length
        value = '100%' if ground.covers(shape) else '0%' if ratio<1e-8 else f'{ratio:.1%}'
        issue['survey'] = value+' on land'


def town_alternative(row, links, layers, tiles, folder, fetch):
    # Require the charted point to be wet in three independent views.
    # A changing river or a dated shoreline alone cannot justify a move.
    if (row.get('type')!='town' or row.get('survey')!='water'
            or 'occurrence' not in row or row['occurrence'][0]<=50):
        return
    old = tuple(row['xy'])
    if old not in links:
        return
    code,xy,names = links[old]
    # Reject implausible links to distant namesakes before framing the panel.
    if row['name'].casefold() not in names or distance(old,xy)>5000:
        return
    point = Point(xy)
    if not mask(point,layers['land']).contains(point) or mask(point,layers['lakes']).covers(point):
        return
    candidate = dict(mode='places',kind='town',xy=xy)
    compare(candidate,tiles,folder)
    if candidate.get('survey')!='land':
        return
    for position,wet in [(Point(old),True),(point,False)]:
        area = position.buffer(MARGIN)
        bounds,water = worldcover.coverage(folder,area,fetch=fetch)
        if not bounds.buffer(1e-8).covers(area):
            return
        if (wet and not water.contains(position)) or (not wet and water.intersects(area)):
            return
    pixels = global_water.occurrence(folder,*xy,fetch=fetch)
    if len(pixels)==25 and max(pixels)<50:
        row['alternative'] = code,xy


def frame(group):
    # Local north-up view with a common scale for both panels.
    points = [p for row in group for p in row['path']]
    points.extend(r['alternative'][1] for r in group if 'alternative' in r)
    lon,lat = group[0]['xy']
    if group[0]['kind']=='late':
        (a,b),(x,y) = group[0]['path']
        lon,lat = (a+x)/2,(b+y)/2
    dx,dy = metres(lat)
    radius = max(max(abs(x-lon)*dx,abs(y-lat)*dy*1.6) for x,y in points)
    width = max(5000,2.5*radius,4*group[0]['metres'] if group[0]['mode']=='places' else 0)
    w,h = width/(2*dx),width/(3.2*dy)
    return box(lon-w,lat-h,lon+w,lat+h),round(width)


def crop(bounds):
    west,south,east,north = bounds.bounds
    scale = 640/(east-west)
    def xy(x,y):
        return [round((x-west)*scale),round((north-y)*400/(north-south))]

    def paths(shape):
        if shape.is_empty:
            return
        if shape.geom_type=='Polygon':
            for ring in [shape.exterior,*shape.interiors]:
                yield from paths(ring)
        elif hasattr(shape,'geoms'):
            for part in shape.geoms:
                yield from paths(part)
        else:
            yield 'M'+' '.join('%d,%d'%tuple(xy(x,y)) for x,y in shape.coords)

    def trace(shapes):
        return ''.join(path for s in shapes for path in
                       paths(clip_by_rect(s,west,south,east,north).simplify(.45/scale)))
    return xy,trace


def panel(group,data,layers,refs,tiles,folder,towns):
    lead = group[0]
    view,width = frame(group)
    xy,trace = crop(view)
    drawn = {name:trace(nearby(tree,view)) for name,tree in layers.items() if name!='home'}
    sources = {}
    for name,tree in refs.items():
        path = trace(nearby(tree,view))
        if path:
            sources[name] = path
    # Preserve tile limits so blank regions cannot be read as surveyed water.
    coverage = [n for n,tile in tiles.items() if tile.intersects(view)]
    if coverage:
        sources['SWBD coverage'] = trace(tiles[n] for n in coverage)
        sources['SWBD land'] = trace(survey.tile(folder,n,'BA040') for n in coverage)
        sources['SWBD water'] = trace(survey.tile(folder,n,code) for n in coverage for code in ('BH080','BH140'))
    if any('permanentWater' in r or r['kind']=='river gap' for r in group):
        bounds,wet = worldcover.coverage(folder,view,fetch=False)
        sources['WorldCover coverage'] = trace([bounds])
        sources['WorldCover water'] = trace([wet])
    for issue in group:
        if 'alternative' in issue:
            issue['candidateMark'] = xy(*issue['alternative'][1])
        if 'deck' in issue:
            issue['deck'] = trace([issue['deck']])
        if 'at' in issue:
            # Show the network at the flagged threshold as well as at
            # full detail. A later lake can also supply a river outlet.
            issue['visible'] = {}
            for key in (['rivers','lakes'] if issue['kind']=='early' else [issue['mode']]):
                tree = layers[key]
                paths = (tree.geometries[j] for j in tree.query(view,predicate='intersects')
                         if data['starts'][key][j]<=issue['at'])
                issue['visible'][key] = trace(paths)
        if 'group' in issue:
            issue['focus'] = trace(layers['rivers'].geometries[issue['group']])
        elif issue['kind'] in WATER_SPANS:
            issue['focus'] = trace([LineString(issue['path'])])
        elif len(issue['path'])==2:
            issue['other'] = xy(*issue['path'][1])
        issue['mark'] = xy(*issue['xy'])
    p = Point(lead['xy'])
    town = towns.nearest(p)
    title = lead.get('name')
    if lead['kind']=='late' and town is not None and lead['metres']>15000:
        names = [data['towns'][towns.nearest(Point(pt))][0] for pt in lead['path']]
        title = 'Between '+' and '.join(names)
    if not title and town is not None:
        name,x,y = data['towns'][town]
        km = distance(lead['xy'],(x,y))/1000
        if km<100:
            title = f'{round(km)} km from {name}' if km>=2 else 'Near '+name
    return dict(volume=data['volume'],title=title or 'Map detail',width=width,drawn=drawn,
                survey=sources,rows=group,units=data['units'])


def water_history(issue, folder, fetch):
    if issue['mode']!='places':
        return
    # Keep the two surveys independent. A historic settlement may
    # predate a reservoir, and an empty cache says nothing about land.
    point = Point(issue['xy'])
    bounds,water = worldcover.coverage(folder,point.buffer(MARGIN),fetch=fetch)
    if bounds.buffer(1e-8).covers(point):
        issue['permanentWater'] = bool(water.covers(point))
    pixels = global_water.occurrence(folder,*issue['xy'],fetch=fetch)
    if len(pixels)==25 and max(pixels)<=100:
        issue['occurrence'] = [pixels[12],min(pixels),max(pixels)]


def report(folder,fetch=False,fetch_bridges=False):
    refs = references(folder)
    links = town_links.load(folder,fetch)
    tiles = water_tiles(folder)
    cases = []
    registry = json.loads((HERE/'volumes.json').read_text())
    for volume in registry:
        data = json.loads(subprocess.check_output(['node',HERE/'geography.cjs',volume]))
        layers = analyse(data)
        data['issues'].extend(surveyed_river_gaps(folder,layers,data['tolerance'],fetch))
        routes = list(home_routes(layers))
        missing = missing_tiles(data['issues'],tiles,places=data['landPlaces'],routes=routes)
        if missing and fetch:
            folder.mkdir(parents=True,exist_ok=True)
            shore.fetch_tiles(folder,missing)
            tiles = water_tiles(folder)
            missing -= {n[:-1] for n in tiles}
        if missing:
            print(volume,'missing SWBD cells:',*sorted(missing),flush=True)
        data['issues'].extend(surveyed_places(data['landPlaces'],data['issues'],tiles,folder,
                                               missing=missing,fetch=fetch))
        data['issues'].extend(surveyed_routes(routes,tiles,folder))
        join_crossings(data['issues'])
        decks = bridges.decks(folder,data['issues'],fetch_bridges)
        for row in data['issues']:
            compare(row,tiles,folder)
            water_history(row,folder,fetch)
            town_alternative(row,links,layers,tiles,folder,fetch)
            route_water(row,folder,fetch)
            if 'crossing' in row:
                match = bridges.match(LineString(row['path']),decks[row['mode']])
                if match:
                    row['overlap'],row['deck'] = match
        data['towns'] = [(name,x,y) for name,x,y,k in data['landPlaces']
                         if k in ('town','historic post town')]
        towns = STRtree([Point(x,y) for _,x,y in data['towns']])
        clusters = groups(data['issues'])
        print(volume,len(data['issues']),'findings in',len(clusters),'areas',flush=True)
        for group in clusters:
            cases.append(panel(group,data,layers,refs,tiles,folder,towns))
    return cases


def write(cases,folder):
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'geography.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['area','volume','vicinity','scope','layer','issue','name','type','longitude','latitude',
                         'metres','SWBD at location','visible from','joined at','units','stroke count','path lon lat','crossing in volume','OSM bridge overlap %','WorldCover 2021 water metres',
                         'GeoNames ID','Alternative longitude','Alternative latitude','WorldCover 2021 permanent water at marker',
                         'Water frequency 1984–2024 %','Minimum in 5×5 pixels %','Maximum in 5×5 pixels %'])
        for i,case in enumerate(cases,1):
            for row in case['rows']:
                code,(lon,lat) = row.get('alternative',('',('','')))
                writer.writerow([i,case['volume'],case['title'],row['region'],row['mode'],row['kind'],
                                 row.get('name',''),row.get('type',''),*(round(v,6) for v in row['xy']),
                                 row['metres'],row.get('survey',''),row.get('at',''),row.get('until',''),
                                 case['units'],len(row.get('group',[])) or '',
                                 ' '.join(f'{x:.6f},{y:.6f}' for x,y in row['path']),
                                 row.get('crossing',''),row.get('overlap',''),row.get('waterMetres',''),
                                 code,lon,lat,{True:'yes',False:'no'}.get(row.get('permanentWater'),''),
                                 *row.get('occurrence',['','',''])])
    for case in cases:
        for row in case['rows']:
            del row['path']
    payload = json.dumps(cases,separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')
    template = (HERE/'geography.html').read_text()
    (folder/'geography.html').write_text(template.replace('/*CASES*/',payload))


if __name__=='__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('survey',type=Path,nargs='?',default=RESULTS/'survey')
    args.add_argument('--fetch-missing',action='store_true',
                      help='Download survey tiles, linked gazetteers and satellite evidence for findings.')
    args.add_argument('--fetch-bridges',action='store_true',
                      help='Cache OpenStreetMap bridge traces near road and railway crossings.')
    options = args.parse_args()
    subprocess.run(['node',HERE/'stage.mjs'],check=True)
    write(report(options.survey,options.fetch_missing,options.fetch_bridges),RESULTS)
