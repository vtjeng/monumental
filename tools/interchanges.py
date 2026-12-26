"""Follow surveyed motorway slip roads across gaps in the national network."""
from collections import defaultdict
from itertools import pairwise
from math import dist

from shapely import LineString, Point, STRtree
from shapely.ops import substring

import openstreetmap


def approaches(lines):
    # Look for nearby motorways within interchange distance. Leave tiny
    # offsets (under about 55 m) alone where carriageways can run parallel.
    tree = STRtree(lines)
    for i,line in enumerate(lines):
        for road in (line,line.reverse()):
            p = Point(road.coords[0])
            if (len(tree.query(p,predicate='dwithin',distance=.0005))==1 and
                    len(tree.query(p,predicate='dwithin',distance=.015))>1):
                yield i,road


def survey(folder,candidates):
    boxes = set()
    for _,road in candidates:
        x,y = road.coords[0]
        bounds = f'{y-.025:.2f},{x-.025:.2f},{y+.025:.2f},{x+.025:.2f}'
        boxes.add(f'way["highway"~"^motorway(_link)?$"]({bounds});')
    return openstreetmap.fetch(folder,'motorway','('+''.join(sorted(boxes))+');') if boxes else []


def ramps(lines, candidates, ways):
    # Crossings on different levels share coordinates but no OSM node.
    coords = {}
    forward,backward = defaultdict(set),defaultdict(set)
    segments = []
    for way in ways:
        if way['tags'].get('oneway')!='yes':
            continue
        for node,p in zip(way['nodes'],way['geometry']):
            coords[node] = (p['lon'],p['lat'])
        for a,b in pairwise(way['nodes']):
            forward[a].add(b)
            backward[b].add(a)
            segments.append((a,b))
    paths = STRtree([LineString([coords[a],coords[b]]) for a,b in segments])
    roads = STRtree(lines)

    def walks(graph,start,limit):
        stack = [([start],0)]
        while stack:
            path,d = stack.pop()
            node = path[-1]
            if d>=limit or not graph[node]:
                yield path
                continue
            for nxt in sorted(graph[node]):
                if nxt not in path:
                    stack.append(([*path,nxt],d+dist(coords[node],coords[nxt])))

    # Match roughly 220 m either side of the merge, allowing for the
    # national survey's single stroke for a pair of carriageways.
    def follows(graph,node,line,exclude=None):
        for path in walks(graph,node,.002):
            if len(path)>1 and path[1]!=exclude:
                arm = LineString([coords[k] for k in path])
                if arm.length>=.002 and line.buffer(.00025).covers(substring(arm,0,.002)):
                    return True
        return False

    def merges(i,p,u,v,out,back):
        for path in walks(out,v,.02):
            for h,node in enumerate(path):
                if len(back[node])<2:
                    continue
                end = Point(coords[node])
                for j in sorted(roads.query(end,predicate='dwithin',distance=.00025)):
                    if j==i or not follows(back,node,lines[j],path[h-1] if h else u):
                        continue
                    if not follows(out,node,lines[j]):
                        continue
                    pt = lines[j].interpolate(lines[j].project(end))
                    ramp = LineString([p,*[coords[n] for n in path[:h]],pt])
                    if ramp.is_simple and ramp.length<.02:
                        yield ramp

    def matches(i,road):
        p = Point(road.coords[0])
        approach = substring(road,0,.002)
        for k in sorted(paths.query(p,predicate='dwithin',distance=.0001)):
            a,b = segments[k]
            segment = paths.geometries[k]
            x = segment.interpolate(segment.project(p)).coords[0]
            # Trace either an entry or an exit without switching direction.
            for u,v,out,back in ((a,b,forward,backward),(b,a,backward,forward)):
                if not any(LineString([x,*[coords[n] for n in path]]).buffer(.0002).covers(approach)
                           for path in walks(back,u,.002)):
                    continue
                for ramp in merges(i,p,u,v,out,back):
                    yield segment.distance(p),ramp

    for i,road in candidates:
        # Draw one connection per approach. Prefer the closest matching
        # carriageway, then its first confirmed merge.
        if road.length>=.002:
            best = min(matches(i,road),key=lambda m:(m[0],m[1].length),default=None)
            if best:
                yield best[1]
