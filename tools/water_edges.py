"""Compare route crossings with surveyed coasts, lake margins and riverbanks."""
from functools import lru_cache
from itertools import combinations, permutations, product
from math import dist, isclose

from shapely import (LineString, Point, Polygon, STRtree, build_area, get_parts, line_merge,
                     linestrings, make_valid, node, set_precision, union_all)
from shapely.ops import substring

import openstreetmap
import big_rivers
import bridges
import global_water
import coastal_sections as sections
import survey
import worldcover


@lru_cache(maxsize=32)
def masks(folder, names, *, include_sea=False):
    bounds = union_all([survey.tile_bounds(n) for n in names])
    inland = union_all([survey.tile(folder,n,code) for n in names for code in ('BH080','BH140')])
    if include_sea:
        land = union_all([survey.tile(folder,n,'BA040') for n in names])
        inland = inland.union(bounds.difference(land))
    return bounds,inland


def spans(line, zone):
    return list(get_parts(line_merge(line.intersection(zone))))


def lake_outlines(rings):
    """Discard only empty retraces left by rounding lake coordinates."""
    for ring in rings:
        lake = Polygon(ring)
        if lake.is_valid:
            yield ring
            continue
        if not lake.convex_hull.area:
            continue
        parts = [p for p in get_parts(make_valid(lake)) if p.area]
        # A split or change in area needs review. Never choose one lobe
        # of a crossing or fill in an island to make an outline valid.
        if len(parts)==1 and isinstance(parts[0],Polygon) and not parts[0].interiors \
                and isclose(parts[0].area,lake.area):
            yield list(parts[0].exterior.coords)
        else:
            yield ring


def lake_bank(folder, lake, routes, protected, cached):
    """Restore dry land beside a route without moving unrelated shores."""
    if not lake.is_valid or lake.interiors:
        return
    gaps = [p for i in routes.query(lake,predicate='intersects')
            for p in spans(routes.geometries[i],lake) if p.length>.009]
    if not gaps:
        return
    names = survey.radar_tiles(folder,[lake],cached)
    bounds,water = masks(folder,tuple(names))
    if not bounds.contains_properly(lake):
        return
    # Follow one continuous bank. A dry hole enclosed by water can
    # be an island, and a cut across the lake can sever an inlet.
    parts = [p for p in get_parts(water) if p.intersection(lake).area>.5*lake.area]
    if len(parts)!=1:
        return
    shore = Polygon(parts[0].exterior).simplify(.0003)
    cuts = []
    for cut in get_parts(lake.difference(shore)):
        if (cut.interiors or not cut.intersects(lake.exterior)
                or len(protected.query(cut,predicate='intersects'))):
            continue
        crossings = [p.intersection(cut) for p in gaps if p.intersects(cut)]
        if not any(p.length>.009 for p in crossings):
            continue
        coverage,observed = worldcover.coverage(folder,cut)
        if (coverage.buffer(1e-8).covers(cut) and observed.intersection(cut).area<.1*cut.area
                and all(p.disjoint(observed) and p.disjoint(water) for p in crossings)):
            cuts.append(cut)
    if cuts:
        revised = lake.difference(union_all(cuts))
        if isinstance(revised,Polygon) and not revised.interiors:
            return revised
    # A discrepancy can follow a lake for many kilometres beyond the
    # road, all the way to a river mouth. Try only the banks by the road.
    current = lake
    for gap in gaps:
        if gap.disjoint(water) and gap.intersects(current):
            local = local_lake_bank(folder,current,shore,gap,water,routes,protected)
            if local is not None:
                current = local
    if current is not lake:
        return current


def local_lake_bank(folder,lake,shore,gap,water,routes,protected):
    # On a narrow arm both banks can be displaced by more than the
    # width of the lake. Match them together and taper back to the
    # drawing within the search radius, about four kilometres.
    radius = .04
    coords = bank_patch(lake,shore,gap.buffer(radius),radius,
                        max_offset=radius,max_tie=radius)
    if not coords:
        return
    trial = Polygon(coords)
    delta = lake.symmetric_difference(trial)
    if (not trial.disjoint(gap) or len(protected.query(delta,predicate='intersects'))
            or any(not gap.buffer(1e-8).covers(p) for k in routes.query(delta,predicate='intersects')
                   for p in spans(routes.geometries[k],delta))):
        return
    bounds,observed = worldcover.coverage(folder,delta)
    if not bounds.buffer(1e-8).covers(delta) or not gap.disjoint(observed):
        return
    # Check the newly exposed ground and any newly drawn water
    # separately. A good match on one side cannot excuse the other.
    dry = lake.difference(trial)
    wet = trial.difference(lake)
    # Rejoining the same segment can leave a sliver at floating-point precision.
    for evidence in (water,observed):
        if (dry.intersection(evidence).area>.1*dry.area
                or wet.difference(evidence).area>.1*wet.area+1e-14):
            return
    return trial


def plate_lakes(folder, rings, routes, barriers, cached):
    def polygon(ring):
        return Polygon([(round(x*10)/10000,round(y*10)/10000) for x,y in ring])
    lakes = list(map(polygon,rings))
    network = STRtree(routes)
    protected = STRtree(barriers)
    shores = STRtree([lake.boundary for lake in lakes])
    for i,lake in enumerate(lakes):
        revised = lake_bank(folder,lake,network,protected,cached)
        if revised is None:
            continue
        # A separate ring can be an island within this lake. Preserve
        # it and river contacts after rounding to the plate's grid.
        ring = [(round(x*10000)/10,round(y*10000)/10) for x,y in revised.exterior.coords]
        rounded = polygon(ring)
        if not rounded.is_valid:
            continue
        delta = lake.symmetric_difference(rounded)
        if (not len(protected.query(delta,predicate='intersects'))
                and all(k==i for k in shores.query(delta,predicate='intersects'))):
            rings[i] = ring


def bank_bends(ring):
    """Keep the pen from rounding a bend through the opposite bank."""
    # The pen cuts at most half the shorter segment on either side
    # of the vertex. Chords of that outermost quadratic bound the
    # area swept out by every smaller cut, including at sharp bends.
    edges = STRtree(linestrings(list(zip(ring,ring[1:]))))
    for i,b in enumerate(ring[:-1]):
        prev = (i-1) % (len(ring)-1)
        u = complex(*ring[prev])-complex(*b)
        v = complex(*ring[i+1])-complex(*b)
        cut = min(abs(u),abs(v))/2
        if not cut:
            continue
        def point(t):
            z = complex(*b)+cut*((1-t)**2*u/abs(u)+t*t*v/abs(v))
            return z.real,z.imag
        swept = Polygon([b,*(point(j/4) for j in range(5))])
        if swept.area and any(j not in (prev,i) for j in edges.query(swept,predicate='intersects')):
            yield b


MAX_BANK_OFFSET = .01


def bank_patch(body, source, zone, taper_limit, *, max_offset=MAX_BANK_OFFSET, max_tie=.006):
    """Trace both banks together, or one edge of a lake. Reject forks."""
    shore = body.exterior
    old = spans(shore,zone)
    new = spans(source.boundary,zone)
    if len(old)!=len(new) or len(old) not in (1,2):
        return
    # Same side of the water at both ends. The survey can run in either
    # direction. Never match one bank to the opposite bank across a bend.
    options = []
    for order in permutations(new):
        parts = []
        error = 0
        for before,after in zip(old,order):
            a,b = before.coords[0],before.coords[-1]
            if dist(a,after.coords[-1])<dist(a,after.coords[0]):
                after = after.reverse()
            gap = max(dist(a,after.coords[0]),dist(b,after.coords[-1]))
            if gap>max_tie or after.hausdorff_distance(before)>max_offset:
                break
            error += gap**2
            u,v = shore.project(Point(a)),shore.project(Point(b))
            if v<u:
                v += shore.length
            if abs(v-u-before.length)>.00001 or min(before.length,after.length)<.005:
                break
            parts.append((u,v,transition(before,after,taper_limit)))
        if len(parts)==len(old):
            options.append((error,parts))
    for _,parts in sorted(options,key=lambda option:option[0]):
        coords = sections.join(shore,parts)
        if coords and Polygon(coords).is_valid:
            return coords


def transition(before,after,taper_limit):
    # Fade the offset between surveys over the approaches. Never draw
    # the straight edge of a survey tile or a clipping window.
    start,end = before.coords[0],before.coords[-1]
    pts = [start]
    # Match the surveyed channel within the maximum search margin.
    # Long reaches can hug a road for kilometres, so retain finer bends.
    taper = min(taper_limit,after.length/5)
    trace = after.simplify(.00006 if after.length>.1 else .00015)
    for p in list(trace.segmentize(after.length/6).coords)[1:-1]:
        t = after.project(Point(p))/after.length
        f = min(1,min(t,1-t)*after.length/taper)
        old = before.interpolate(t,normalized=True).coords[0]
        pts.append(tuple(x*f+y*(1-f) for x,y in zip(p,old)))
    return LineString([*pts,end])


