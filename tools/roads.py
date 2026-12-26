"""Indonesian national roads and operating toll roads, Ditjen Bina Marga."""
from collections import defaultdict
import json
import subprocess
from urllib.parse import urlencode

from shapely import LineString, Point, Polygon, STRtree, union_all
from shapely.ops import substring

import interchanges

SERVICE = 'https://gisportal.binamarga.pu.go.id/arcgis/rest/services/'
NATIONAL = 'Jalan/Road_Network_National/MapServer/0'
TOLL = 'Tol/Jalan_Tol_Operasi/MapServer/0'

# The national links stop at the city streets in Padang. Complete the
# arterial circuit to the shared junction in BIG Rupabumi Indonesia,
# layer 833, OBJECTIDs 611, 620 and 562 respectively. The last joins the
# bypass at their surveyed crossing. Coordinates rounded to the chart grid.
# https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer/833
PADANG = [
    [(100.37786,-.94555),(100.37633,-.94465),(100.37601,-.94339),
     (100.36662,-.94653),(100.36299,-.94830)],
    [(100.35098,-.90417),(100.35104,-.90596),(100.35349,-.90813),
     (100.35722,-.91298),(100.35992,-.91712),(100.36132,-.91989),
     (100.36133,-.93848),(100.36299,-.94830)],
    [(100.38343,-.98875),(100.38413,-.98606),(100.38331,-.98293),
     (100.38234,-.98017),(100.37977,-.97646),(100.37899,-.96940),
     (100.37928,-.96256),(100.37857,-.95920),(100.37752,-.95814),
     (100.37491,-.95703),(100.37089,-.95679),(100.36914,-.95571),
     (100.36397,-.95444),(100.36354,-.95027),(100.36299,-.94830)]
]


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
            # Two supplemental traces duplicate other records. Cisumdawu
            # belongs to the toll survey, and Lombok's airport bypass has
            # its own national record. Route IDs alone are not unique.
            if a['ROAD_STATUS']=='N' or (main and a['LINK_NAME'] not in (
                    'Tol Cisumdawu Seksi 1','BANDARA INTERNASIONAL LOMBOK (BIL) - MANDALIKA')):
                yield main,road

    # One carriageway per expressway. The operating service also lists
    # construction work, and is separate from the non-toll survey.
    toll = query(folder,TOLL,'toll',where='1=1',outFields='*',**options)
    if not toll['features']:
        raise ValueError('Missing Bina Marga toll roads')
    for road in sorted(toll['features'],key=lambda r:r['attributes']['OBJECTID']):
        a = road['attributes']
        if a['JALUR']=='A' and a['STATUS'].startswith('Operasi'):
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
    lines = [LineString(path) for path in PADANG]
    major = [True]*len(lines)
    motorways = []
    for main,road in links(root):
        for path in road['geometry']['paths']:
            line = LineString(path)
            if line.length:  # Two parts of 63028 repeat a single coordinate.
                lines.append(line)
                major.append(main)
                if 'JALUR' in road['attributes']:
                    motorways.append(line)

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


def restore_bends(source, sketch, islands, water):
    """Keep shortcuts from inventing a crossing or lengthening an existing one."""
    def crosses(line):
        return len(water.query(line,predicate='crosses')) or len(islands.query(line,predicate='crosses'))

    def dry(line):
        return not len(water.query(line,predicate='intersects')) and len(islands.query(line,predicate='within'))

    def over_water(line):
        parts = islands.geometries[islands.query(line,predicate='intersects')]
        ground = parts[0] if len(parts)==1 else union_all(parts)
        inland = line.intersection(ground)
        for j in water.query(inland,predicate='intersects'):
            inland = inland.difference(water.geometries[j])
        return line.length-inland.length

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
            # Keep actual bridges. Only undo a shortcut if it adds
            # appreciably more water than the surveyed route (at least
            # the 55 m allowance used when fitting the shore).
            wet = over_water(chord)
            if wet>.0005 and over_water(section)<min(wet-.0005,.8*wet):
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
