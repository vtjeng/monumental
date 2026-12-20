"""Choose the heavy stroke on an undirected network of river reaches."""
from collections import defaultdict
from heapq import heappop, heappush
from math import inf

from shapely import LineString, Point, STRtree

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


def trace_stem(mouth, graph, channels, lengths, limit):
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


def main_stems(channels, shores, detail):
    """Rank whole networks before filtering out small or remote reaches."""
    coast = STRtree(shores)

    def coast_distance(xy):
        point = Point(xy)
        return point.distance(coast.geometries[coast.nearest(point)])

    graph = defaultdict(list)
    lengths = []
    for i, (_, line) in enumerate(channels):
        a, b = line.coords[0], line.coords[-1]
        graph[a].append((b, i))
        graph[b].append((a, i))
        lengths.append(line.length)

    major = set()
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
        ends = [u for u in nodes if len(graph[u]) == 1]
        if len(ends) < 2:
            continue
        # Skip small networks before querying the coast. Each edge occurs twice.
        if sum(lengths[i] for u in nodes for _, i in graph[u]) <= 2 * DETAIL_LIMIT:
            continue

        # Neither digitisation direction nor Orde reliably identifies the
        # outlet. Estimate it by the terminal nearest the mapped shoreline.
        gap, mouth = min((coast_distance(u), u) for u in ends)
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
