"""Restore displaced inlet banks and headlands from independent shore surveys."""
from itertools import accumulate, pairwise

import numpy as np
from shapely import (LineString, Point, Polygon, STRtree, get_parts, line_locate_point, line_merge,
                     make_valid, set_precision, union_all)
from shapely.ops import split, substring

import fort_islands
import river_gaps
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


def islet_ring(body, site):
    def error(shape):
        if not shape.is_valid or not shape.contains(site):
            return float('inf')
        return body.symmetric_difference(shape).area

    def plate(shape):
        return [(round(x*10000)/10,round(y*10000)/10) for x,y in shape.exterior.coords]

    limit = .04*body.area
    ring = plate(body.simplify(.00015))
    if error(Polygon([(x/1000,y/1000) for x,y in ring]))<=limit:
        return ring

    # At the scale of a bastion, rounding a simplified shore can lose
    # the entire projection. Round the survey first, then remove a bend
    # only if the new edge agrees at least as well with the source.
    rounded = set_precision(body,.0001)
    if rounded.is_empty or not isinstance(rounded,Polygon) or rounded.interiors:
        return
    points = list(rounded.exterior.coords)[:-1]
    best = error(Polygon(points))
    for i in range(len(points)-1,-1,-1):
        if len(points)==3:
            break
        shorter = points[:i]+points[i+1:]
        score = error(Polygon(shorter))
        if score<=best:
            points,best = shorter,score
    if best<=limit:
        return plate(Polygon(points))


def offshore_islands(group, candidates, borders, changes, chart, protected):
    """Keep the channel around a detached settlement and verify state ownership."""
    if not candidates:
        return
    names = [name for name,parts in borders.items() for _ in parts]
    states = STRtree([p for parts in borders.values() for p in parts])
    for body,site,verified in candidates:
        if any(body.intersects(other) for other in changes):
            continue
        # Preserve the same rounded survey ring in all three layers.
        ring = islet_ring(body,site)
        if not ring:
            continue
        shape = Polygon(ring)
        owners = states.query(shape,predicate='intersects')
        if len(owners)==1 and states.geometries[owners[0]].covers(shape):
            state = names[owners[0]]
            if verified and verified!=state:
                continue
        elif not len(owners) and verified:
            state = verified
        else:
            continue
        if state not in group['states']:
            continue
        island = Polygon([(x/1000,y/1000) for x,y in ring])
        if (any(len(index.query(island,predicate='intersects')) for index in (chart,protected))
                or any(island.intersects(other) for other in changes)):
            continue
        for layer in (group['coast'],group['india'],group['states'][state]):
            layer.append(ring.copy())
        changes.append(island)


def dry_headlands(folder, group, sites, barriers, cached, borders, *, lines=(), forts=(), routes=()):
    """Update the Indian coast, national outline and state together."""
    def outlines(key):
        return [Polygon([(x/1000,y/1000) for x,y in ring]) for ring in group[key] if len(ring)>3]

    home = STRtree(outlines('india'))
    chart = STRtree(outlines('coast'))
    islands = []
    domestic = water_edges.dry_sections(folder,home,chart,sites,lines,barriers,cached,islands=islands,routes=routes)
    # Check neighbouring routes too. The domestic pass already compares
    # crossings on the home coast and must keep the state layers aligned.
    outside = [p for p in sites if not len(home.query(p,predicate='dwithin',distance=water_edges.SHORE_REACH))]
    foreign = [line for line in routes if not len(home.query(line,predicate='intersects'))]
    adjacent = water_edges.dry_sections(folder,chart,chart,outside,foreign,barriers,cached,routes=routes)
    changed = []
    deferred = []
    for options,neighbour in ((domestic,False),(adjacent,True)):
        for i,arc,_,patch in options:
            # A survey can lead across a strait, or follow a land border.
            # The shore being replaced must already be on the sea mask.
            if (any(patch.intersects(other) for other in changed)
                    or any(neighbour or j!=i for j in home.query(patch,predicate='intersects'))):
                continue
            if any(patch.intersection(chart.geometries[j]).area>1e-10
                   for j in chart.query(patch,predicate='intersects')):
                continue
            if water_edges.splice_plate(group,[arc],[],neighbour=neighbour):
                changed.append(patch)
            elif not neighbour:
                deferred.append(arc)
    candidates = [(body,site,None) for body,site in islands]
    for name,x,y in forts:
        site = Point(x,y)
        if len(chart.query(site,predicate='dwithin',distance=.0002)):
            continue
        fort = fort_islands.outline(folder,name,x,y)
        if fort:
            state,body = fort
            candidates.append((body,site,state))
    offshore_islands(group,candidates,borders,changed,chart,STRtree([*barriers,*routes]))
    return deferred


