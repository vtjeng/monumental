"""Replace broad inlets with surveyed riverbanks and their tributaries."""
from collections import defaultdict
from itertools import groupby

from shapely import (LineString, MultiLineString, Point, Polygon, STRtree, get_parts,
                     line_merge, set_precision, union_all)
from shapely.ops import nearest_points, substring

import big_coast
import big_rivers
import bridges
import coastal_sections as coast
import openstreetmap
import river_gaps
import river_order
import survey
import water_edges
import worldcover


def tributary(folder, old, bank, network):
    """Follow a unique surveyed course from an upstream tie to the bank."""
    tip = Point(old.coords[-1])
    options = []
    for k in network.query(tip,predicate='dwithin',distance=.02):
        way = network.geometries[k]
        for end in (0,-1):
            mouth = Point(way.coords[end])
            if mouth.distance(tip)>.02 or mouth.distance(bank.exterior)>.0002:
                continue
            course = way if end else way.reverse()
            ties = [p for p in get_parts(course.intersection(old))
                    if isinstance(p,Point) and not p.is_empty]
            for tie in sorted(ties,key=old.project,reverse=True):
                at = old.project(tie)
                if not 0<at<old.length or course.project(tie)>=course.length:
                    continue
                tail = substring(course,course.project(tie),course.length)
                removed = substring(old,at,old.length)
                if not .5*removed.length<tail.length<2*removed.length or tail.hausdorff_distance(removed)>.02:
                    continue
                options.append((at,tail,removed))
                break
    if len(options)!=1:
        return
    at,tail,removed = options[0]
    # Narrow tributaries may disappear from the permanent water mask.
    # Require a second trace within about 55 metres along every bend.
    ways = openstreetmap.rivers(folder,round(tip.x,2),round(tip.y,2))
    if not any(way.buffer(.0005).covers(tail) for way in ways):
        return
    shore = bank.exterior
    mouth = shore.interpolate(shore.project(Point(tail.coords[-1])))
    tail = LineString([*tail.simplify(.0001).coords[:-1],mouth])
    line = LineString([*substring(old,0,at).coords[:-1],*tail.coords])
    if line.is_simple and line.intersection(bank).length<1e-10:
        return line,tail,removed


def attachment(folder, old, bank, network, streams, j, banks, roads, proposed):
    """Reject changes which sever a tributary or move a bridge."""
    change = tributary(folder,old,bank,network)
    if not change:
        return
    line,tail,removed = change
    if not proposed.covers(line):
        return
    for part in (tail,removed):
        if any(len(index.query(part,predicate='intersects')) for index in (banks,roads)):
            return
        if any(t!=j for t in streams.query(part,predicate='dwithin',distance=.0002)):
            return
    # Check the actual integer paths. An interpolated contact can move
    # by half a grid step and put a short bend across the opposite bank.
    path = [q for q,_ in groupby(coast.grid(line))]
    outline = coast.grid(bank.exterior)
    x,y = tail.coords[-1]
    survey.pin(outline,Point(x*1e5,y*1e5),set())
    channel = Polygon(outline)
    drawing = LineString(path)
    if (channel.is_valid and drawing.is_simple
            and drawing.intersection(channel).equals(Point(path[-1]))):
        return path,outline


def confirmed(folder, gain, bank, roads):
    """Verify the water, the exposed land and every new road crossing."""
    dry = gain.difference(bank)
    inlet = gain.intersection(bank)
    if not inlet.area or not dry.area:
        return False
    bounds,water = worldcover.coverage(folder,bank.union(gain))
    if (bank.difference(bounds).area>1e-10
            or inlet.intersection(water).area<.9*inlet.area
            or bank.intersection(water).area<.9*bank.area
            or not worldcover.supports_land(dry,gain,bounds,water)):
        return False
    return verified_bridges(folder,bank,roads)


def verified_bridges(folder, bank, roads):
    gaps = [part for k in roads.query(bank,predicate='intersects')
            for part in get_parts(roads.geometries[k].intersection(bank)) if part.length]
    if not gaps:
        return True
    decks = bridges.survey(folder,gaps)['roads']
    return all((match:=bridges.match(gap,decks)) and match[0]>=90 for gap in gaps)


def shore_changes(island, bank, sea, tip, pins, others, roads):
    """Replace the inlet between two crossings that enclose the misplaced tip."""
    shore = island.exterior
    at = shore.project(tip)
    edges = STRtree(sea.geometries[sea.query(bank,predicate='intersects')])
    for a,b,arc in coast.crossings(shore,edges):
        if (at-a)%shore.length>=b-a:
            continue
        # Both surveys must share a continuous opening. Keep the vertices
        # on both lips so the river cannot pull away from the coast.
        lip = arc.intersection(bank.boundary)
        if not isinstance(lip,LineString) or lip.length<.0002:
            continue
        fit = coast.fit(shore,[(0,arc,b-a)],pins,others,roads)
        if fit:
            yield fit[0],coast.grid(lip)


