"""Recover inland bends shared by state, country and neighbouring outlines.

All plate coordinates are millidegrees. Towns nominate border stretches
for comparison, never the line to draw.
"""
from itertools import groupby, pairwise
from math import floor

from shapely import (LineString, Polygon, STRtree, box, dwithin, get_parts,
                     points, prepare, union_all)
from shapely.affinity import scale
from shapely.ops import substring

import openstreetmap


# Allow several kilometres of generalisation in the old drawing. The
# two detailed accounts must agree to about half a kilometre throughout.
REACH = 50
AGREEMENT = 5


def windows(sites):
    # Cache neighbouring searches together, with room on either side
    # of a town to reach a junction with the old drawing.
    def tiles(v):
        return range(floor((v-180)/500),floor((v+180)/500)+1)
    cells = {(x,y) for p in sites for x in tiles(p.x) for y in tiles(p.y)}
    area = union_all([box(x/2,y/2,(x+1)/2,(y+1)/2) for x,y in sorted(cells)])
    return sorted(p.bounds for p in get_parts(area))


def stretches(ring, group):
    # Stop at a change of neighbour or state. Only a complete match
    # permits replacing the same run of edges in all three drawings.
    def key(a,b):
        return (a,b) if a<b else (b,a)
    owners = {key(a,b):[] for a,b in pairwise(ring)}
    foreign = {id(r) for r in group['countries']}
    for layer in [group['countries'],*group['states'].values()]:
        for path in layer:
            for a,b in pairwise(path):
                if (edge:=key(a,b)) in owners:
                    owners[edge].append(path)
    for pair,part in groupby(pairwise(ring),key=lambda e:owners[key(*e)]):
        if len(pair)==2 and id(pair[0]) in foreign and id(pair[1]) not in foreign:
            edges = list(part)
            yield pair,LineString([edges[0][0],*(b for a,b in edges)])


def courses(guide, survey, band, smooth):
    # Tie the new course back to exact vertices of the common drawing.
    vertices = points(guide.coords)
    for part in get_parts(survey.intersection(guide.buffer(REACH))):
        if not isinstance(part,LineString):
            continue
        prepare(part)
        hits = dwithin(part,vertices,4).nonzero()[0]
        if len(hits)<2:
            continue
        i,j = hits[0],hits[-1]
        a,b = part.project(vertices[i]),part.project(vertices[j])
        if a==b:
            continue
        old = LineString(guide.coords[i:j+1])
        arc = substring(part,a,b)
        # Round survey detail like the surrounding frontier. Retain
        # the finer course where a bend is too tight to generalise.
        for tolerance,round_off in [(1.1,True),(.4,False)]:
            path = [old.coords[0],*arc.simplify(tolerance).coords[1:-1],old.coords[-1]]
            if round_off:
                smooth([path],.9)
            middle = [(round(x,1),round(y,1)) for x,y in path[1:-1]]
            new = LineString([path[0],*middle,path[-1]])
            if new.is_simple and band.covers(new) and old.hausdorff_distance(new)<=REACH:
                yield old,new


def replace(ring, old, new):
    # A neighbouring ring may traverse the common edge backwards
    # or start in its middle. Reject a second edit of the same stretch.
    for src,dest in [(old,new),(old.reverse(),new.reverse())]:
        path = list(src.coords)
        if path[0] not in ring:
            continue
        i = ring.index(path[0])
        rotated = ring[i:-1]+ring[:i+1]
        if rotated[:len(path)]==path:
            if i+len(path)<=len(ring):
                return ring[:i]+list(dest.coords)+ring[i+len(path):]
            return list(dest.coords)+rotated[len(path):]


def revise(rings, old, new, sites):
    trial = [replace(ring,old,new) for ring in rings]
    if not all(trial):
        return False
    national,other,state = map(Polygon,trial)
    if not all(p.is_valid for p in (national,other,state)):
        return False
    before = Polygon(rings[0])
    if not set(sites.query(before,predicate='contains')) < set(sites.query(national,predicate='contains')):
        return False
    if not national.touches(other) or not state.touches(other):
        return False
    for ring,revised in zip(rings,trial):
        ring[:] = revised
    return True


def refine(folder, group, reference, towns, smooth):
    sites = STRtree(towns)
    national = union_all([p if p.is_valid else p.buffer(0) for parts in reference.values() for p in parts])
    foreign = STRtree([Polygon(ring) for ring in group['countries'] if len(ring)>3])
    for ring in group['india']:
        if len(ring)<4:
            continue
        home = Polygon(ring)
        near = sites.query(home.boundary,predicate='dwithin',distance=REACH)
        outside = [p for p in sites.geometries[near]
                   if not home.contains(p) and len(foreign.query(p,predicate='within'))]
        if not outside:
            continue
        shared = list(stretches(ring,group))
        if not shared:
            continue
        region = max(get_parts(national),key=lambda p:p.intersection(home).area)
        candidates = [p for p in outside if region.contains(p) and region.exterior.distance(p)<REACH]
        if not candidates:
            continue
        survey = region.exterior.simplify(.15)
        for chain in openstreetmap.land_borders(folder,windows(candidates)):
            band = scale(chain,1000,1000,origin=(0,0)).simplify(.15).buffer(AGREEMENT)
            for section in get_parts(survey.intersection(band)):
                for pair,guide in shared:
                    if not section.dwithin(guide,AGREEMENT):
                        continue
                    for old,new in courses(guide,section,band,smooth):
                        if revise([ring,*pair],old,new,sites):
                            print('Restored surveyed border near',tuple(round(v/1000,3) for v in new.centroid.coords[0]))
