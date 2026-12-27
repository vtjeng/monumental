"""Check both approaches to long coastal road crossings against mapped bridges."""
from collections import defaultdict

from shapely import LineString, MultiLineString, Point, Polygon, STRtree, get_parts, line_merge, union_all
from shapely.ops import nearest_points, substring

import openstreetmap
import survey
import transport
import water_edges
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


def groups(ways, key):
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
    return roads,bridges


def routes(roads, bridges, minimum, through_fork):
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


def bridged_routes(ways, key, minimum, *, through_fork=False):
    yield from routes(*groups(ways,key),minimum,through_fork)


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


def surveyed_junctions(ways):
    # A numbered road ends at a vertex of the through highway. Split
    # there, never at a nearby flyover or an inferred intersection.
    roads,bridges = groups(ways,'ref')
    ends = defaultdict(list)
    for parts in roads.values():
        for road in get_parts(line_merge(MultiLineString(parts))):
            if road.length>.02:
                ends[road.coords[0]].append(road)
                ends[road.coords[-1]].append(road.reverse())
    for road,deck in routes(roads,bridges,.003,True):
        for xy in road.coords[1:-1]:
            if xy not in ends or Point(xy).distance(deck)>.03:
                continue
            point = Point(xy)
            k = road.project(point)
            for branch in ends[xy]:
                if not road.intersection(branch).equals(point):
                    continue
                left,right = substring(road,k,0),substring(road,k,road.length)
                if right.covers(deck):
                    left,right = right,left
                if left.covers(deck):
                    yield deck,(left,right,branch)


def tie_arm(old, arm, inland):
    # Find a tie beyond the junction and any bridge. Blend only a small
    # residual offset into the unchanged road.
    if min(old.length,arm.length)<inland+.01:
        return
    x,y = nearest_points(substring(old,inland,.07),substring(arm,inland,.075))
    a,b = old.project(x),arm.project(y)
    offset = x.distance(y)
    if offset>.003 or b<=0 or not .6<a/b<1.5:
        return
    new = substring(arm,0,b).simplify(.00008)
    if offset>1e-10:
        a += 3*offset
        if a>=old.length:
            return
        new = LineString([*new.coords,old.interpolate(a)])
    before = substring(old,0,a)
    if before.hausdorff_distance(new)<.02:
        return before,new,substring(old,a,old.length)


def junction_edit(folder, paths, indices, node, deck, arms):
    inland = max(arms[0].project(Point(p)) for p in deck.coords)+.003
    pieces = []
    for j,arm in zip(indices,arms):
        line = paths.geometries[j]
        reverse = line.coords[-1]==node
        change = tie_arm(line.reverse() if reverse else line,arm,inland if not pieces else .02)
        if not change:
            return
        before,new,tail = change
        if any(k not in indices for p in (before,new)
               for k in paths.query(p,predicate='dwithin',distance=.001)):
            return
        coords = [*new.coords,*list(tail.coords)[1:]]
        full = LineString([(round(x,4),round(y,4)) for x,y in coords])
        if not full.is_simple:
            return
        pieces.append((before,new,full.reverse() if reverse else full))
    # Preserve exactly one common node and check all three approaches
    # together. The incoming bridge can still span most of the water.
    revised = [full for _,_,full in pieces]
    if not MultiLineString(revised).is_simple:
        return
    old = MultiLineString([p for p,_,_ in pieces])
    new = MultiLineString([p for _,p,_ in pieces])
    area = old.union(new)
    bounds,water = worldcover.coverage(folder,area)
    corridor = deck.buffer(.0005)
    if (bounds.buffer(1e-8).covers(area) and deck.intersection(water).length>.5*deck.length
            and old.intersection(water).difference(corridor).length>.009
            and new.intersection(water).difference(corridor).length<.0005):
        return revised


def restore_junctions(folder, lines, gaps, ways):
    options = list(surveyed_junctions(ways))
    paths = STRtree(lines)
    for i,gap in gaps:
        for node in (lines[i].coords[0],lines[i].coords[-1]):
            point = Point(node)
            if point.distance(gap)>.02:
                continue
            others = [j for j in paths.query(point,predicate='intersects') if j!=i]
            indices = [i,*others]
            if len(others)!=2 or any(node not in (lines[j].coords[0],lines[j].coords[-1]) for j in others):
                continue
            matches = []
            for deck,(bridge,x,y) in options:
                if Point(bridge.coords[0]).distance(point)>.02 or deck.distance(gap)>.02:
                    continue
                for arms in ((bridge,x,y),(bridge,y,x)):
                    change = junction_edit(folder,paths,indices,node,deck,arms)
                    if change:
                        matches.append(change)
            # Parallel carriageways can describe the same junction.
            if matches and all(a.hausdorff_distance(b)<.001 for alt in matches[1:]
                               for a,b in zip(matches[0],alt)):
                for j,line in zip(indices,matches[0]):
                    lines[j] = line
                paths = STRtree(lines)