def restore(folder, groups, scales, fixed, anchors, roads):
    """Find estuaries where the drawn sea runs inland over a tributary."""
    land,marine = anchors
    rings = groups[1]
    islands = STRtree(list(map(coast.polygon,rings)))
    neighbours = STRtree(list(map(coast.polygon,groups[0])))
    rivers = [q for k in (2,4) for q,z in zip(groups[k],scales[k]) if z]
    streams = river_gaps.drawing(rivers)
    sea = STRtree(big_coast.coastlines(folder))
    # Near the seaward end, ordinary river-mouth matching already applies.
    tips = [t for t in big_rivers.offshore_ends(islands,neighbours,streams)
            if not len(sea.query(t[-1],predicate='dwithin',distance=.02))]
    if not tips:
        return 0
    rows = big_rivers.windows(folder,[p.coords[0] for _,_,_,p in tips],(598,707,566,673))
    bodies = STRtree(list(big_rivers.areas(rows)))
    network = STRtree(list(big_rivers.network(rows)))
    restored = set()
    for i,j,end,p in tips:
        if j in restored:
            continue
        original = coast.polygon(rings[i])
        old = streams.geometries[j]
        if end==0:
            old = old.reverse()
        banks = STRtree(list(map(coast.polygon,groups[6])))
        others = STRtree([*neighbours.geometries,*(coast.polygon(r) for k,r in enumerate(rings) if k!=i)])
        for k in bodies.query(p,predicate='dwithin',distance=.01):
            body = bodies.geometries[k]
            # Overlapping river polygons require a shared upstream seam.
            # Never drop islands or displace an existing named feature.
            if body.interiors:
                continue
            bank = set_precision(body.simplify(.0001),.00001)
            if not isinstance(bank,Polygon) or bank.is_empty:
                continue
            if any(len(index.query(bank,predicate='intersects')) for index in (banks,land,streams,others)):
                continue
            pins = fixed.intersection(rings[i])
            for ring,lip in shore_changes(original,body,sea,p,pins,others,roads):
                proposed = coast.polygon(ring)
                gain = proposed.difference(original)
                if (not proposed.covers(bank) or not gain.contains(p)
                        or not set(lip).issubset(set(ring).intersection(coast.grid(bank.exterior)))
                        or original.difference(proposed).area>.01*gain.area
                        or not river_gaps.preserves_land(original,proposed,roads,banks,land)
                        or any(len(index.query(gain,predicate='intersects')) for index in (banks,marine))
                        or any(t!=j for t in streams.query(original.symmetric_difference(proposed),predicate='intersects'))):
                    continue
                change = attachment(folder,old,bank,network,streams,j,banks,roads,proposed)
                if not change:
                    continue
                path,outline = change
                if not fixed.intersection(rivers[j][1:-1]).issubset(path) or not confirmed(folder,gain,bank,roads):
                    continue
                fixed.add(path[-1])
                if end==0:
                    path.reverse()
                rings[i] = ring
                rivers[j][:] = path
                groups[6].append(outline)
                scales[6].append(river_order.bank_zoom(bank))
                restored.add(j)
                streams = river_gaps.drawing(rivers)
                break
            if j in restored:
                break
    return len(restored)


def outlet_candidates(islands, rivers):
    # A lake near the sea is only a search location. A continuous
    # surveyed channel must also cross the drawn bank and reach the sea.
    for j,body in enumerate(rivers):
        if not body.is_valid or body.interiors:
            continue
        for i in islands.query(body,predicate='within'):
            shore = islands.geometries[i].exterior
            if not 0<body.distance(shore)<=.025:
                continue
            tip,sea = nearest_points(body,shore)
            yield i,j,tip,sea


