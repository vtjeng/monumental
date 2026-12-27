"""Check road crossings against surveyed water, highways and bridges."""
from collections import defaultdict

from shapely import LineString, MultiLineString, Point, Polygon, STRtree, get_parts, line_merge, set_precision, union_all
from shapely.ops import nearest_points, substring

import coastal_sections as sections
import openstreetmap
import survey
import transport
import water_edges
import worldcover


def offshore_gaps(island, routes):
    # Follow the same island at both ends. A short crossing of a long
    # inlet can be a ferry even when the opposite bank is close.
    bank = island.exterior
    for i in routes.query(bank,predicate='intersects'):
        for gap in get_parts(line_merge(routes.geometries[i].difference(island))):
            if gap.is_closed or survey.length(list(gap.coords))<100:
                continue
            start,end = gap.boundary.geoms
            if max(bank.distance(start),bank.distance(end))>1e-9:
                continue
            length = abs(bank.project(start)-bank.project(end))
            if min(length,bank.length-length)<2*gap.length:
                yield gap


def headlands(folder, islands, roads, protected, *, sites=()):
    """Restore surveyed land along roads and in coastal site views."""
    radius = .02  # Half the width of a typical site close-up, in degrees.
    landmarks = STRtree(list(sites))
    routes = STRtree(roads)
    fixed = STRtree(protected)
    empty = STRtree([])
    islands = list(islands)
    for i,island in enumerate(islands):
        if not island.is_valid or island.interiors:
            continue
        gaps = list(offshore_gaps(island,routes))
        nearby = [landmarks.geometries[k] for k in landmarks.query(
            island.exterior,predicate='dwithin',distance=radius)]
        if not gaps and not nearby:
            continue
        # Look beyond the road for two real ties to the existing shore.
        # Neither a tile edge nor the search boundary can supply a tie.
        views = [p.buffer(2*radius) for p in nearby]
        zone = union_all(views+[g.buffer(.025) for g in gaps])
        names = survey.radar_tiles(folder,[zone],False)
        bounds,water = water_edges.masks(folder,tuple(names),include_sea=True)
        dry = [g for g in gaps if bounds.contains_properly(g) and water.disjoint(g)]
        if not dry and not nearby:
            continue
        zone = union_all(views+[g.buffer(.025) for g in dry])
        coverage,observed = worldcover.coverage(folder,zone)
        known = zone.intersection(bounds).intersection(coverage)
        wet = set_precision(water,0).union(observed)
        spans = STRtree([g for g in dry if known.contains_properly(g) and g.disjoint(wet)])
        if not len(spans.geometries) and not nearby:
            continue
        sources = STRtree([LineString(survey.radar_bank(p)) for p in get_parts(wet.boundary.intersection(known))
                           if isinstance(p,LineString)])

        focus = union_all([p.buffer(radius) for p in nearby]) if nearby else None

        def confirmed(area):
            if not known.contains_properly(area) or len(fixed.query(area,predicate='intersects')):
                return False
            if area.intersection(wet).area>.1*area.area:
                return False
            # A second road can cross a small channel in the same
            # headland. Keep every crossing supported by both sources.
            crossing = area.intersection(observed).intersection(water)
            if len(routes.query(crossing,predicate='intersects')):
                return False
            if any(area.buffer(1e-9).covers(spans.geometries[k])
                   for k in spans.query(area,predicate='intersects')):
                return True
            # Away from roads, ignore shifts within radar resolution.
            # A narrow channel can be small relative to the whole patch.
            if focus is None or len(routes.query(area,predicate='intersects')):
                return False
            core = area.buffer(-1/3600)
            return core.intersects(focus) and core.disjoint(wet)

        # The shared section matcher walks clockwise with land on its right.
        bank = island.exterior
        shore = bank.reverse() if bank.is_ccw else bank
        # Keep detail to about one WorldCover pixel beside narrow roads.
        choices = [(area,line,b-a) for a,b,line,area in sections.replacements(
            shore,sources,empty,empty,spans,empty,attached=True,confirm=confirmed,focus=focus,
            tolerances=(.0001,.00005,0))]
        if not choices:
            continue
        neighbours = STRtree([p for j,p in enumerate(islands) if i!=j])
        result = sections.fit(shore,choices,set(),neighbours,routes)
        if result:
            ring,_ = result
            islands[i] = sections.polygon(ring[::-1] if bank.is_ccw else ring)
            yield i,islands[i]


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


