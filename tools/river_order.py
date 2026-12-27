"""Choose river stroke weights and reveal scales from connected reaches."""
from collections import defaultdict
from heapq import heappop, heappush
from math import hypot, inf
from statistics import median

from shapely import LineString, MultiLineString, Point, Polygon, STRtree, get_parts, set_precision
from shapely.ops import substring

import worldcover

# Chart distances in degrees, as in the rest of the linework generator.
DETAIL_LIMIT = .28
OVERVIEW_LIMIT = .65


def reaches(course, ends):
    """Split at every original endpoint, including T junctions."""
    points = list(course.coords)
    start = 0
    for i in range(1, len(points)):
        if points[i] in ends:
            part = LineString(points[start:i+1])
            if part.length:
                yield part
            start = i


def simplify_course(course, tolerance):
    """Keep surveyed curves where simplification would draw a sharp point."""
    draft = course.simplify(tolerance,preserve_topology=False)
    points = list(draft.coords)
    refine = set()
    for i,(a,b,c) in enumerate(zip(points,points[1:],points[2:])):
        # The pen leaves turns sharper than about 26 degrees unrounded
        # to protect narrow features. Recover both sides from the source.
        ux,uy = a[0]-b[0],a[1]-b[1]
        vx,vy = c[0]-b[0],c[1]-b[1]
        if ux*vx+uy*vy>.9*hypot(ux,uy)*hypot(vx,vy):
            refine.update((i,i+1))
    if not refine:
        return draft
    source = list(course.coords)
    path = [points[0]]
    start = 0
    for i,point in enumerate(points[1:]):
        stop = source.index(point,start+1)
        if i in refine and stop>start+1:
            # Less than one pixel of error at the closest view.
            section = LineString(source[start:stop+1])
            path.extend(section.simplify(.00015,preserve_topology=False).coords[1:-1])
        path.append(point)
        start = stop
    return LineString(path)


def drainage(mouth, graph, lengths):
    # Shortest paths give each junction a single route out, even in a delta.
    downstream = {}
    distance = {mouth: 0}
    queue = [(0, mouth)]
    while queue:
        cost, u = heappop(queue)
        if cost > distance[u]:
            continue
        for v, i in graph[u]:
            d = cost + lengths[i]
            if d < distance.get(v, inf):
                downstream[v] = u, i
                distance[v] = d
                heappush(queue, (d, v))

    return downstream, distance


def trace_stem(mouth, graph, channels, lengths, limit):
    downstream, distance = drainage(mouth, graph, lengths)
    # Apply the length threshold to a source-to-mouth course. Two
    # tributaries can never qualify by adding their lengths together.
    if max(distance[u] for u in distance if len(graph[u]) == 1) <= limit:
        return []

    upstream = defaultdict(list)
    farthest = distance.copy()
    for v in sorted(downstream, key=distance.get, reverse=True):
        u, i = downstream[v]
        upstream[u].append((v, i))
        farthest[u] = max(farthest[u], farthest[v])

    # Follow the same named river through a fork, even if another branch
    # is longer. Otherwise take the longest course up to its last fork,
    # leaving the individual headwaters fine.
    u = mouth
    stem = []
    name = ''
    while upstream[u]:
        options = upstream[u]
        same = [(v, i) for v, i in options if name and channels[i][0] == name]
        v, i = max(same or options, key=lambda branch: (farthest[branch[0]], branch[0]))
        if len(options) > 1 and not same and not upstream[v]:
            break
        stem.append(i)
        name = channels[i][0] or name
        u = v
    return stem


def channel_graph(channels):
    graph = defaultdict(list)
    lengths = []
    for i, (_, line) in enumerate(channels):
        a, b = line.coords[0], line.coords[-1]
        graph[a].append((b, i))
        graph[b].append((a, i))
        lengths.append(line.length)
    return graph,lengths


def components(graph):
    seen = set()
    for seed in graph:
        if seed in seen:
            continue
        nodes = [seed]
        seen.add(seed)
        for u in nodes:
            for v, _ in graph[u]:
                if v not in seen:
                    nodes.append(v)
                    seen.add(v)
        yield nodes