def joined_banks(body, island, source, tip, radius):
    zone = tip.buffer(radius)
    # Only the end of one channel should lie in the window. Trace both
    # sides as one continuous arc, including the bend beyond the old tip.
    if len(water_edges.spans(body.exterior,zone))!=1:
        return
    coords = water_edges.bank_patch(body,source,zone,.01,max_offset=.03)
    if not coords:
        return
    patch = Polygon(coords).intersection(island)
    if not isinstance(patch,Polygon) or patch.is_empty or patch.interiors:
        return
    new = set_precision(patch,.00001)
    if not isinstance(new,Polygon) or new.is_empty or new.interiors:
        return
    # A single shared edge must survive rounding on the atlas grid.
    if body.exterior.is_ccw!=new.exterior.is_ccw:
        new = new.reverse()
    coast_ring = coast.grid(island.exterior)
    bank_ring = coast.grid(new.exterior)
    if not river_gaps.bank_contacts([coast_ring],[bank_ring]):
        return
    updated = coast.polygon(coast_ring)
    drawn = coast.polygon(bank_ring)
    if not updated.is_valid or not drawn.is_valid or not updated.covers(drawn):
        return
    mouth = line_merge(updated.exterior.intersection(drawn.exterior))
    if not isinstance(mouth,LineString) or mouth.length<.0002:
        return
    return coast_ring,bank_ring,drawn,mouth


def outlet_score(folder, body, drawn, mouth, source, barriers, others):
    # Check the newly exposed land and newly drawn water separately.
    # A good fit along most of the river can still flood a bar at sea.
    gain = drawn.difference(body)
    cut = body.difference(drawn)
    delta = gain.union(cut)
    if gain.area<1e-8 or any(len(t.query(delta,predicate='intersects')) for t in (barriers,others)):
        return 0
    if gain.difference(source).area>.1*gain.area or cut.intersection(source).area>.1*cut.area:
        return 0
    coverage,wet = worldcover.coverage(folder,delta)
    if not coverage.buffer(1e-9).covers(delta):
        return 0
    missed = gain.difference(wet).area
    lost = cut.intersection(wet).area
    if missed>.1*gain.area or lost>.1*cut.area:
        return 0
    if not wet.intersection(mouth.buffer(.001)).buffer(.0003).covers(mouth):
        return 0
    return delta.area-2*(missed+lost)


def complete(folder, shores, banks, holes, fixed, barriers):
    """Recover missing lower reaches on rivers represented entirely by banks."""
    islands = STRtree(list(map(coast.polygon,shores)))
    rivers = list(water_edges.water_bodies(banks,holes))
    targets = list(outlet_candidates(islands,rivers))
    if not targets:
        return 0
    sources = big_rivers.banks(folder,[LineString([tip,q]) for _,_,tip,q in targets])
    sea = STRtree(big_coast.coastlines(folder))
    count = 0
    for i,j,tip,_ in targets:
        island = coast.polygon(shores[i])
        body = rivers[j]
        protected = fixed.intersection(banks[j])
        others = STRtree([p for k,p in enumerate(rivers) if k!=j])
        best = None
        score = 0
        # Clipping a winding river can split it. One continuous part
        # must still meet both the old channel and the national coast.
        zone = tip.buffer(.04)
        nearby = sorted(sources.query(tip,predicate='dwithin',distance=.01))
        for source in (p for n in nearby for p in get_parts(sources.geometries[n].intersection(zone))):
            if (not isinstance(source,Polygon) or not source.intersects(body)
                    or not source.intersects(island.exterior)
                    or not len(sea.query(source,predicate='intersects'))):
                continue
            # Vary the length of the approach to find a tie upstream
            # of the last bend without displacing another tributary.
            for margin in range(5,35,2):
                result = joined_banks(body,island,source,tip,margin*.001)
                if not result:
                    continue
                shore,bank,drawn,mouth = result
                if not protected.issubset(bank) or not source.buffer(.00015).covers(mouth):
                    continue
                improvement = outlet_score(folder,body,drawn,mouth,source,barriers,others)
                if improvement>score:
                    best = shore,bank,drawn
                    score = improvement
        if best:
            shores[i],banks[j],rivers[j] = best
            count += 1
    return count


def shared_mouths(shores, banks, contacts):
    """Find continuous stretches drawn as both coastline and riverbank."""
    def edges(ring):
        for a,b in zip(ring,ring[1:]):
            if a in contacts and b in contacts and a!=b:
                yield (a,b) if a<b else (b,a)

    bank_at = {edge:k for k,ring in enumerate(banks) for edge in edges(ring)}
    for i,ring in enumerate(shores):
        shared = defaultdict(list)
        for edge in edges(ring):
            if edge in bank_at:
                shared[bank_at[edge]].append([(x/1e5,y/1e5) for x,y in edge])
        for k,parts in shared.items():
            mouth = line_merge(MultiLineString(parts))
            # One opening at least a kilometre long. Leave intertwined
            # arms of deltas alone when the same pair meets more than once.
            if isinstance(mouth,LineString) and mouth.length>.01:
                yield i,k,mouth