def surveyed_banks(index, gap):
    # Both sides of an existing channel must match. Keep the full water
    # polygons for comparison, but trace only the outer banks of the river.
    zone = gap.buffer(.04)
    nearby = [index.geometries[j] for j in index.query(gap,predicate='dwithin',distance=.01)]
    water = union_all([p.intersection(zone) for p in nearby])
    parts = [p for p in get_parts(water) if isinstance(p,Polygon)]
    banks = union_all([Polygon(p.exterior) for p in parts])
    # Do not flood a river island large enough for the plate to depict.
    islands = [p for body in parts for ring in body.interiors if (p:=Polygon(ring)).area>.000004]
    return zone,water,banks,islands


def water_bodies(rings, islands):
    for i,ring in enumerate(rings):
        holes = [[(x/1e5,-y/1e5) for x,y in zip(h[::2],h[1::2])] for h in islands.get(i,[])]
        yield Polygon(sections.polygon(ring).exterior,holes)


def island_paths(body):
    return [[v for x,y in sections.grid(hole) for v in (x,-y)] for hole in body.interiors]


def surveyed_ground(folder, target, island, cached):
    """Follow the dry ground at a place until it rejoins the chart or runs out of evidence."""
    zone = target.buffer(.015)
    previous = None
    while True:
        names = tuple(survey.radar_tiles(folder,[zone],cached))
        bounds,inland = masks(folder,names)
        ground = union_all([survey.tile(folder,n,'BA040') for n in names]).difference(inland)
        if not ground.intersects(target):
            return
        if not isinstance(target,Point):
            # A road can follow a generalised coast for many kilometres.
            # Follow the radar headland to both ties before clipping the
            # satellite survey. Never use a tile edge as a shoreline.
            additions = [part for part in get_parts(ground.difference(island))
                         if part.intersects(target) and part.intersects(island)
                         and part.exterior.length<2*sections.MAX_ARC]
            if additions:
                extra = union_all(additions).buffer(.001)
                zone = zone.union(extra)
                if not bounds.covers(extra) and names!=previous:
                    previous = names
                    continue
        window,wet = worldcover.coverage(folder,zone)
        # Join numerical seams between adjacent windows. Snap just this
        # overlay so the two ties stay on the original shore.
        frame = bounds.intersection(window)
        local = ground.intersection(frame)
        frame = set_precision(frame,1e-7)
        dry = local.buffer(0).difference(wet,grid_size=1e-7)
        if not isinstance(target,Point):
            return frame,dry,names,wet

        # Follow only the connected land containing the site, even at a delta.
        if previous is not None and previous.covers(frame):
            return
        previous = frame
        body = next((p for p in get_parts(dry) if p.contains(target)),None)
        if body is None:
            return
        addition = next((p for p in get_parts(body.difference(island)) if p.contains(target)),None)
        if addition is None:
            return
        if frame.contains_properly(addition):
            return frame,body,names,wet
        # A clipped edge is never a shore. Follow the cut into the
        # next window, stopping at missing tiles or a regional change.
        zone = zone.union(addition.buffer(.001))
        x,y,u,v = zone.bounds
        if max(u-x,v-y)>.35:
            return


def former_basins(folder, names, dry, wet, patch):
    """Recheck enclosed survey lakes that would block an otherwise dry coast."""
    holes = [Polygon(h) for h in dry.interiors if h.intersects(patch)]
    if not holes:
        return Polygon()
    lakes = union_all([survey.tile(folder,n,'BH080') for n in names])
    rivers = union_all([survey.tile(folder,n,'BH140') for n in names])
    recovered = []
    for basin in get_parts(lakes):
        # Only complete lakes away from the sea and channels qualify.
        # WorldCover must show no permanent water anywhere in the basin.
        if (basin.intersects(patch) and any(h.covers(basin) for h in holes)
                and basin.disjoint(rivers) and basin.disjoint(wet)):
            recovered.append(basin.intersection(global_water.lost_water(folder,basin)))
    return union_all(recovered)


SHORE_REACH = .014


def dry_sections(folder, home, chart, sites, approaches, barriers, cached, *, islands=None, routes=(), ponds_by_arc=None):
    """Find missing shore sections for both the plate and the archipelago."""
    # Check gaps near land. Both ties must lie on the same
    # island, even for a road that continues across the channel.
    targets = []
    for p in sites:
        if not len(chart.query(p,predicate='covered_by')) and len(home.query(p,predicate='dwithin',distance=SHORE_REACH)):
            targets.append(p)
    for road in approaches:
        if not len(home.query(road,predicate='intersects')) or len(home.query(road,predicate='within')):
            continue
        gap = road
        for i in chart.query(road,predicate='intersects'):
            gap = gap.difference(chart.geometries[i])
        targets.extend(part for part in get_parts(gap) if part.length>.001)
    land = STRtree([p for p in targets if isinstance(p,Point)])
    links = STRtree([p for p in targets if isinstance(p,LineString)])
    protected = STRtree(barriers)
    # Approaches nominate missing land. The full route network guards
    # against filling crossings even where no approach triggered a check.
    transport = STRtree(routes)
    occupied = STRtree(sites) if ponds_by_arc is not None else None
    empty = STRtree([])
    options = {}
    for target in targets:
        nearby = ([home.nearest(target)] if isinstance(target,Point)
                  else home.query(target,predicate='dwithin',distance=SHORE_REACH))
        if not len(nearby):
            continue
        evidence = surveyed_ground(folder,target,home.geometries[nearby[0]],cached)
        if not evidence:
            continue
        frame,dry,names,wet = evidence
        # A sliver along a pixel edge can disappear when the pen
        # rounds a bend. Look for support a full WorldCover pixel
        # inland, including on a partially submerged approach.
        if not dry.intersects(target):
            continue
        if isinstance(target,Point):
            if dry.boundary.distance(target)<=.0001:
                continue
            # A fully surveyed island across a channel needs its own
            # ring. Leave the assignment to a jurisdiction to the caller.
            if (islands is not None and not dry.interiors and frame.contains_properly(dry)
                    and not len(chart.query(dry,predicate='dwithin',distance=.0002))
                    and not len(protected.query(dry,predicate='intersects'))
                    and not len(transport.query(dry,predicate='intersects'))):
                islands.append((dry,target))
                continue
            supported = target
        else:
            supported = target.intersection(dry.buffer(-.0001))
            if supported.is_empty:
                continue
        source = STRtree([p.exterior for p in get_parts(dry)
                          if isinstance(p,Polygon) and p.intersects(target)])

        enclosed = []
        def confirmed(patch):
            # Never adopt an edge clipped by a survey window, a new
            # river crossing or a bend that fills a surveyed inlet.
            if patch.exterior.is_ccw or not frame.contains_properly(patch):
                return False
            if not patch.intersects(supported) or len(protected.query(patch,predicate='intersects')):
                return False
            tolerance = .04 if isinstance(target,Point) else .1
            missing = patch.difference(dry)
            # A pool can straddle the old outline. Require the whole pool
            # and a margin for rounding inside the revised shore. Leave
            # open inlets and clipped water in the sea mask.
            if ponds_by_arc is not None and not isinstance(target,Point):
                edge = patch.buffer(1e-7)
                enclosed[:] = [p for p in get_parts(wet)
                               if p.intersects(patch) and frame.contains_properly(p)
                               and not len(protected.query(p,predicate='intersects'))
                               and not len(occupied.query(p,predicate='intersects'))
                               and edge.covers(p.buffer(.00002).difference(island))]
                if enclosed:
                    missing = missing.difference(union_all(enclosed),grid_size=1e-7)
            # A road may cross the new land. If simplifying the shore
            # would cover a wet part of the road, retry with finer bends.
            if len(transport.query(missing,predicate='intersects')):
                return False
            if missing.area>tolerance*patch.area:
                if not isinstance(target,Point):
                    return False
                former = former_basins(folder,names,dry,wet,patch)
                if missing.difference(former).area>tolerance*patch.area:
                    return False
            if isinstance(target,Point):
                return patch.contains(target)
            return target.intersection(patch).intersection(dry).length>.0005

        for i in nearby:
            island = home.geometries[i]
            # Require a connected strip of land from the town to the
            # existing coast in both surveys, even after removing a
            # WorldCover pixel on each side of the neck.
            attached = isinstance(target,Point) and any(
                part.contains(target) and part.intersects(island)
                for part in get_parts(dry.buffer(-.0001)))
            for a,b,arc,patch in sections.replacements(island.exterior,source,land,empty,links,empty,
                                                      confirm=confirmed,attached=attached,routes=transport):
                options[i,a,b] = (i,arc,b-a,patch)
                if enclosed:
                    ponds_by_arc[arc] = enclosed.copy()
    return [options[k] for k in sorted(options)]


def dry_shores(folder, rings, neighbours, sites, roads, barriers, fixed, cached, *, ponds=None):
    islands = list(map(sections.polygon,rings))
    chart = STRtree([*islands,*neighbours])
    pools = {} if ponds is not None else None
    options = dry_sections(folder,STRtree(islands),chart,sites,roads,barriers,cached,
                           routes=roads,ponds_by_arc=pools)
    changed = sections.refine(rings,neighbours,[item[:3] for item in options],fixed,STRtree(roads))
    if ponds is not None:
        for arc in changed:
            ponds.extend(pools.get(arc,()))
    return changed