def networks(channels):
    graph,lengths = channel_graph(channels)
    for nodes in components(graph):
        yield nodes, graph, lengths


def ocean_distance(coast, xy):
    point = Point(xy)
    return point.distance(coast.geometries[coast.nearest(point)])


def main_stems(channels, shores, detail):
    """Rank whole networks before filtering out small or remote reaches."""
    coast = STRtree(shores)
    major = set()
    for nodes, graph, lengths in networks(channels):
        ends = [u for u in nodes if len(graph[u]) == 1]
        if len(ends) < 2:
            continue
        # Skip small networks before querying the coast. Each edge occurs twice.
        if sum(lengths[i] for u in nodes for _, i in graph[u]) <= 2 * DETAIL_LIMIT:
            continue

        # Neither digitisation direction nor Orde reliably identifies the
        # outlet. Estimate it by the terminal nearest the mapped shoreline.
        gap, mouth = min((ocean_distance(coast, u), u) for u in ends)
        limit = DETAIL_LIMIT if detail.intersects(Point(mouth)) else OVERVIEW_LIMIT
        stem = trace_stem(mouth, graph, channels, lengths, limit)
        # A disconnected inland fragment may itself be a tributary.
        # Beyond about 5 km from shore, require a named main course
        # long enough to qualify in its own right.
        if gap > .05:
            named = defaultdict(float)
            for i in stem:
                if channels[i][0]:
                    named[channels[i][0]] += lengths[i]
            if max(named.values(), default=0) <= limit:
                continue
        major.update(stem)
    return major


def clip_banks(body, pins, land):
    # The independently surveyed estuary polygons sometimes overrun
    # the chart's coast. End them on the same shore.
    for j in land.query(body, predicate='intersects'):
        island = land.geometries[j]
        if island.contains(body):
            yield body, pins
            continue
        if not island.is_valid:
            island = island.buffer(0)
        clipped = set_precision(body.intersection(island), .00001)
        for piece in get_parts(clipped):
            if not isinstance(piece, Polygon) or piece.is_empty:
                continue
            joins = pins.intersection(piece.exterior.coords)
            if joins:
                yield piece, joins


def banks(features, contacts, detail, local, shores):
    """Use the surveyed water surface wherever the river layer stops at a bank."""
    land = STRtree([Polygon(shore) for shore in shores])
    for feature in features:
        for ring in feature['geometry']['rings']:
            polygon = Polygon(ring)
            if polygon.exterior.is_ccw:
                continue
            for body in get_parts(polygon if polygon.is_valid else polygon.buffer(0)):
                border = list(body.exterior.coords)
                pins = contacts.intersection(border)
                if not pins:
                    continue
                # Restore exact confluences after thinning. An unpinned
                # simplification can strand the last reach on dry land.
                tolerance = .00035 if local.intersects(body) else .00055 if detail.intersects(body) else .001
                keep = set(body.simplify(tolerance).exterior.coords) | pins
                simple = Polygon([p for p in border if p in keep])
                yield from clip_banks(simple if simple.is_valid else body, pins, land)


def zoom(length, major):
    # Length is in chart degrees. A continuous curve avoids a wave of
    # unrelated rivers all appearing when the reader crosses one scale.
    return round(15 + 24/(length + .06) if major else 85 + 32/(length + .022))


