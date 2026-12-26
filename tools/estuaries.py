"""Replace broad inlets with surveyed riverbanks and their tributaries."""
from itertools import groupby

from shapely import LineString, Point, Polygon, STRtree, get_parts, set_precision
from shapely.ops import substring

import big_coast
import big_rivers
import bridges
import coastal_sections as coast
import openstreetmap
import river_gaps
import river_order
import survey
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