def bank_bends_near_site(bank, body, site):
    # Reinsert only the survey points between existing vertices. Follow
    # the orientation of the ring, even when a bend is very detailed.
    source = sections.grid(body.exterior)[:-1]
    positions = {p:i for i,p in enumerate(source)}
    step = 1 if Polygon(bank).exterior.is_ccw==body.exterior.is_ccw else -1
    focus = Point(sections.vertex(site.coords[0]))
    # Try the full survey first. If that would submerge a road or
    # stream, limit the restoration to the vicinity of the site, then
    # to the simplification tolerance of the original bank.
    candidates = {radius:[bank[0]] for radius in (float("inf"),500,100)}
    for a,b in zip(bank,bank[1:]):
        if a in positions and b in positions and LineString([a,b]).distance(focus)<500:
            u,v = positions[a],positions[b]
            count = ((v-u)*step)%len(source)
            for j in range(1,count):
                q = source[(u+j*step)%len(source)]
                distance = dist(q,focus.coords[0])
                for radius,points in candidates.items():
                    if distance<radius:
                        points.append(q)
        for points in candidates.values():
            points.append(b)
    previous = bank
    for points in candidates.values():
        if points!=previous and points!=bank:
            yield points
        previous = points


def restore_bank_bends(features, rings, islands, sites, barriers):
    """Recover bends where simplifying the original bank submerged a site."""
    # Give the independently verified bank from site_banks priority.
    bodies = list(water_bodies(rings,islands))
    water = STRtree(bodies)
    wet = STRtree([p for p in sites if len(water.query(p,predicate='within'))])
    if not len(wet.geometries):
        return
    protected = STRtree([*sites,*barriers])
    for feature in features:
        for ring in feature['geometry']['rings']:
            source = Polygon(ring)
            if source.exterior.is_ccw or not source.is_valid:
                continue
            # The coarsest bank simplification permits .001 degrees of error.
            for n in wet.query(source.exterior,predicate='dwithin',distance=.001):
                site = wet.geometries[n]
                if source.intersects(site):
                    continue
                for i in water.query(site,predicate='within'):
                    body = bodies[i]
                    if not body.is_valid or not body.contains(site):
                        continue
                    for refined in bank_bends_near_site(rings[i],source,site):
                        new = Polygon(sections.polygon(refined).exterior,body.interiors)
                        if not new.is_valid or not new.disjoint(site):
                            continue
                        if len(protected.query(new.difference(body),predicate='intersects')):
                            continue
                        rings[i],bodies[i] = refined,new
                        break


def site_banks(folder, rings, islands, sites, barriers, fixed, cached):
    """Retrace a bank only where both surveys put a mapped site on land."""
    land = STRtree(sites)
    lines = STRtree(barriers)
    for i,body in enumerate(water_bodies(rings,islands)):
        if not body.is_valid:
            continue
        for j in sorted(land.query(body,predicate='contains')):
            site = land.geometries[j]
            if not body.contains(site):
                continue
            zone = site.buffer(.04)
            names = tuple(survey.radar_tiles(folder,[zone],cached))
            bounds,radar = masks(folder,names)
            if not bounds.covers(zone) or radar.intersects(site):
                continue
            banks = STRtree(get_parts(radar))
            pins = fixed.intersection(rings[i])
            fit = satellite_banks(folder,body,site,banks,pins,land,lines)
            if fit:
                rings[i],body = fit
                islands[i] = island_paths(body)


def satellite_banks(folder, body, gap, banks, pins, land, roads):
    """Check a dry crossing or settlement against a second bank outline."""
    _,national,_,islands = surveyed_banks(banks,gap)
    if national.is_empty or national.intersects(gap):
        return
    coverage,observed = worldcover.water(folder,gap)
    if observed.is_empty or observed.intersects(gap):
        return
    bounds,water,channel,shoals = surveyed_banks(STRtree(get_parts(observed)),gap)
    # The two surveys must follow the same channel past the road.
    # A dry road alone cannot identify which branch to draw.
    nearby = water.intersection(gap.buffer(.004))
    if nearby.is_empty or not national.buffer(.002).covers(nearby):
        return
    # A channel can move around an island between surveys. Only cut
    # holes that both sources place inside the revised banks.
    confirmed = union_all(islands)
    agreed = [h for h in shoals if h.intersection(confirmed).area>.8*h.area]
    disputed = [h for h in shoals if h not in agreed]
    best = None
    gain = 0
    for _,ring,new in bank_options(body,gap,water,bounds.intersection(coverage),
                                   channel,disputed,pins,land,roads):
        holes = list(new.interiors)
        for h in agreed:
            if new.contains(h):
                holes.append(sections.polygon(sections.grid(h.exterior.simplify(.00008))).exterior)
        new = Polygon(new.exterior,holes)
        if not new.is_valid or any(new.intersection(h).area>.1*h.area for h in agreed):
            continue
        # Choose the greatest net reduction in water classification
        # errors across the reach, including the opposite bank.
        delta = body.symmetric_difference(new)
        if isinstance(gap,Point):
            # A settlement cannot justify changing a route or river
            # contact. Both surveys must favour the revised bank.
            if new.covers(gap) or len(roads.query(delta,predicate='intersects')):
                continue
            if delta.intersection(new.symmetric_difference(national)).area>=.5*delta.area:
                continue
        error = delta.intersection(new.symmetric_difference(observed)).area
        improvement = delta.area-2*error
        if error<.2*delta.area and improvement>gain:
            best = ring,new
            gain = improvement
    return best


def along_river(folder, body, roads, banks, land, pins, cached):
    """Find one dry road repeatedly crossing the same misplaced river."""
    for j in roads.query(body,predicate='intersects'):
        road = roads.geometries[j]
        gaps = [p for p in get_parts(road.intersection(body)) if p.length>.009]
        if len(gaps)<2:
            continue
        sources = [p for p in banks.geometries[banks.query(road,predicate='dwithin',distance=.01)]
                   if p.disjoint(road) and all(p.distance(g)<.01 for g in gaps)]
        if len(sources)!=1:
            continue
        source = sources[0]
        # Follow the road past the whole series of apparent crossings.
        # Tapering back in the middle can put it under water again.
        zone = road.buffer(.021)
        best = better_banks(body,road,source,zone,Polygon(source.exterior),[],pins,land,roads)
        if not best:
            continue
        ring,new = best
        if dry_length(new.difference(body),source,roads)>.0005:
            continue
        # Bring across surveyed islands within this reach, retaining
        # existing holes wherever the surveys overlap.
        holes = list(new.interiors)
        for h in source.interiors:
            island = Polygon(h)
            if island.area>.000004 and zone.contains(island) and new.contains(island):
                holes.append(sections.polygon(sections.grid(h.simplify(.00006))).exterior)
        new = Polygon(new.exterior,holes)
        if not new.is_valid:
            continue
        # Require independent evidence for the change along both banks.
        delta = body.symmetric_difference(new)
        names = tuple(survey.radar_tiles(folder,[delta],cached))
        bounds,water = masks(folder,names)
        if (bounds.covers(delta) and delta.area
                and delta.intersection(new.symmetric_difference(water)).area<.2*delta.area):
            return ring,new


def outer_banks(body, source, zone, keep=None):
    """Keep the far end of a river where both surveys span its full width."""
    old,new = body.exterior,source.exterior
    if old.is_ccw!=new.is_ccw:
        old = old.reverse()
    points = [p for p in get_parts(old.intersection(new)) if isinstance(p,Point) and zone.contains(p)]
    centre = zone.centroid
    for p,q in permutations(points,2):
        if p.distance(q)>.005:
            continue
        a,b = old.project(p),old.project(q)
        if not keep and (b-a)%old.length<old.length/2:
            continue
        # Opposite banks. A cut across a meander can contain dry land.
        chord = LineString([p,q])
        if max(chord.difference(poly).length for poly in (body,source))>1e-8:
            continue
        arc = (substring(old,a,b) if a<b else
               LineString([*substring(old,a,old.length).coords[:-1],*substring(old,0,b).coords]))
        if keep and not keep.issubset(sections.grid(arc)):
            continue
        # A cut along one side can leave the entire broken end as a spur.
        if arc.distance(centre)<=body.distance(centre):
            continue
        u,v = new.project(p),new.project(q)
        yield u,v if u<v else v+new.length,arc