def regional_scales(lines, folder):
    """Keep at most two heavy strokes at a fork on the regional plate."""
    courses = [LineString([(x/1e5,y/1e5) for x,y in line]) for line in lines]
    starts = [zoom(r.length,True) for r in courses]
    ends = defaultdict(list)
    for i,r in enumerate(courses):
        for e in (0,-1):
            ends[r.coords[e]].append((i,e))
    for refs in ends.values():
        if len(refs)<3:
            continue
        # A long distributary may carry less water than a short one.
        # Sample clearance to the nearest bank over the first 1–5 km
        # beyond the junction. Break ties by the original reveal order.
        arms = {i:substring(courses[i].reverse() if e else courses[i],0,.05) for i,e in refs
                if not courses[i].is_closed}
        for i,e in refs:
            if i not in arms:
                starts[i] = -abs(starts[i])
        if len(arms)<3:
            continue
        _,wet = worldcover.coverage(folder,MultiLineString(list(arms.values())))
        banks = wet.boundary
        def rank(i):
            points = (arms[i].interpolate(d/1000) for d in range(10,51,5))
            clearance = median(p.distance(banks) if wet.covers(p) else 0 for p in points)
            return clearance,-abs(starts[i])
        a,b,*branches = sorted(arms,key=rank,reverse=True)
        first = min(abs(starts[i]) for i in arms)
        for i in (a,b):
            if starts[i]>0:
                starts[i] = first
        for i in branches:
            starts[i] = -abs(starts[i])
    return starts


def bank_zoom(body):
    return zoom(body.length/2,body.length>.5)


def branch_scales(ordered, downstream, distance, lengths, shown, major, gap):
    starts = {}
    # Longest source first. Keep the same scale down to the next
    # larger branch, even if a source file cuts the line many times.
    for source in ordered:
        v = source
        branch = []
        while v in downstream:
            u, i = downstream[v]
            if i in starts or i not in shown or (branch and (i in major) != (branch[0] in major)):
                break
            branch.append(i)
            v = u
        if branch:
            scale = zoom(distance[source] - distance[v], branch[0] in major)
            for i in branch:
                starts[i] = scale

    # A feeder never precedes its receiving reach. Cyclic bypasses
    # are minor detail and don't contribute to the main length.
    for v in reversed(ordered):
        u, i = downstream[v]
        if i not in starts:
            continue
        if u in downstream:
            starts[i] = max(starts[i], starts.get(downstream[u][1], 0))
        elif gap > .025:
            # Keep fragments with no nearby recorded outlet until a
            # detailed view. Don't infer a route across the missing map.
            starts[i] = max(starts[i], 145 + round(zoom(lengths[i], False)/3))
    for i in shown:
        starts.setdefault(i, zoom(lengths[i], False))
    return starts


def coastal_reveals(channels, starts, surfaces, coast, major, tolerances=(.005,.025)):
    """Give every seaward course a visible route out from its first frame."""
    # A broad channel or reservoir is one drawable feature, regardless
    # of the number of reaches entering it. Use negative IDs for banks.
    scale = {i: z for i, z in starts.items() if z}
    contacts = defaultdict(set)
    outlets = {}
    for i in scale:
        line = channels[i]
        contacts[line.coords[0]].add(i)
        contacts[line.coords[-1]].add(i)
    for j, (ring, z) in enumerate(surfaces):
        scale[~j] = z
        outlets[~j] = ring.distance(coast.geometries[coast.nearest(ring)])
        for p in ring.coords:
            contacts[p].add(~j)

    # Only exact shared vertices join adjacent banks or river mouths.
    graph = defaultdict(set)
    for p, features in contacts.items():
        if len(features) == 1:
            i, = features
            if i >= 0:
                outlets[i] = min(outlets.get(i, inf), ocean_distance(coast, p))
        else:
            for i in features:
                graph[i].update(features - {i})

    # Trace from all mouths. Prefer the fewest minor links before the
    # main stem, then the earliest existing route. Otherwise the Citarum
    # can drain through a side canal while its own mouth is still blank.
    # Use more distant outlets only for networks without a closer one.
    receiver = {}
    for tolerance in tolerances:
        queue = []
        for i, gap in outlets.items():
            if gap <= tolerance and i not in receiver:
                heappush(queue, (0, scale[i], 0, i, i))
        while queue:
            minor, at, hops, i, parent = heappop(queue)
            if i in receiver:
                continue
            receiver[i] = parent
            minor += i >= 0 and i not in major
            for j in graph[i]:
                if j not in receiver:
                    heappush(queue, (minor, max(at, scale[j]), hops + 1, j, i))

    # Work back toward the coast. Advance only the receiving path, never
    # an entire basin. An earlier reach also needs its bank at either end.
    for i in reversed(receiver):
        parent = receiver[i]
        scale[parent] = min(scale[parent], scale[i])
    for i, z in starts.items():
        if z:
            starts[i] = scale[i]
            for j in graph[i]:
                if j < 0:
                    scale[j] = min(scale[j], scale[i])
    return [(ring, scale[~j]) for j, (ring, _) in enumerate(surfaces)]