def inland_banks(folder, island, site, line, radar):
    """Find the transition from two banks to a single river far inland."""
    zone = site.buffer(.1)
    tip = Point(line.coords[-1])
    frame,wet = worldcover.coverage(folder,zone)
    if zone.difference(frame).area>1e-10:
        return
    # Close pixel gaps in a bank, but keep the channel around islands
    # independently recorded by both surveys.
    water = wet.intersection(zone).buffer(.00025,quad_segs=2).buffer(-.00025,quad_segs=2)
    matches = []
    for way,_,at,start in river_gaps.approach_ties(folder,site,line):
        # Keep about 500 m of surveyed course after the tie and check
        # the next 500 m inside the widened river as well.
        if way.length-start<.01:
            continue
        reach = substring(way,start,start+.01)
        if not wet.covers(reach) or not radar.covers(reach):
            continue
        matches.append((at,reach))
    if len(matches)!=1:
        return
    at,reach = matches[0]
    tail = substring(reach,0,.005)
    stop = Point(tail.coords[-1])
    a,b = reach.interpolate(.003),reach.interpolate(.007)
    dx,dy = b.y-a.y,a.x-b.x
    # Cut across the flow. Follow only the downstream banks back to
    # the drawn shoreline, never the edge of the observation window.
    cut = LineString([(stop.x+i*dx,stop.y+i*dy) for i in (-4,4)])
    body = next((g for g in get_parts(water) if g.covers(reach)),None)
    if body is None or not cut.is_valid:
        return
    old = min(water_edges.spans(island.exterior,zone),key=tip.distance,default=None)
    if old is None:
        return
    for part in get_parts(split(body,cut)):
        if not part.covers(Point(reach.coords[-1])) or not part.boundary.dwithin(stop,1e-8):
            continue
        for rim in water_edges.spans(part.exterior,site.buffer(.0999)):
            if rim.is_closed or not rim.dwithin(stop,1e-8):
                continue
            ties = [p for p in get_parts(old.intersection(rim)) if isinstance(p,Point)]
            if len(ties)<2:
                continue
            a,b = min(ties,key=old.project),max(ties,key=old.project)
            if not old.project(a)<old.project(tip)<old.project(b):
                continue
            bank = substring(rim,rim.project(a),rim.project(b))
            before = substring(old,old.project(a),old.project(b))
            if not bank.dwithin(stop,1e-8) or bank.hausdorff_distance(before)>.028:
                continue
            holes = [h for h in part.interiors if (bar:=Polygon(h)).area>.000004
                     and bar.difference(radar).area>=bar.area/2]
            if not holes:
                continue
            u = bank.project(stop)
            arc = LineString([*substring(bank,0,u).simplify(.00015).coords,
                              *list(substring(bank,u,bank.length).simplify(.00015).coords)[1:]])
            channel = Polygon(arc.coords,holes)
            if channel.is_valid and channel.contains(Point(reach.coords[-1])):
                yield arc,channel,(at,tail),radar


def inlet_sections(folder, island, site, line, cached):
    tip = Point(line.coords[-1])
    # Use the marine survey for both ties. A riverbank can cross the
    # old inlet many times and leave an arm folded back across itself.
    zone = site.buffer(.2)
    names = survey.radar_tiles(folder,[zone],cached)
    ground = union_all([survey.tile(folder,n,'BA040') for n in names])
    water = union_all([survey.tile(folder,n,'BH140') for n in names])
    old = min(get_parts(island.exterior.intersection(zone)),key=tip.distance)
    if not isinstance(old,LineString):
        return
    for channel in get_parts(water):
        if (not channel.dwithin(site,.014) or channel.contains(site)
                or not channel.intersection(ground.boundary).length):
            continue
        edges = survey.shore_parts(ground.difference(channel),names)
        for k in edges.query(old,predicate='intersects'):
            for edge in get_parts(edges.geometries[k].intersection(zone)):
                if not isinstance(edge,LineString) or edge.is_closed:
                    continue
                ties = [p for p in get_parts(old.intersection(edge)) if isinstance(p,Point)
                        and ground.boundary.dwithin(p,1e-7) and not channel.dwithin(p,.0001)]
                at = old.project(tip)
                a = max((p for p in ties if old.project(p)<at),key=old.project,default=None)
                b = min((p for p in ties if old.project(p)>at),key=old.project,default=None)
                if a is None or b is None:
                    continue
                after = substring(edge,edge.project(a),edge.project(b))
                if after.intersection(channel.boundary).length>=.01:
                    arc = after.simplify(.00015)
                    match = river_gaps.surveyed_approach(folder,site,line,arc,channel,ground.boundary)
                    if match:
                        yield arc,channel,match,None

    # A long estuary may reach the sea beyond the local window.
    # Try a local transition only after looking for both marine ties.
    if ground.contains(site.buffer(.1)):
        for channel in get_parts(water):
            if channel.dwithin(site,.014) and not channel.contains(site) and channel.dwithin(tip,.014):
                yield from inland_banks(folder,island,site,line,channel)