def estuary_banks(body, gap, banks, island, pins, land, roads):
    """Trace a displaced mouth between its inland ties and the drawn coast."""
    if not pins or body.interiors:
        return
    # Clip the survey at the map's actual shore. A river may run beside
    # a sandbar before reaching the sea at several separate openings.
    zone = gap.buffer(.035)
    matches = []
    for j in banks.query(gap,predicate='dwithin',distance=.01):
        source = banks.geometries[j]
        if source.intersection(gap).length>.002:
            continue
        for channel in get_parts(source.intersection(island)):
            if not isinstance(channel,Polygon) or not channel.intersects(body):
                continue
            if channel.boundary.intersection(island.exterior).length<.0001:
                continue
            choices = []
            for cut in outer_banks(body,channel,zone,keep=pins):
                coords = sections.join(channel.exterior,[cut])
                if not coords:
                    continue
                ring = list(map(sections.vertex,coords))
                new = sections.polygon(ring)
                if not new.is_valid or not zone.covers(new) or new.hausdorff_distance(body)>.01:
                    continue
                if (new.intersection(gap).length>.002 or new.intersection(body).area<.5*new.area
                        or new.boundary.intersection(island.exterior).length<.0001):
                    continue
                added = new.difference(body)
                if len(land.query(added,predicate='intersects')) or dry_length(added,source,roads)>.0005:
                    continue
                # Reject a cut across another branch or one that would
                # cover a river island. The retained tip can taper inland.
                error = new.difference(channel).area
                if error<.2*new.area and not any(new.intersects(Polygon(h)) for h in channel.interiors):
                    choices.append((error,ring,new))
            if choices:
                matches.append(min(choices,key=lambda c:c[0])[1:])
    if len(matches)==1:
        return matches[0]


def continuous_banks(pieces, source, zone, gaps, pins, land, roads):
    # Keep the two distant ends of the old drawing. Only the intervening
    # reach comes from the new survey, including any river islands.
    source = source.simplify(.00006)
    ends = [body for body in pieces if not zone.covers(body)]
    if len(ends)!=2 or any(body.interiors for body in pieces):
        return
    before = union_all(pieces)
    options = []
    for cuts in product(*(outer_banks(body,source,zone) for body in ends)):
        coords = sections.join(source.exterior,cuts)
        if not coords:
            continue
        ring = list(map(sections.vertex,coords))
        if not pins.issubset(ring):
            continue
        shell = sections.polygon(ring)
        if not shell.is_valid:
            continue
        holes = [sections.polygon(sections.grid(h)).exterior for h in source.interiors
                 if zone.contains(h) and shell.contains(Polygon(h))]
        new = Polygon(shell.exterior,holes)
        if not new.is_valid or any(g.intersection(new).length>.002 for g in gaps):
            continue
        delta = new.symmetric_difference(before)
        if not zone.covers(delta) or new.hausdorff_distance(before)>.01:
            continue
        added = new.difference(before)
        if len(land.query(added,predicate='intersects')) or dry_length(added,source,roads)>.0005:
            continue
        options.append((new.symmetric_difference(source).intersection(zone).area,ring,new))
    if options:
        return min(options,key=lambda o:o[0])[1:]


def join_fragments(folder, rings, scales, islands, gaps, banks, roads, land, fixed, rivers):
    """Find crossings on both sides of a break in the same channel."""
    removed = set()
    for i,j in combinations(gaps,2):
        if i in removed or j in removed:
            continue
        shared = set(rings[i]).intersection(rings[j])
        if len(shared)!=1:
            continue
        tip, = shared
        point = Point(tip[0]/1e5,tip[1]/1e5)
        zone = point.buffer(.10)
        bodies = list(water_bodies(rings,islands))
        group = [k for k,b in enumerate(bodies) if zone.intersects(b)]
        pieces = [bodies[k] for k in group]
        # Never absorb a nearby pond or replace a third local channel.
        if (removed.intersection(group) or not all(p.is_valid for p in pieces)
                or any(zone.covers(bodies[k]) for k in group if k not in (i,j))):
            continue
        ends = survey.endpoints(rivers)
        pins = (fixed | ends.keys()) & set().union(*(rings[k] for k in group))
        matches = []
        for n in banks.query(point,predicate='dwithin',distance=.01):
            plan = continuous_banks(pieces,banks.geometries[n],zone,gaps[i]+gaps[j],
                                    pins-{tip},land,roads)
            if plan:
                matches.append(plan)
        if len(matches)!=1:
            continue
        ring,new = matches[0]
        lost = pins.difference(ring)
        if lost and (tip in fixed or tip not in ends):
            continue
        added = new.difference(union_all(pieces))
        streams = STRtree([LineString([(x/1e5,y/1e5) for x,y in q]) for q in rivers])
        if any(tip not in (rivers[k][0],rivers[k][-1])
               for k in streams.query(added,predicate='intersects')):
            continue
        if lost and not reconnect_banks(folder,rings,rivers,{i:(ring,new,lost)},fixed):
            continue
        rings[i] = ring
        scales[i] = min(scales[k] for k in group)
        islands[i] = island_paths(new)
        removed.update(set(group)-{i})
    if removed:
        keep = [k for k in range(len(rings)) if k not in removed]
        scales[:] = [scales[k] for k in keep]
        rings[:] = [rings[k] for k in keep]
        moved = {j:islands[k] for j,k in enumerate(keep) if k in islands}
        islands.clear()
        islands.update(moved)


def short_crossings(body, roads):
    # Include single incursions down to about 100 m. The length of a
    # crossing says little about the displacement of the river beside it.
    for j in roads.query(body,predicate='intersects'):
        for span in get_parts(roads.geometries[j].intersection(body)):
            if .0009<span.length<=.009:
                yield span


def dry_crossing(folder, gap):
    # Only request a detailed bank survey when the satellite sees
    # water in the neighbourhood but none on the crossing itself.
    coverage,water = worldcover.water(folder,gap)
    return not water.is_empty and coverage.covers(gap) and water.disjoint(gap)


def bank_retreats(lake, gap, sources):
    # Follow a single surveyed bank between its two crossings of the
    # old outline. A river mouth or the edge of a tile is never a tie.
    for a,b,arc in sections.crossings(lake.exterior,sources,attached=True):
        if arc.distance(gap)>.01 or arc.length>=4*(b-a):
            continue
        path = sections.join(lake.exterior,[(a,b,arc.simplify(.00006))])
        outline = sections.polygon(sections.grid(LineString(path)))
        trial = Polygon(outline.exterior,lake.interiors)
        if not trial.is_valid or not trial.disjoint(gap):
            continue
        cut = lake.difference(trial)
        # Moving a rounded crossing by one grid step is harmless.
        # Never move a road from one side of a waterway to the other.
        if not cut.area or not lake.buffer(.000015).covers(trial):
            continue
        yield trial,cut,arc,arc.length<=.25*(b-a)


def confirm_banks(folder, body, gap, banks, pins, land, roads, streams, *, extended=False):
    """Use the national bank shape where satellite water supports the change."""
    bounds,water,channel,islands = surveyed_banks(banks,gap)
    if water.is_empty or water.intersects(gap):
        return
    best = None
    gain = 0
    observed = None
    for _,ring,new in bank_options(body,gap,water,bounds,channel,islands,pins,land,roads,
                                   extended=extended):
        if observed is None:
            coverage,observed = worldcover.water(folder,gap)
            if observed.is_empty or observed.intersects(gap):
                return
        # A shorter false crossing elsewhere is still an error. Check
        # each new stretch against the survey, regardless of net gains.
        added = new.difference(body)
        if (not added.area or len(streams.query(added,predicate='intersects'))
                or dry_length(added,water,roads)>.0005):
            continue
        removed = body.difference(new)
        if not coverage.covers(added) or not coverage.covers(removed):
            continue
        area = added.area+removed.area
        overlap = added.intersection(observed)
        error = added.area-overlap.area+removed.intersection(observed).area
        improvement = area-2*error
        if error>=.2*area or improvement<=gain:
            continue
        # A single 10 m pixel can straddle a narrow channel. Allow that
        # much uncertainty at its margins, but score the unbuffered data.
        if overlap.buffer(.00009).intersection(added).area>=.6*added.area:
            best = improvement,ring,new
            gain = improvement
    if best or not extended:
        return best

    # Sometimes only the bank beside the road was generalised. Follow
    # that bank between real ties, leaving the opposite side in place.
    sources = STRtree([p.exterior for p in get_parts(channel) if isinstance(p,Polygon)])
    for new,cut,arc,shortcut in bank_retreats(body,gap,sources):
        # A shortcut across a bend can sever the tail of a river.
        if shortcut or not bounds.contains_properly(cut):
            continue
        ring = sections.grid(new.exterior)
        if not pins.issubset(ring) or len(streams.query(cut,predicate='intersects')):
            continue
        added = new.difference(body)
        if len(land.query(added,predicate='intersects')) or len(streams.query(added,predicate='intersects')):
            continue
        if observed is None:
            coverage,observed = worldcover.water(folder,gap)
        if not coverage.covers(cut) or observed.intersects(gap):
            continue
        # Check exposed land and adjacent water independently. Allow
        # small gaps in the satellite mask along the surveyed edge.
        if any(cut.intersection(source).area>.1*cut.area for source in (water,observed)):
            continue
        near = observed.intersection(arc.buffer(.001)).buffer(.0005)
        if arc.difference(near).length>.1*arc.length:
            continue
        if any(len(roads.query(cut.intersection(source),predicate='intersects'))
               for source in (water,observed)):
            continue
        improvement = cut.area-2*cut.intersection(observed).area
        if improvement>gain:
            best = improvement,ring,new
            gain = improvement
    return best


