"""Compare route crossings with surveyed coasts, lake margins and riverbanks."""
from functools import lru_cache
from itertools import permutations
from math import dist, isclose

from shapely import (LineString, Point, Polygon, STRtree, build_area, get_parts, line_merge,
                     linestrings, make_valid, node, union_all)
from shapely.ops import substring

import big_rivers
import coastal_sections as sections
import survey


@lru_cache(maxsize=32)
def masks(folder, names):
    bounds = union_all([survey.tile_bounds(n) for n in names])
    inland = union_all([survey.tile(folder,n,code) for n in names for code in ('BH080','BH140')])
    return bounds,inland


def spans(line, zone):
    return list(get_parts(line_merge(line.intersection(zone))))


def lake_outlines(rings):
    """Discard only empty retraces left by rounding lake coordinates."""
    for ring in rings:
        lake = Polygon(ring)
        if lake.is_valid:
            yield ring
            continue
        if not lake.convex_hull.area:
            continue
        parts = [p for p in get_parts(make_valid(lake)) if p.area]
        # A split or change in area needs review. Never choose one lobe
        # of a crossing or fill in an island to make an outline valid.
        if len(parts)==1 and isinstance(parts[0],Polygon) and not parts[0].interiors \
                and isclose(parts[0].area,lake.area):
            yield list(parts[0].exterior.coords)
        else:
            yield ring


def bank_bends(ring):
    """Keep the pen from rounding a bend through the opposite bank."""
    # The pen cuts at most half the shorter segment on either side
    # of the vertex. Chords of that outermost quadratic bound the
    # area swept out by every smaller cut, including at sharp bends.
    edges = STRtree(linestrings(list(zip(ring,ring[1:]))))
    for i,b in enumerate(ring[:-1]):
        prev = (i-1) % (len(ring)-1)
        u = complex(*ring[prev])-complex(*b)
        v = complex(*ring[i+1])-complex(*b)
        cut = min(abs(u),abs(v))/2
        if not cut:
            continue
        def point(t):
            z = complex(*b)+cut*((1-t)**2*u/abs(u)+t*t*v/abs(v))
            return z.real,z.imag
        swept = Polygon([b,*(point(j/4) for j in range(5))])
        if swept.area and any(j not in (prev,i) for j in edges.query(swept,predicate='intersects')):
            yield b


def bank_patch(body, source, zone):
    """Trace both banks together, or one edge of a lake. Reject forks."""
    shore = body.exterior
    old = spans(shore,zone)
    new = spans(source.boundary,zone)
    if len(old)!=len(new) or len(old) not in (1,2):
        return
    # Same side of the water at both ends. The survey can run in either
    # direction. Never match one bank to the opposite bank across a bend.
    options = []
    for order in permutations(new):
        parts = []
        error = 0
        for before,after in zip(old,order):
            a,b = before.coords[0],before.coords[-1]
            if dist(a,after.coords[-1])<dist(a,after.coords[0]):
                after = after.reverse()
            gap = max(dist(a,after.coords[0]),dist(b,after.coords[-1]))
            if gap>.006 or after.hausdorff_distance(before)>.01:
                break
            error += gap**2
            u,v = shore.project(Point(a)),shore.project(Point(b))
            if v<u:
                v += shore.length
            if abs(v-u-before.length)>.00001 or min(before.length,after.length)<.005:
                break
            parts.append((u,v,transition(before,after)))
        if len(parts)==len(old):
            options.append((error,parts))
    for _,parts in sorted(options,key=lambda option:option[0]):
        coords = sections.join(shore,parts)
        if coords and Polygon(coords).is_valid:
            return coords


def transition(before,after):
    # Fade the offset between surveys over the approaches. Never draw
    # the straight edge of a survey tile or a clipping window.
    start,end = before.coords[0],before.coords[-1]
    pts = [start]
    for p in list(after.simplify(.00015).segmentize(after.length/6).coords)[1:-1]:
        t = after.project(Point(p))/after.length
        f = min(1,5*t,5*(1-t))
        old = before.interpolate(t,normalized=True).coords[0]
        pts.append(tuple(x*f+y*(1-f) for x,y in zip(p,old)))
    return LineString([*pts,end])


