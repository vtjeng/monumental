"""Restore displaced inlet banks and headlands from independent shore surveys."""
from itertools import accumulate, pairwise

import numpy as np
from shapely import (LineString, Point, Polygon, STRtree, get_parts, line_locate_point, line_merge,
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


def headland(shore, source, site):
    """Find the survey excursion that returns to the same drawn shore."""
    zone = site.buffer(.35)
    old = min(water_edges.spans(shore,zone),key=site.distance,default=None)
    new = min(water_edges.spans(source,zone),key=site.distance,default=None)
    if old is None or new is None or new.is_closed:
        return
    # Prefer joins within one drawing unit. On parallel beaches the
    # nearest convergence can be slightly farther from the old line.
    for gap in (.001,.0025):
        parts = water_edges.spans(new,zone.difference(old.buffer(gap)))
        part = min(parts,key=site.distance,default=None)
        if part is None:
            continue
        ends = [Point(part.coords[i]) for i in (0,-1)]
        if any(old.distance(p)>gap+1e-6 or zone.boundary.distance(p)<1e-7 for p in ends):
            continue
        a,b = map(old.project,ends)
        if not .004<abs(b-a)<.6 or part.length>3*abs(b-a):
            continue
        before = substring(old,a,b)
        if before.hausdorff_distance(part)>.022:
            continue
        trace = part.simplify(.00028)
        if len(trace.coords)<3:
            continue
        gain = Polygon([*before.coords,*list(trace.coords)[-2:0:-1]])
        if gain.is_valid and gain.contains(site):
            return before,gain


def dry_rim(old, gain, site, water, protected):
    # Snap numerical seams between adjacent satellite windows before
    # tracing the part still attached to the mainland. A channel can
    # separate the site from land even when the radar marks both dry.
    dry = next((p for p in get_parts(gain.difference(water,grid_size=1e-7))
                if p.contains(site)),None)
    # Reject edits that would lose over a third of the surveyed land.
    if dry is None or dry.area<2*gain.area/3:
        return
    parts = get_parts(line_merge(dry.exterior.difference(old.buffer(.00008))))
    if len(parts)!=1 or parts[0].is_closed:
        return
    line = parts[0].simplify(.00022)
    a,b = (old.project(Point(line.coords[i])) for i in (0,-1))
    if a==b or len(line.coords)<3:
        return
    before = substring(old,a,b)
    arc = LineString([before.coords[0],*list(line.coords)[1:-1],before.coords[-1]])
    land = Polygon([*before.coords,*list(arc.coords)[-2:0:-1]])
    # Leave room for plate rounding and reject a simplified outline
    # that would fill appreciable amounts of observed water.
    if (land.is_valid and land.contains(site) and arc.distance(site)>.00025
            and land.intersection(water).area<.04*land.area
            and not len(protected.query(land,predicate='intersects'))):
        return arc


def coastal_places(folder, group, sites, radar, names, sources, protected):
    plate = max(group['india'],key=lambda ring: Polygon(ring).area)
    sea = max(group['coast'],key=lambda ring: Polygon(ring).area)
    mainland = Polygon([(x/1000,y/1000) for x,y in plate])
    shores = mainland_coasts(plate,sea)
    points = STRtree(sites)
    # Only inspect places outside the drawing and within the original
    # generalisation distance. No coordinates are moved to meet a bank.
    nearby = set()
    for shore in shores:
        nearby.update(points.query(shore,predicate='dwithin',distance=.014))
    changed = []
    for i in sorted(nearby):
        site = sites[i]
        if (mainland.covers(site) or len(protected.query(site,predicate='intersects'))
                or not radar.contains(site)
                or any(region.intersects(site) for region in changed)):
            continue
        if any(survey.tile(folder,n,code).covers(site)
               for n in names if survey.tile_bounds(n).covers(site) for code in ('BH080','BH140')):
            continue
        source = sources.geometries[sources.nearest(site)]
        shore = min(shores,key=site.distance)
        proposal = headland(shore,source,site)
        if not proposal:
            continue
        old,gain = proposal
        if (gain.intersection(mainland).area>1e-10
                or any(gain.intersects(region) for region in changed)):
            continue
        bounds,water = worldcover.coverage(folder,gain)
        if gain.difference(bounds).area>1e-10:
            continue
        arc = dry_rim(old,gain,site,water,protected)
        if arc and water_edges.splice_plate(group,[arc],[]):
            changed.append(gain)


def offshore_islands(group, candidates, borders, changes, chart, protected):
    """Keep the channel around a detached settlement and verify state ownership."""
    if not candidates:
        return
    names = [name for name,parts in borders.items() for _ in parts]
    states = STRtree([p for parts in borders.values() for p in parts])
    for body,site in candidates:
        if any(body.intersects(other) for other in changes):
            continue
        # Preserve the same rounded survey ring in all three layers.
        ring = [(round(x*10000)/10,round(y*10000)/10)
                for x,y in body.exterior.simplify(.00015).coords]
        shape = Polygon(ring)
        if not shape.is_valid:
            continue
        owners = states.query(shape,predicate='intersects')
        if len(owners)!=1 or not states.geometries[owners[0]].covers(shape):
            continue
        state = names[owners[0]]
        if state not in group['states']:
            continue
        island = Polygon([(x/1000,y/1000) for x,y in ring])
        if (not island.contains(site) or island.symmetric_difference(body).area>.04*body.area
                or any(len(index.query(island,predicate='intersects')) for index in (chart,protected))
                or any(island.intersects(other) for other in changes)):
            continue
        for layer in (group['coast'],group['india'],group['states'][state]):
            layer.append(ring.copy())
        changes.append(island)


def dry_headlands(folder, group, sites, barriers, cached, borders, *, lines=()):
    """Update the Indian coast, national outline and state together."""
    def outlines(key):
        return [Polygon([(x/1000,y/1000) for x,y in ring]) for ring in group[key] if len(ring)>3]

    home = STRtree(outlines('india'))
    chart = STRtree(outlines('coast'))
    islands = []
    options = water_edges.dry_sections(folder,home,chart,sites,lines,barriers,cached,islands=islands)
    changed = []
    deferred = []
    for i,arc,_,patch in options:
        # A survey can lead across a strait, or follow a land border.
        # The shore being replaced must already be on the sea mask.
        if (any(patch.intersects(other) for other in changed)
                or any(j!=i for j in home.query(patch,predicate='intersects'))):
            continue
        if any(patch.intersection(chart.geometries[j]).area>1e-10
               for j in chart.query(patch,predicate='intersects')):
            continue
        if water_edges.splice_plate(group,[arc],[]):
            changed.append(patch)
        else:
            deferred.append(arc)
    offshore_islands(group,islands,borders,changed,chart,STRtree(barriers))
    return deferred


def restore(folder, group, routes, rivers, lakes, sites, cached):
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
    if len(sources.geometries):
        coastal_places(folder,group,sites,radar,names,sources,protected)