def arterial_query(zone, *, local=False):
    x,y,u,v = zone.bounds
    kinds = "motorway|trunk|primary" + ("|secondary|tertiary" if local else "")
    return f'way["highway"~"^({kinds})$"]({y:.2f},{x:.2f},{v:.2f},{u:.2f});'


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
                change = transport.detour(folder,lines[i],gap,route,decks[ref],water)
                if change:
                    edits[i].append(change)
    apply_edits(lines,edits,paths)


def apply_edits(lines, edits, paths, *, precision=4):
    for i,options in edits.items():
        revised = transport.revise(lines[i],options,paths,i)
        if revised:
            rounded = LineString([(round(x,precision),round(y,precision)) for x,y in revised.coords])
            if rounded.is_simple:
                lines[i] = rounded
                paths = STRtree(lines)


def highways(folder, gaps, *, key='ref', local=False):
    # Include the approaches and batch overlapping windows together.
    # Each response can include complete ways from adjacent windows.
    areas = union_all([p.envelope.buffer(.12).envelope for p in gaps])
    clauses = sorted(arterial_query(zone,local=local) for zone in get_parts(areas))
    ways = {}
    for j in range(0,len(clauses),10):
        query = '('+''.join(clauses[j:j+10])+');'
        for way in openstreetmap.fetch(folder,'arterials',query,delay=8 if j else 0):
            ways[way['id']] = way
    roads,bridges = groups(ways.values(),key)
    # Stop at forks and changes of route number or road class.
    network = STRtree([r for parts in roads.values() for r in get_parts(line_merge(MultiLineString(parts)))])
    decks = STRtree([d for parts in bridges.values() for d in parts])
    return network,decks


def reservoir_approach(folder, old, route, lake, decks):
    # A long submerged approach can predate a reservoir. Require the
    # replacement to meet the drawing and continue along the same valley.
    ties = sorted((old.project(p),route.project(p)) for p in get_parts(old.intersection(route))
                  if isinstance(p,Point))
    for a,b in ties:
        if a+.04>old.length or b+.04>route.length or not .8*a<b<1.5*a:
            continue
        approach = substring(old,a,a+.04)
        if (not substring(old,a,old.length).disjoint(lake)
                or not substring(route,b,b+.06).buffer(.01).covers(approach)):
            continue
        before = substring(old,0,a)
        new = substring(route,0,b).simplify(.00015)
        if before.hausdorff_distance(new)>.3*a or len(decks.query(before,predicate='dwithin',distance=.0005)):
            continue
        # Both surveys must show extensive flooding on the old road
        # and a completely dry alternative, including its new endpoint.
        area = before.union(new)
        tiles = survey.radar_tiles(folder,[area],False)
        bounds,radar = water_edges.masks(folder,tuple(tiles))
        if not bounds.covers(area) or radar.intersects(new) or before.intersection(radar).length<.3*a:
            continue
        bounds,wet = worldcover.coverage(folder,area)
        if (bounds.buffer(1e-8).covers(area) and new.disjoint(wet)
                and before.intersection(radar.intersection(wet)).length>.3*a):
            return 0,a,new