def surveyed_opening(island, bank, mouth, sea, pins):
    """Use the national coast from the last crossing before the seam to the next after it."""
    shore = island.exterior
    a,b = sorted(shore.project(Point(v)) for v in (mouth.coords[0],mouth.coords[-1]))
    if abs(b-a-mouth.length)>1e-7:
        return
    # The replacement can cross the obsolete seam many times. A single
    # continuous survey must cover it all and cut across both banks.
    for j in sorted(sea.query(mouth,predicate='intersects')):
        line = sea.geometries[j]
        if line.length<mouth.length:
            continue
        spans = [(u,v) for u,v,_ in coast.crossings(shore,STRtree([line]))
                 if v>a+1e-8 and u<b-1e-8]
        if not spans:
            continue
        u,v = min(x for x,_ in spans),max(y for _,y in spans)
        if u>a or v<b or v-u>2*mouth.length or v>shore.length:
            continue
        arc = substring(line,line.project(shore.interpolate(u)),line.project(shore.interpolate(v)))
        if not isinstance(arc,LineString) or arc.length>3*mouth.length:
            continue
        fit = coast.fit(shore,[(0,arc.simplify(.00015),v-u)],pins.intersection(coast.grid(shore)),STRtree([]))
        if not fit:
            continue
        proposed = coast.polygon(fit[0])
        kept = max(get_parts(bank.intersection(proposed)),key=lambda p:p.area,default=None)
        if not isinstance(kept,Polygon) or kept.area<bank.area/2 or kept.interiors:
            continue
        outline = coast.grid(kept.exterior)
        if not pins.intersection(coast.grid(bank.exterior)).issubset(outline):
            continue
        # Round the intersection on both outlines together, including
        # any point in the interior of a straight coastal segment.
        edge = fit[0]
        river_gaps.bank_contacts([edge],[outline])
        proposed = coast.polygon(edge)
        kept = coast.polygon(outline)
        if not proposed.is_valid or not kept.is_valid or not proposed.covers(kept):
            continue
        cut = line_merge(kept.boundary.intersection(proposed.boundary))
        if isinstance(cut,LineString) and .0002<cut.length<mouth.length/2:
            yield proposed,kept


def realign(folder, groups, holes, contacts, fixed, obstacles):
    """Replace a seam along a bank with a short opening across the channel."""
    shores,banks = groups[1],groups[6]
    sea = STRtree(big_coast.coastlines(folder))
    count = 0
    for i,k,mouth in list(shared_mouths(shores,banks,contacts)):
        island,bank = coast.polygon(shores[i]),coast.polygon(banks[k])
        for proposed,kept in surveyed_opening(island,bank,mouth,sea,fixed):
            # Reclassifying river as sea changes neither the wet nor the
            # dry area. Check the actual changes after subtracting both.
            change = island.symmetric_difference(proposed).union(bank.difference(kept))
            if len(obstacles.query(change,predicate='intersects')):
                continue
            if any(not kept.contains_properly(Polygon([(x/1e5,-y/1e5) for x,y in zip(h[::2],h[1::2])]))
                   for h in holes.get(k,[])):
                continue
            others = STRtree([coast.polygon(r) for r in groups[0]+shores+banks
                              if r is not shores[i] and r is not banks[k]])
            if len(others.query(change,predicate='intersects')):
                continue
            # A broader inlet can reveal islands previously omitted at
            # sea. Only accept closed survey rings inside the revised bay.
            islets = []
            for j in sorted(sea.query(change.envelope)):
                q = sea.geometries[j]
                if not q.is_ring or not change.envelope.contains(q):
                    continue
                part = coast.polygon(coast.grid(q.simplify(.0001)))
                if (part.is_valid and part.disjoint(proposed)
                        and not any(len(index.query(part,predicate='intersects')) for index in (others,obstacles))
                        and all(part.disjoint(p) for p in islets)):
                    islets.append(part if not part.exterior.is_ccw else part.reverse())
            before = island.difference(bank)
            after = proposed.difference(kept).union(union_all(islets))
            dry = after.difference(before)
            wet = before.difference(after)
            if not dry.area or not wet.area:
                continue
            bounds,water = worldcover.coverage(folder,dry.union(wet))
            if (wet.difference(bounds).area>1e-10 or wet.intersection(water).area<.85*wet.area
                    or not all(worldcover.supports_land(p,after,bounds,water) for p in [dry,*islets])):
                continue
            shores[i] = coast.grid(proposed.exterior)
            banks[k] = coast.grid(kept.exterior)
            shores.extend(coast.grid(p.exterior) for p in islets)
            count += 1
            break
    return count
