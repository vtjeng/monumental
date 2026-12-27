"""Reconnect a missing arm of a displaced river fork on a Natural Earth sheet."""
from collections import defaultdict
from math import dist

from shapely import LineString, MultiLineString, Point, get_parts, line_merge, union_all
from shapely.ops import substring

import bridges
import openstreetmap
import worldcover


def candidates(paths, numbers, starts):
    ends = defaultdict(list)
    for i,line in enumerate(paths):
        if line.length:
            for e in (0,-1):
                ends[line.coords[e]].append((i,e))
    # Two long branches already meet. Look for a third loose arm
    # of the same numbered river within about a kilometre.
    loose = [(pt,refs[0]) for pt,refs in ends.items() if len(refs)==1 and paths[refs[0][0]].length>=.1]
    for pt,refs in ends.items():
        long = [(i,e) for i,e in refs if paths[i].length>=.1]
        if len(long)<2:
            continue
        incoming = [(i,e) for p,(i,e) in loose if numbers[i] and dist(pt,p)<=.012
                    and sum(numbers[k]==numbers[i] for k,_ in long)>=2]
        if len(incoming)!=1:
            continue
        i,e = incoming[0]
        arms = {ref:None for ref in long}
        # Some drawings split off a short segment at the junction.
        # Preserve its index and the original direction of every part.
        for k,f in refs:
            if (k,f) in arms:
                continue
            if paths[k].length>.012:
                break
            other = ends[paths[k].coords[-1-f]]
            if len(other)>2:
                break
            j,t = next(((m,u) for m,u in other if m!=k),(i,e))
            if numbers[k]!=numbers[j] or paths[j].length<.1 or (j,t) in arms:
                break
            arms[j,t] = (k,f)
        else:
            arms.setdefault((i,e),None)
            members = [*arms,*(ref for ref in arms.values() if ref)]
            if len({k for k,_ in members})==len(members) and len({starts[k] for k,_ in members})==1:
                yield pt,arms


def approaches(graph, path, splits=2):
    # Follow short sections through splits around islands. Stop once
    # the survey extends beyond the comparison window.
    if path.length>=.25:
        yield substring(path,0,.25)
        return
    yield path
    # One split and rejoin around an island is enough. Leave longer
    # chains of alternate channels to a more detailed survey.
    if not splits:
        return
    for next_path in graph[path.coords[-1]]:
        if next_path.coords[1]==path.coords[-2]:
            continue
        longer = LineString([*path.coords,*next_path.coords[1:]])
        if next_path.is_ring:
            # Both arms can be stored as one loop. Follow it to a tie
            # in either direction, never through its starting point twice.
            yield substring(longer,0,min(.25,longer.length))
        elif longer.is_simple:
            yield from approaches(graph,longer,splits-1)


def ties(way, drawn):
    # Stay clear of the displaced junction. Both approaches must agree
    # on the heading across the tie, locally and over about 2 km.
    for p in get_parts(drawn.intersection(way)):
        if not isinstance(p,Point) or p.is_empty:
            continue
        a,b = drawn.project(p),way.project(p)
        if min(a,b)<.05 or max(a,b)>.25 or drawn.length-a<.02:
            continue
        if all(way.interpolate(b-d).distance(drawn.interpolate(a+d))>1.85*d for d in (.005,.02)):
            portion = substring(way,0,b)
            if portion.is_simple:
                yield a,portion


def surveyed_forks(ways, origin, count):
    graph = defaultdict(list)
    # Only shared survey vertices connect. A geometric intersection
    # between two edges is insufficient evidence for a junction.
    edges = [pair for r in ways for pair in zip(r.coords,r.coords[1:])]
    for r in get_parts(line_merge(MultiLineString(edges))):
        graph[r.coords[0]].append(r)
        graph[r.coords[-1]].append(LineString(r.coords[::-1]))
    for point,rays in graph.items():
        if len(rays)>=count and dist(point,origin)<=.05:
            yield [list(approaches(graph,r)) for r in rays]


