"""Detect displaced banks where two shorelines cross in different orders."""
from itertools import accumulate, pairwise

import numpy as np
from shapely import (LineString, Polygon, STRtree, get_parts, line_locate_point,
                     make_valid, union_all)
from shapely.ops import substring

import survey
import water_edges
import worldcover


def positions(line, points):
    # Project on the nearest block. A national survey can have hundreds
    # of thousands of vertices and thousands of crossings.
    coords = list(line.coords)
    blocks = [LineString(coords[i:i+129]) for i in range(0,len(coords)-1,128)]
    offsets = np.cumsum([0]+[b.length for b in blocks])
    ids = STRtree(blocks).nearest(points)
    return offsets[ids]+line_locate_point(np.array(blocks)[ids],points)


def aligned(old, new, x, y):
    # Following the wrong arm of a spit can leave both tips on the map.
    # Check the direction on either side, beyond the radar stair steps.
    def vector(line,offset,step):
        a = line.interpolate(offset)
        b = line.interpolate(max(0,offset+step))
        return b.x-a.x,b.y-a.y

    for step in (-.004,.004):
        u,v = vector(old,x,step)
        dx,dy = vector(new,y,step)
        if u*dx+v*dy<=0:
            return False
    return True


def intervals(old, new, ties):
    # A safe crossing has every earlier tie before it on both paths
    # and every later tie after it. Find the spans between safe ties
    # where the two orders disagree by more than about a kilometre.
    later = list(accumulate((y for x,y in reversed(ties)),min))[::-1]
    high = 0
    stable = []
    for i,(_,y) in enumerate(ties):
        high = max(high,y)
        if high==y==later[i]:
            stable.append(i)

    pending = None
    for index,(i,j) in enumerate(pairwise(stable)):
        if j-i<3:
            continue
        inside = [y for x,y in ties[i+1:j]]
        if max(inside)-min(inside)<.01:
            continue
        left = next((ties[k] for k in reversed(stable[:index+1]) if aligned(old,new,*ties[k])),None)
        right = next((ties[k] for k in stable[index+1:] if aligned(old,new,*ties[k])),None)
        if not left or not right:
            continue
        # If the intervening survey doubles back inside the same inlet,
        # restore the returning arm as part of the same edit.
        if pending:
            start,end = pending
            gap = left[1]-end[1]
            if gap<=0 or (gap<.2 and gap>2*new.interpolate(left[1]).distance(new.interpolate(end[1]))):
                left = start
            else:
                yield pending
        pending = left,right
    if pending:
        yield pending


def sections(old, new):
    points = [p for p in get_parts(old.intersection(new)) if p.geom_type=='Point']
    if len(points)<4:
        return
    ties = sorted(zip(positions(old,points),positions(new,points)))
    if ties[0][1]>ties[-1][1]:
        new = new.reverse()
        ties = [(x,new.length-y) for x,y in ties]
    for (a,u),(b,v) in intervals(old,new,ties):
        if .04<v-u<1.6 and b-a<1.6:
            yield substring(old,a,b),substring(new,u,v)


def confirmed(folder, mainland, change):
    # Require broad agreement overall and independent support for each
    # direction. A large gain on one bank can conceal a flooded spit.
    bounds,water = worldcover.coverage(folder,change)
    if change.difference(bounds).area>1e-10:
        return False
    added = change.difference(mainland)
    removed = change.intersection(mainland)
    dry = added.difference(water).area
    wet = removed.intersection(water).area
    return (dry+wet>=.9*change.area and dry>=2*added.area/3 and wet>=2*removed.area/3)


def mainland_coasts(mainland, land):
    # Only follow edges shared with the sea mask, never a land border.
    edges = {frozenset(pair) for pair in pairwise(land)}
    parts = []
    for a,b in pairwise(mainland):
        if frozenset((a,b)) in edges:
            if not parts or parts[-1][-1]!=a:
                parts.append([a])
            parts[-1].append(b)
    return [LineString([(x/1000,y/1000) for x,y in part]) for part in parts]


def restore(folder, group, routes, rivers, lakes, cached):
    def degrees(ring):
        return [(x/1000,y/1000) for x,y in ring]

    def area(ring):
        return Polygon(ring).area

    plate = max(group['india'],key=area)
    land = max(group['coast'],key=area)
    shores = mainland_coasts(plate,land)
    names = survey.radar_tiles(folder,shores,cached)
    radar = union_all([survey.tile(folder,n,'BA040') for n in names])
    sources = survey.shore_parts(radar,names)
    mainland = Polygon(degrees(plate))
    protected = STRtree([*routes,*(LineString(degrees(r)) for r in rivers if len(r)>1),
                         *(Polygon(degrees(r)) for r in lakes),
                         *(Polygon(degrees(r)) for r in group['coast'] if r is not land)])
    for shore in shores:
        for i in sorted(sources.query(shore,predicate='intersects')):
            source = sources.geometries[i]
            if source.is_closed or source.length<.04:
                continue
            for before,after in sections(shore,source):
                # Both banks must fit within twice the plate's original
                # .014 degree generalisation corridor.
                if before.hausdorff_distance(after)>.028:
                    continue
                arc = after.simplify(.00042)
                swept = make_valid(Polygon([*before.coords,*list(arc.coords)[-2:0:-1]]))
                change = union_all([p for p in get_parts(swept) if p.area])
                if (change.is_empty or len(protected.query(change,predicate='intersects'))
                        or not confirmed(folder,mainland,change)):
                    continue
                water_edges.splice_plate(group,[arc],[])
