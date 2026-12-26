"""Check both approaches to long coastal road crossings against mapped bridges."""
from collections import defaultdict

from shapely import LineString, MultiLineString, Point, Polygon, STRtree, get_parts, line_merge, union_all
from shapely.ops import nearest_points, substring

import openstreetmap
import transport
import worldcover


def continuations(road, ends):
    yield road
    for k in (0,-1):
        for arm in ends.get(road.coords[k],()):
            if arm is road:
                continue
            route = line_merge(MultiLineString([road,arm]))
            if isinstance(route,LineString) and route.is_simple and not route.is_closed:
                yield route


def bridged_routes(ways, key, minimum, *, through_fork=False):
    roads,bridges = defaultdict(list),defaultdict(list)
    for way in ways:
        tags = way['tags']
        ref = tags.get(key)
        if not ref:
            continue
        line = LineString([(p['lon'],p['lat']) for p in way['geometry']])
        roads[ref].append(line)
        if tags.get('bridge','no')!='no':
            bridges[ref].append(line)
    for ref,parts in bridges.items():
        decks = STRtree([p for p in get_parts(line_merge(MultiLineString(parts))) if p.length>minimum])
        chains = get_parts(line_merge(MultiLineString(roads[ref])))
        ends = defaultdict(list)
        if through_fork:
            for chain in chains:
                for k in (0,-1):
                    ends[chain.coords[k]].append(chain)
        for road in chains:
            for j in decks.query(road,predicate='covers'):
                for route in continuations(road,ends):
                    yield route,decks.geometries[j]


def crossings(ways, minimum):
    # At a bypass the road into town may change class. Explore one
    # fork on a common route number, current or former. Both dry ties
    # must still match, and revise rejects conflicting alternatives.
    yield from bridged_routes(ways,'highway',minimum)
    for key in ('ref','ref:old'):
        yield from bridged_routes(ways,key,minimum,through_fork=True)


def approaches(line, gap, road, bridge):
    a,b = sorted(line.project(Point(gap.coords[k])) for k in (0,-1))
    u,v = sorted(road.project(Point(bridge.coords[k])) for k in (0,-1))
    if line.project(road.interpolate(u))>line.project(road.interpolate(v)):
        road = road.reverse()
        u,v = road.length-v,road.length-u
    # Find one tie beyond each end of the bridge and the drawn inlet.
    if min(a,line.length-b,u,v-u,road.length-v)<=.002:
        return
    p,x = nearest_points(substring(line,max(0,a-.06),a),substring(road,0,u-.002))
    q,y = nearest_points(substring(line,b,min(b+.06,line.length)),substring(road,v+.002,road.length))
    left,right = p.distance(x),q.distance(y)
    if max(left,right)>.005:
        return
    # Take up a small offset gradually on the dry approaches.
    start,end = line.project(p)-3*left,line.project(q)+3*right
    if start<=0 or end>=line.length:
        return
    section = substring(road,road.project(x),road.project(y)).simplify(.00008)
    coords = list(section.coords)
    if left>1e-10:
        coords.insert(0,line.interpolate(start).coords[0])
    if right>1e-10:
        coords.append(line.interpolate(end).coords[0])
    before,new = substring(line,start,end),LineString(coords)
    if (new.is_simple and .8<new.length/before.length<1.2
            and new.hausdorff_distance(before)<.02):
        return start,end,new


def confirmed(old, new, bridge, bounds, water):
    if not bounds.covers(old) or not bounds.covers(new):
        return
    # Reject flyovers and candidate routes that still run through
    # water away from their surveyed deck.
    wet = new.intersection(water)
    if (bridge.intersection(water).length>.5*bridge.length
            and wet.difference(bridge.buffer(.0005)).length<.0005
            and old.intersection(water).length-wet.length>.009):
        return True


def restore(folder, lines, coast, home):
    mainland = max((Polygon(r) for r in home.geoms if len(r.coords)>3),key=lambda p:p.area).buffer(0)
    shore = mainland.boundary.intersection(coast)
    paths = STRtree(lines)
    gaps = [(i,gap) for i in paths.query(shore,predicate='intersects')
            for gap in get_parts(lines[i].difference(mainland))
            if .009<gap.length<.15 and gap.distance(shore)<.001]
    if not gaps:
        return
    clauses = []
    for zone in get_parts(union_all([gap.envelope.buffer(.07).envelope for _,gap in gaps])):
        x,y,u,v = zone.bounds
        clauses.append(f'way["highway"~"^(motorway|trunk|primary)$"]({y:.2f},{x:.2f},{v:.2f},{u:.2f});')
    ways = openstreetmap.fetch(folder,'arterials','('+''.join(sorted(clauses))+');')
    options = list(crossings(ways,.003))
    decks = STRtree([bridge for _,bridge in options])
    edits = defaultdict(list)
    for i,gap in gaps:
        nearby = decks.query(gap,predicate='dwithin',distance=.02)
        for j in sorted(nearby):
            road,bridge = options[j]
            change = approaches(lines[i],gap,road,bridge)
            if change:
                a,b,new = change
                original = substring(lines[i],a,b)
                bounds,water = worldcover.along(folder,original.union(new))
                if confirmed(original,new,bridge,bounds,water):
                    edits[i].append(change)
    for i,options in edits.items():
        revised = transport.revise(lines[i],options,paths,i)
        if revised:
            lines[i] = LineString([(round(x,4),round(y,4)) for x,y in revised.coords])