def trace(folder, wet, path, digits):
    # A bridge deck may obscure a few pixels of otherwise continuous
    # water. Require an actual crossing at every such interruption.
    clipped = path.simplify(.0002)
    grid = LineString([(round(x,digits),round(y,digits)) for x,y in clipped.coords])
    if not grid.is_simple:
        return
    if not wet.covers(grid):
        gaps = [p for p in get_parts(grid.difference(wet)) if p.length>1e-10]
        if any(p.length>.0002 for p in gaps):
            return
        if gaps:
            decks = bridges.survey(folder,gaps)
            crossings = [grid.intersection(tree.geometries[i]) for tree in decks.values()
                         for i in tree.query(grid,predicate='crosses')]
            if not all(any(gap.distance(p)<.0002 for p in crossings) for gap in gaps):
                return
    return grid


def replacement(folder, wet, rays, drawn, digits):
    matches = {}
    for i,ways in enumerate(rays):
        options = {path:(at,path) for way in ways for at,path in ties(way,drawn)}
        # Prefer the first tie with a wet continuation. Avoid swapping
        # channels at the point where a coarse chord cuts across a river.
        def rank(option):
            at,path = option
            return (not wet.covers(substring(drawn,at,at+.025)),at,path.length)
        for at,path in sorted(options.values(),key=rank):
            route = trace(folder,wet,path,digits)
            if route is not None:
                matches[i] = at,route
                break
    if len(matches)==1:
        return next(iter(matches.items()))


def match(folder, origin, drawn, digits):
    ways = openstreetmap.rivers(folder,*origin,radius=.25)
    solutions = []
    for rays in surveyed_forks(ways,origin,len(drawn)):
        area = MultiLineString([way for ray in rays for way in ray])
        _,wet = worldcover.coverage(folder,area)
        choices = [replacement(folder,wet,rays,r,digits) for r in drawn.values()]
        if all(choices) and len({i for i,_ in choices})==len(drawn):
            solutions.append(dict(zip(drawn,[choice for _,choice in choices])))
    if len(solutions)==1:
        return solutions[0]


def splice(lines, paths, arms, drawn, matches, units):
    scale = 1000*units
    def pack(segment):
        return [tuple(round(x*scale,1) if units==1 else round(x*scale) for x in p) for p in segment.coords]

    changes = {}
    patches = []
    joined = []
    for ref,(at,route) in matches.items():
        i,e = ref
        keep = substring(drawn[ref],at,drawn[ref].length)
        revised = LineString([*route.coords,*keep.coords[1:]])
        if not revised.is_simple or any(not revised.intersection(r).equals(Point(route.coords[0])) for r in joined):
            return
        joined.append(revised)
        patches.extend((route,substring(drawn[ref],0,at)))
        if arms[ref]:
            k,f = arms[ref]
            split = paths[k].length
            changes[k,f] = pack(substring(route,0,split))
            route = substring(route,split,route.length)
            patches.append(paths[k])
        # Retain the original plate vertices beyond the last changed bend.
        original = lines[i][::-1] if e else lines[i]
        retained = len(keep.coords)-1
        changes[ref] = pack(route)+original[-retained:]

    changed = {i for i,e in changes}
    patch = union_all(patches)
    if any(patch.intersects(line) for i,line in enumerate(paths) if i not in changed):
        return
    for (i,e),points in changes.items():
        lines[i][:] = points[::-1] if e else points
        paths[i] = LineString([(x/scale,y/scale) for x,y in lines[i]])


def restore(lines, numbers, starts, folder, *, units=1):
    """Require a unique survey fork with a separate wet route to each arm."""
    scale = 1000*units
    paths = [LineString([(x/scale,y/scale) for x,y in r]) if len(r)>1 else LineString() for r in lines]
    for origin,arms in candidates(paths,numbers,starts):
        drawn = {(i,e):LineString(paths[i].coords[::-1]) if e else paths[i] for i,e in arms}
        matches = match(folder,origin,drawn,4 if units==1 else 5)
        if matches:
            splice(lines,paths,arms,drawn,matches,units)