def arterial_query(zone):
    x,y,u,v = zone.bounds
    return f'way["highway"~"^(motorway|trunk|primary)$"]({y:.2f},{x:.2f},{v:.2f},{u:.2f});'


def inland_gaps(folder, paths, ways):
    # The old coast can omit a whole estuary. Use independent radar
    # water along corridors where a numbered highway follows the map.
    roads,_ = groups(ways,'ref')
    for ref,parts in roads.items():
        for road in get_parts(line_merge(MultiLineString(parts))):
            if road.length<.02:
                continue
            near = road.buffer(.0005)
            for i in paths.query(near):
                line = paths.geometries[i]
                if line.intersection(near).length<.015:
                    continue
                reach = line.intersection(road.envelope.buffer(.025))
                names = survey.radar_tiles(folder,[reach],False)
                _,water = water_edges.masks(folder,tuple(names))
                for gap in water_edges.spans(reach,water):
                    if gap.length>.004 and .001<gap.distance(road)<.025:
                        yield i,ref,gap,road,water


def detour(folder, line, gap, route, decks, channels):
    # Use actual intersections on the dry approaches. Never join
    # halfway across a bridge or flyover, even if the ground is dry.
    spans = [d for d in decks if route.covers(d)]
    corridor = union_all(spans).buffer(.0005)
    a,b = sorted(line.project(Point(gap.coords[k])) for k in (0,-1))
    ties = sorted((line.project(p),route.project(p)) for p in get_parts(line.intersection(route))
                  if isinstance(p,Point) and p.disjoint(corridor))
    # Follow the survey past neighbouring channels too. A tie just
    # before the next bend can put the old road straight back in water.
    left = [(d,t) for d,t in ties if d<a-.005 and substring(line,max(0,d-.01),d).disjoint(channels)]
    right = [(d,t) for d,t in ties if d>b+.005 and substring(line,d,d+.01).disjoint(channels)]
    if not left or not right:
        return
    (start,x),(end,y) = left[-1],right[0]
    before = substring(line,start,end)
    trace = substring(route,x,y)
    new = trace.simplify(.00008)
    ratio = new.length/before.length
    offset = new.hausdorff_distance(before)
    if not new.is_simple or not .8<ratio<1.5 or offset>.05:
        return
    area = before.union(new)
    bounds,water = worldcover.coverage(folder,area)
    if (not bounds.buffer(1e-8).covers(area) or new.boundary.intersects(water)
            or gap.intersection(water).difference(corridor).length<.003
            or new.intersection(water).difference(corridor).length>.0001):
        return
    # A longer diversion can follow a series of bridges around the
    # head of an inlet. Confirm separate crossings in the water mask.
    if offset>.025 or ratio>1.25:
        crossings = [d for d in spans if trace.covers(d) and d.intersection(water).length>.5*d.length]
        if not any(a.distance(b)>.002 for a in crossings for b in crossings):
            return
    return start,end,new


def follow_highways(folder, lines, ways):
    paths = STRtree(lines)
    edits = defaultdict(list)
    for i,ref,gap,road,water in inland_gaps(folder,paths,ways):
        # Extend the survey beyond the coastal query. Overlapping
        # windows return whole ways, so merge by ID before tracing.
        more = openstreetmap.fetch(folder,'arterials',arterial_query(gap.buffer(.09)))
        roads,decks = groups({w['id']:w for w in ways+more}.values(),'ref')
        for route in get_parts(line_merge(MultiLineString(roads[ref]))):
            if route.is_simple and not route.is_closed and route.covers(road):
                change = detour(folder,lines[i],gap,route,decks[ref],water)
                if change:
                    edits[i].append(change)
    apply_edits(lines,edits,paths)


def apply_edits(lines, edits, paths):
    for i,options in edits.items():
        revised = transport.revise(lines[i],options,paths,i)
        if revised:
            rounded = LineString([(round(x,4),round(y,4)) for x,y in revised.coords])
            if rounded.is_simple:
                lines[i] = rounded
                paths = STRtree(lines)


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
        clauses.append(arterial_query(zone))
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
    apply_edits(lines,edits,paths)
    restore_junctions(folder,lines,gaps,ways)
    follow_highways(folder,lines,ways)
