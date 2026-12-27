"""Restore broad lower courses absent from the chart's river network."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby

from shapely import Geometry, LineString, Point, Polygon, STRtree, get_parts, line_merge, set_precision, union_all
from shapely.ops import split, substring

import big_coast
import big_rivers
import coastal_sections as coast
import estuaries
import river_gaps
import river_order
import survey
import water_edges
import worldcover


# Degrees downstream of the last mapped point, about 220 m at the equator.
SECTION = .002


def to_sea(upper, network, sea):
    """Follow exact endpoint joins to a unique mouth in a survey window."""
    origin = Point(upper.coords[-1])
    paths = [upper]
    found = []
    examined = 0
    while paths:
        # A dense braid cannot be settled by following the first exit.
        examined += 1
        if examined>256:
            return
        path = paths.pop()
        tip = Point(path.coords[-1])
        if len(sea.query(tip,predicate='dwithin',distance=.0002)):
            found.append(path)
            if len(found)>1:
                return
            continue
        # Only endpoints inside the survey window have complete adjacency.
        if tip.distance(origin)>.025:
            continue
        for i in network.query(tip,predicate='intersects'):
            reach = network.geometries[i]
            if reach.coords[-1]==path.coords[-1]:
                reach = reach.reverse()
            if reach.coords[0]!=path.coords[-1]:
                continue
            joined = LineString([*path.coords,*reach.coords[1:]])
            if joined.is_simple:
                paths.append(joined)
    if found:
        return found[0]


def tidal_courses(folder, candidates, land, sea):
    """Recover lower rivers split into separate channel and estuary surveys."""
    if not candidates:
        return
    points = [way.coords[-1] for *_,way in candidates]
    rows = big_rivers.windows(folder,points,(566,673,598,707))
    links = STRtree(list(big_rivers.network(rows)))
    bodies = STRtree(list(big_rivers.areas(rows)))
    for group,j,end,tie,upper in candidates:
        channel = to_sea(upper,links,sea)
        if channel is None:
            continue
        # The atlas may already show a tidal estuary as open sea.
        # Stop at the single entry into that water, retaining any islands.
        island = land.geometries[land.nearest(tie)]
        hit = channel.intersection(island.exterior)
        if not isinstance(hit,Point) or hit.is_empty:
            continue
        course = substring(channel,0,channel.project(hit))
        if course.length<.05 or not island.contains(course.interpolate(.001)):
            continue
        parts = [bodies.geometries[k] for k in bodies.query(course,predicate='intersects')
                 if bodies.geometries[k].intersection(course).length>0]
        body = union_all(parts)
        if isinstance(body,Polygon) and body.covers(course):
            yield group,j,end,tie,course,body


def courses(lines, isolated, network, sea, land):
    """Separate direct outlets from possible breaks near the coast."""
    direct,candidates = [],[]
    for group in isolated:
        for j in group:
            line = lines.geometries[j]
            for end in (0,-1):
                tip = Point(line.coords[end])
                if len(lines.query(tip,predicate='dwithin',distance=.0002))!=1:
                    continue
                for k in network.query(tip,predicate='dwithin',distance=.004):
                    reach = network.geometries[k]
                    for way in (reach,reach.reverse()):
                        # Shorter continuations already have a line matching pass.
                        if way.length-way.project(tip)<.05:
                            continue
                        mouth = Point(way.coords[-1])
                        if len(sea.query(mouth,predicate='dwithin',distance=.0002)):
                            direct.append((group[0],j,end,tip,way))
                            continue
                        island = land.geometries[land.nearest(tip)]
                        if island.exterior.distance(mouth)>.05:
                            continue
                        # The printed river can drift away from the actual
                        # banks before the survey sheet runs out. Go back
                        # to the last shared bend, preserving earlier ones.
                        hits = [p for p in get_parts(way.intersection(line))
                                if isinstance(p,Point) and not p.is_empty]
                        if hits:
                            tie = max(hits,key=way.project)
                            if way.project(tie)<way.project(tip):
                                tail = substring(way,way.project(tie),way.length)
                                candidates.append((group[0],j,end,tie,tail))
    return direct,candidates


def lower_bank(body, course, tip, island, *, tidal=False):
    """Taper both banks to the pen, then clip the mouth to the actual coast."""
    start = course.project(tip)
    # Take a cross section about 220 m downstream. The taper begins
    # inside surveyed water, clear of the join between source sheets.
    at = start+SECTION
    apex = course.interpolate(start+.0005)
    centre = course.interpolate(at)
    a,b = course.interpolate(at-.001),course.interpolate(at+.001)
    if a.equals(b) or not body.contains(apex):
        return
    dx,dy = b.y-a.y,a.x-b.x
    cross = LineString([(centre.x+t*dx,centre.y+t*dy) for t in (-5,5)])
    # Cut the local channel only. Farther bends can cross the same
    # transect again. Leave channels split by an island for review.
    for segment in get_parts(cross.intersection(body)):
        if not isinstance(segment,LineString) or segment.distance(centre)>1e-9:
            continue
        if not .0004<segment.length<.01:
            return
        a,b = segment.coords[0],segment.coords[-1]
        def beyond(p,q):
            return tuple(x+.01*(x-y) for x,y in zip(p,q))
        blade = LineString([beyond(a,b),apex.coords[0],beyond(b,a)])
        pieces = list(get_parts(split(body,blade)))
        if len(pieces)!=2:
            return
        tail = substring(course,at,course.length)
        lower = max(pieces,key=lambda p:p.intersection(tail).length)
        if lower.intersection(tail).length<.99*tail.length:
            return
        # Simplify before clipping, so the two outlines share every
        # coastal bend. A single touching point cannot open a river.
        simple = lower.simplify(.00008)
        opening = simple.intersection(island.exterior)
        clipped = simple.intersection(island)
        if tidal:
            # Omit offshore fragments without discarding any island on
            # the landward course. Both banks must reach the same opening.
            pieces = [p for p in get_parts(clipped)
                      if isinstance(p,Polygon) and p.covers(centre)]
            if len(pieces)!=1:
                return
            clipped, = pieces
            ports = [p for p in get_parts(line_merge(opening)) if p.intersects(clipped)]
            if len(ports)!=1 or clipped.intersection(tail).length<.99*tail.length:
                return
            opening, = ports
        # An already clipped course ends exactly on the coast. Otherwise
        # allow for the offset between the two independent surveys.
        tolerance = 1e-8 if tidal else .003
        if (not isinstance(opening,LineString) or opening.length<.0002
                or opening.distance(Point(course.coords[-1]))>tolerance):
            return
        expected = clipped if tidal else lower
        bank = set_precision(clipped,.00001)
        head = set_precision(apex,.00001)
        if (isinstance(bank,Polygon) and not bank.is_empty and bank.exterior.covers(head)
                and bank.area>=.95*expected.area and len(bank.interiors)==len(expected.interiors)):
            return bank,head


def reopen(folder, body, course, tip, island, sea, pins, neighbours, roads, obstacles):
    """Recover the bay when the drawn shore covers a surveyed opening."""
    mouth = Point(course.coords[-1])
    if not island.contains(mouth):
        return
    for ring,lip in estuaries.shore_changes(island,body,sea,mouth,pins,neighbours,roads):
        proposed = coast.polygon(ring)
        lower = lower_bank(body,course,tip,proposed)
        if not lower:
            continue
        bank,head = lower
        if not set(lip).issubset(set(ring).intersection(coast.grid(bank.exterior))):
            continue
        # Only cut back a coast. Allow tiny slivers from rounding the
        # two crossings, but leave headland recovery to the land survey.
        bay = island.difference(proposed)
        if bay.is_empty or proposed.difference(island).area>.01*bay.area:
            continue
        change = island.symmetric_difference(proposed)
        if any(len(t.query(change,predicate='intersects')) for t in (roads,*obstacles)):
            continue
        bounds,water = worldcover.coverage(folder,bay)
        if bay.difference(bounds).area<=1e-10 and bay.intersection(water).area>=.9*bay.area:
            yield bank,head,ring,change


def approach(old, course, head, network, body):
    """Keep the old river up to its last crossing of the incoming survey."""
    tip = Point(old.coords[-1])
    start = course.project(tip)
    stop = course.project(head)
    if stop<=start:
        return
    # A tributary already inside the surveyed banks can meet the
    # channel directly, provided the join stays entirely in water.
    direct = LineString([tip,head])
    if body.covers(direct):
        return LineString([*old.coords,head.coords[0]]),tip,direct

    link = substring(course,0,stop)
    approaches = [link]
    if not start:
        # Independently digitised records can disagree by a couple of
        # metres where a river crosses a sheet boundary.
        seam = Point(course.coords[0])
        for k in network.query(seam,predicate='dwithin',distance=.00002):
            feeder = network.geometries[k]
            if feeder.equals(course):
                continue
            for way in (feeder,feeder.reverse()):
                if seam.distance(Point(way.coords[-1]))<=.00002:
                    approaches.append(LineString([*way.coords[:-1],*link.coords]))
    options = []
    for way in approaches:
        ties = [p for p in get_parts(way.intersection(old)) if isinstance(p,Point) and not p.is_empty]
        if not ties:
            continue
        tie = max(ties,key=old.project)
        at = old.project(tie)
        if not 0<old.length-at<.01 or not at:
            continue
        tail = substring(way,way.project(tie),way.length)
        if not .0001<tail.length<.015:
            continue
        added = LineString([*tail.simplify(.00005).coords[:-1],head.coords[0]])
        line = LineString([*substring(old,0,at).coords[:-1],*added.coords])
        if line.is_simple:
            options.append((line,substring(old,at,old.length),added))
    if len(options)==1:
        return options[0]


def verified(folder, bank, course, roads):
    # Leave room for mixed pixels along the two edges. Check the
    # middle separately so broad pools cannot mask a dry channel.
    bounds,water = worldcover.coverage(folder,bank)
    return (bank.difference(bounds).area<=1e-10
            and bank.intersection(water).area>=.8*bank.area
            and course.intersection(water).length>=.9*course.length
            and estuaries.verified_bridges(folder,bank,roads))


@dataclass
class Proposal:
    river: int
    path: list
    bank: Polygon
    footprint: Geometry
    island: int
    revised_shore: list | None


def restore(folder, groups, scales, holes, fixed, places, roads, network):
    """Attach each missing lower course once, with a shared shore opening."""
    rivers = [line for k in (2,4) for line,z in zip(groups[k],scales[k]) if z]
    lines = river_gaps.drawing(rivers)
    land = STRtree(list(map(coast.polygon,groups[1])))
    banks = STRtree(list(map(coast.polygon,groups[6])))
    isolated = survey.isolated(land,banks,lines)
    sea = STRtree(big_coast.coastlines(folder))
    targets,candidates = courses(lines,isolated,network,sea,land)
    tidal = list(tidal_courses(folder,candidates,land,sea))
    if not targets and not tidal:
        return 0
    mouths = [w.coords[-1] for _,_,_,_,w in targets]
    bodies = STRtree(list(big_rivers.areas(big_rivers.windows(folder,mouths,(598,707)))))
    choices = defaultdict(list)
    neighbours = list(map(coast.polygon,groups[0]))
    options = [(g,j,end,p,w,bodies.geometries[k],False) for g,j,end,p,w in targets
               for k in bodies.query(w.interpolate(w.project(p)+SECTION),predicate='within')]
    options.extend((*item,True) for item in tidal)
    for group,j,end,tip,course,body,split_course in options:
        i = land.nearest(tip)
        island = land.geometries[i]
        old = lines.geometries[j]
        if end==0:
            old = old.reverse()
        lower = lower_bank(body,course,tip,island,tidal=split_course)
        ring = groups[1][i]
        coast_change = Polygon()
        if lower:
            bank,head = lower
        elif split_course:
            continue
        else:
            others = STRtree([*neighbours,*(g for n,g in enumerate(land.geometries) if n!=i)])
            bays = list(reopen(folder,body,course,tip,island,sea,fixed.intersection(ring),
                                  others,roads,(banks,places,lines)))
            if len(bays)!=1:
                continue
            bank,head,ring,coast_change = bays[0]
        # The outgoing stroke can cross the bank it will be replaced by.
        # Check its retained section against the bank after rounding below.
        if (any(len(t.query(bank,predicate='intersects')) for t in (banks,places))
                or any(m!=j for m in lines.query(bank,predicate='intersects'))):
            continue
        if split_course:
            at = old.project(tip)
            if not 0<at<old.length:
                continue
            removed = substring(old,at,old.length)
            # Compare like lengths up to the old tip. Two rivers can
            # meet upstream and pass close again after very different bends.
            overlap = course.project(Point(old.coords[-1]))
            if not .6*removed.length<=overlap<=2*removed.length:
                continue
            added = LineString([tip,head])
            line = LineString([*substring(old,0,at).coords,head.coords[0]])
        else:
            change = approach(old,course,head,network,body)
            if not change:
                continue
            line,removed,added = change
        if any(len(t.query(part,predicate='intersects')) for part in (removed,added)
               for t in (roads,banks)):
            continue
        if any(m!=j for part in (removed,added)
               for m in lines.query(part,predicate='dwithin',distance=.0002)):
            continue
        path = [p for p,_ in groupby(coast.grid(line))]
        if len(path)<2:
            continue
        drawn = river_gaps.drawing([path]).geometries[0]
        if (not fixed.intersection(rivers[j][1:-1]).issubset(path)
                or not drawn.is_simple or not coast.polygon(ring).covers(drawn)
                or not drawn.intersection(bank).equals(head)):
            continue
        # Check that the renderer can remove the coastal stroke
        # across the mouth after both surveys round to the chart grid.
        shore,outline = ring[:],coast.grid(bank.exterior)
        if not river_gaps.bank_contacts([shore],[outline]):
            continue
        tail = substring(course,course.project(head),course.length)
        if verified(folder,bank,tail,roads):
            footprint = bank.union(added).union(coast_change)
            revised = None if coast_change.is_empty else ring
            choices[group].append(Proposal(j,path if end else path[::-1],bank,footprint,i,revised))

    # Treat overlapping proposals symmetrically, independent of the
    # order of survey features and the order of the rivers on the plate.
    proposals = [items[0] for items in choices.values() if len(items)==1]
    footprints = STRtree([p.footprint for p in proposals])
    revised = Counter(p.island for p in proposals if p.revised_shore is not None)
    accepted = 0
    for proposal in proposals:
        if len(footprints.query(proposal.footprint,predicate='intersects'))!=1:
            continue
        if proposal.revised_shore is not None:
            # Two independent edits of the same original ring would
            # overwrite each other. Leave competing revisions for review.
            if revised[proposal.island]!=1:
                continue
            groups[1][proposal.island][:] = proposal.revised_shore
        accepted += 1
        path,bank = proposal.path,proposal.bank
        rivers[proposal.river][:] = path
        fixed.update((path[0],path[-1]))
        if bank.interiors:
            holes[len(groups[6])] = water_edges.island_paths(bank)
        groups[6].append(coast.grid(bank.exterior))
        scales[6].append(river_order.bank_zoom(bank))
    return accepted