def surveyed_banks(index, gap):
    # Both sides of an existing channel must match. Keep the full water
    # polygons for comparison, but trace only the outer banks of the river.
    zone = gap.buffer(.04)
    nearby = [index.geometries[j] for j in index.query(gap,predicate='dwithin',distance=.01)]
    water = union_all([p.intersection(zone) for p in nearby])
    parts = [p for p in get_parts(water) if isinstance(p,Polygon)]
    banks = union_all([Polygon(p.exterior) for p in parts])
    # Do not flood a river island large enough for the plate to depict.
    islands = [p for body in parts for ring in body.interiors if (p:=Polygon(ring)).area>.000004]
    return zone,water,banks,islands


def water_bodies(rings, islands):
    for i,ring in enumerate(rings):
        holes = [[(x/1e5,-y/1e5) for x,y in zip(h[::2],h[1::2])] for h in islands.get(i,[])]
        yield Polygon(sections.polygon(ring).exterior,holes)


def refine_banks(folder, rings, islands, routes, land, fixed, cached, rivers=()):
    """Check long crossings against radar, then detailed surveyed banks."""
    roads = STRtree(routes)
    missing = set()
    ends = survey.endpoints(rivers)
    protected = fixed | ends.keys()

    def crossings(body):
        links = roads.geometries[roads.query(body,predicate='intersects')]
        return sorted((p for road in links for p in get_parts(road.intersection(body))
                       if p.length>.009),key=lambda p:-p.length)

    targets = []
    for i,body in enumerate(water_bodies(rings,islands)):
        if body.is_valid and (gaps:=crossings(body)):
            targets.append((i,body,gaps))
    banks = big_rivers.banks(folder,[p for _,_,gaps in targets for p in gaps])

    def options(gaps):
        for national in (False,True):
            for gap in gaps:
                if national:
                    bounds,water,channel,shoals = surveyed_banks(banks,gap)
                    if channel.is_empty or water.intersection(gap).length>.0005:
                        continue
                else:
                    names = tuple(survey.radar_tiles(folder,[gap],False))
                    if cached and any(not (folder/(name+'.zip')).exists() for name in names):
                        missing.update(name for name in names if not (folder/(name+'.zip')).exists())
                        continue
                    bounds,water = masks(folder,names)
                    if water.is_empty or water.intersects(gap):
                        continue
                    channel,shoals = water,[]
                yield gap,water,bounds,channel,shoals

    pending = {}
    for i,body,gaps in targets:
        pins = protected.intersection(rings[i])
        for gap,*source in options(gaps):
            if gap.intersection(body).length<.009:
                continue
            best = better_banks(body,gap,*source,pins,land,roads)
            if best:
                rings[i],body = best
        # Recheck the remaining crossings. An earlier edit may have
        # exposed a shorter approach that ends at a tributary.
        if pins.intersection(ends):
            for gap,*source in options(crossings(body)):
                best = better_banks(body,gap,*source,pins.difference(ends),land,roads)
                if best and (lost:=pins.difference(best[0])):
                    pending[i] = (*best,lost)
                    break
    reconnect_banks(folder,rings,rivers,pending,fixed)
    if missing:
        print('Skipping uncached bank tiles:',*sorted(missing))


