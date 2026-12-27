"""Follow surveyed inland banks where the atlas hides a road on dry ground."""
from itertools import pairwise

from shapely import LineString, Polygon, STRtree, get_parts, set_precision
from shapely.ops import substring

import coastal_sections as sections
import lake_rivers
import survey
import water_edges
import worldcover


def submerged(line, lake, exposed, lookup):
    """Recover a hidden reach between two real crossings of the same channel."""
    network = lookup(exposed.centroid)
    for i in network.query(exposed,predicate='dwithin',distance=.01):
        way = network.geometries[i]
        if not way.is_simple:
            continue
        for a,b in pairwise(lake_rivers.crossings(line,way)):
            start,end = line.project(a),line.project(b)
            if not 0<start<end<line.length:
                continue
            old = substring(line,start,end)
            if not old.buffer(1e-9).covers(exposed):
                continue
            reach = substring(way,way.project(a),way.project(b))
            if (reach.length>2*old.length or reach.hausdorff_distance(old)>.008
                    or not lake.covers(reach)):
                continue
            before = substring(line,0,start)
            after = substring(line,end,line.length)
            path = LineString([*before.coords[:-1],*reach.simplify(.00005).coords,*after.coords[1:]])
            result = lake_rivers.rounded(path)
            if result.is_simple and lake.covers(result):
                yield result


def preserve_channels(old, lake, streams, lookup):
    changes = {}
    for j in streams.query(old.symmetric_difference(lake),predicate='intersects'):
        line = streams.geometries[j]
        # A rounded bank can move the exit by less than a grid step.
        # Preserve the actual contact as well as the visible landward path.
        if (line.intersection(old).equals(line.intersection(lake))
                or (line.intersection(old.exterior).equals_exact(line.intersection(lake.exterior),.00001)
                    and line.intersection(old).equals_exact(line.intersection(lake),.00001))):
            continue
        # Multiple exposed channels need a joint solution at the fork.
        if changes or not old.covers(line):
            return
        choices = list(submerged(line,lake,line.difference(lake),lookup))
        if len(choices)!=1:
            return
        new, = choices
        for other in streams.query(new,predicate='intersects'):
            if other==j:
                continue
            r = streams.geometries[other]
            if not new.intersection(r).equals(line.intersection(r)):
                return
        changes[j] = new
    return changes


def banks(lake, gap, sources):
    # Follow a single surveyed bank between its two crossings of the
    # old outline. A river mouth or the edge of a tile is never a tie.
    for a,b,arc in sections.crossings(lake.exterior,sources,attached=True):
        if arc.distance(gap)>.01 or arc.length>=4*(b-a):
            continue
        path = sections.join(lake.exterior,[(a,b,arc.simplify(.00006))])
        trial = sections.polygon(sections.grid(LineString(path)))
        if not trial.is_valid or not trial.disjoint(gap):
            continue
        cut = lake.difference(trial)
        # Moving a rounded crossing by one grid step is harmless.
        # Never move a road from one side of a waterway to the other.
        if not cut.area or not lake.buffer(.000015).covers(trial):
            continue
        shortcut = arc if arc.length<=.25*(b-a) else None
        yield trial,cut,shortcut


def revise(folder, lake, gap, surveyed, routes, streams, neighbours, lookup):
    zone = gap.envelope.buffer(.05)
    tiles = survey.radar_tiles(folder,[zone],False)
    bounds,water = water_edges.masks(folder,tuple(tiles),include_sea=True)
    if not bounds.contains_properly(gap) or water.intersects(gap):
        return
    # Prefer the national lake outline where available. The radar
    # survey also covers wide channels missing from the lake register.
    local = set_precision(water.boundary,0).intersection(zone) if not water.is_empty else water
    radar = STRtree([p for p in get_parts(local) if isinstance(p,LineString)])
    for sources in (surveyed,radar):
        for trial,cut,shortcut in banks(lake,gap,sources):
            if (not bounds.contains_properly(cut) or not zone.contains_properly(cut)
                    or water.intersection(cut).area>.1*cut.area
                    or len(neighbours.query(cut,predicate='intersects'))>1):
                continue
            coverage,wet = worldcover.coverage(folder,cut)
            if (not coverage.buffer(1e-8).covers(cut) or cut.intersection(wet).area>.1*cut.area
                    or gap.intersection(wet).length>.1*gap.length):
                continue
            # A short cut across the head of an inlet could close an
            # entire branch. Require water along the new bank to within
            # two radar pixels as well as dry ground beyond it.
            if shortcut is not None and not wet.intersection(zone).buffer(.0005).covers(shortcut):
                continue
            # Preserve separate crossings and shared routes, including
            # bridges on the same road a short distance from this gap.
            if any(not gap.buffer(.00001).covers(p)
                   for k in routes.query(cut,predicate='intersects')
                   for p in water_edges.spans(routes.geometries[k],cut)):
                continue
            changes = preserve_channels(lake,trial,streams,lookup)
            if changes is not None:
                return trial,changes


def recover(folder, rings, bodies, roads, rivers, lookup):
    """Return revised lake and river lines in degrees on the atlas grid."""
    surveyed = STRtree([p.exterior for body in bodies for p in get_parts(body) if isinstance(p,Polygon)])
    routes = STRtree(roads)
    rivers = list(rivers)
    streams = STRtree(rivers)
    neighbours = STRtree(rings)
    for i,lake in enumerate(rings):
        if not lake.is_valid or lake.interiors:
            continue
        gaps = [p for k in routes.query(lake,predicate='intersects')
                for p in water_edges.spans(routes.geometries[k],lake) if p.length>.001]
        for gap in gaps:
            if lake.disjoint(gap):
                continue
            result = revise(folder,lake,gap,surveyed,routes,streams,neighbours,lookup)
            if result:
                lake,changes = result
                if changes:
                    for j,line in changes.items():
                        rivers[j] = line
                    streams = STRtree(rivers)
                yield i,lake,changes