def river_links(channels, shores, detail, local, features, selected, trunks):
    """Assign one reveal scale to a connected stroke, across all its reaches."""
    coast = STRtree(shores)
    # Use the full survey for proximity, including unplotted channels
    # and water bodies that lack an exact shared endpoint.
    water = STRtree([line for _, line in channels] +
                    [Polygon(ring) for feature in features for ring in feature['geometry']['rings']])
    contacts = {xy for _, line in channels for xy in (line.coords[0], line.coords[-1])}
    bodies = list(banks(features, contacts, detail, local, shores))
    # Adjacent bank polygons can share the very same confluence.
    at_bank = defaultdict(list)
    for j, (_, pins) in enumerate(bodies):
        for p in pins:
            at_bank[p].append(j)
    surface_zoom = [bank_zoom(body) for body, _ in bodies]
    surface_gap = [body.distance(coast.geometries[coast.nearest(body)]) for body, _ in bodies]
    major = trunks.copy()
    shown_banks = set()
    starts = {}
    for nodes, graph, lengths in networks(channels):
        edges = {i for u in nodes for _, i in graph[u]}
        shown = edges & selected
        if not shown:
            continue
        ends = [u for u in nodes if len(graph[u]) == 1]
        gap, mouth = min((ocean_distance(coast, u), u) for u in ends or nodes)
        banks_here = [u for u in nodes if u in at_bank]
        # Omit only a single unnamed stroke shorter than a captionable
        # stretch, well inland and separated from all other water.
        # The proximity query counts the stroke itself. Zero reserves
        # its original encoded slot so no other reveal scale moves.
        if len(edges) == 1 and len(ends) == 2 and not banks_here and gap > .025:
            i, = edges
            name, line = channels[i]
            if (not name and lengths[i] < .04
                    and not coast.query(line, predicate='dwithin', distance=.025).size
                    and water.query(line, predicate='dwithin', distance=.005).size == 1):
                starts[i] = 0
                continue

        if banks_here and gap > .005:
            # A river can stop at a broad channel or reservoir, even at
            # a fork. The terminal nearest the sea may be a headwater.
            mouth = min(banks_here, key=lambda u: (min(surface_gap[j] for j in at_bank[u]),
                                                   ocean_distance(coast, u), u))
            gap = 0
            if ends:
                limit = DETAIL_LIMIT if detail.intersects(Point(mouth)) else OVERVIEW_LIMIT
                stem = trace_stem(mouth, graph, channels, lengths, limit)
                major.difference_update(edges)
                major.update(stem)
                shown.update(stem)

        downstream, distance = drainage(mouth, graph, lengths)
        # Follow recorded reaches to a known bank or coastal outlet.
        # In a disconnected inland fragment restore only short joins
        # or local detail. There is no reliable outlet to trace there.
        need = {u for u in nodes if any(i in shown for _, i in graph[u])}
        ordered = sorted(downstream, key=distance.get, reverse=True)
        for v in ordered:
            if v not in need:
                continue
            u, i = downstream[v]
            if gap < .025 or i in shown or detail.intersects(channels[i][1]) or lengths[i] < .015:
                shown.add(i)
                need.add(u)

        starts.update(branch_scales(ordered, downstream, distance, lengths, shown, major, gap))
        for p in banks_here:
            for j in at_bank[p]:
                for _, i in graph[p]:
                    if i in starts:
                        shown_banks.add(j)
                        surface_zoom[j] = min(surface_zoom[j], starts[i])
    surfaces = [(bodies[j][0].exterior, surface_zoom[j]) for j in sorted(shown_banks)]
    surfaces = coastal_reveals([line for _,line in channels], starts, surfaces, coast, major)
    return major, starts, surfaces


