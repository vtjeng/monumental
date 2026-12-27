"""Trace roads between a national network and its neighbours."""
from collections import defaultdict
from math import dist

from shapely import LineString, MultiLineString, Point, STRtree

import arterials
import openstreetmap


# Natural Earth can put both the road and the border several kilometres
# away from the surveyed crossing. Use it only to locate the search.
REACH = .05


def groups(crossings):
    ends = defaultdict(list)
    for i,(_,line) in enumerate(crossings):
        for p in (line.coords[0],line.coords[-1]):
            ends[p].append(i)
    seen = set()
    for i in range(len(crossings)):
        if i in seen:
            continue
        stack,group = [i],[]
        while stack:
            j = stack.pop()
            if j in seen:
                continue
            seen.add(j)
            rank,line = crossings[j]
            group.append((rank,line))
            for p in (line.coords[0],line.coords[-1]):
                stack.extend(ends[p])
        yield group


def survey(folder, group):
    ways = {}
    for _,line in group:
        x,y,u,v = line.bounds
        bounds = f'{y-REACH:.2f},{x-REACH:.2f},{v+REACH:.2f},{u+REACH:.2f}'
        query = f'way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]({bounds});'
        for way in openstreetmap.fetch(folder,'border',query):
            ways[tuple(way['nodes'])] = way
    return arterials.road_graph(ways.values())


def continuation(group, graph, contacts, network, boundary):
    xy,edges = graph
    anchors = []
    for p,arms in sorted(contacts.items()):
        # A fork needs a shared road node with enough branches.
        gap,node = min(((dist(xy[n],p),n) for n in edges if len(edges[n])>len(arms)),
                       default=(float('inf'),None))
        if gap>REACH:
            return
        anchors.append(node)
    guide = MultiLineString([line for _,line in group])
    graph = xy,edges,anchors[0]
    # Two independent anchors bound a winding road on the far side.
    width = arterials.REACH if len(anchors)==2 else REACH
    paths = arterials.paths_along(graph,guide,width=width)

    def route(node, end):
        if node not in paths:
            return
        points = [end]
        while paths[node] is not None:
            node = paths[node]
            points.append(xy[node])
        if len(points)<2:
            return
        line = LineString(points).simplify(.00065)
        if not line.is_simple:
            return
        for i in network.query(line,predicate='intersects'):
            if not line.intersection(network.geometries[i]).equals(Point(end)):
                return
        return line

    if len(anchors)==2:
        # The old drawing can loop across a border and back. Require a
        # continuous road between the two surviving approaches.
        line = route(anchors[1],xy[anchors[1]])
    else:
        # Follow a connected street right up to the national road, and
        # check that it continues along that road beyond the join.
        nodes = list(paths)
        tree = STRtree([Point(xy[n]) for n in nodes])
        crossings = guide.intersection(boundary)
        options = set()
        for i in network.query(crossings,predicate='dwithin',distance=REACH):
            road = network.geometries[i]
            for end in (road.coords[0],road.coords[-1]):
                tip = Point(end)
                if crossings.distance(tip)>REACH:
                    continue
                for j in tree.query(tip,predicate='dwithin',distance=.0003):
                    n = nodes[j]
                    if arterials.continues(graph,n,road,False):
                        options.add((dist(end,xy[n]),end,n))
        lines = {}
        for _,end,n in sorted(options):
            if end not in lines:
                candidate = route(n,end)
                if candidate:
                    lines[end] = candidate
        if len(lines)!=1:
            return
        line, = lines.values()
    if line:
        return line,dict(zip(sorted(contacts),[xy[n] for n in anchors]))


def neighbours(folder, roads, home, foreign, national):
    outside,crossings = [],[]
    ends = defaultdict(set)
    for rank,line in roads:
        if not home.intersects(line):
            for p in (line.coords[0],line.coords[-1]):
                ends[p].add(len(outside))
            outside.append((rank,line))
        elif len(foreign.query(line,predicate='intersects')):
            crossings.append((rank,line))

    network = STRtree(national)
    boundary = home.boundary
    removed,links = set(),[]
    for group in groups(crossings):
        points = {p for _,line in group for p in (line.coords[0],line.coords[-1]) if p in ends}
        # An extra side of a small loop in the old drawing can have
        # both ends inside this group. Only count the outward arms.
        internal = {i for p in points for i in ends[p] if outside[i][1].length<2*REACH
                    and all(outside[i][1].coords[k] in points for k in (0,-1))}
        contacts = {p:ends[p]-internal for p in points if ends[p]-internal}
        if not 1<=len(contacts)<=2:
            continue
        result = continuation(group,survey(folder,group),contacts,network,boundary)
        if not result:
            continue
        line,moved = result
        # Move every approach to a fork together. Reject a fold or a
        # second crossing through the approaching road.
        revisions = {}
        for i in set.union(*contacts.values()):
            rank,arm = outside[i]
            coords = list(arm.coords)
            for k in (0,-1):
                coords[k] = moved.get(coords[k],coords[k])
            revised = LineString(coords)
            if not revised.is_simple or not revised.touches(line):
                break
            revisions[i] = rank,revised
        else:
            for i,item in revisions.items():
                outside[i] = item
            removed.update(internal)
            links.append((min(rank for rank,_ in group),line))

    for i,item in enumerate(outside):
        if i not in removed:
            yield item
    yield from links
