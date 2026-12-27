"""Retrace displaced lower rivers between existing junctions and the coast."""
from collections import defaultdict
from itertools import groupby
from math import atan2, cos, pi, sin

from shapely import LineString, Point, STRtree, get_parts, union_all
from shapely.ops import substring

import big_rivers
import coastal_sections as coast
import river_gaps
import survey
import worldcover


def paths(lines, stem, end, way):
    """Trace inland to the last actual crossing of each incoming arm."""
    old = lines.geometries[stem]
    if not end:
        old = old.reverse()
    start = old.coords[0]
    cuts = {}
    for j in lines.query(way,predicate='intersects'):
        hits = [p for p in get_parts(way.intersection(lines.geometries[j]))
                if isinstance(p,Point) and not p.is_empty]
        if hits:
            cuts[j] = max(map(way.project,hits))
    if not cuts:
        return

    # The survey can miss the old stem altogether but cross both arms
    # of the fork upstream. Keep the junction on the last of those arms.
    last = max(cuts,key=cuts.get)
    if last==stem:
        arms = {stem}
    else:
        arms = set(lines.query(Point(start),predicate='intersects'))-{stem}
        if last not in arms or len(arms)!=2 or not arms.issubset(cuts):
            return
    first = min(arms,key=cuts.get)
    if cuts[last]>=way.length or (len(arms)>1 and cuts[first]==cuts[last]):
        return

    removed = [] if last==stem else [old]
    revised = {}
    for j in arms:
        line = lines.geometries[j]
        reverse = (not end) if j==stem else line.coords[0]==start
        if reverse:
            line = line.reverse()
        if j!=stem and line.coords[-1]!=start:
            return
        tie = way.interpolate(cuts[j])
        at = line.project(tie)
        if at<=0 or at>=line.length:
            return
        removed.append(substring(line,at,line.length))
        prefix = substring(line,0,at)
        upper = list(prefix.coords[:-1])
        if j==last and j!=stem:
            upper.append(tie.coords[0])
        else:
            to = way.length if j==stem else cuts[last]
            upper.extend(substring(way,cuts[j],to).simplify(.00005).coords)
        revised[j] = LineString(upper[::-1] if reverse else upper)
    if last!=stem:
        lower = substring(way,cuts[last],way.length).simplify(.00005)
        revised[stem] = lower if end else lower.reverse()
    branch = last if last!=stem else None
    return revised,branch,union_all(removed),substring(way,cuts[first],way.length)


def proposal(lines, stem, end, way, shore, roads, banks, *, overshoot, verify, estuary=False):
    # A shifted coastline can clip the last part of an estuary. Require
    # one crossing, with the whole replacement on the inland side.
    mouth = way.intersection(shore)
    if not isinstance(mouth,Point) or mouth.is_empty or way.length-way.project(mouth)>overshoot:
        return
    inland = substring(way,0,way.project(mouth))
    if not isinstance(inland,LineString):
        return
    result = paths(lines,stem,end,inland)
    if not result:
        return
    revised,branch,old,new = result
    tip = Point(lines.geometries[stem].coords[end])
    # Compare the common part only. A missing final bend can lie well
    # beyond the sheet edge where the earlier survey stopped.
    course = new
    if estuary:
        # The survey can continue between the piers beyond the edge
        # of the drawn land. Identify the river on both sides of the
        # bank, but only draw the inland reach. Leave forks for review.
        if branch is not None or tip.distance(Point(way.coords[-1]))>.008 or old.disjoint(shore):
            return
        course = substring(way,way.project(Point(new.coords[0])),way.length)
    approach = substring(course,0,course.project(tip))
    if (old.length<.001 or approach.length<.6*old.length
            or course.length>=2*(old.length+tip.distance(mouth))
            or old.hausdorff_distance(approach)>.01 or not course.is_simple):
        return
    for part in (old,new):
        if (set(lines.query(part,predicate='dwithin',distance=.0002))-revised.keys()
                or len(banks.query(part,predicate='intersects'))):
            return
    if set(roads.query(old,predicate='intersects'))!=set(roads.query(new,predicate='intersects')):
        return
    if verify(old,course):
        return revised,branch,old,new,mouth


def observed(folder, old, new):
    area = old.union(new)
    bounds,wet = worldcover.coverage(folder,area)
    return (area.difference(bounds).length<=1e-10 and new.intersection(wet).length>=.9*new.length
            and old.intersection(wet).length<.5*old.length)