def reservoir_roads(folder, lines, lakes):
    paths = STRtree(lines)
    for lake in lakes:
        for i in sorted(paths.query(lake,predicate='intersects')):
            line = lines[i]
            if line.is_closed or not line.is_simple or line.intersection(lake).length<.01:
                continue
            for old in (line,line.reverse()):
                tip = Point(old.coords[0])
                if tip.distance(lake)>.03 or len(paths.query(tip,predicate='dwithin',distance=.001))>1:
                    continue
                network,decks = highways(folder,[lake],key='highway',local=True)
                options = []
                for j in sorted(network.query(tip,predicate='dwithin',distance=.03)):
                    route = network.geometries[j]
                    if not route.is_simple or route.is_closed:
                        continue
                    if route.project(tip)>route.length/2:
                        route = route.reverse()
                    start = Point(route.coords[0])
                    # An apparent endpoint at the survey limit is no
                    # destination. Look for a fork near the former end.
                    arms = network.geometries[network.query(start,predicate='intersects')]
                    if start.distance(tip)>.03 or sum(arm.touches(start) for arm in arms)<3:
                        continue
                    change = reservoir_approach(folder,old,route,lake,decks)
                    if change:
                        options.append(change)
                if len(options)==1:
                    revised = transport.revise(old,options,paths,i)
                    if revised:
                        coords = [(round(x,4),round(y,4)) for x,y in revised.coords]
                        result = LineString(coords if old is line else coords[::-1])
                        if not result.is_simple:
                            continue
                        lines[i] = result
                        paths = STRtree(lines)
                        break


def bank_gaps(folder, lines, water):
    # A road clipping a bend can return along the same bank. A short
    # walk along that bank rules out most crossings to the far side.
    for i,line in enumerate(lines):
        if not line.is_simple or line.is_closed:
            continue
        for j in sorted(water.query(line,predicate='crosses')):
            body = water.geometries[j]
            bank = body.exterior
            for gap in water_edges.spans(line,body):
                if gap.length<.0009 or any(p.distance(bank)>1e-9 for p in gap.boundary.geoms):
                    continue
                a,b = (bank.project(p) for p in gap.boundary.geoms)
                if min(abs(a-b),bank.length-abs(a-b))>2*gap.length:
                    continue
                bounds,observed = worldcover.water(folder,gap)
                if bounds.covers(gap) and gap.intersection(observed).length>.0005:
                    yield i,gap,bounds,observed


def follow_banks(folder, lines, land, water):
    gaps = list(bank_gaps(folder,lines,water))
    if not gaps:
        return
    network,decks = highways(folder,[gap for _,gap,_,_ in gaps],key='highway')
    edits = defaultdict(list)
    for i,gap,bounds,observed in gaps:
        line = lines[i]
        a,b = sorted(line.project(p) for p in gap.boundary.geoms)
        for j in sorted(network.query(gap,predicate='dwithin',distance=.0005)):
            route = network.geometries[j]
            if not route.is_simple or route.is_closed:
                continue
            # Tie into the existing drawing on both dry approaches.
            # Allow small survey offsets, never a diversion or a bridge.
            ties = sorted((line.project(p),route.project(p)) for p in get_parts(line.intersection(route))
                          if isinstance(p,Point) and bounds.contains(p) and p.disjoint(observed))
            left = [(d,t) for d,t in ties if d<a-.001]
            right = [(d,t) for d,t in ties if d>b+.001]
            if not left or not right:
                continue
            (start,x),(end,y) = left[-1],right[0]
            before = substring(line,start,end)
            bend = substring(route,x,y).simplify(.00008)
            if (not bounds.covers(before) or not bounds.covers(bend)
                    or before.hausdorff_distance(bend)>.0005 or not .9<bend.length/before.length<1.1
                    or len(decks.query(before,predicate='dwithin',distance=.0005))
                    or not len(land.query(bend,predicate='within'))
                    or len(water.query(bend,predicate='intersects'))
                    or bend.intersection(observed).length>.0001):
                continue
            edits[i].append((start,end,bend))
    apply_edits(lines,edits,STRtree(lines),precision=5)


def restore_bridges(folder, lines, coast, mainland):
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


def restore(folder, lines, coast, home):
    mainland = max((Polygon(r) for r in home.geoms if len(r.coords)>3),key=lambda p:p.area).buffer(0)
    restore_bridges(folder,lines,coast,mainland)
    paths = STRtree(lines)
    edits = transport.surveyed_edits(folder,paths,mainland,highways,cached=False)
    apply_edits(lines,edits,paths)
