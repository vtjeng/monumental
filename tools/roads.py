"""Indonesian national roads and operating toll roads, Ditjen Bina Marga."""
from collections import defaultdict
import json
import subprocess
from urllib.parse import urlencode

from shapely import LineString, Point, Polygon, STRtree, union_all
from shapely.ops import substring

import arterials
import bridges
import interchanges

SERVICE = 'https://gisportal.binamarga.pu.go.id/arcgis/rest/services/'
NATIONAL = 'Jalan/Road_Network_National/MapServer/0'
TOLL = 'Tol/Jalan_Tol_Operasi/MapServer/0'


def query(folder, layer, name, **params):
    file = folder/(name+'.json')
    if file.exists():
        raw = file.read_bytes()
    else:
        url = SERVICE+layer+'/query?'+urlencode(dict(f='json', **params))
        raw = subprocess.check_output(['curl','-fsSL','--retry','2',url])
    result = json.loads(raw)
    if 'error' in result or result.get('exceededTransferLimit'):
        raise ValueError('Incomplete Bina Marga response for '+name)
    if not file.exists():
        file.write_bytes(raw)
    return result


def repeats_route(road, network, codes, tolerance):
    # Toll records use a separate numbering system. Only compare their
    # geometry with roads identified as toll roads in the other survey.
    a = road['attributes']
    code = 'toll' if (a['LINK_NAME'] or '').casefold().startswith('tol ') else a['ROUTEID']
    if not code or not road['geometry']['paths']:
        return False
    for path in road['geometry']['paths']:
        line = LineString(path)
        # An unmatched tip can be the only approach to a junction.
        for end in (path[0],path[-1]):
            if not len(network.query(Point(end),predicate='dwithin',distance=tolerance)):
                return False
        # A route number can describe many sections. Require nearly the
        # whole trace on one of them, allowing different cuts at junctions.
        nearby = network.query(line,predicate='dwithin',distance=tolerance)
        matches = (network.geometries[i] for i in nearby if codes[i]==code)
        if not any(line.difference(other.buffer(tolerance)).length<=.05*line.length for other in matches):
            return False
    return True


def links(root):
    folder = root/'roads'
    folder.mkdir(exist_ok=True)
    # Read every batch, including the short streets between longer links.
    # The ArcGIS object IDs are sparse. A count alone cannot detect a
    # duplicated page or the loss of one particular mountain pass.
    ids = sorted(query(folder,NATIONAL,'ids',where='1=1',returnIdsOnly='true')['objectIds'])
    if not ids or len(set(ids))!=len(ids):
        raise ValueError('Review Bina Marga road index')
    options = dict(outSR=4326,geometryPrecision=5,maxAllowableOffset=.00018)
    fields = 'OBJECTID,ROUTEID,LINK_NAME,REAL_LENGTH,BM_PROV_ID,ROAD_FUNCTION,ROAD_STATUS,ROAD_CLASS,DESCRIPTION'
    selected = []
    for i in range(0,len(ids),400):
        batch = ids[i:i+400]
        roads = query(folder,NATIONAL,'national'+str(i),
                      where=f'OBJECTID BETWEEN {batch[0]} AND {batch[-1]}',
                      outFields=fields,**options)['features']
        roads.sort(key=lambda road:road['attributes']['OBJECTID'])
        if [r['attributes']['OBJECTID'] for r in roads]!=batch:
            raise ValueError('Review Bina Marga road batch '+str(i))
        for road in roads:
            a = road['attributes']
            # Include the arterial approaches maintained outside the
            # national classification, e.g. Simpang Haru in Padang.
            main = a['ROAD_FUNCTION'] in ('A','A (BA)')
            if a['ROAD_STATUS']=='N' or main:
                selected.append((main,road))

    # One carriageway per expressway. The operating service also lists
    # construction work, and is separate from the non-toll survey.
    toll = query(folder,TOLL,'toll',where='1=1',outFields='*',**options)
    if not toll['features']:
        raise ValueError('Missing Bina Marga toll roads')
    operating = [r for r in sorted(toll['features'],key=lambda r:r['attributes']['OBJECTID'])
                 if r['attributes']['JALUR']=='A' and r['attributes']['STATUS'].startswith('Operasi')]
    national = [r for _,r in selected if r['attributes']['ROAD_STATUS']=='N']
    paths,codes = [],[]
    for road in national+operating:
        a = road['attributes']
        for path in road['geometry']['paths']:
            paths.append(LineString(path))
            codes.append('toll' if 'JALUR' in a else a['ROUTEID'])
    network = STRtree(paths)
    # Both centre lines were independently simplified by the provider.
    tolerance = 2*options['maxAllowableOffset']
    for main,road in selected:
        if road['attributes']['ROAD_STATUS']=='N' or not repeats_route(road,network,codes,tolerance):
            yield main,road
    for road in operating:
        yield True,road


def through_roads(lines, major):
    # A classified arterial can temporarily become a collector, even
    # for a single block in town. Follow unbranched sections between two
    # arterial ends. Never infer a turn at a fork or a grade crossing.
    ends = defaultdict(list)
    for i,line in enumerate(lines):
        ends[line.coords[0]].append(i)
        ends[line.coords[-1]].append(i)
    tips = {p for p,edges in ends.items() if sum(major[i] for i in edges)==1}
    for start in tips:
        for i in ends[start]:
            point, chain = start, []
            while not major[i]:
                chain.append(i)
                line = lines[i]
                point = line.coords[-1] if line.coords[0]==point else line.coords[0]
                if point in tips:
                    if point!=start:
                        for j in chain:
                            major[j] = True
                    break
                if len(ends[point])!=2:
                    break
                a,b = ends[point]
                i = a if i==b else b