def join_course(folder, group, land, index, site, river, line, section, obstacles, towns):
    """Test the rounded river and both banks together, including any channel islands."""
    arc,channel,(at,tail),radar = section
    hit = Point(tail.coords[-1])
    u = arc.project(hit)
    tied = LineString([*substring(arc,0,u).coords,*list(substring(arc,u,arc.length).coords)[1:]])
    islands = [Polygon(h) for h in channel.interiors]
    trial = dict(coast=group['coast'].copy(),india=group['india'].copy(),
                 states={name:rings.copy() for name,rings in group['states'].items()})
    if not water_edges.splice_plate(trial,[tied],islands):
        return

    # The two banks may move by the survey simplification tolerance
    # plus half a grid diagonal. Preserve the water between them.
    def polygon(ring):
        return Polygon([(x/1000,y/1000) for x,y in ring])

    shape = polygon(trial['coast'][index])
    if (not shape.is_valid or not shape.contains(site) or shape.intersects(channel.buffer(-.00023))
            or any(k!=index for k in land.query(shape.difference(land.geometries[index]),predicate='intersects'))):
        return
    revised = shape
    for ring in trial['coast'][len(group['coast']):]:
        part = polygon(ring)
        if (not part.is_valid or revised.intersects(part)
                or any(k!=index for k in land.query(part,predicate='intersects'))):
            return
        revised = revised.union(part)

    # A river island can straddle the old bank. Check the net change
    # after rounding the mainland and all the islands together.
    previous = land.geometries[index]
    added = revised.difference(previous)
    lost = previous.difference(revised)
    change = added.union(lost)
    if (len(obstacles.query(change,predicate='intersects'))
            or len(towns.query(lost,predicate='intersects'))
            or not confirmed(folder,previous,change)):
        return
    if radar is not None and (added.intersection(radar).area>added.area/3
                              or lost.difference(radar).area>lost.area/3):
        return

    # Keep upstream vertices exactly as recorded, including any fixed junctions.
    count = len(substring(line,0,at).coords)-1
    points = river[:count]+[(round(x*10000)/10,round(y*10000)/10) for x,y in tail.coords]
    course = LineString([(x/1000,y/1000) for x,y in points])
    if (not count or not course.is_simple or not shape.covers(course)
            or not course.intersection(shape.boundary).equals(Point(course.coords[-1]))
            or len(obstacles.query(substring(line,at,line.length),predicate='intersects'))
            or len(obstacles.query(LineString(course.coords[count-1:]),predicate='intersects'))):
        return
    group.update(trial)
    return points


def river_inlets(folder, group, sites, rivers, barriers, cached):
    """Recover a misplaced inlet and its upstream approach together."""
    def degrees(ring):
        return [(x/1000,y/1000) for x,y in ring]

    def land_index():
        return STRtree([Polygon(degrees(r)) if len(r)>3 else Polygon() for r in group['coast']])

    land = land_index()
    home = STRtree([LineString(degrees(r)) for r in group['india'] if len(r)>3])
    lines = [LineString(degrees(r)) if len(r)>1 else LineString() for r in rivers]
    ends = [(i,end,Point(line.coords[end])) for i,line in enumerate(lines) if line.length>.01
            for end in (0,-1)]
    tips = STRtree([p for _,_,p in ends])
    towns = STRtree(sites)
    for site in sites:
        if len(land.query(site,predicate='covered_by')) or not len(home.query(site,predicate='dwithin',distance=.014)):
            continue
        index = land.nearest(site)
        island = land.geometries[index]
        for j in tips.query(site,predicate='dwithin',distance=.1):
            i,end,tip = ends[j]
            if lines[i].coords[end]!=tip.coords[0] or not island.boundary.dwithin(tip,1e-8):
                continue
            line = lines[i] if end else lines[i].reverse()
            obstacles = STRtree([*barriers,*lines[:i],*lines[i+1:]])
            for section in inlet_sections(folder,island,site,line,cached):
                river = rivers[i] if end else rivers[i][::-1]
                points = join_course(folder,group,land,index,site,river,line,section,obstacles,towns)
                if points:
                    rivers[i][:] = points if end else points[::-1]
                    lines[i] = LineString(degrees(rivers[i]))
                    land = land_index()
                    break
            else:
                continue
            break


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