def caption(course, p):
    """Choose a straight stretch close to the name's original position."""
    at = course.project(p)
    radius = min(.03,course.length/4)

    def fit(t):
        # At close range only the centre of the reach sits beside the
        # letters. A long chord can conceal a bend right under the word.
        a,b = course.interpolate(t-radius),course.interpolate(t+radius)
        q = course.interpolate(t)
        angle = (atan2(a.y-b.y,b.x-a.x)+pi/2)%pi-pi/2
        def error(i):
            x,y = course.interpolate(t+i*radius/5).coords[0]
            return abs((x-q.x)*sin(angle)+(y-q.y)*cos(angle))/abs(i)

        bend = max(error(i) for i in range(-5,6) if i)
        return bend,abs(t-at),[round(q.x,4),round(q.y,4),round(angle,3)]

    steps = [at+i*radius/10 for i in range(-15,16)]
    return min(fit(t) for t in steps if radius<=t<=course.length-radius)[2]


def restore(folder, rivers, shores, banks, network, sea, roads, fixed, captions):
    """Accept one observed outlet per isolated system, preserving its stroke order."""
    def candidates(tip, shore):
        for k in network.query(tip,predicate='dwithin',distance=.008):
            line = network.geometries[k]
            if not big_rivers.single_outlet(line,sea):
                continue
            if len(sea.query(Point(line.coords[0]),predicate='dwithin',distance=.0002)):
                line = line.reverse()
            if tip.distance(Point(line.coords[-1]))>.05:
                continue
            # Limit the search to the downstream neighbourhood.
            yield substring(line,max(0,line.project(tip)-.25),line.length)
    return retrace(rivers,shores,banks,roads,fixed,candidates,overshoot=.01,
                   verify=lambda old,new:observed(folder,old,new),captions=captions)


def estuaries(islands, lines, overshoot):
    """Single ends that cross the coast near the mouth, including a return to land."""
    edges = STRtree([p.exterior for p in islands.geometries])
    for j,line in enumerate(lines.geometries):
        for end in (0,-1):
            tip = Point(line.coords[end])
            if len(lines.query(tip,predicate='dwithin',distance=.0002))!=1:
                continue
            hits = edges.query(tip,predicate='dwithin',distance=overshoot)
            if len(hits)!=1:
                continue
            i, = hits
            ground = islands.geometries[i]
            if ground.contains(tip) and edges.geometries[i].distance(tip)>.0002:
                continue
            start = max(0,line.length-overshoot) if end else 0
            tail = substring(line,start,line.length if end else overshoot)
            if tail.difference(ground).length>.0002 and tail.intersection(ground).length>.0002:
                yield i,j,end,tip


def retrace(rivers, shores, banks, roads, fixed, candidates, *, overshoot, verify,
            captions=(), include_estuaries=False):
    """Require one safe surveyed course per system and preserve its junctions."""
    lines = river_gaps.drawing(rivers)
    islands = STRtree(list(map(coast.polygon,shores)))
    water = STRtree(list(map(coast.polygon,banks)))
    choices = defaultdict(list)

    def consider(key, island, j, end, tip, *, estuary=False):
        shore = islands.geometries[island].exterior
        for way in candidates(tip,shore):
            change = proposal(lines,j,end,way,shore,roads,water,overshoot=overshoot,
                              verify=verify,estuary=estuary)
            if change:
                choices[key].append((island,j,end,*change))

    for group in survey.isolated(islands,water,lines):
        for _,island,j,end,tip in river_gaps.coastal_ends(islands,lines,group):
            consider(group[0],island,j,end,tip)
    if include_estuaries:
        for island,j,end,tip in estuaries(islands,lines,overshoot):
            consider(('estuary',j),island,j,end,tip,estuary=True)

    proposals = [items[0] for items in choices.values() if len(items)==1]
    footprints = STRtree([new for *_,new,_ in proposals])
    count = 0
    for island,j,end,revised,branch,old,new,mouth in proposals:
        if (len(footprints.query(new,predicate='intersects'))!=1
                or new.difference(islands.geometries[island]).length>1e-10):
            continue
        replacements = {k:[p for p,_ in groupby(coast.grid(path))] for k,path in revised.items()}
        if any(len(path)<2 or not LineString(path).is_simple
               or not fixed.intersection(rivers[k][1:-1]).issubset(path)
               for k,path in replacements.items()):
            continue
        ring = shores[island]
        pin = survey.pin(ring,Point(mouth.x*1e5,mouth.y*1e5),fixed)
        replacements[j][end] = pin
        for k,path in replacements.items():
            rivers[k][:] = path
            fixed.update((path[0],path[-1]))
        for label in captions:
            p = Point(label[1:3])
            if old.distance(p)>.001:
                continue
            owner = lines.nearest(p)
            if owner in revised:
                label[1:] = caption(revised[owner] if owner==branch else new,p)
        count += 1
    return count