def reconnect_banks(folder, rings, rivers, pending, fixed):
    """Move a bank and its tributary together or leave both intact."""
    if not pending:
        return
    locations = [(round(x/1e5,2),round(y/1e5,2)) for _,_,lost in pending.values() for x,y in lost]
    network = STRtree(list(big_rivers.network(big_rivers.windows(folder,locations,(566,673)))))
    lines = STRtree([LineString(q) for q in rivers])
    ends = survey.endpoints(rivers)
    added = []
    for i,(ring,body,lost) in pending.items():
        # A short terminal reach can lie along the old shore. Preserve
        # its join with the incoming line. Never move a fork.
        incoming = [(q,end) for p in lost for q,end in ends[p] if q[-1-end] not in lost]
        if len(incoming)!=1:
            continue
        q,end = incoming[0]
        tip = q[end]
        stub = None
        if len(lost)>1:
            other = list(lost-{tip})
            if len(other)!=1 or len(ends[other[0]])!=1 or len(ends[tip])!=2:
                continue
            stub,far = ends[other[0]][0]
            if len(stub)!=2 or stub[-1-far]!=tip or dist(*stub)>100:
                continue
        old = q if end else q[::-1]
        line = LineString([(x/1e5,y/1e5) for x,y in old])
        change = big_rivers.inland_course(line,network,body)
        if not change:
            continue
        result,tail = change
        updated = sections.grid(result)
        if not fixed.intersection(q[1:-1]).issubset(updated):
            continue
        contact = Point(tail.coords[-1])
        updated[-1] = survey.pin(ring,Point(contact.x*1e5,contact.y*1e5),set())
        revised = Polygon(sections.polygon(ring).exterior,body.interiors)
        if not revised.is_valid or revised.intersection(LineString(
                [(x/1e5,y/1e5) for x,y in updated])).length:
            continue
        # Check both the removed path and the new one for other
        # tributaries, including joins between stored vertices.
        old_tail = substring(line,line.project(Point(tail.coords[0])),line.length)
        paths = [LineString(sections.grid(p)) for p in (old_tail,tail)]
        if (not LineString(updated).is_simple or len(set(updated))!=len(updated)
                or any(rivers[j] is not q and rivers[j] is not stub
                       for p in paths for j in lines.query(p,predicate='intersects'))
                or any(paths[1].intersects(p) for p in added)):
            continue
        added.append(paths[1])
        rings[i] = ring
        fixed.add(updated[-1])
        if stub:
            stub[:] = updated[-2:] if far else updated[-2:][::-1]
            updated.pop()
            fixed.add(updated[-1])
        q[:] = updated if end else updated[::-1]


def better_banks(body, gap, water, bounds, channel, islands, pins, land, roads):
    # Compare different lengths of approach. A good match at
    # the road can still displace a bend farther downstream.
    best = None
    gain = 0
    for margin in range(4,21):
        zone = gap.buffer(margin/1000)
        if not bounds.contains(zone):
            continue
        coords = bank_patch(body,channel,zone)
        if not coords:
            continue
        revised = list(map(sections.vertex,coords))
        if not pins.issubset(revised):
            continue
        candidate = Polygon(sections.polygon(revised).exterior,body.interiors)
        if not candidate.is_valid or candidate.intersection(gap).length>.0005:
            continue
        added = candidate.difference(body)
        if len(land.query(added,predicate='intersects')) or any(p.intersects(added) for p in islands):
            continue
        removed = body.difference(candidate)
        if any(r.intersection(added).length-r.intersection(removed).length>.0005 for r in
               roads.geometries[roads.query(added,predicate='intersects')]):
            continue
        # The new water must agree more closely with actual mapped
        # water, including the opposite bank of a displaced channel.
        if candidate.intersection(zone).symmetric_difference(water.intersection(zone)).area >= \
                body.intersection(zone).symmetric_difference(water.intersection(zone)).area:
            continue
        # Count the improvement along the whole route, excluding
        # lengths which the survey also places in water.
        saved = dry_length(removed,water,roads)-dry_length(added,water,roads)
        if saved>gain:
            best = revised,candidate
            gain = saved
    return best


def dry_length(change, water, roads):
    dry = change.difference(water)
    return sum(r.intersection(dry).length for r in
               roads.geometries[roads.query(dry,predicate='intersects')])


def whole_inlet(shore,trace,a,b):
    # Crossing one bank several times is common in estuaries. Find
    # adjacent ties on either side that enclose the same arms on both
    # outlines, including any channel doubling back between the ties.
    window = substring(shore,max(a-.2,0),min(b+.2,shore.length))
    ties = sorted((shore.project(p),trace.project(p)) for p in get_parts(window.intersection(trace))
                  if p.geom_type=='Point')
    for i in reversed(range(len(ties))):
        u,x = ties[i]
        if u>a+1e-7:
            continue
        for j in range(i+1,len(ties)):
            v,y = ties[j]
            if v<b-1e-7:
                continue
            if abs(y-x)>4*(v-u) or abs(y-x)<(v-u)/3:
                continue
            lo,hi = sorted((x,y))
            if all((lo<=z<=hi)==(u<=w<=v) for w,z in ties):
                return u,v,substring(trace,x,y)