def connections(lines, tolerance):
    """Join reaches at endpoints, including branches ending mid-channel."""
    graph = defaultdict(set)
    for i,line in enumerate(lines.geometries):
        for xy in (line.coords[0],line.coords[-1]):
            for j in lines.query(Point(xy),predicate='dwithin',distance=tolerance):
                if i!=j:
                    graph[i].add(j)
                    graph[j].add(i)
    return graph


def major_pen(group, start):
    # A negative start switches the pen assigned to this group.
    return (group==2)==(start>0)


def merge_strokes(groups, scales):
    """Give identical finished paths one pen, regardless of direction."""
    copies = defaultdict(list)
    for k in (2,4):
        for i,z in enumerate(scales[k]):
            if z:
                path = tuple(groups[k][i])
                copies[min(path,path[::-1])].append((k,i))

    for ids in copies.values():
        if len(ids)<2:
            continue
        # Preserve the earliest reveal and the heavier pen. Zero leaves
        # the other source slots unused without shifting later indices.
        first = min(abs(scales[k][i]) for k,i in ids)
        group,index = max(ids,key=lambda p:major_pen(p[0],scales[p[0]][p[1]]))
        start = first if scales[group][index]>0 else -first
        for k,i in ids:
            scales[k][i] = 0
        scales[group][index] = start


def final_reveals(groups, scales):
    """Advance only the missing links to an outlet on the finished drawing."""
    merge_strokes(groups,scales)
    # Coastal edits can change the best outlet after initial ranking. Use
    # the actual contacts here, never an assumed flow direction or a
    # nearby but disconnected mouth. Coordinates are in chart grid units.
    shores = STRtree([LineString(r) for r in groups[0]+groups[1]])
    banks = STRtree([Polygon(r) for r in groups[6]])
    ids = [(k,j) for k in (2,4) for j,z in enumerate(scales[k]) if z]
    lines = STRtree([LineString(groups[k][j]) for k,j in ids])
    graph = connections(lines,20)
    queue = []
    for i,line in enumerate(lines.geometries):
        for xy in (line.coords[0],line.coords[-1]):
            p = Point(xy)
            if len(shores.query(p,predicate='dwithin',distance=20)):
                heappush(queue,(0,0,i,i))
            for j in banks.query(p,predicate='dwithin',distance=20):
                heappush(queue,(scales[6][j],0,i,i))

    # Prefer the path that is already visible earliest. Breaking ties by
    # hops avoids advancing an entire basin for one short missing link.
    receiver = {}
    while queue:
        at,hops,i,parent = heappop(queue)
        if i in receiver:
            continue
        receiver[i] = parent
        k,j = ids[i]
        for other in graph[i]:
            if other not in receiver:
                heappush(queue,(max(at,abs(scales[k][j])),hops+1,other,i))
    for i in reversed(receiver):
        k,j = ids[i]
        z = abs(scales[k][j])
        a,b = ids[receiver[i]]
        if z<abs(scales[a][b]):
            scales[a][b] = z if scales[a][b]>0 else -z
        line = lines.geometries[i]
        for xy in (line.coords[0],line.coords[-1]):
            for body in banks.query(Point(xy),predicate='dwithin',distance=20):
                scales[6][body] = min(scales[6][body],z)

    # A lake can acquire a route to sea when an inlet is restored.
    # Recheck shared vertices against the finished coast, using the
    # same half-kilometre tolerance as the atlas shoreline check.
    starts = {i:abs(scales[k][j]) for i,(k,j) in enumerate(ids)}
    major = {i for i,(k,j) in enumerate(ids) if major_pen(k,scales[k][j])}
    surfaces = [(body.exterior,z) for body,z in zip(banks.geometries,scales[6])]
    domestic = STRtree([LineString(r) for r in groups[1]])
    ordered = coastal_reveals(lines.geometries,starts,surfaces,domestic,major,(500,))
    for i,(k,j) in enumerate(ids):
        scales[k][j] = starts[i] if scales[k][j]>0 else -starts[i]
    scales[6][:] = [z for _,z in ordered]
