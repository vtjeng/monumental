"""Recover lake outlines where surveys and satellite water agree."""
import numpy as np
from shapely import Point, Polygon, STRtree, get_parts, set_precision, union_all

import survey
import worldcover


def outline(basin):
    # Keep islands through simplification and rounding to the atlas grid.
    new = set_precision(basin.simplify(.00006), .00001)
    if isinstance(new,Polygon) and not new.is_empty and len(new.interiors)==len(basin.interiors):
        return new


def refine(folder, rings, bodies, protected):
    """Replace isolated lake outlines only where independent water evidence improves."""
    chart = STRtree(rings)
    survey_lakes = STRtree(bodies)
    barriers = STRtree(protected)
    for i,old in enumerate(rings):
        if not old.is_valid or old.interiors:
            continue
        hits = survey_lakes.query(old, predicate='intersects')
        if len(hits)!=1:
            continue
        basin = bodies[hits[0]]
        if not isinstance(basin, Polygon) or not basin.is_valid or not old.intersection(basin).area:
            continue
        new = outline(basin)
        if new is None:
            continue
        area = old.union(new)
        # Preserve adjacent lakes, existing islands and points of contact
        # with other features, including the tolerance for a river outlet.
        if (len(chart.query(area,predicate='intersects'))!=1
                or len(survey_lakes.query(area,predicate='intersects'))!=1):
            continue
        # Allow the revision to uncover an existing land marker.
        close = barriers.query(area,predicate='dwithin',distance=.0002)
        if any(not isinstance(g,Point) or new.covers(g) for g in barriers.geometries[close]):
            continue
        bounds,water = worldcover.coverage(folder,area)
        if not bounds.buffer(1e-8).covers(area):
            continue
        # A partly drained reservoir can look better simply by shrinking.
        # Require water across most of the candidate and less disagreement
        # counting both lost water and newly submerged ground.
        observed = area.intersection(water)
        if (new.intersection(observed).area > new.area/2
                and new.symmetric_difference(observed).area < old.symmetric_difference(observed).area):
            yield i,new


def radar_outline(basin):
    # The vectorised radar mask retains steps from its one-arcsecond
    # grid. Average locally around the closed ring, bounding the movement
    # by one cell even after rounding and simplification.
    cell = 1/3600

    def bank(ring):
        xy = np.asarray(ring.segmentize(cell).coords)[:-1]
        for _ in range(3):
            xy = (np.roll(xy,1,axis=0) + 2*xy + np.roll(xy,-1,axis=0))/4
        return xy

    shape = Polygon(bank(basin.exterior),[bank(r) for r in basin.interiors])
    if not shape.is_valid:
        return
    new = outline(shape)
    if new is not None and new.boundary.hausdorff_distance(basin.boundary)<=cell:
        return new


def unlisted(folder, rings, bodies, protected, roads):
    """Check isolated basins outside a lake register against radar and satellite water."""
    chart = STRtree(rings)
    register = STRtree(bodies)
    occupied = STRtree(protected)
    routes = STRtree(roads)
    candidates = {}
    for i,lake in enumerate(rings):
        if (lake.is_valid and not lake.is_empty and not lake.interiors
                and len(chart.query(lake,predicate='intersects'))==1
                and not len(register.query(lake,predicate='intersects'))
                and not len(occupied.query(lake,predicate='dwithin',distance=.0002))):
            candidates[i] = lake

    radar = STRtree(list(sources(folder,list(candidates.values()),False,overlap=True)))
    for i,old in candidates.items():
        hits = radar.query(old,predicate='intersects')
        if len(hits)!=1:
            continue
        basin = radar.geometries[hits[0]]
        # Without a name to match, require substantial overlap in both
        # directions. A tiny corner of a neighbouring pond is ambiguous.
        if old.intersection(basin).area<.25*max(old.area,basin.area):
            continue
        new = radar_outline(basin)
        if new is None or len(chart.query(new,predicate='intersects'))!=1:
            continue
        if any(len(t.query(new,predicate='dwithin',distance=.0002))
               for t in (register,occupied,routes)):
            continue
        area = old.union(new)
        bounds,water = worldcover.coverage(folder,area)
        if not bounds.buffer(1e-8).covers(area):
            continue
        observed = area.intersection(water)
        if (new.intersection(observed).area<.75*max(new.area,observed.area)
                or new.symmetric_difference(observed).area>=old.symmetric_difference(observed).area):
            continue
        if any(routes.geometries[k].intersects(observed) for k in routes.query(old,predicate='intersects')):
            continue
        yield i,new