def connected_ranks(lines, ranks):
    """Reveal through links with the routes at both ends, tier by tier."""
    result = list(ranks)
    for tier in sorted(set(ranks))[:-1]:
        visible = [r<=tier for r in result]
        through_roads(lines,visible)
        for i,show in enumerate(visible):
            if show and result[i]>tier:
                result[i] = tier
    return result


def network(root):
    lines,major = [],[]
    motorways = []
    for main,road in links(root):
        for path in road['geometry']['paths']:
            line = LineString(path)
            if line.length:  # Two parts of 63028 repeat a single coordinate.
                lines.append(line)
                major.append(main)
                if 'JALUR' in road['attributes']:
                    motorways.append(line)

    city = list(arterials.connections(root,lines,major,motorways))
    lines.extend(city)
    major.extend([True]*len(city))
    through_roads(lines,major)
    candidates = list(interchanges.approaches(motorways))
    ways = interchanges.survey(root/'roads',candidates)
    ramps = list(interchanges.ramps(motorways,candidates,ways))
    return lines,major,ramps


def trace(lines, major, ramps, local):
    lines = [*lines,*ramps]
    # Protect junctions before simplification. An end can meet the middle
    # of a through road within the survey's generalisation error. Keep the
    # nearest point on that road without extending either line across a gap.
    tree = STRtree(lines)
    stops = defaultdict(set)
    for i,line in enumerate(lines):
        for point in (Point(line.coords[0]),Point(line.coords[-1])):
            for j in tree.query(point,predicate='dwithin',distance=.0002):
                if i!=j:
                    distance = lines[j].project(point)
                    if 0 < distance < lines[j].length:
                        stops[j].add(distance)
    for i,line in enumerate(lines):
        cuts = [0,*sorted(stops[i]),line.length]
        # Keep the curve of a short slip road, even away from monuments.
        ramp = i>=len(major)
        tolerance = .00009 if ramp else .00035 if local.intersects(line) else .00065
        for a,b in zip(cuts,cuts[1:]):
            section = substring(line,a,b) if len(cuts)>2 else line
            yield 3 if ramp or major[i] else 5,section,section.simplify(tolerance)


def align_crossings(folder, sections, islands, water):
    # Batch just the spans where a shortcut displaced the crossing.
    # Surveying all roads would include many thousands of dry bends.
    spans = []
    result = {}
    pending = []

    def defer(span):
        spans.append(span)
        return False

    for key,(source,sketch) in sections.items():
        before = len(spans)
        result[key] = restore_bends(source,sketch,islands,water,defer)
        if len(spans)>before:
            pending.append(key)
    if pending:
        decks = bridges.survey(folder,spans)['roads']

        def confirmed(span):
            match = bridges.match(span,decks)
            return match is not None and match[1].buffer(.00017).covers(span)

        for key in pending:
            result[key] = restore_bends(*sections[key],islands,water,confirmed)
    return result


def restore_bends(source, sketch, islands, water, confirm=None):
    """Keep shortcuts from inventing, lengthening or displacing crossings."""
    def crosses(line):
        return len(water.query(line,predicate='crosses')) or len(islands.query(line,predicate='crosses'))

    def dry(line):
        return not len(water.query(line,predicate='intersects')) and len(islands.query(line,predicate='within'))

    def over_water(line):
        parts = islands.geometries[islands.query(line,predicate='intersects')]
        ground = parts[0] if len(parts)==1 else union_all(parts)
        wet = line.difference(ground)
        for j in water.query(line,predicate='intersects'):
            wet = wet.union(line.intersection(water.geometries[j]))
        return wet

    if not crosses(sketch):
        return sketch
    points = list(source.coords)
    result = []
    start = 0
    for a,b in zip(sketch.coords,sketch.coords[1:]):
        # Douglas-Peucker keeps an ordered subset of the source vertices.
        end = points.index(b,start+1)
        if end>start+1 and crosses(chord:=LineString([a,b])):
            section = LineString(points[start:end+1])
            if dry(section):
                # About nine metres, below one pixel at most scales.
                bend = section.simplify(.00008)
                if not dry(bend):
                    bend = section
                result.extend(bend.coords[:-1])
                start = end
                continue
            # A shortcut can slide a bridge along a river even if it
            # crosses the same width of water. Retain the survey when
            # the crossing moves by over one pixel at the closest view.
            wet = over_water(chord).length
            actual = over_water(section)
            displaced = (confirm and wet>.0005 and actual.geom_type=='LineString'
                         and .0005<actual.length<=wet+.0005
                         and not chord.buffer(.00017).covers(actual) and confirm(actual))
            if wet>.0005 and (actual.length<min(wet-.0005,.8*wet) or displaced):
                result.extend(section.coords[:-1])
                start = end
                continue
        result.append(a)
        start = end
    return LineString([*result,points[-1]])


def shore_bends(points, shores):
    """Pin a road corner if rounding it could take the stroke over water."""
    for a,b,c in zip(points,points[1:],points[2:]):
        # linework.js rounds within half of each adjoining segment.
        # The entire quadratic lies inside this triangle.
        x,y = b
        legs = [((x+a[0])/2e5,(y+a[1])/2e5),(x/1e5,y/1e5),((x+c[0])/2e5,(y+c[1])/2e5)]
        triangle = Polygon(legs)
        if (triangle.area and len(shores.query(triangle,predicate='intersects'))
                and not len(shores.query(LineString(legs),predicate='intersects'))):
            yield b
