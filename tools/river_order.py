"""Choose river stroke weights and reveal scales from connected reaches."""
from collections import defaultdict
from heapq import heappop, heappush
from math import inf

from shapely import LineString, Point, Polygon, STRtree, get_parts, set_precision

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


def networks(channels):
    graph = defaultdict(list)
    lengths = []
    for i, (_, line) in enumerate(channels):
        a, b = line.coords[0], line.coords[-1]
        graph[a].append((b, i))
        graph[b].append((a, i))
        lengths.append(line.length)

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


def river_links(channels, shores, detail, local, features, selected, trunks):
    """Assign one reveal scale to a connected stroke, across all its reaches."""
    coast = STRtree(shores)
    contacts = {xy for _, line in channels for xy in (line.coords[0], line.coords[-1])}
    bodies = list(banks(features, contacts, detail, local, shores))
    # Adjacent bank polygons can share the very same confluence.
    at_bank = defaultdict(list)
    for j, (_, pins) in enumerate(bodies):
        for p in pins:
            at_bank[p].append(j)
    surface_zoom = [zoom(body.length/2, body.length > .5) for body, _ in bodies]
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
    return major, starts, [(bodies[j][0].exterior, surface_zoom[j]) for j in sorted(shown_banks)]