def refine_banks(folder, rings, islands, routes, land, fixed, cached, rivers=(), scales=None, shores=()):
    """Check long crossings against radar, then detailed surveyed banks."""
    roads = STRtree(routes)
    missing = set()
    ends = survey.endpoints(rivers)
    protected = fixed | ends.keys()

    def crossings(body):
        links = roads.geometries[roads.query(body,predicate='intersects')]
        return sorted((p for road in links for p in get_parts(road.intersection(body))
                       if p.length>.009),key=lambda p:-p.length)

    targets = []
    short = []
    for i,body in enumerate(water_bodies(rings,islands)):
        if not body.is_valid:
            continue
        short.extend(p for p in short_crossings(body,roads) if dry_crossing(folder,p))
        if gaps:=crossings(body):
            targets.append((i,body,gaps))
    banks = big_rivers.banks(folder,[p for _,_,gaps in targets for p in gaps])

    def options(gaps):
        for national in (False,True):
            for gap in gaps:
                if national:
                    bounds,water,channel,shoals = surveyed_banks(banks,gap)
                    if channel.is_empty or water.intersection(gap).length>.0005:
                        continue
                else:
                    names = tuple(survey.radar_tiles(folder,[gap],False))
                    if cached and any(not (folder/(name+'.zip')).exists() for name in names):
                        missing.update(name for name in names if not (folder/(name+'.zip')).exists())
                        continue
                    bounds,water = masks(folder,names)
                    if water.is_empty or water.intersects(gap):
                        continue
                    channel,shoals = water,[]
                yield gap,water,bounds,channel,shoals

    pending = {}
    for i,body,gaps in targets:
        pins = protected.intersection(rings[i])
        for gap,*source in options(gaps):
            if gap.intersection(body).length<.009:
                continue
            best = better_banks(body,gap,*source,pins,land,roads)
            if best:
                rings[i],body = best
        # Recheck the remaining crossings. An earlier edit may have
        # exposed a shorter approach that ends at a tributary.
        if pins.intersection(ends):
            for gap,*source in options(crossings(body)):
                best = better_banks(body,gap,*source,pins.difference(ends),land,roads)
                if best and (lost:=pins.difference(best[0])):
                    pending[i] = (*best,lost)
                    break
    reconnect_banks(folder,rings,rivers,pending,fixed)
    # A road that follows a river can still cross the drawing several
    # times after the individual approaches have been checked.
    pending = {}
    ends = survey.endpoints(rivers)
    protected = fixed | ends.keys()
    for i,body in enumerate(water_bodies(rings,islands)):
        if not body.is_valid or len(crossings(body))<2:
            continue
        pins = protected.intersection(rings[i])
        best = along_river(folder,body,roads,banks,land,pins.difference(ends),cached)
        if best:
            pending[i] = (*best,pins.difference(best[0]))
    for i,body in reconnect_banks(folder,rings,rivers,pending,fixed).items():
        islands[i] = island_paths(body)
    if scales is not None:
        gaps = {i:parts for i,b in enumerate(water_bodies(rings,islands))
                if b.is_valid and (parts:=crossings(b))}
        join_fragments(folder,rings,scales,islands,gaps,banks,roads,land,fixed,rivers)
    protected = fixed | survey.endpoints(rivers).keys()
    coast = STRtree([sections.polygon(r) for r in shores])
    for i,body in enumerate(water_bodies(rings,islands)):
        if not body.is_valid:
            continue
        pins = protected.intersection(rings[i])
        for gap in crossings(body):
            if gap.intersection(body).length<.009:
                continue
            best = satellite_banks(folder,body,gap,banks,pins,land,roads)
            if not best:
                shores_here = [p for p in coast.geometries[coast.query(body)]
                               if body.intersects(p.exterior) and p.is_valid]
                if len(shores_here)==1:
                    best = estuary_banks(body,gap,banks,shores_here[0],pins,land,roads)
            if best:
                rings[i],body = best
                if body.interiors:
                    islands[i] = island_paths(body)
    if short:
        # An earlier repair can remove one crossing but leave the next
        # bend unresolved. Recheck the original locations on the new banks.
        banks = big_rivers.banks(folder,short)
        paths = STRtree(short)
        streams = STRtree([LineString([(x/1e5,y/1e5) for x,y in q]) for q in rivers])
        for i,body in enumerate(water_bodies(rings,islands)):
            if not body.is_valid:
                continue
            pins = protected.intersection(rings[i])
            # A surveyed road and its simplified stroke can suggest
            # different repairs to one bend. Compare them on the same
            # banks and prefer the largest gain in satellite agreement.
            gaps = [short[j] for j in paths.query(body,predicate='intersects')]
            # Try local repairs first. A displaced meander can extend
            # well beyond a short crossing, so follow unresolved bends
            # to the edge of the survey window in a second pass.
            for extended in (False,True):
                while gaps:
                    options = []
                    for gap in gaps:
                        if gap.intersection(body).length<.0009:
                            continue
                        plan = confirm_banks(folder,body,gap,banks,pins,land,roads,streams,
                                             extended=extended)
                        if plan:
                            gain,ring,new = plan
                            options.append((gain,gap,ring,new))
                    if not options:
                        break
                    # A repair can resolve several crossings or expose a
                    # better fit nearby. Reassess the remaining candidates.
                    _,chosen,rings[i],body = max(options,key=lambda item:(item[0],item[1].wkb))
                    gaps.remove(chosen)
    if missing:
        print('Skipping uncached bank tiles:',*sorted(missing))


def inlet_edits(ring, body, lost, rivers, ends, lines, network, fixed, added):
    """Plan all incoming reaches before committing any change to the bank."""
    edits = []
    remaining = set(lost)
    tails = []
    for tip in sorted(lost):
        incoming = [(q,end) for q,end in ends[tip] if q[-1-end] not in lost]
        if not incoming:
            continue
        if len(incoming)!=1 or tip not in remaining:
            return
        remaining.remove(tip)
        q,end = incoming[0]
        # Retain a short terminal reach that ran along the old shore.
        # Leave forks and links to another tributary untouched.
        stub = None
        for branch,at in ends[tip]:
            if branch is q:
                continue
            other = branch[-1-at]
            if (stub or other not in remaining or len(ends[other])!=1
                    or len(branch)!=2 or dist(*branch)>100):
                return
            remaining.remove(other)
            stub = branch,at

        # A survey can split the approach just before it reaches the
        # bank. Trace through a degree-two join, keeping both records.
        join = q[-1-end]
        split = not stub and len(q)==2 and dist(*q)<2000 and len(ends[join])==2
        if split:
            stub = q,-1-end
            (q,end), = [(line,k) for line,k in ends[join] if line is not q]
        old = q if end else q[::-1]
        if split:
            old = old+[tip]
        line = LineString([(x/1e5,y/1e5) for x,y in old])
        change = big_rivers.inland_course(line,network,body)
        if not change:
            return
        result,tail = change
        updated = sections.grid(result)
        if not fixed.intersection(q[1:-1]).issubset(updated):
            return
        contact = Point(tail.coords[-1])
        updated[-1] = survey.pin(ring,Point(contact.x*1e5,contact.y*1e5),set())
        revised = Polygon(sections.polygon(ring).exterior,body.interiors)
        river = LineString([(x/1e5,y/1e5) for x,y in updated])
        if not revised.is_valid or revised.intersection(river).length:
            return
        # Check both the removed path and the new one for other
        # tributaries, including joins between stored vertices.
        old_tail = substring(line,line.project(Point(tail.coords[0])),line.length)
        paths = [LineString(sections.grid(p)) for p in (old_tail,tail)]
        if (not LineString(updated).is_simple or len(set(updated))!=len(updated)
                or any(rivers[j] is not q and (not stub or rivers[j] is not stub[0])
                       for p in paths for j in lines.query(p,predicate='intersects'))
                or any(paths[1].intersects(p) for p in added+tails)):
            return
        tails.append(paths[1])
        if stub:
            if len(updated)<3:
                return
            branch,at = stub
            edits.append((branch,updated[-2:][::-1] if at else updated[-2:]))
            updated.pop()
        edits.append((q,updated if end else updated[::-1]))
    if not remaining:
        added.extend(tails)
        return edits


def reconnect_banks(folder, rings, rivers, pending, fixed):
    """Move a bank and its tributaries together or leave them intact."""
    accepted = {}
    if not pending:
        return accepted
    locations = [(round(x/1e5,2),round(y/1e5,2)) for _,_,lost in pending.values() for x,y in lost]
    network = STRtree(list(big_rivers.network(big_rivers.windows(folder,locations,(566,673)))))
    lines = STRtree([LineString(q) for q in rivers])
    ends = survey.endpoints(rivers)
    added = []
    for i,(ring,body,lost) in pending.items():
        edits = inlet_edits(ring,body,lost,rivers,ends,lines,network,fixed,added)
        if edits is None:
            continue
        rings[i] = ring
        accepted[i] = body
        for original,replacement in edits:
            original[:] = replacement
            fixed.update((replacement[0],replacement[-1]))
    return accepted


