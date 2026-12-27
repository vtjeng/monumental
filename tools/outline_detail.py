"""Restore survey vertices without folding an outline back on itself."""
from collections import defaultdict
from itertools import pairwise
import math

from shapely import LineString, MultiPoint, Point, Polygon, STRtree, build_area, get_parts, linestrings, node, union_all
from shapely.ops import substring

import survey
import water_edges
import worldcover


def bend(a,b,c,limit):
    # Cut a short quadratic into each side of a bend. Bound displacement
    # at the midpoint in thousandths of a degree. Never move a junction.
    u,v = complex(*a)-complex(*b), complex(*c)-complex(*b)
    if not abs(u) or not abs(v):
        return [b]
    turn = abs(u/abs(u)+v/abs(v))
    if turn<.02 or turn>1.88:
        return [b]
    cut = min(.46*abs(u),.46*abs(v),4*limit/turn)
    deviation = cut*turn/4
    if deviation<.32:
        return [b]
    count = math.ceil(math.sqrt(deviation/.22))
    def point(t):
        offset = cut*((1-t)**2*u/abs(u)+t*t*v/abs(v))
        return (b[0]+offset.real,b[1]+offset.imag)
    return [point(i/count) for i in range(count+1)]


def smooth(paths,limit,*,fixed=()):
    """Round bends while preserving shared junctions and survey contacts."""
    paths = list(paths)
    edges = defaultdict(set)
    for line in paths:
        for a,b in pairwise(line):
            edges[a].add(b)
            edges[b].add(a)
    for line in paths:
        if len(line)<3:
            continue
        closed = line[0]==line[-1]
        out = []
        for j,p in enumerate(line[:-1] if closed else line):
            if p in fixed or len(edges[p])!=2 or (not closed and j in (0,len(line)-1)):
                out.append(p)
            else:
                out.extend(bend(line[j-1 if j else -2],p,line[j+1],limit))
        if closed:
            out.append(out[0])
        line[:] = out


def missed_inlet(path, ends):
    """Does a straight shortcut across a bay strand a river on the plate?"""
    if len(path)<3:
        return False
    # Both sources are rounded to millidegrees. A river may meet
    # the bank between vertices, well away from the shortcut.
    chord = LineString([path[0],path[-1]])
    nearby = ends.query(LineString(path),predicate='dwithin',distance=2)
    return any(chord.distance(ends.geometries[i])>5 for i in nearby)


def radar_bend(folder, chord, cached):
    # Match both ends on one continuous shore. Reject long detours up
    # a channel or two plausible banks of a narrow island.
    shores = survey.radar_shores(folder,[chord.buffer(.012)],cached)
    a,b = map(Point,chord.coords)
    matches = []
    for i in shores.query(a,predicate='dwithin',distance=.004):
        shore = shores.geometries[i]
        if shore.distance(b)>.004:
            continue
        arc = substring(shore,shore.project(a),shore.project(b))
        if .95*chord.length<=arc.length<2*chord.length and arc.hausdorff_distance(chord)<.012:
            matches.append(arc)
    if len(matches)==1:
        bend = water_edges.transition(chord,matches[0],.01).simplify(.0003)
        return [(round(x*1000,1),round(y*1000,1)) for x,y in bend.coords[1:-1]]


def supports_change(area, old, ground):
    # The bend switches land and water throughout the changed area.
    # Require a clear majority for the switch, and reject any sizable
    # lobe where it would increase the discrepancy.
    wrong = old.symmetric_difference(ground)
    return wrong.area>.7*area.area and all(
        part.area<.00001 or wrong.intersection(part).area>=.5*part.area
        for part in get_parts(area))


def surveyed_bends(folder, coasts, candidates, protected, cached, *, straight=()):
    """Verify charted bends with radar and radar traces with satellite water."""
    def degrees(coords):
        return [(x/1000,y/1000) for x,y in coords]
    land = STRtree([Polygon(degrees(ring)).buffer(0) for ring in coasts if len(ring)>3])
    barriers = STRtree(protected)
    changes = {}
    traces = dict(candidates)
    for edge in straight:
        middle = radar_bend(folder,LineString(degrees(edge)),cached)
        if middle:
            traces[edge] = middle
    for (a,b),middle in traces.items():
        path = degrees([a,*middle,b])
        if not LineString(path).is_simple:
            continue
        # The detailed shore may cross the chord several times. Compare
        # the area between them, including both headlands and bays.
        change = build_area(node(LineString([*path,path[0]])))
        if not change.area or len(barriers.query(change,predicate='intersects')):
            continue
        owners = land.query(change,predicate='intersects')
        if len(owners)!=1:
            continue
        body = land.geometries[owners[0]]
        if body.boundary.covers(LineString([path[0],path[-1]])):
            changes[a,b] = change,body.intersection(change)

    names = survey.radar_tiles(folder,[area for area,_ in changes.values()],cached)
    cells = STRtree([survey.tile_bounds(name) for name in names])
    for edge,(area,old) in changes.items():
        hits = cells.query(area,predicate='intersects')
        if not union_all(cells.geometries[hits]).covers(area):
            continue
        radar = union_all([survey.tile(folder,names[i],'BA040').intersection(area) for i in hits])
        if not supports_change(area,old,radar):
            continue
        if edge not in candidates:
            bounds,wet = worldcover.coverage(folder,area)
            if not bounds.buffer(1e-8).covers(area) or not supports_change(area,old,area.difference(wet)):
                continue
        yield edge,traces[edge]


def conflicts(points, owners):
    if len(points)<3 or LineString(points).is_simple:
        return
    segments = linestrings(list(pairwise(points)))
    for i,j in zip(*STRtree(segments).query(segments,predicate='intersects')):
        if i>=j:
            continue
        # Neighbours should share exactly one endpoint.
        if j==i+1 or (i==0 and j==len(segments)-1):
            if segments[i].intersection(segments[j]).length==0:
                continue
        yield owners[i]
        yield owners[j]


