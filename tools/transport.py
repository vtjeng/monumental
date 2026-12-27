"""Reference geometry and shared checks for transport routes."""
from shapely import LineString, get_parts, line_merge
from shapely.ops import nearest_points, substring

import coastal_sections as sections
import survey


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