def better_banks(body, gap, water, bounds, channel, islands, pins, land, roads):
    options = bank_options(body,gap,water,bounds,channel,islands,pins,land,roads)
    best = max(options,key=lambda option:option[0],default=None)
    if best:
        return best[1:]


def bank_options(body, gap, water, bounds, channel, islands, pins, land, roads, *, extended=False):
    # Compare different lengths of approach. A good match at
    # the road can still displace a bend farther downstream.
    margins = range(21,40) if extended else range(4,21)
    for margin in margins:
        zone = gap.buffer(margin/1000)
        if not bounds.contains(zone):
            continue
        # On longer bends limit the blend to the maximum displacement
        # allowed between the two banks, preserving the surveyed turn.
        coords = bank_patch(body,channel,zone,MAX_BANK_OFFSET if extended else .02)
        if not coords:
            continue
        revised = list(map(sections.vertex,coords))
        if not pins.issubset(revised):
            continue
        candidate = Polygon(sections.polygon(revised).exterior,body.interiors)
        if not candidate.is_valid or candidate.intersection(gap).length>.0005:
            continue
        added = candidate.difference(body)
        if len(land.query(added,predicate='intersects')) or any(p.intersects(added) for p in islands):
            continue
        removed = body.difference(candidate)
        if any(r.intersection(added).length-r.intersection(removed).length>.0005 for r in
               roads.geometries[roads.query(added,predicate='intersects')]):
            continue
        # The new water must agree more closely with actual mapped
        # water, including the opposite bank of a displaced channel.
        if candidate.intersection(zone).symmetric_difference(water.intersection(zone)).area >= \
                body.intersection(zone).symmetric_difference(water.intersection(zone)).area:
            continue
        if isinstance(gap,Point):
            gain = candidate.distance(gap)
        else:
            # Count the improvement along the whole route, excluding
            # lengths which the survey also places in water.
            gain = dry_length(removed,water,roads)-dry_length(added,water,roads)
        if gain>0:
            yield gain,revised,candidate


def dry_length(change, water, roads):
    dry = change.difference(water)
    return sum(r.intersection(dry).length for r in
               roads.geometries[roads.query(dry,predicate='intersects')])


def inlet_crossings(shore, edges):
    # A short surveyed bank can cut across an entire old bend. Test
    # the length ratio in inlet_patches once both banks are included.
    for a,b,trace in sections.crossings(shore,edges):
        if b<=shore.length and .0001<b-a<=1.6 and not sections.deep_inlet(trace,b-a):
            yield a,b,trace


def changed_area(old, new):
    # Count crossings by parity. Filling every bounded face would
    # include unchanged water between the two arms of a hairpin.
    if len(old.coords)==len(new.coords)==2:
        return Polygon()
    delta = Polygon([*new.coords,*list(old.coords)[-2:0:-1]])
    return union_all([p for p in get_parts(make_valid(delta)) if p.area])


def inlet_patches(shore,trace,a,b):
    # Crossing one bank several times is common in estuaries. Find
    # adjacent ties on either side that enclose the same arms on both
    # outlines, including any channel doubling back between the ties.
    window = substring(shore,max(a-.2,0),min(b+.2,shore.length))
    ties = sorted((shore.project(p),trace.project(p)) for p in get_parts(window.intersection(trace))
                  if p.geom_type=='Point')
    for i in reversed(range(len(ties))):
        u,x = ties[i]
        if u>a+1e-7:
            continue
        for j in range(i+1,len(ties)):
            v,y = ties[j]
            if v<b-1e-7:
                continue
            if abs(y-x)>4*(v-u) or abs(y-x)<(v-u)/3:
                continue
            lo,hi = sorted((x,y))
            if all((lo<=z<=hi)==(u<=w<=v) for w,z in ties):
                return [(u,v,substring(trace,x,y))]

    return paired_banks(ties,trace,a,b)


def paired_banks(ties,trace,a,b):
    # The surveyed course can cross the opposite bank of the old river.
    # Look for two ties adjacent on the old shore enclosing the target
    # on the survey. All intervening crossings must disappear in a
    # single second edit, bounded by adjacent ties on the survey.
    ordered = sorted(ties,key=lambda pair:pair[1])
    targets = [z for w,z in ties if min(abs(w-a),abs(w-b))<1e-7]
    if len(targets)!=2:
        return
    options = []
    for (u,x),(v,y) in zip(ties,ties[1:]):
        lo,hi = sorted((x,y))
        if not lo<=min(targets)<max(targets)<=hi or not (v-u)/3<hi-lo<4*(v-u):
            continue
        crossings = [w for w,z in ties if lo<z<hi]
        if not crossings:
            continue
        for left,right in zip(ordered,ordered[1:]):
            (p,m),(q,n) = sorted((left,right))
            if not (q<u or v<p) or (n-m)*(y-x)<=0:
                continue
            if not (q-p)/3<abs(n-m)<4*(q-p):
                continue
            if [w for w,z in ties if p<w<q]==crossings:
                options.append([(u,v,substring(trace,x,y)),(p,q,substring(trace,m,n))])
    if len(options)==1:
        return options[0]


def bridged_island(spur, shore, land, routes, tips, home):
    """Separate a surveyed island that the old coast joins to the mainland."""
    owners = home.query(spur,predicate='intersects')
    # Interpolated ties can lie a fraction of a grid step outside.
    if (len(owners)!=1 or spur.difference(home.geometries[owners[0]]).area>1e-10
            or len(tips.query(spur,predicate='intersects'))):
        return
    pieces = [land.geometries[i] for i in land.query(spur,predicate='intersects')
              if land.geometries[i].intersection(spur).area>.000001]
    if len(pieces)!=1:
        return
    island, = pieces
    if (island.intersection(spur).area<.8*island.area or shore.intersects(island)
            or len(home.query(island,predicate='intersects'))!=1):
        return
    # Each route must cross the same narrow channel between the two
    # surveyed shores. Exclude dead ends and routes following the sea.
    channel = spur.difference(island)
    crossings = []
    for i in routes.query(channel,predicate='intersects'):
        wet = routes.geometries[i].intersection(channel)
        span = max(get_parts(wet),key=lambda p:p.length)
        if (wet.length-span.length>.002 or span.length>.03 or span.length<.005
                or span.distance(shore)>.0001 or span.distance(island)>.0001):
            return
        crossings.append(span)
    if len(crossings)>=2 and all(p.hausdorff_distance(crossings[0])<.005 for p in crossings):
        return island


def surveyed_mouth(old, shore, ways, water, others):
    """Follow one observed river from an upstream tie to the revised shore."""
    tip = Point(old.coords[-1])
    options = []
    for way in ways:
        hit = shore.intersection(way)
        if not isinstance(hit,Point) or hit.is_empty or hit.distance(tip)>.02:
            continue
        if Point(way.coords[0]).distance(hit)<.002:
            way = way.reverse()
        end = way.project(hit)
        if way.length-end>.002:
            continue
        ties = [p for p in get_parts(old.intersection(way)) if isinstance(p,Point) and not p.is_empty]
        for tie in sorted(ties,key=old.project,reverse=True):
            a,b = old.project(tie),way.project(tie)
            if a<.02 or not .005<old.length-a<.04 or not .005<end-b<.05:
                continue
            # A nearby distributary can also reach this coast. Verify
            # agreement upstream and observed water along the new course.
            if substring(old,a-.02,a).difference(way.buffer(.002)).length>.003:
                continue
            tail = substring(way,b,end).simplify(.0001)
            if tail.intersection(water).length<.8*tail.length:
                continue
            if any(len(others.query(p,predicate='intersects'))
                   for p in (tail,substring(old,a,old.length))):
                continue
            path = LineString([*substring(old,0,a).coords[:-1],*tail.coords])
            at = shore.project(hit)
            if not 0<at<shore.length or not path.is_simple:
                continue
            edge = LineString([*substring(shore,0,at).coords[:-1],tail.coords[-1],
                               *substring(shore,at,shore.length).coords[1:]])
            if isinstance(path.intersection(edge),Point):
                options.append((path,edge))
                break
    if len(options)==1:
        return options[0]


def first_contact(points, edge):
    # Rounding the two drawings to the plate grid can put a bend just
    # offshore. Stop at the first contact within the mouth, and reject
    # earlier crossings rather than cutting off an upstream reach.
    river = LineString(points)
    shore = LineString([(round(x*10000)/10,round(y*10000)/10) for x,y in edge.coords])
    hits = get_parts(river.intersection(shore))
    if not len(hits) or not all(isinstance(p,Point) for p in hits):
        return
    hit = min(hits,key=river.project)
    a,b = river.project(hit),shore.project(hit)
    if river.length-a>2 or not 0<b<shore.length:
        return
    if len(hits)>1:
        tip = (round(hit.x,1),round(hit.y,1))
        points = [*substring(river,0,a).coords[:-1],tip]
        coords = [*substring(shore,0,b).coords[:-1],tip,*substring(shore,b,shore.length).coords[1:]]
        shore = LineString(coords)
        river = LineString(points)
        edge = LineString([(x/1000,y/1000) for x,y in coords])
    if (river.is_simple and shore.is_simple and
            river.intersection(shore).equals(Point(points[-1]))):
        return edge,points