def refine(outlines, detail, *, fine=()):
    """Make one choice per edge, even when neighbours trace it in reverse."""
    outlines = list(outlines)
    survey = {}
    arcs = {}
    for ring in outlines:
        anchors = set(ring)
        for a,b in pairwise(ring):
            if a==b:
                continue
            edge = min(a,b),max(a,b)
            if edge not in arcs:
                survey[edge] = detail(*edge)
                arcs[edge] = survey[edge] if edge in fine else [(round(x),round(y)) for x,y in survey[edge]]
            # The other way round a small island can also fit the corridor.
            if any(p in anchors and p!=a and p!=b for p in arcs[edge]):
                arcs[edge] = []

    def trace(ring):
        points = [ring[0]]
        owners = []
        for a,b in pairwise(ring):
            if a==b:
                continue
            edge = min(a,b),max(a,b)
            interior = arcs[edge]
            for p in [*(interior if a<b else reversed(interior)),b]:
                if points[-1]!=p:
                    points.append(p)
                    owners.append(edge)
        return points,owners

    # Retry a crossing at the finest grid the atlas can store. If the
    # bend still crosses, keep the original chord and recheck its neighbours.
    precise = set(fine)
    while True:
        failed = {edge for ring in outlines for edge in conflicts(*trace(ring)) if arcs[edge]}
        if not failed:
            break
        for edge in failed:
            if edge in precise:
                arcs[edge] = []
            else:
                arcs[edge] = [(round(x,1),round(y,1)) for x,y in survey[edge]]
                precise.add(edge)
    for ring in outlines:
        ring[:] = trace(ring)[0]


def shared_edge(countries, corners):
    # A spike on one side of a border can leave a triangular gap in
    # the land fill. Require the direct edge on another country's ring.
    if len(corners)!=3:
        return False
    for ring in countries:
        if not corners.issubset(ring) or LineString(ring).is_simple:
            continue
        for i in range(1,len(ring)-1):
            a,tip,b = ring[i-1:i+2]
            if {a,tip,b}!=corners:
                continue
            fixed = ring[:i]+ring[i+1:]
            if not LineString(fixed).is_simple:
                continue
            if any((b,a) in pairwise(r) for r in countries if r is not ring):
                ring[:] = fixed
                return True
    return False


def remove_seams(coast, countries, land, borders):
    """Discard inland gaps from joining administrative areas into a land mask."""
    shells = STRtree([Polygon(r) for r in coast if len(r)>=4])
    ground = STRtree(land)
    regions = STRtree(borders)

    def containers(tree, shape):
        return sum(tree.geometries[i].contains_properly(shape) for i in tree.query(shape))

    def edges(ring):
        return {frozenset(edge) for edge in pairwise(ring)}

    keep = []
    for ring in coast:
        corners = set(ring)
        # Include collapsed rings, which still leave a coastal stroke.
        footprint = MultiPoint(ring).convex_hull
        if containers(shells,footprint)%2==0 or not containers(ground,footprint):
            keep.append(ring)
            continue
        boundary = edges(ring)
        copies = [r for r in countries if len(r)==len(ring) and edges(r)==boundary]
        if len(corners)<3 or (copies and containers(regions,footprint)):
            for copy in copies:
                countries.remove(copy)
        elif not shared_edge(countries,corners):
            keep.append(ring)
    coast[:] = keep


def advance(flags, a, b, tier):
    # Advance the next split of this chord. Its children retain
    # their original error bounds and appear in the same order.
    if b==a+1:
        return False
    next_flag = min(flags[a+1:b])
    for k in range(a+1,b):
        if flags[k]==next_flag:
            flags[k] = tier*2
    return True


def prevent_false_crossings(plans, tiers):
    """Keep simplification from introducing crossings between strokes."""
    paths = [(points,flags) for points,flags in plans if len(points)>1]
    original = [LineString(points) for points,_ in paths]
    for tier in range(tiers):
        while True:
            keys = [[i for i,f in enumerate(flags) if f>>1<=tier] for _,flags in paths]
            strokes = [LineString([p[i] for i in idx]) for (p,_),idx in zip(paths,keys)]
            changed = set()
            for i,j in zip(*STRtree(strokes).query(strokes,predicate='intersects')):
                if i==j:
                    continue
                # Separate shores must stay apart even at a single point.
                # Where the originals meet, preserve genuine junctions.
                separate = original[i].disjoint(original[j])
                if not separate and (not strokes[i].crosses(strokes[j]) or original[i].crosses(original[j])):
                    continue
                conflict = strokes[j].intersects if separate else strokes[j].crosses
                points,flags = paths[i]
                for a,b in pairwise(keys[i]):
                    if b>a+1 and conflict(LineString([points[a],points[b]])):
                        advance(flags,a,b,tier)
                        changed.add(i)
            if not changed:
                break
            # A newly exposed bend may now cross its own opposite bank.
            for i in changed:
                if original[i].is_ring:
                    restore_bends(*paths[i],tiers)


def restore_bends(points, flags, tiers):
    """Refine shortcuts that cross another bank, from overview to close-up."""
    for tier in range(tiers):
        while True:
            visible = [i for i,f in enumerate(flags) if f>>1<=tier]
            path = [points[i] for i in visible]
            if len(path)<4 or LineString(path).is_simple:
                break
            edges = linestrings(list(pairwise(path)))
            crossed = STRtree(edges).query(edges,predicate='crosses')[0]
            changed = False
            for j in set(crossed):
                a,b = visible[j],visible[j+1]
                changed |= advance(flags,a,b,tier)
            if not changed:
                break
