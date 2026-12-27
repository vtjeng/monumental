"""Recover a confluence where a tributary stops short of a continuous stroke."""
from itertools import combinations, permutations

from shapely import LineString, Point, STRtree, get_parts, union_all
from shapely.ops import substring

import coastal_sections as coast
import river_gaps
import survey


# Degrees on the national sheet. Limit the displacement of a bend
# separately from the length we can follow a river to a shared crossing.
OFFSET = .008
SPAN = .075


def forks(network, tip):
    """Two incoming arms and one outgoing arm, all drawn away from the fork."""
    for i in network.query(tip, predicate='dwithin', distance=OFFSET):
        feeder = network.geometries[i]
        node = feeder.coords[-1]
        point = Point(node)
        if point.distance(tip) > OFFSET:
            continue
        other = set(network.query(point, predicate='intersects')) - {i}
        if len(other) != 1:
            continue
        main = network.geometries[other.pop()]
        # A crossing in the middle of a survey segment is not a junction.
        if node not in main.coords[1:-1]:
            continue
        at = main.project(point)
        yield (substring(main, at, at+SPAN), substring(main, at, max(0, at-SPAN)),
               substring(feeder, feeder.length, max(0, feeder.length-SPAN)))


def tie(way, drawn):
    """Take the first crossing at which the two paths continue in the same direction."""
    hits = [p for p in get_parts(way.intersection(drawn)) if isinstance(p, Point) and not p.is_empty]
    for p in sorted(hits, key=way.project):
        x, y = way.project(p), drawn.project(p)
        # Compare the last and first hundred metres on either side of
        # the tie. Reject sharp reversals, loops and divergent courses.
        if not (.002 < x < SPAN and .001 < y < min(SPAN, drawn.length-.001)):
            continue
        if way.interpolate(x-.001).distance(drawn.interpolate(y+.001)) < .00145:
            continue
        new, old = substring(way,0,x), substring(drawn,0,y)
        if new.hausdorff_distance(old) > OFFSET:
            continue
        keep = substring(drawn,y,drawn.length)
        # Test the exact simplified, rounded reach that will appear in print.
        path = coast.grid(new.simplify(.00005))
        stroke = LineString([(x/100000, y/100000) for x,y in path])
        return path + coast.grid(keep)[1:], old, stroke


def matches(network, tip, drawn):
    for arms in forks(network, tip):
        # The new tributary has to be incoming. The original sheet can
        # carry the river name across either of the two incoming arms.
        for order in permutations(range(3)):
            if order[0] == 0:
                continue
            joins = [tie(arms[k], line) for k, line in zip(order, drawn)]
            if all(joins):
                yield joins


def safe(joins, lines, pair, roads, banks, previous):
    paths, old, new = zip(*joins)
    revised = river_gaps.drawing(paths).geometries
    node = Point(revised[0].coords[0])
    if (any(not line.is_simple for line in revised)
            or any(not a.intersection(b).equals(node) for a,b in combinations(revised,2))):
        return False
    for a,b in zip(old,new):
        if set(roads.query(a,predicate='intersects')) != set(roads.query(b,predicate='intersects')):
            return False
    patch = union_all([*old, *new])
    return (not len(banks.query(patch, predicate='intersects'))
            and not (set(lines.query(patch, predicate='dwithin', distance=.0002)) - pair)
            and all(patch.distance(p) > .0002 for p in previous))


def restore(shores, lakes, rivers, roads, lookup):
    """Join isolated systems only to rivers that already drain on the sheet."""
    lines = river_gaps.drawing(rivers)
    land = STRtree(list(map(coast.polygon, shores)))
    water = STRtree(list(map(coast.polygon, lakes)))
    banks = river_gaps.drawing(shores + lakes)
    groups = list(survey.isolated(land, water, lines))
    isolated = {j for group in groups for j in group}
    changed = {}
    for group in groups:
        options = []
        for j in group:
            line = lines.geometries[j]
            for end in (0,-1):
                tip = Point(line.coords[end])
                if len(lines.query(tip, predicate='dwithin', distance=.0002)) != 1:
                    continue
                nearby = set(lines.query(tip, predicate='dwithin', distance=.0035)) - {j}
                if len(nearby) != 1 or nearby & isolated:
                    continue
                k = nearby.pop()
                main = lines.geometries[k]
                at = main.project(tip)
                if min(at,main.length-at) <= .002:
                    continue
                drawn = (line.reverse() if end else line, substring(main,at,0),
                         substring(main,at,main.length))
                for joins in matches(lookup(tip), tip, drawn):
                    options.append((j,end,k,joins))
        if len(options) != 1:
            continue
        j,end,k,joins = options[0]
        if k in changed or not safe(joins, lines, {j,k}, roads, banks, changed.values()):
            continue
        # Split at the exact node so the zoom hierarchy follows all
        # three arms, even when the receiver used to be a single stroke.
        side, left, right = [path for path,_,_ in joins]
        rivers[j] = side[::-1] if end else side
        rivers[k] = left[::-1]
        rivers.append(right)
        changed[k] = union_all([stroke for _,_,stroke in joins])
    return len(changed)
