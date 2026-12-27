"""Move lake banks and their river contacts together on the atlas grid."""
from bisect import bisect_right
from itertools import accumulate
from math import dist

from shapely import LineString, Point, Polygon, STRtree, get_parts, remove_repeated_points, union_all
from shapely.ops import substring

from coastal_sections import grid, vertex


def rounded(line):
    return remove_repeated_points(LineString([(x/100000,y/100000) for x,y in grid(line)]))


def pinned(body, hits):
    # Locate all crossings before rounding moves the underlying segment.
    edge = body.exterior
    ring = grid(edge)
    lengths = list(accumulate(map(dist,edge.coords,edge.coords[1:]),initial=0))
    for hit in sorted(hits,key=edge.project,reverse=True):
        point = vertex(hit.coords[0])
        if point not in ring:
            ring.insert(bisect_right(lengths,edge.project(hit)),point)
    return Polygon([(x/100000,y/100000) for x,y in ring],body.interiors)


def crossings(line, edge):
    return sorted((p for p in get_parts(line.intersection(edge))
                   if isinstance(p,Point) and not p.is_empty),key=line.project)


def tie(arm, approach, submerged):
    """Both lines start by the lake. Walk out to a common bend."""
    if approach.is_empty or arm.distance(Point(approach.coords[0]))>.025:
        return
    for hit in crossings(approach,arm):
        x,y = approach.project(hit),arm.project(hit)
        if min(x,y,arm.length-y)<.001 or max(x,y)>.1:
            continue
        # Continue in the same direction at the join. A crossing of
        # parallel valleys or an approach from behind is insufficient.
        if approach.interpolate(x-.001).distance(arm.interpolate(y+.001))<.0015:
            continue
        reach = substring(approach,0,x)
        removed = substring(arm,0,y)
        # The old tip may now lie along the submerged reach. Check
        # continuity on both sides of this bank, up to the same .025°
        # search radius and never beyond halfway to the opposite bank.
        tip = Point(arm.coords[0])
        if min(reach.distance(tip),submerged.distance(tip))>.01 or reach.hausdorff_distance(removed)>.025:
            continue
        keep = substring(arm,y,arm.length)
        added = rounded(reach.simplify(.00005))
        return LineString([*added.coords,*keep.coords[1:]]),removed,added


def through(body, arms, network):
    # Require a single continuous surveyed channel. Never use a hidden
    # chord of the old lake as evidence for a newly visible river bend.
    for i in network.query(body,predicate='intersects'):
        way = network.geometries[i]
        if not way.is_simple:
            continue
        bank = crossings(way,body.exterior)
        for a,b in zip(bank,bank[1:]):
            x,y = way.project(a),way.project(b)
            if not x or y==way.length:
                continue
            centre = substring(way,x,y)
            if centre.difference(body).length>1e-9:
                continue
            before = substring(way,x,max(0,x-.1))
            after = substring(way,y,y+.1)
            depth = min(.025,centre.length/2)
            start = substring(centre,0,depth)
            finish = substring(centre,centre.length-depth,centre.length)
            for left,right,entry,exit_bank in ((before,after,start,finish),(after,before,finish,start)):
                u = tie(arms[0],left,entry)
                if not u:
                    continue
                v = tie(arms[1],right,exit_bank)
                if not v:
                    continue
                lake = pinned(body,(a,b))
                middle = rounded(centre.simplify(.00005))
                if left is after:
                    middle = middle.reverse()
                route = LineString([*u[0].coords[::-1],*middle.coords[1:],*v[0].coords[1:]])
                if (lake.is_valid and middle.is_valid and route.is_simple and lake.covers(middle)
                        and all(line.intersection(lake).equals(Point(line.coords[0]))
                                for line in (u[0],v[0]))):
                    yield lake,[u[0],v[0],middle],union_all([*u[1:],*v[1:],middle])


def trace(old, new, lines, barriers, lookup):
    """Propose one topology-preserving revision or leave the lake alone."""
    contacts = lines.query(old.union(new), predicate='dwithin', distance=.0002)
    if not len(contacts):
        return new,{},new
    if len(contacts) not in (1,3):
        return
    arms,hidden = {},{}
    for i in contacts:
        line = lines.geometries[i]
        if old.covers(line):
            hidden[i] = line
            continue
        if line.intersection(old).length:
            return
        if old.exterior.covers(Point(line.coords[0])):
            arms[i] = line
        elif old.exterior.covers(Point(line.coords[-1])):
            arms[i] = line.reverse()
        else:
            return

    if len(arms)==1 and not hidden:
        arm, = arms.values()
        hits = crossings(arm,new.boundary)
        if len(hits)!=1 or not new.contains(Point(arm.coords[0])):
            return
        hit, = hits
        at = arm.project(hit)
        if at>=arm.length:
            return
        lake = pinned(new,hits)
        kept = rounded(substring(arm,at,arm.length))
        if not lake.is_valid or not kept.is_valid or not kept.intersection(lake).equals(Point(kept.coords[0])):
            return
        revised,patch = [kept],substring(arm,0,at)
    elif len(arms)==2 and len(hidden)==1:
        centre, = hidden.values()
        by_tip = {line.coords[0]:i for i,line in arms.items()}
        ends = (centre.coords[0],centre.coords[-1])
        if len(by_tip)!=2 or set(by_tip)!=set(ends):
            return
        # Follow the stored direction of the submerged line.
        arms = {by_tip[p]:arms[by_tip[p]] for p in ends}
        matches = list(through(new,list(arms.values()),lookup(new.representative_point())))
        if len(matches)!=1:
            return
        lake,revised,patch = matches[0]
        patch = patch.union(centre)
    else:
        return

    # Protect nearby tributaries and infrastructure along the changed
    # reaches, including beyond the envelope of the two shorelines.
    if (set(lines.query(patch,predicate='dwithin',distance=.0002))-set(contacts)
            or len(barriers.query(patch,predicate='intersects'))):
        return
    changes = {}
    for i,line in zip([*arms,*hidden],revised):
        reverse = i in arms and arms[i].coords[0]!=lines.geometries[i].coords[0]
        changes[i] = line.reverse() if reverse else line
    return lake,changes,patch


def connected(proposals, rings, channels, protected, lookup):
    """Keep each revised lake independent of other proposed edits."""
    channels = list(channels)
    lines = STRtree(channels)
    barriers = STRtree(protected)
    lakes = STRtree(rings)
    footprints = []
    for i,body in proposals:
        result = trace(rings[i],body,lines,barriers,lookup)
        if result is None:
            continue
        lake,changes,patch = result
        if set(lakes.query(patch,predicate='intersects'))-{i}:
            continue
        area = lake.union(patch)
        if any(area.intersects(other) for other in footprints):
            continue
        # Consecutive lakes can share a river. Match the next bank
        # against the updated line so both ends retain their revisions.
        if changes:
            for j,line in changes.items():
                channels[j] = line
            lines = STRtree(channels)
        footprints.append(area)
        yield i,lake,changes