def plate_outlet(folder, rivers, index, old_shore, shore, added):
    # Endpoints in the spatial index are stored in start/end order.
    i,end = divmod(index,2)
    points = rivers[i] if end else rivers[i][::-1]
    line = LineString([(x/1000,y/1000) for x,y in points])
    tip = Point(line.coords[-1])
    # The original river can stop just inside the rounded shore.
    if (added.distance(tip)>.001 or tip.distance(old_shore)>.001
            or tip.distance(shore)>.02 or line.length<.025):
        return
    x,y = round(tip.x,2),round(tip.y,2)
    ways = openstreetmap.rivers(folder,x,y)
    others = STRtree([LineString([(x/1000,y/1000) for x,y in r])
                      for j,r in enumerate(rivers) if i!=j and len(r)>1])
    _,water = worldcover.window(folder,x,y)
    match = surveyed_mouth(line,shore,ways,water,others)
    if match:
        path,edge = match
        if path.intersection(added).length<.005:
            return
        updated = [(round(u*10000)/10,round(v*10000)/10) for u,v in path.coords]
        # Preserve the original precision at upstream confluences.
        for j,(before,after) in enumerate(zip(line.coords,path.coords)):
            if before!=after:
                break
            updated[j] = points[j]
        contact = first_contact(updated,edge)
        if contact:
            edge,updated = contact
            return edge,rivers[i],updated if end else updated[::-1]


def bridge_opening(dry, lakes, deck, gap, bounds, observed):
    """Reconnect a tidal channel that radar closed at a bridge."""
    # Only a continuous stretch of observed water under the deck can
    # overturn the radar mask. Keep the exact shores at both ends.
    crossing = next((p for p in spans(deck,observed) if p.length>=.7*deck.length),None)
    if crossing is None:
        return
    mask = dry.difference(lakes)
    patches = get_parts(observed.intersection(mask))
    for channel in patches:
        if (not bounds.contains_properly(channel)
                or channel.intersection(deck).length<.5*deck.length
                or channel.boundary.intersection(dry.boundary).length<.001
                or channel.boundary.intersection(lakes.boundary).length<.001):
            continue
        # Allow the same survey to recover the adjoining embankment,
        # but never trace a clipping edge or extend it across the deck.
        approaches = [p for p in get_parts(bounds.difference(observed).difference(mask))
                      if bounds.contains_properly(p) and p.intersects(channel)
                      and p.intersection(gap).length>.001 and p.intersection(deck).length<.0005]
        land = union_all(approaches)
        if channel.boundary.intersection(lakes.boundary).difference(land).length>.001:
            return channel,land

    # Radar can also narrow an existing channel at the bridge. Widen it
    # only along the same continuous crossing, between real survey ties.
    if crossing.intersection(lakes).length<.001:
        return
    banks = [p for p in patches if p.intersection(crossing).length>0]
    if (banks and all(bounds.contains_properly(p)
                      and p.boundary.intersection(lakes.boundary).length>.001 for p in banks)):
        return union_all(banks),Polygon()


def channel_islands(channel, radar, observed):
    # A hole in a patch of new water can also be water already mapped
    # by radar. Require dry land in both surveys.
    islands = []
    for part in get_parts(channel):
        for ring in part.interiors:
            p = Polygon(ring)
            if p.area>.000001 and radar.covers(p) and not p.intersection(observed).area:
                islands.append(p)
    return islands


def add_islands(group, borders, islands):
    # Outside the previous mainland outline, check state membership
    # independently on the national survey. Work in plate millidegrees.
    if not islands or not borders:
        return
    land = STRtree([Polygon(r) for r in group['coast']])
    added = []
    for island in islands:
        points = [(round(x*10000)/10,round(y*10000)/10)
                  for x,y in island.exterior.simplify(.00015).coords]
        area = Polygon(points)
        if (not area.is_valid or len(land.query(area,predicate='intersects'))
                or any(area.intersects(other) for other in added)):
            continue
        states = [name for name,parts in borders.items() if any(p.covers(area) for p in parts)]
        if len(states)!=1 or states[0] not in group['states']:
            continue
        for layer in (group['coast'],group['india'],group['states'][states[0]]):
            layer.append(points.copy())
        added.append(area)


def under_bridges(folder, gaps, dry, lakes):
    mask = dry.difference(lakes)
    # Search only where radar separates inland water from open sea
    # at the same route. A causeway can be real.
    coast = STRtree([p.boundary for p in get_parts(dry)])
    inland = STRtree(get_parts(lakes))
    near = [gap for gap in gaps if gap.length>.009
            and len(coast.query(gap,predicate='dwithin',distance=.005))
            and len(inland.query(gap,predicate='dwithin',distance=.005))]
    islands = []
    if not near:
        return mask,islands
    paths = STRtree(near)
    for network in bridges.survey(folder,near).values():
        for deck in network.geometries:
            if deck.length<.003:
                continue
            match = bridges.match(deck,paths)
            if match and match[0]>=90:
                _,gap = match
                bounds,observed = worldcover.along(folder,gap)
                opening = bridge_opening(dry,lakes,deck,gap,bounds,observed)
                if opening:
                    channel,approach = opening
                    islands.extend(channel_islands(channel,mask,observed))
                    mask = mask.difference(channel).union(approach)
    return mask,islands


def bay_islands(folder, bay, mask):
    # The radar outline can span several smaller islands. Use the
    # finer dry outlines where both surveys agree on most of the land.
    if bay.is_empty:
        return
    for radar in get_parts(mask):
        if radar.area<=.000001 or not bay.contains_properly(radar):
            continue
        bounds,water = worldcover.coverage(folder,radar.buffer(.002))
        islands = []
        for dry in get_parts(bounds.difference(water)):
            if dry.area<=.000001 or not bounds.contains_properly(dry):
                continue
            island = Polygon(dry.exterior).simplify(.00015)
            if bay.contains_properly(island) and island.intersection(radar).area>.5*island.area:
                islands.append(island)
        if sum(p.intersection(radar).area for p in islands)>.5*radar.area:
            yield from islands


def island_bridges(folder, gap, island, mask, water, protected):
    # One bank can hide a crossing. Follow the full route out of the
    # radar island and verify a distinct deck on each side.
    for i in protected.query(island,predicate='intersects'):
        route = protected.geometries[i]
        if not isinstance(route,LineString) or not route.buffer(1e-8).covers(gap):
            continue
        reach = route.intersection(island.buffer(.02))
        if not isinstance(reach.intersection(island),LineString):
            continue
        channels = [p for p in get_parts(reach.difference(mask))
                    if p.length>.001 and p.distance(island)<1e-8]
        if len(channels)!=2 or any(p.intersection(water).length<.8*p.length for p in channels):
            continue
        for network in bridges.survey(folder,channels).values():
            decks = [m[1] for p in channels if (m:=bridges.match(p,network)) and m[0]>=90]
            if len(decks)==2 and decks[0].disjoint(decks[1]):
                return i,union_all(decks).buffer(.0005)


def island_banks(shore, edges, island, paired):
    candidates = sections.crossings if paired else sections.stretches
    for a,b,arc in candidates(shore,edges):
        if b>shore.length or not .0005<arc.distance(island)<.03:
            continue
        if not substring(shore,a,b).intersects(island):
            continue
        if paired:
            source = edges.geometries[edges.nearest(arc.interpolate(.5,normalized=True))]
            patches = inlet_patches(shore,source,a,b)
            if not patches or len(patches)!=1:
                continue
            (a,b,arc), = patches
        bank = arc.simplify(.00015)
        if bank.is_simple and bank.distance(island)>.0005:
            yield bank,changed_area(substring(shore,a,b),bank)