def plate_shores(folder, group, routes, rivers, cached):
    """Keep the land mask, national border and state washes on the same shore."""
    def degrees(ring):
        return [(x/1000,y/1000) for x,y in ring]

    islands = [Polygon(degrees(r)) for r in group['india']]
    home = STRtree([p if p.is_valid else p.buffer(0) for p in islands])
    sea = STRtree([LineString(degrees(r)) for r in group['coast'] if len(r)>1])
    gaps = []
    for route in routes:
        for i in home.query(route,predicate='intersects'):
            gap = route.difference(home.geometries[i])
            gaps.extend(p for p in get_parts(gap) if .009<p.length<.25 and
                        len(sea.query(p,predicate='dwithin',distance=.001)))
    names = survey.radar_tiles(folder,[p.buffer(.02) for p in gaps],cached)
    if not names:
        return
    _,water = masks(folder,tuple(names))
    mask = union_all([survey.tile(folder,n,'BA040') for n in names]).difference(water)
    edges = survey.shore_parts(mask,names)
    # A crossing may include both a real bridge and an approach on
    # surveyed land. Measure each continuous dry stretch separately.
    targets = STRtree([q for p in gaps for q in get_parts(p.intersection(mask)) if q.length])
    tips = STRtree([Point(p) for r in rivers for p in degrees([r[0],r[-1]])])
    roads = STRtree(routes)
    for ring in list(group['india']):
        shore = LineString(degrees(ring))
        if not len(targets.query(shore,predicate='dwithin',distance=.001)):
            continue
        for a,b,trace in sections.stretches(shore,edges):
            if b>shore.length:
                continue
            old = substring(shore,a,b)
            area = Polygon([*trace.coords,*list(old.coords)[-2:0:-1]])
            if not area.is_valid or not survey.gains_approach(area,targets):
                continue
            source = edges.geometries[edges.nearest(trace.interpolate(.5,normalized=True))]
            inlet = whole_inlet(shore,source,a,b)
            if not inlet:
                continue
            u,v,arc = inlet
            old = substring(shore,u,v)
            new = arc.simplify(.00042)
            if not new.is_simple or new.length>1.6:
                continue
            # Only the changed parts of the estuary need checking.
            delta = Polygon([*new.coords,*list(old.coords)[-2:0:-1]])
            edits = build_area(node(delta.boundary))
            if len(tips.query(edits,predicate='dwithin',distance=.001)):
                continue
            # A railway across a real channel can gain a short bridge.
            # Require a net improvement on every affected route.
            removed = edits.difference(mask)
            added = edits.intersection(mask)
            if any(r.intersection(removed).length-r.intersection(added).length>.0005 for r in
                   roads.geometries[roads.query(removed,predicate='intersects')]):
                continue
            # An inlet can cut through the old mainland and leave
            # islands between its arms. Keep the enclosed land too.
            islands = [p for p in get_parts(mask) if p.area>.000001 and edits.contains(p)
                       and len(home.query(p,predicate='within'))==1]
            splice_plate(group,new,islands)


def splice_plate(group,new,islands):
    def coords(path):
        return [(round(x*10000)/10,round(y*10000)/10) for x,y in path.coords]

    line = LineString(coords(new))
    # All three outlines must agree on both ties.
    x,y = Point(line.coords[0]),Point(line.coords[-1])

    def matches(r):
        path = LineString(r)
        return max(path.distance(x),path.distance(y))<.2

    states = [state for state in group['states'].values() if any(matches(r) for r in state)]
    if len(states)==1 and any(matches(r) for r in group['coast']):
        for layer in (group['coast'],group['india'],states[0]):
            survey.splice(layer,line,1000)
            layer.extend(coords(p.exterior.simplify(.00015)) for p in islands)
