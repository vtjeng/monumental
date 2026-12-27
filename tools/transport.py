"""Reference geometry and shared checks for transport routes."""
from collections import defaultdict

from shapely import LineString, Point, STRtree, get_parts, line_merge, union_all
from shapely.ops import nearest_points, substring

import coastal_sections as sections
import survey
import worldcover


LONG_SPAN = 1000  # metres, also the threshold for priority review


def surveyed_spans(paths, tiles, folder):
    # Measure each unbroken stretch within radar water. A route running
    # exactly along a bank has no measurable length inside the water.
    for i,water in survey.water_hits(paths,tiles,folder):
        wet = paths.geometries[i].intersection(water).difference(water.boundary)
        for part in get_parts(line_merge(wet)):
            size = round(survey.length(part.coords))
            if size>=LONG_SPAN:
                yield i,part,size,water


def surveyed_edits(folder, paths, mainland, network_source, *, cached):
    # The drawing may omit the water altogether. Use the same radar
    # scan as the review gallery before looking for a different route.
    lines = paths.geometries
    domestic = sorted(paths.query(mainland,predicate='intersects'))
    cells = [lines[i].intersection(mainland) for i in domestic]
    names = survey.radar_tiles(folder,cells,cached)
    tiles = {n:survey.tile_bounds(n) for n in names}
    local = STRtree(paths.geometries[domestic])
    gaps = [(domestic[i],gap,water) for i,gap,_,water in surveyed_spans(local,tiles,folder)
            if mainland.covers(gap)]
    if not gaps:
        return {}
    network,decks = network_source(folder,[g for _,g,_ in gaps])
    edits = defaultdict(list)
    for i,gap,water in gaps:
        for j in sorted(network.query(gap,predicate='dwithin',distance=.025)):
            route = network.geometries[j]
            if not route.is_simple or route.is_closed:
                continue
            spans = decks.geometries[decks.query(route,predicate='intersects')]
            change = detour(folder,lines[i],gap,route,spans,water)
            if change:
                edits[i].append(change)
    return edits


def detour(folder, line, gap, route, decks, channels):
    # Use actual intersections on the dry approaches. Never join
    # halfway across a bridge or flyover, even if the ground is dry.
    spans = [d for d in decks if route.covers(d)]
    corridor = union_all(spans).buffer(.0005)
    a,b = sorted(line.project(Point(gap.coords[k])) for k in (0,-1))
    ties = sorted((line.project(p),route.project(p)) for p in get_parts(line.intersection(route))
                  if isinstance(p,Point) and p.disjoint(corridor))
    # Follow the survey past neighbouring channels too. A tie just
    # before the next bend can put the old route straight back in water.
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


def terminus(line, track, sea, *, inland=.08, corridor=.02, tolerance=.003):
    """Match a free endpoint along an unbranched approach from inland."""
    if min(track.length,line.length)<inland+.02:
        return
    # Seek an inland tie beyond the crossing. Where two parallel
    # drawings never meet, blend a small offset over the last dry km.
    tail = substring(track,inland,min(track.length,inland+.37))
    p,q = nearest_points(tail,substring(line,.05,line.length-.01))
    a,b = line.project(q),track.project(p)
    offset = p.distance(q)
    if offset>tolerance or not .75<a/b<1.25:
        return
    original = substring(line,0,a)
    approach = substring(track,0,b)
    if original.hausdorff_distance(approach)>corridor:
        return
    # A loop or an out-and-back spur can occupy the same corridor.
    positions = [line.project(approach.interpolate(i/20,normalized=True)) for i in range(21)]
    if any(x>y for x,y in zip(positions,positions[1:])):
        return
    revised = approach.simplify(.00008)
    if offset>1e-10:
        a += offset*4
        if a>=line.length or substring(line,a-offset*4,a).intersects(sea):
            return
        revised = LineString([*revised.coords,line.interpolate(a)])
    wet = original.intersection(sea).length
    if wet>.009 and revised.intersection(sea).length<wet/2 and revised.is_simple:
        return a,revised


def revise(old, edits, paths, i):
    # Parallel routes can support the same drawing. If the surveyed
    # alternatives diverge on an overlapping reach, leave it for review.
    patches = []
    for a,b,new in sorted(edits,key=lambda e:e[:2]):
        if any(x<b and y>a and new.hausdorff_distance(other)>.001
               for x,y,other in edits):
            continue
        if patches and a<patches[-1][1]:
            continue
        before = substring(old,a,b)
        if any(k!=i for p in (before,new)
               for k in paths.query(p,predicate='dwithin',distance=.001)):
            continue
        patches.append((a,b,new))
    if patches:
        revised = LineString(sections.join(old,patches))
        if revised.is_simple:
            return revised