def crossing_islands(folder, group, gaps, frame, mask, edges, borders, protected):
    """Recover the dry interval between two water crossings on one route."""
    islands = STRtree([p for p in get_parts(mask) if p.area and frame.contains_properly(p)])
    for gap in gaps:
        if gap.length<.004:
            continue
        for j in islands.query(gap,predicate='intersects'):
            radar = islands.geometries[j]
            if gap.intersection(radar).length<.002:
                continue
            bounds,water = worldcover.coverage(folder,radar.buffer(.002))
            pair = None
            if any(radar.distance(Point(gap.coords[k]))<.001 for k in (0,-1)):
                pair = island_bridges(folder,gap,radar,mask,water,protected)
                if not pair:
                    continue
                # A road deck can join the dry pixels to the mainland.
                # Confine the finer outline to the independent survey.
                dry = [p for p in get_parts(set_precision(radar.difference(water),.0001))
                       if p.area>.000001 and p.intersection(gap).length>.002]
            else:
                dry = [p for p in get_parts(bounds.difference(water))
                       if bounds.contains_properly(p) and p.intersection(radar).area>.75*radar.area]
            if len(dry)!=1:
                continue
            island = Polygon(dry[0].exterior).simplify(.00015)
            if (island.intersection(radar).area<.9*island.area
                    or island.intersection(gap).length<.002):
                continue
            # Use the same grid as the three finished layers.
            plate = Polygon([(round(x*10000)/10,round(y*10000)/10) for x,y in island.exterior.coords])
            if not plate.is_valid:
                continue
            polygons = (Polygon(r) for r in group['coast'] if len(r)>3)
            land = [p for p in polygons if p.intersects(plate)]
            if not land:
                add_islands(group,borders,[island])
                continue
            if len(land)!=1 or land[0].intersection(plate).area>.2*plate.area:
                continue
            # A misplaced bank may cover one tip. Retrace only the
            # part corroborated as water and insert both outlines together.
            owners = [s for s,parts in borders.items() if any(p.covers(plate) for p in parts)]
            if len(owners)!=1:
                continue
            mainland = Polygon([(x/1000,y/1000) for x,y in land[0].exterior.coords])
            shore = mainland.exterior
            overlap = mainland.intersection(island)
            for bank,cut in island_banks(shore,edges,island,pair):
                if not cut.area or overlap.difference(cut).area>1e-10:
                    continue
                touched = protected.query(cut,predicate='intersects')
                if len(touched):
                    if not pair or list(touched)!=[pair[0]]:
                        continue
                    crossing = protected.geometries[pair[0]].intersection(cut)
                    if crossing.difference(pair[1]).length>.0005:
                        continue
                area,seen = worldcover.coverage(folder,cut)
                # Count only former mainland confirmed as water. A
                # winding bank can also regain ground around a bend.
                if (area.buffer(1e-8).covers(cut)
                        and cut.intersection(mainland).intersection(seen).area>.8*cut.area
                        and splice_plate(group,[bank],[island],owner=owners[0])):
                    # The route can cross just one of several islands
                    # uncovered when the bank moves inland.
                    add_islands(group,borders,list(bay_islands(folder,cut,mask)))
                    break


def plate_shores(folder, group, routes, rivers, cached, displaced=(), borders=None, sites=()):
    """Keep the land mask, national border and state washes on the same shore."""
    def degrees(ring):
        return [(x/1000,y/1000) for x,y in ring]

    islands = [Polygon(degrees(r)) for r in group['india']]
    home = STRtree([p if p.is_valid else p.buffer(0) for p in islands])
    sea = STRtree([LineString(degrees(r)) for r in group['coast'] if len(r)>1])
    gaps = []
    for route in routes:
        for i in home.query(route,predicate='intersects'):
            gap = route.difference(home.geometries[i])
            gaps.extend(p for p in get_parts(gap) if .001<p.length<.25 and
                        len(sea.query(p,predicate='dwithin',distance=.001)))
    names = survey.radar_tiles(folder,[p.buffer(.02) for p in [*gaps,*displaced]],cached)
    if not names:
        return
    frame,water = masks(folder,tuple(names))
    dry = union_all([survey.tile(folder,n,'BA040') for n in names])
    mask,offshore = under_bridges(folder,gaps,dry,water)
    edges = survey.shore_parts(mask,names)
    # A crossing may include both a real bridge and an approach on
    # surveyed land. Measure each continuous dry stretch separately.
    # Check both errors together. A displaced route can lie on an
    # equally displaced headland, invisible to a land-containment test.
    targets = STRtree([q for p in gaps for q in get_parts(p.intersection(mask)) if q.length]
                      + list(displaced))
    # Shorter crossings can be genuine bridges or small offsets between
    # surveys. Require dry ground beyond the simplification tolerance
    # around the entire crossing, not just one of its approaches.
    short = STRtree([p for p in gaps if p.length<=.009 and mask.covers(p.buffer(.0005))])
    tips = STRtree([Point(p) for r in rivers for p in degrees([r[0],r[-1]])])
    roads = STRtree(routes)
    # An island hidden inside the mainland is a long detour between
    # two close ties. Check these separately from estuary corrections.
    if displaced:
        coast = survey.shore_parts(dry,names)
        land = STRtree([Polygon(p) for p in coast.geometries if p.is_ring])
        for ring in list(group['india']):
            shore = LineString(degrees(ring))
            if not len(targets.query(shore,predicate='dwithin',distance=.035)):
                continue
            for a,b,trace in sections.crossings(shore,coast):
                if b>shore.length or not 3*trace.length<=b-a<=1.6:
                    continue
                old = substring(shore,a,b)
                spur = Polygon([*trace.coords,*list(old.coords)[-2:0:-1]])
                if not spur.is_valid or not survey.gains_approach(spur,targets):
                    continue
                island = bridged_island(spur,trace,land,roads,tips,home)
                if island:
                    splice_plate(group,[trace.simplify(.00015)],[island])
                    break
    for ring in list(group['india']):
        shore = LineString(degrees(ring))
        if not len(targets.query(shore,predicate='dwithin',distance=.035 if displaced else .001)):
            continue
        for a,b,trace in inlet_crossings(shore,edges):
            old = substring(shore,a,b)
            area = Polygon([*trace.coords,*list(old.coords)[-2:0:-1]])
            if not area.is_valid:
                continue
            if not survey.gains_approach(area,targets) and not any(
                    short.geometries[j].difference(area).length<1e-8 for j in short.query(area)):
                continue
            source = edges.geometries[edges.nearest(trace.interpolate(.5,normalized=True))]
            patches = inlet_patches(shore,source,a,b)
            if not patches:
                continue
            arcs = [arc.simplify(.00042) for _,_,arc in patches]
            if any(not arc.is_simple or arc.length>1.6 for arc in arcs):
                continue
            if len(arcs)==2 and arcs[0].intersects(arcs[1]):
                continue
            # An area swept by both banks remains dry. Check only land
            # that actually changes sides in the complete revision.
            edits = Polygon()
            for (u,v,_),arc in zip(patches,arcs):
                old = substring(shore,u,v)
                edits = edits.symmetric_difference(changed_area(old,arc))
            # A railway across a real channel can gain a short bridge.
            # Require a net improvement on every affected route.
            removed = edits.difference(mask)
            added = edits.intersection(mask)
            if any(r.intersection(removed).length-r.intersection(added).length>.0005 for r in
                   roads.geometries[roads.query(removed,predicate='intersects')]):
                continue
            # An inlet can cut through the old mainland and leave
            # islands between its arms. Keep the enclosed land too.
            islands = [p for p in get_parts(mask) if p.area>.000001 and edits.contains(p)
                       and len(home.query(p,predicate='within'))==1]
            contacts = tips.query(edits,predicate='dwithin',distance=.001)
            if not len(contacts):
                if splice_plate(group,arcs,islands) and borders:
                    # Between the two banks, water outside the old
                    # mainland can still contain uncharted islands.
                    bay = build_area(node(edits.boundary)).difference(edits)
                    offshore.extend(bay_islands(folder,bay,mask))
            elif len(contacts)==1 and len(arcs)==1 and not islands:
                change = plate_outlet(folder,rivers,contacts[0],shore,arcs[0],added)
                if change:
                    edge,river,updated = change
                    if splice_plate(group,[edge],[]):
                        river[:] = updated
    add_islands(group,borders,offshore)
    if borders:
        protected = STRtree([*routes,*sites,*(LineString(degrees(r)) for r in rivers if len(r)>1)])
        crossing_islands(folder,group,gaps,frame,mask,edges,borders,protected)


def splice_plate(group,arcs,islands,*,owner=None,neighbour=False):
    def coords(path):
        return [(round(x*10000)/10,round(y*10000)/10) for x,y in path.coords]

    lines = [LineString(coords(arc)) for arc in arcs]
    # All copies must agree on every tie before either bank moves.
    ties = [Point(line.coords[end]) for line in lines for end in (0,-1)]

    def matches(r):
        if len(r)<3:
            return False
        path = LineString(r)
        return all(path.distance(p)<.2 for p in ties)

    if neighbour:
        layers = group['coast'],group['countries']
    else:
        states = [state for state in group['states'].values() if any(matches(r) for r in state)]
        if len(states)!=1 or owner and states[0] is not group['states'].get(owner):
            return
        layers = group['coast'],group['india'],states[0]
    changes = []
    for layer in layers:
        candidates = [i for i,r in enumerate(layer) if matches(r)]
        if len(candidates)!=1:
            return
        i, = candidates
        revised = [layer[i]]
        for line in lines:
            path = LineString(revised[0])
            if any(path.distance(Point(line.coords[end]))>=.2 for end in (0,-1)):
                return
            survey.splice(revised,line,1000)
        if LineString(layer[i]).is_simple and not LineString(revised[0]).is_simple:
            return
        changes.append((layer,i,revised[0]))
    for layer,i,ring in changes:
        layer[i] = ring
        layer.extend(coords(p.exterior.simplify(.00015)) for p in islands)
    return True
