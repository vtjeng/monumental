"""Reconnect national arterials through streets omitted at city limits."""
from collections import defaultdict
from heapq import heappop, heappush
from itertools import pairwise
from math import dist

from shapely import LineString, Point, STRtree, get_parts, prepare
from shapely.ops import substring

import big_coast
import openstreetmap


# Search roughly nine kilometres along each approach. An isolated
# end at a port or a frontier cannot establish a missing junction.
REACH = .08


def junctions(root, roads, tips):
    points = STRtree([p for i,p in tips])
    locations = [p.coords[0] for i,p in tips
                 if len(points.query(p,predicate='dwithin',distance=2*REACH))>1]
    # BIG Rupabumi Indonesia classifies arterials as Jalan Arteri (1).
    rows = big_coast.windows(root/'big-roads',locations,(833,),REACH,
                             fields=('FGSRJL',),where='FGSRJL=1')
    arms = defaultdict(set)
    for row in rows.values():
        for path in row['geometry']['paths']:
            if len(path)<2:
                continue
            line = LineString(path)
            if line.is_simple and not line.is_closed:
                arms[line.coords[0]].add(line)
                arms[line.coords[-1]].add(line.reverse())
    for centre,branches in sorted(arms.items()):
        if len(branches)<2 or len(roads.query(Point(centre),predicate='dwithin',distance=.0005)):
            continue
        ends,others = {},[]
        for branch in sorted(branches,key=lambda b:b.wkb):
            # A nearby end may belong to a perpendicular road. Check
            # about a kilometre of the continuing national approach.
            matches = []
            for k in points.query(branch,predicate='dwithin',distance=.002):
                i,p = tips[k]
                d = branch.project(p)
                if .002<d<REACH and branch.length>=d+.01:
                    tail = substring(branch,d,d+.01)
                    if roads.geometries[i].buffer(.002).covers(tail):
                        matches.append((i,p,substring(branch,0,d)))
            if len(matches)==1:
                i,p,guide = matches[0]
                if i in ends:
                    break
                ends[i] = p,guide
            elif not matches:
                others.append(branch)
        else:
            if len(ends)>=2:
                yield centre,ends,others


def road_graph(ways):
    # A street crossing on a flyover has no shared node. Retain node
    # identity even where two coordinates coincide. The atlas draws
    # physical links, so the direction of one-way traffic is immaterial.
    xy,edges = {},defaultdict(set)
    for way in ways:
        if way['tags'].get('access') in ('no','private'):
            continue
        for n,p in zip(way['nodes'],way['geometry']):
            xy[n] = p['lon'],p['lat']
        for u,v in pairwise(way['nodes']):
            edges[u].add(v)
            edges[v].add(u)
    return xy,edges


def streets(ways, centre):
    xy,edges = road_graph(ways)
    hubs = (n for n in edges if len(edges[n])>=3 and dist(centre,xy[n])<.0005)
    hub = min(hubs,key=lambda n:(dist(centre,xy[n]),n),default=None)
    return xy,edges,hub


def paths_along(graph, guide, *, width=.003):
    # The shortest street across town can bypass the surveyed route.
    # Search only the arterial corridor, allowing for local diversions.
    xy,edges,hub = graph
    if hub is None:
        return {}
    band = guide.buffer(width)
    prepare(band)
    paths = {}
    queue = [(0,hub,None)]
    while queue:
        length,n,parent = heappop(queue)
        if n in paths:
            continue
        paths[n] = parent
        for other in edges[n]:
            d = length+dist(xy[n],xy[other])
            if other not in paths and d<1.25*guide.length and band.covers(LineString([xy[n],xy[other]])):
                heappush(queue,(d,other,n))
    return paths


def trace(graph, guide, target, road, *, crossing=False):
    xy,edges,_ = graph
    paths = paths_along(graph,guide)
    tie = target.coords[0]
    tolerance = .001 if crossing else .0003
    candidates = [(dist(xy[n],tie),n) for n in paths if dist(xy[n],tie)<tolerance]
    for _,node in sorted(candidates):
        if crossing and len(edges[node])<3:
            continue
        if not continues(graph,node,road,crossing):
            continue
        end = road.interpolate(road.project(Point(xy[node]))).coords[0] if crossing else tie
        coords = []
        while node is not None:
            coords.append(xy[node])
            node = paths[node]
        if len(coords)<2:
            continue
        # Collapse roundabouts at the central junction and tie the other
        # end exactly to the national road, retaining the intervening bends.
        start = guide.coords[0]
        bends = [p for p in coords if dist(p,start)>.0005 and dist(p,end)>.0003]
        route = LineString([end,*bends,start])
        if (route.is_simple and .8<route.length/guide.length<1.25
                and route.hausdorff_distance(guide)<.003):
            return route


def continues(graph, node, road, crossing):
    xy,edges,_ = graph
    # Follow the national road beyond its endpoint, or in both directions
    # from a crossing. Nearby disconnected streets prove neither.
    # Allow for an offset between divided carriageways and a single line.
    band = road.buffer(.0003)
    at = road.project(Point(xy[node]))
    queue,seen = [node],{node}
    sides = set()
    while queue:
        n = queue.pop()
        for k in edges[n]-seen:
            seen.add(k)
            step = LineString([xy[n],xy[k]])
            if not band.covers(substring(step,0,.001)):
                continue
            d = road.project(Point(xy[k]))-at
            if abs(d)>=.001:
                sides.add(d>0)
            else:
                queue.append(k)
    return len(sides)==(2 if crossing else 1)


def connections(root, lines, major, motorways):
    roads = STRtree(lines)
    express = set(motorways)
    tips = [(i,p) for i,line in enumerate(lines) if major[i] and line not in express and not line.is_closed
            for p in (Point(line.coords[0]),Point(line.coords[-1]))
            if len(roads.query(p,predicate='dwithin',distance=.0002))==1]
    for centre,ends,others in junctions(root,roads,tips):
        x,y = centre
        bounds = f'{y-REACH:.2f},{x-REACH:.2f},{y+REACH:.2f},{x+REACH:.2f}'
        query = f'way["highway"~"^(trunk|primary|secondary|tertiary)(_link)?$"]({bounds});'
        graph = streets(openstreetmap.fetch(root,'street-check',query),centre)
        links = []

        def connect(i,p,guide,crossing=False):
            route = trace(graph,guide,p,lines[i],crossing=crossing)
            if route and not len(roads.query(substring(route,.0005,route.length),predicate='intersects')):
                links.append(route)

        for i,(p,guide) in ends.items():
            connect(i,p,guide)
        if len(links)<2:
            continue
        # A remaining branch can meet a bypass partway along its length.
        # Stop at the first crossing and verify that it really is a junction.
        for branch in others:
            arm = substring(branch,0,REACH)
            hits = [(arm.project(p),i,p) for i in roads.query(arm,predicate='intersects')
                    for p in get_parts(arm.intersection(lines[i])) if isinstance(p,Point)]
            if hits:
                d,i,p = min(hits,key=lambda hit:hit[0])
                if d<=.002 or not major[i] or lines[i] in express:
                    continue
                if len(roads.query(p,predicate='dwithin',distance=.0002))==1:
                    connect(i,p,substring(arm,0,d),crossing=True)
        if all(a.intersection(b).equals(Point(centre)) for i,a in enumerate(links) for b in links[:i]):
            yield from links