def sources(folder, anchors, cached, *, overlap=False):
    # A polygon may straddle the seam. A label can sit on the seam
    # itself, so require a strict interior point only after joining.
    match = 'intersects' if overlap else 'contains'
    sites = STRtree(anchors)
    pending = survey.radar_cells(anchors)
    tried = set()
    bounds,edges,joined = [],[],[]
    while pending:
        tried.update(pending)
        for name in survey.tiles(folder,pending,cached):
            cell = survey.tile_bounds(name)
            bounds.append(cell)
            border = cell.boundary
            for part in get_parts(survey.tile(folder,name,'BH080')):
                if part.intersects(border):
                    edges.append(part)
                elif len(sites.query(part,predicate=match)):
                    yield part
        # Keep the unlabelled pieces too. A long inlet can turn back
        # into a previously visited cell on the far side of a peninsula.
        limit = union_all(bounds).boundary
        pending = set()
        pieces = get_parts(union_all(edges))
        edges = []
        for part in pieces:
            if part.disjoint(limit):
                if len(sites.query(part,predicate=match)):
                    # Tile batches can change the first vertex of a closed
                    # ring, which changes the bends kept by simplify().
                    joined.append(part.normalize())
                continue
            edges.append(part)
            if len(sites.query(part,predicate='intersects')):
                # Sample both sides of the edge at survey precision.
                cut = part.intersection(limit)
                pending.update(survey.radar_cells([cut.buffer(1e-6)]))
        pending -= tried
    yield from sorted(joined,key=lambda lake:lake.bounds)


def satellite_shore(observed, bounds, anchor, radar):
    # Use this survey as a shoreline only if it closes inside the window.
    if not set_precision(bounds,1e-7).contains_properly(observed):
        return
    # The raster contains single dry pixels. Keep islands large enough
    # to span the simplification tolerance on both sides.
    tolerance = .0003
    islands = [r for r in observed.interiors if Polygon(r).area>=(2*tolerance)**2]
    outline = Polygon(observed.exterior,islands).simplify(tolerance)
    # Rounding can cut off narrow inlets. Keep only the named component
    # and reject any substantial loss of water or surveyed islands.
    for lake in get_parts(set_precision(outline,.0001)):
        if lake.contains(anchor) and lake.intersection(observed).area>=.99*observed.area:
            if not any(lake.covers(Polygon(r).representative_point()) for r in radar.interiors):
                return lake


def discover(folder, anchors, land, protected, cached):
    """Yield isolated lakes in degrees. Leave network connections for review."""
    ground = STRtree(land)
    occupied = STRtree(protected)
    sites = [p for p in anchors if len(ground.query(p,predicate='within'))==1
             and not len(occupied.query(p,predicate='intersects'))]
    labels = STRtree(sites)
    for body in sources(folder,sites,cached):
        # Keep a point symbol for small pools. This area is roughly
        # one square kilometre in the latitudes covered by these maps.
        if body.area<.0001:
            continue
        lake = set_precision(body.simplify(.0003),.0001)
        if not isinstance(lake,Polygon) or lake.is_empty or len(lake.interiors)!=len(body.interiors):
            continue
        if len(ground.query(Polygon(lake.exterior),predicate='within'))!=1:
            continue
        conflicts = occupied.geometries[occupied.query(lake,predicate='intersects')]
        if any(not isinstance(g,Point) for g in conflicts):
            continue
        # A seasonal reservoir may be much larger in either survey.
        # Check a single connected water body containing the same point.
        bounds,water = worldcover.coverage(folder,body)
        if body.difference(bounds).area>1e-10:
            continue
        wet = get_parts(set_precision(water,1e-7))
        for i in labels.query(lake,predicate='contains'):
            observed = next((p for p in wet if p.contains(sites[i])),None)
            if observed is None:
                continue
            overlap = observed.intersection(lake).area
            if overlap<.85*lake.area or overlap<.75*observed.area:
                continue
            if not len(conflicts):
                yield lake
                break
            if any(water.intersects(p.buffer(.0005)) for p in conflicts):
                continue
            newer = satellite_shore(observed,bounds,sites[i],body)
            if (newer is not None and len(ground.query(Polygon(newer.exterior),predicate='within'))==1
                    and not len(occupied.query(newer,predicate='intersects'))):
                yield newer
                break
