"""Restore selected USGS/NGA SWBD 2.1 islands, shores and reservoirs.
https://doi.org/10.5066/F79G5K8R. Each survey.json row gives the feature,
a review label, source tiles, a point identifying the survey polygon and,
for a coastal arc, the two crossings with the base drawing. These points
select shapes only. Gazetteer coordinates are never moved.
"""
from functools import lru_cache
from math import cos, floor, hypot, radians
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np
import shapefile
from shapely import (LineString, MultiLineString, Point, Polygon, box, build_area,
                     get_parts, is_ccw, line_merge, linestrings, node, set_precision, STRtree, union_all)
from shapely.ops import substring

from river_order import connections
import shore
import big_coast
import shared_islands
import coastal_sections
from coastal_sections import grid, polygon, vertex


def metres(lat):
    return 111195*cos(radians(lat)),111195


def radar_bank(line):
    """Soften one-cell steps without moving either end of an open bank."""
    xy = np.asarray(line.segmentize(1/3600).coords)
    if line.is_closed:
        xy = xy[:-1]
        for _ in range(3):
            xy = (np.roll(xy,1,axis=0) + 2*xy + np.roll(xy,-1,axis=0))/4
        return np.vstack((xy,xy[0]))
    for _ in range(3):
        xy[1:-1] = (xy[:-2] + 2*xy[1:-1] + xy[2:])/4
    return xy


def distance(a,b):
    x,y = metres((a[1]+b[1])/2)
    return hypot(x*(a[0]-b[0]),y*(a[1]-b[1]))


def length(path):
    return sum(distance(a,b) for a,b in zip(path,path[1:]))


def tile_bounds(name):
    x,y = int(name[1:4]), int(name[5:7])*(-1 if name[4]=='s' else 1)
    if name.startswith("w"):
        x = -x
    return box(x,y,x+1,y+1)


@lru_cache(None)
def tile(folder, name, code):
    path = shore.swbd_archive(folder,name)
    water = []
    with shapefile.Reader(str(path)) as src:
        for row in src.iterShapeRecords():
            if row.record[0] != code:
                continue
            q = row.shape.points
            cuts = list(row.shape.parts)+[len(q)]
            rings = MultiLineString([q[a:b] for a,b in zip(cuts,cuts[1:])])
            # Split self-crossings before assembling holes. Otherwise some
            # tiles invert the ocean and islands (e.g. the Gilis).
            water.append(set_precision(build_area(node(rings)),1e-7))
    body = union_all(water)
    return tile_bounds(name).difference(body) if code=='BA040' else body


def water_hits(tree, tiles, folder):
    # Collect the polygons touching each feature before clipping. A tile
    # edge through the middle of a channel is not a bank.
    wet = {}
    for name,bounds in tiles.items():
        if not len(tree.query(bounds,predicate='intersects')):
            continue
        for code in ('BA040','BH080','BH140'):
            shape = tile(folder,name,code)
            if code=='BA040':
                shape = bounds.difference(shape)
            for body in get_parts(shape):
                for i in tree.query(body,predicate='intersects'):
                    wet.setdefault(i,[]).append(body)
    for i in sorted(wet):
        yield i,union_all(wet[i])


def features(folder, volume):
    data = json.loads(Path(__file__).with_suffix('.json').read_text())
    for kind,name,tiles,x,y,ends in data[volume]:
        code = 'BH080' if kind in ('lake','lagoon','inlet') else 'BA040'
        pieces = union_all([tile(folder,t,code) for t in tiles])
        if kind in ('delta','estuary'):
            # SWBD classifies the channels separating delta islands as
            # rivers (BH140), so the ocean mask alone joins them to land.
            pieces = pieces.difference(union_all([tile(folder,t,'BH140') for t in tiles]))
            kind = 'Andhra Pradesh' if kind=='delta' else 'arc'
        point = Point(x,y)
        shape = min(get_parts(pieces),key=point.distance)
        if kind in ('arc','inlet'):
            # Follow the surveyed shore between the two real crossings.
            # A clipped tile edge must never become part of the map.
            bank = shape.exterior
            a,b = Point(ends[:2]),Point(ends[2:])
            u,v = bank.project(a),bank.project(b)
            if u>v:
                u,v,a,b = v,u,b,a
            line = substring(bank,u,v)
            if line.distance(point)>.0005:
                line = LineString([*substring(bank,v,bank.length).coords[:-1],*substring(bank,0,u).coords])
                a,b = b,a
            if line.length>1.6 or line.distance(point)>.0005:
                raise ValueError('Review coastal crossings at '+name)
            shape = LineString([(a.x,a.y),*list(line.coords)[1:-1],(b.x,b.y)])
        elif not shape.contains(point):
            raise ValueError('No survey polygon for '+name)
        elif kind not in ('lake','lagoon'):
            shape = Polygon(shape.exterior)
        yield kind,name,shape.simplify(.00065 if volume=='india' else .00042)

    # Small and very small island outlines from USGS Global Islands (2014
    # Landsat composites), https://www.usgs.gov/publications/global-islands
    # Selected from the Global_Islands service, layers 1 and 2, in WGS84.
    for kind,name,ring in data['islets'].get(volume,[]):
        yield kind,name,Polygon(ring)

    # BIG Rupabumi Indonesia, coastline (layer 21). Use the surveyed
    # port edges and reclaimed shores where the older SWBD mask differs.
    # https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer/21
    if volume=='indonesia':
        shores = STRtree(big_coast.coastlines(folder))
        for name,ends in data['coastalArcs'][volume]:
            a,b = Point(ends[:2]),Point(ends[2:])
            line = shores.geometries[shores.nearest(a)]
            # Survey simplification can move each tie by up to .00015°.
            arc = substring(line,line.project(a),line.project(b))
            if max(line.distance(a),line.distance(b))>.00016 or arc.length>1.6:
                raise ValueError('Review BIG shoreline at '+name)
            # A bend closer than this to the tie can double back over it.
            middle = [p for p in arc.coords if min(a.distance(Point(p)),b.distance(Point(p)))>.00016]
            yield 'arc',name,LineString([a,*middle,b])


def splice(rings, arc, unit):
    # Both crossings must be on the same original ring. Keep the
    # remainder of that ring intact, including any river junctions.
    a,b = Point(arc.coords[0]),Point(arc.coords[-1])
    for i,ring in enumerate(rings):
        if len(ring)<3:
            continue
        old = LineString(ring)
        if max(old.distance(a),old.distance(b))>.0002*unit:
            continue
        u,v = old.project(a),old.project(b)
        if u>v:
            u,v,arc = v,u,arc.reverse()
        # The surveyed section may pass the first vertex (Buru) or span
        # more than half an island (Rupat). Compare the two old shores
        # with the survey at their midpoints before choosing what to keep.
        mid = (u+v)/2
        direct = old.interpolate(mid)
        across = old.interpolate((mid+old.length/2)%old.length)
        if arc.distance(direct)<arc.distance(across):
            rings[i] = [*substring(old,0,u).coords[:-1],*arc.coords,*substring(old,v,old.length).coords[1:]]
        else:
            rings[i] = [arc.coords[0],*substring(old,u,v).coords[1:-1],*arc.reverse().coords]
        rings[i] = [p for j,p in enumerate(rings[i]) if not j or p!=rings[i][j-1]]
        if unit==100000:
            rings[i] = [(round(x),round(y)) for x,y in rings[i]]
        return i
    raise ValueError('No land outline at '+str(a))


def chart(folder, rings, volume='indonesia', connections=()):
    protected = set()
    for i,line in connections:
        if splice(rings,LineString(grid(line)),100000)!=i:
            raise ValueError('Ambiguous coastal contact at '+str(line.coords[0]))
        protected.add(i)
    for kind,name,shape in features(folder,volume):
        if kind=='arc':
            protected.add(splice(rings,LineString(grid(shape)),100000))
            continue
        if kind!='island':
            raise ValueError('Unknown coastal feature at '+name)
        protected.add(len(rings))
        rings.append(grid(shape.exterior))

    for i,ring in enumerate(rings):
        if not Polygon(ring).is_valid:
            raise ValueError(f'Invalid shoreline {i}')
    return protected


def chart_rows(file, key):
    text = Path('indonesia',file+'.js').read_text()
    rows,_ = json.JSONDecoder().raw_decode(text.split('const '+key+'=')[1])
    return rows


def chart_places(sites):
    for site in sites:
        yield Point(site['lon'],site['lat']),'monument'
    for file,keys in [('monuments',['cities']),('detail',['detailTowns','detailPeaks']),
                      ('landmarks',['chartLandmarks','localLandmarks'])]:
        for key in keys:
            for _,x,y,*meta in chart_rows(file,key):
                yield Point(x,y),meta[0] if file=='landmarks' else 'town'


def chart_points(sites):
    """Index the anchors before any offsets for type or symbols."""
    land,water = [],[]
    for point,kind in chart_places(sites):
        (water if kind in ('anchorage','bay','reef') else land).append(point)
    return STRtree(land),STRtree(water)


def gains_approach(extra, roads):
    return any(r.intersection(extra).length>.009 for r in
               roads.geometries[roads.query(extra,predicate='intersects')])


def island_outline(island, original, land, water, roads, tips, radar):
    # Keep towns on land and harbours at sea. Do not lose an existing
    # approach road to a discrepancy between the surveys.
    sources = island if original is None else island.union(original)
    dry = set(land.query(sources,predicate='contains'))
    if dry-set(land.query(island,predicate='covers')):
        return
    marine = water.query(island,predicate='contains')
    if len(marine):
        # The port symbol may be just inland on both surveys. Consider
        # another simplification only to recover a missing approach road.
        if original is None or len(marine)!=1:
            return
        if not gains_approach(island.difference(original),roads):
            return
        point = water.geometries[marine[0]]
        if island.exterior.distance(point)>.00042:
            return
        simplified = coastal_sections.harbour_chord(island,point)
        if simplified is None:
            # A broader bend may already preserve the port at chart scale.
            simplified = island.simplify(.001)
            if simplified.covers(point):
                return
        island = simplified
    # The source is generalised to .00015 degrees. Keep that precision
    # beside coastal settlements and surveyed river mouths.
    coastal = land.geometries[land.query(island.exterior,predicate='dwithin',distance=.00015)]
    outlets = tips.geometries[tips.query(island.exterior,predicate='dwithin',distance=.0002)]
    required = []
    for j in roads.query(sources,predicate='intersects'):
        line = roads.geometries[j]
        inside = line.intersection(island)
        if original is not None and line.intersection(original).length>inside.length+.0005:
            return
        required.append(inside)

    # A road skirting a bay may need a few extra bends. Keep the rest
    # of the island at the ordinary tolerance and refine only near misses.
    near = []
    # Give islets below the base map's area threshold the same detail
    # whether a town falls just offshore or on the island itself.
    offshore = original is None and not dry and not required
    if original is None and not required and island.area<.00055:
        errors = (.0003,.00015,0)
    elif radar or offshore or any(not island.covers(p) for p in coastal):
        errors = (.00042,.00015,0)
    else:
        errors = (.0015,.0007,.0003,.00015,0)
    for error in errors:
        if near:
            zone = union_all(near).buffer(.003)
            shore = island.exterior
            parts = [part.simplify(tolerance) for section,tolerance in
                     [(shore.difference(zone),errors[0]),(shore.intersection(zone),error)]
                     for part in get_parts(section) if part.length]
            line = line_merge(MultiLineString(parts))
            if not line.is_ring:
                continue
        else:
            line = island.simplify(error).exterior
        # BIG traces islands in both directions. The chart expects
        # clockwise exteriors so the watercolour wash falls inland.
        ring = grid(line.reverse() if is_ccw(line) else line)
        outline = polygon(ring)
        if not outline.is_valid or abs(outline.area-island.area)>.1*island.area:
            continue
        lost = dry-set(land.query(outline,predicate='contains'))
        misses = [land.geometries[j] for j in lost]
        misses.extend(water.geometries[j] for j in water.query(outline,predicate='contains'))
        misses.extend(p for p in coastal if p.distance(outline)>.00015)
        misses.extend(p for p in outlets if p.distance(outline.exterior)>.0002)
        # About 55 m of tolerance per road for rounding and generalisation.
        misses.extend(gap for road in required if (gap:=road.difference(outline)).length>.0005)
        if not misses:
            return ring
        near.extend(misses)


def nearby_islands(shores, land, chart):
    # A gazetteer point may fall just beyond a small island. Only use
    # the closest survey line, within about 1 km and closer than any
    # existing land. Never move the point or bridge an open coast.
    selected = set()
    for point in land.geometries:
        if len(chart.query(point,predicate='within')):
            continue
        hits,distance = shores.query_nearest(point,max_distance=.01,return_distance=True)
        if len(hits)!=1 or not shores.geometries[hits[0]].is_ring:
            continue
        if not len(chart.query(point,predicate='dwithin',distance=distance[0])):
            selected.add(hits[0])
    return selected


class IslandSurvey(NamedTuple):
    outline: Polygon
    nearby: bool = False
    radar: bool = False


def island_surveys(shores, secondary, land, roads, drawing, mapped):
    # The radar mosaic is already joined across tiles and stripped of
    # artificial borders. Only complete rings can supply a whole island.
    # Adding distant tiles can rotate a ring's first vertex, changing
    # which bends survive simplification. Start at a stable vertex.
    radar = [Polygon(line).normalize() for line in secondary.geometries if line.is_ring]
    index = STRtree(radar)
    for line in shores.geometries:
        if line.is_ring:
            island = Polygon(line)
            # Compare the two outlines before accepting a whole island
            # where a road crosses the preferred shoreline.
            if len(roads.query(line,predicate='intersects')):
                for j in index.query(island,predicate='intersects'):
                    candidate = radar[j]
                    if island.intersection(candidate).area<.5*max(island.area,candidate.area):
                        continue
                    if coastal_sections.improves_roads(island,island,candidate,roads,drawing):
                        yield IslandSurvey(candidate,radar=True)
            yield IslandSurvey(island)
        elif line.is_closed:
            for part in get_parts(build_area(node(line))):
                if part.area:
                    yield IslandSurvey(Polygon(part.exterior))
    for island in radar:
        yield IslandSurvey(island,radar=True)

    # Prefer a source containing the anchor over a nearby island.
    combined = STRtree([*shores.geometries,*secondary.geometries])
    for i in sorted(nearby_islands(combined,land,mapped)):
        island = Polygon(combined.geometries[i])
        secondary_source = i>=len(shores.geometries)
        yield IslandSurvey(island.normalize() if secondary_source else island,nearby=True,radar=secondary_source)

    # A single isolated dot can misrepresent a whole island group.
    # Within about 1 km include substantial neighbours even if a
    # smaller rock is closest. Where the surrounding 10 km is blank,
    # show the group at that scale, down to about 0.1 square km.
    context = set()
    for point in land.geometries:
        if len(mapped.query(point,predicate='dwithin',distance=.01)):
            continue
        nearby = shores.query(point,predicate='dwithin',distance=.01)
        if not len(nearby):
            continue
        # Use the extent of a small unmapped island. Moving a settlement
        # inland should not erase the surrounding group when its far
        # shore still lies in a blank part of the map.
        focus = point
        for j in nearby:
            line = shores.geometries[j]
            if not line.is_ring:
                continue
            island = Polygon(line)
            if island.covers(point) and not len(mapped.query(island,predicate='dwithin',distance=.01)):
                focus = line
                break
        isolated = not len(mapped.query(point,predicate='dwithin',distance=.1))
        if not isolated and focus is not point:
            isolated = any(not len(mapped.query(Point(xy),predicate='dwithin',distance=.1))
                           for xy in focus.coords)
        for j in shores.query(focus,predicate='dwithin',distance=.1 if isolated else .01):
            line = shores.geometries[j]
            if line.is_ring and Polygon(line).area>=(.00001 if isolated else .00004):
                context.add(j)
    for j in sorted(context):
        yield IslandSurvey(Polygon(shores.geometries[j]),nearby=True)


def radar_cells(crossings):
    tiles = set()
    for line in crossings:
        west,south,east,north = map(floor,line.bounds)
        # A point on a seam can be inside a lake only after the two
        # halves have been joined. Include every touching tile.
        point = isinstance(line,Point)
        if point and line.x==west:
            west -= 1
        if point and line.y==south:
            south -= 1
        for x in range(west,east+1):
            for y in range(south,north+1):
                if point or line.intersects(box(x,y,x+1,y+1)):
                    tiles.add(f"{'w' if x<0 else 'e'}{abs(x):03}{'s' if y<0 else 'n'}{abs(y):02}")
    return tiles


def tiles(folder, cells, cached_only):
    """Find SWBD cells across regions. The last letter varies even between neighbours."""
    if not cells:
        return []
    def available():
        return sorted(f.stem for f in folder.glob('*.zip') if f.stem[:-1] in cells)
    names = available()
    missing = cells-{n[:-1] for n in names}
    if missing and not cached_only:
        shore.fetch_tiles(folder,missing)
        names = available()
    return names


def radar_tiles(folder, crossings, cached_only):
    cells = radar_cells(crossings)
    names = tiles(folder,cells,cached_only)
    missing = cells-{n[:-1] for n in names}
    if missing:
        print('No comparison tiles available:',*sorted(missing))
    return names


def shore_parts(land, tiles):
    if land.is_empty:
        return STRtree([])
    # Never draw the straight edge of a clipped tile as a shoreline.
    edges = union_all([tile_bounds(t) for t in tiles]).boundary
    # At some tile seams a thin hole touches the coast. Merging the
    # entire boundary there splits the real shoreline into fragments.
    return STRtree([part for island in get_parts(land)
                    for part in get_parts(line_merge(island.exterior.difference(edges)))])


def radar_shores(folder, crossings, cached_only):
    tiles = radar_tiles(folder,crossings,cached_only)
    mask = union_all([tile(folder,t,'BA040') for t in tiles])
    return shore_parts(mask,tiles)


def restore_estuaries(folder, rings, shores, banks, land, water, roads, drawing, tips,
                      fixed, neighbours, cached_only):
    """Replace both banks together, only where a real channel improves the chart."""
    channels = STRtree(list(map(polygon,banks)))
    updated = set()
    for i,ring in enumerate(rings):
        island = polygon(ring)
        spans = list(coastal_sections.inlet_spans(island,shores,channels))
        if not spans:
            continue
        tiles = radar_tiles(folder,spans,cached_only)
        river = union_all([tile(folder,t,'BH140') for t in tiles])
        if river.is_empty:
            continue
        # BA040 stops at the sea. Subtract BH140 to trace the river
        # inland without extending a closed coastal stroke across it.
        mask = union_all([tile(folder,t,'BA040') for t in tiles])
        sea = shore_parts(mask,tiles)
        ground = mask.difference(river)
        banks_index = shore_parts(ground,tiles)
        # The two surveys can cross the chart in different places.
        # Compare their spans along the old shore, including at its seam.
        shore = island.exterior
        centres = [shore.project(span.interpolate(.5,normalized=True)) for span in spans]
        for a,b,mouth in coastal_sections.crossings(shore,sea):
            if not .0001<b-a<=1.6 or not any((x-a)%shore.length<=b-a for x in centres):
                continue
            pair = coastal_sections.estuary_banks(island,mouth,banks_index,river)
            if not pair:
                continue
            trial = [rings[i]]
            for bank in pair:
                splice(trial,LineString(grid(bank)),100000)
            candidate = polygon(trial[0])
            if not candidate.is_valid or fixed.intersection(rings[i]).difference(trial[0]):
                continue
            current = polygon(rings[i])
            lost = current.difference(candidate)
            gained = candidate.difference(current)
            if any(len(t.query(lost,predicate='intersects')) for t in (land,tips)):
                continue
            # Rounding a crossing can move a road contact by one
            # diagonal step on the chart grid.
            if any(t.geometries[j].intersection(lost).length>.000015
                   for t in (roads,drawing) for j in t.query(lost,predicate='intersects')):
                continue
            if any(len(t.query(gained,predicate='intersects')) for t in (water,tips,neighbours)):
                continue
            if any(j!=i and gained.intersects(polygon(other)) for j,other in enumerate(rings)):
                continue
            if len(land.query(gained,predicate='contains')) or any(
                    roads.geometries[j].intersection(gained).length>.0005
                    for j in roads.query(gained,predicate='intersects')):
                rings[i] = trial[0]
                updated.add(i)
        # Inland of the paired banks the chart can retain a blunt end
        # to the inlet. Follow the surveyed river around any dry bend.
        shore = polygon(rings[i]).exterior
        options = list(coastal_sections.inland_banks(shore,banks_index,ground,land,water,roads,tips))
        if options:
            others = STRtree([*neighbours.geometries,*(polygon(r) for j,r in enumerate(rings) if j!=i)])
            fit = coastal_sections.fit(shore,options,fixed.intersection(rings[i]),others,roads)
            if fit:
                rings[i] = fit[0]
                updated.add(i)
    return updated


def crosses_shore(course, sections):
    """Prefer an already selected shore if it can trim the last reach."""
    if len(course)<2:
        return False
    reach = LineString(course[-2:])
    hits = sections.query(reach,predicate='intersects')
    if len(hits)!=1:
        return False
    cut = reach.intersection(sections.geometries[hits[0]])
    # A cut within one diagonal grid step of the previous vertex
    # could erase the last segment when the shoreline is rounded.
    return (cut.geom_type=='Point' and cut.distance(Point(course[-1]))<=.003
            and cut.distance(Point(course[-2]))>.000015)


def refine_coasts(folder, rings, neighbours, protected, links, sites, rivers, banks, fixed,
                  drawing, cached_only):
    """Resolve required contacts, then match islands and individual shores."""
    land,water = chart_points(sites)
    roads = STRtree(links)
    base = list(map(polygon,rings))
    shores = STRtree(big_coast.coastlines(folder))
    other = STRtree(list(map(polygon,neighbours)))

    # Use the mapped end of a reviewed river, not the superseded tip
    # from the generalised river network, when testing its approach.
    data = json.loads(Path(__file__).with_suffix('.json').read_text())
    mouths = {vertex(old):Point(course[-1]) for _,old,_,course in data['mouths']}
    reaches = endpoints(rivers)
    terminal = {p:Point(p[0]/100000,p[1]/100000)
                for p,ends in reaches.items() if len(ends)==1}
    # Only sea ends of the old chart can be stranded by additional land.
    original = STRtree(base)
    approaches = {}
    for key,tip in terminal.items():
        if key in mouths or len(original.query(tip,predicate='covered_by')):
            continue
        line,end = reaches[key][0]
        x,y = line[1 if end==0 else -2]
        approaches[tip] = Point(x/100000,y/100000)
    tips = STRtree(list(terminal.values()))

    def radar(lines):
        return radar_shores(folder,lines,cached_only)

    drawing = STRtree(drawing)
    candidates,secondary = coastal_sections.discover(
        folder,base,shores,land,water,roads,tips,drawing,radar,approaches)
    # Keep a locally matched harbour edge within the national survey's
    # precision. Replacing the whole island can erase the approach roads.
    protected.update(i for i,line,_ in candidates
                     if len(water.query(line,predicate='dwithin',distance=.00015)))
    sections = STRtree([line for _,line,_ in candidates])
    contacts = [mouths[vertex(old)] for _,old,_,course in data['mouths']
                if not crosses_shore(course,sections)]
    outlets = contacts.copy()
    for _,ends in data['coastalArcs']['indonesia']:
        contacts.extend((Point(ends[:2]),Point(ends[2:])))
    terminal.update(mouths)
    connections = list(coastal_sections.contact_sections(
        base,shores,contacts,radar,
        land,water,roads,STRtree(list(terminal.values())),outlets))
    protected.update(chart(folder,rings,connections=connections))
    protected.update(restore_estuaries(folder,rings,shores,banks,land,water,roads,drawing,
                                        tips,fixed,other,cached_only))
    existing = STRtree(list(map(polygon,rings)))
    chosen = []
    updated = []
    mapped = STRtree([*existing.geometries,*other.geometries])
    for island,close,from_radar in island_surveys(shores,secondary,land,roads,drawing,mapped):
        if len(other.query(island,predicate='intersects')):
            continue
        hits = existing.query(island,predicate='intersects')
        original = None
        if not len(hits):
            if not (close or len(land.query(island,predicate='contains')) or
                    len(roads.query(island,predicate='intersects'))):
                continue
        elif len(hits)<=2 and not close:
            i = max(hits,key=lambda j:island.intersection(existing.geometries[j]).area)
            original = existing.geometries[i]
            if i in protected:
                continue
            # Require a stronger match when we also need to revise the
            # shore of a second island across a strait.
            minimum = 2/3 if len(hits)==2 else .5
            if island.intersection(original).area<minimum*max(island.area,original.area):
                continue
        else:
            continue
        outline = island_outline(island,original,land,water,roads,tips,from_radar)
        if not outline:
            continue
        candidate = polygon(outline)
        if len(other.query(candidate,predicate='intersects')):
            continue
        if any(j not in hits for j in existing.query(candidate,predicate='intersects')):
            continue
        if any(candidate.intersects(p) for p in chosen):
            continue
        if len(hits)==2:
            j, = (k for k in hits if k!=i)
            if j>=len(base):
                continue
            extra = candidate.difference(original)
            if not len(land.query(extra,predicate='contains')) and not gains_approach(extra,roads):
                continue
            # Keep the matching island and the shore across the strait
            # together. Neither replacement is safe on its own.
            obstacles = STRtree([*other.geometries,candidate,
                                  *(polygon(q) for k,q in enumerate(rings) if k not in hits)])
            blocked = fixed.intersection(rings[j])
            if j in protected:
                blocked.update(set(rings[j]).difference(grid(base[j].exterior)))
            opposite = polygon(rings[j])
            ties = [p for k,line,_ in candidates if k==j
                    for p in (Point(line.coords[0]),Point(line.coords[-1]))
                    if opposite.exterior.distance(p)<=.00001]
            for source in (shores,secondary):
                facing = coastal_sections.facing_shore(
                    opposite,candidate,source,blocked,obstacles,(land,roads,drawing,tips),ties)
                if facing:
                    break
            else:
                continue
            rings[j] = facing
            protected.add(j)
        updated.append(outline)
        if original is None:
            chosen.append(candidate)
            rings.append(outline)
        else:
            rings[i] = outline
            protected.add(i)

        # The pen in linework.js rounds bends by up to .0014 degrees.
        # Leave the two ends of a shore beside a settlement in place.
        shore = polygon(outline).exterior.coords
        edges = linestrings(list(zip(shore,shore[1:])))
        for j in land.query(edges,predicate='dwithin',distance=.0014)[0]:
            fixed.update(outline[j:j+2])
    changes = coastal_sections.refine(rings,other.geometries,candidates,fixed,roads)
    revised = STRtree([*changes,*(line for _,line in connections)])
    extend_outlets(rings,reaches,approaches,revised,fixed)
    updated.extend(shared_islands.reconcile(folder,rings,neighbours,secondary,shores,
                                            land,water,roads,drawing,tips,fixed))
    return updated,STRtree([LineString(grid(line)) for line in changes])


def extend_outlets(rings, reaches, approaches, revised, fixed):
    """Join a former sea end to a single newly surveyed shore."""
    chart_index = STRtree(list(map(polygon,rings)))
    for tip,previous in approaches.items():
        hits = revised.query(tip,predicate='dwithin',distance=.003)
        if len(hits)!=1:
            continue
        i = chart_index.nearest(tip)
        island = chart_index.geometries[i]
        if not island.contains(LineString([previous,tip])):
            continue
        mouth = coastal_sections.extension(island.exterior,tip,previous)
        if mouth is None or revised.geometries[hits[0]].distance(mouth)>.00001:
            continue
        river,end = reaches[vertex(tip.coords[0])][0]
        crossing = Point(mouth.x*100000,mouth.y*100000)
        river[end] = pin(rings[i],crossing,fixed)


def isolated(land, water, lines, *, coast_tolerance=.0002):
    """Find whole components with no visible outlet, in geographic degrees."""
    edges = STRtree([p.exterior for p in land.geometries])
    graph = connections(lines,.0002)
    unseen = set(range(len(lines.geometries)))
    while unseen:
        component = [unseen.pop()]
        drains = False
        for j in component:
            for k in graph[j] & unseen:
                unseen.remove(k)
                component.append(k)
            if not drains:
                line = lines.geometries[j]
                for xy in (line.coords[0],line.coords[-1]):
                    tip = Point(xy)
                    if (len(edges.query(tip,predicate='dwithin',distance=coast_tolerance)) or
                        len(water.query(tip,predicate='dwithin',distance=.0002)) or
                        not len(land.query(tip,predicate='within'))):
                        drains = True
                        break
        if not drains:
            yield component


def complete_outlets(coasts, banks, rivers, fixed, *, coast_tolerance=.0002):
    """Extend an isolated component only along a single clear approach to sea."""
    land = STRtree(list(map(polygon,coasts)))
    edges = STRtree([p.exterior for p in land.geometries])
    water = STRtree(list(map(polygon,banks)))
    lines = STRtree([LineString([(x/1e5,y/1e5) for x,y in line]) for line in rivers])
    for component in isolated(land,water,lines,coast_tolerance=coast_tolerance):
        possible = []
        for j in component:
            line = rivers[j]
            for end in (0,-1):
                key = line[end]
                tip = Point(key[0]/1e5,key[1]/1e5)
                if len(lines.query(tip,predicate='dwithin',distance=.0002))!=1:
                    continue
                hits = edges.query(tip,predicate='dwithin',distance=.003)
                if len(hits)!=1:
                    continue
                i, = hits
                prev = Point(lines.geometries[j].coords[1 if end==0 else -2])
                mouth = coastal_sections.extension(edges.geometries[i],tip,prev)
                if mouth is None:
                    continue
                tail = LineString([prev,mouth])
                if tail.difference(land.geometries[i]).length>1e-8:
                    continue
                if len(water.query(tail,predicate='intersects')):
                    continue
                if any(k!=j for k in lines.query(LineString([tip,mouth]),predicate='intersects')):
                    continue
                possible.append((i,line,end,mouth))
        if len(possible)==1:
            i,line,end,mouth = possible[0]
            line[end] = pin(coasts[i],Point(mouth.x*1e5,mouth.y*1e5),fixed)


def coastal_tails(islands, rivers, protected):
    """Stop at the first coastal bend when a terminal segment repeats the shore."""
    edges = STRtree([LineString(ring) for ring in islands])
    streams = STRtree([LineString(r) for r in rivers])
    barriers = STRtree(protected)
    for j,line in enumerate(rivers):
        for end in (0,-1):
            if len(line)<3:
                break
            a,b,c = line[:3] if end==0 else line[-1:-4:-1]
            # Independently rounded contours can fall on either side
            # of each other by one grid step, even over a long stretch.
            hits = edges.query(Point(a),predicate='dwithin',distance=1)
            if len(hits)!=1:
                continue
            i, = hits
            tail = LineString([a,b])
            edge = LineString(islands[i])
            if edge.distance(Point(b))>1:
                continue
            local = edge.intersection(tail.envelope.buffer(2))
            if not local.buffer(1).covers(tail):
                continue
            if (len(barriers.query(tail,predicate='dwithin',distance=1))
                    or set(streams.query(tail,predicate='dwithin',distance=1))!={j}
                    or set(edges.query(tail,predicate='dwithin',distance=1))!={i}):
                continue
            ring = islands[i].copy()
            pin(ring,Point(b),set(),tolerance=1)
            ground = Polygon(ring)
            if not ground.is_valid or not ground.contains(Point(c)) or not ground.covers(LineString([b,c])):
                continue
            islands[i][:] = ring
            line.pop(end)


def outlet(island, other, tip):
    # Only trim short overhangs (up to about 330 m). Leave ambiguous
    # channels and reaches ending inland for geographic review.
    shore = island.boundary
    distance = shore.distance(tip)
    if distance>300 or not island.contains(Point(other)):
        return
    # Allow a surveyed end just inland by the drawing's pixel tolerance.
    if island.covers(tip) and distance<=20:
        crossing = shore.interpolate(shore.project(tip))
        if LineString([other,crossing]).difference(island).length>1e-6:
            return
    else:
        crossing = shore.intersection(LineString([other,tip]))
    if crossing.geom_type=='Point' and not crossing.is_empty and crossing.distance(tip)<=300:
        return crossing


def trim_outlets(islands, rivers, fixed, sections=None, neighbours=(), banks=()):
    """Give a river end and the coast a common vertex that survives smoothing."""
    other_land = STRtree([Polygon(ring) for ring in neighbours])
    water = STRtree([Polygon(ring) for ring in banks])
    index = STRtree([Polygon(ring) for ring in islands])
    changed = set()
    for point,contacts in endpoints(rivers).items():
        if len(contacts)!=1:
            continue
        line,end = contacts[0]
        tip = Point(point)
        if len(water.query(tip,predicate='dwithin',distance=20)):
            continue
        if sections is not None and not len(sections.query(tip,predicate='dwithin',distance=300)):
            continue
        i = index.nearest(tip)
        if i is None:
            continue
        other = line[1 if end==0 else -2]
        crossing = outlet(index.geometries[i],other,tip)
        # A rounded mouth may already have split this edge slightly
        # off the indexed line. Intersect the river with the new bank.
        if crossing is not None and i in changed:
            crossing = outlet(Polygon(islands[i]),other,tip)
        if crossing is None or len(other_land.query(crossing,predicate='dwithin',distance=20)):
            continue
        if (round(crossing.x),round(crossing.y))!=other:
            line[end] = pin(islands[i],crossing,fixed)
            changed.add(i)


def pin(ring, crossing, fixed, tolerance=1e-6):
    mouth = round(crossing.x),round(crossing.y)
    if mouth not in ring:
        for j,(a,b) in enumerate(zip(ring,ring[1:])):
            if LineString([a,b]).distance(crossing)<=tolerance:
                ring.insert(j+1,mouth)
                break
        else:
            raise ValueError('Missing shoreline at '+str(mouth))
    fixed.add(mouth)
    return mouth


def endpoints(rivers):
    ends = {}
    for line in rivers:
        for end in (0,-1):
            ends.setdefault(line[end],[]).append((line,end))
    return ends


def connect(ends, name, old, trim, tail):
    matches = ends.get(old,[])
    if len(matches)!=1:
        raise ValueError('Review river endpoint near '+name)
    line,end = matches[0]
    if end==0:
        line[:trim] = reversed(tail)
    else:
        line[len(line)-trim:] = tail


def river_mouths(coasts, rivers, fixed, sections):
    """Tie each reviewed channel to a shared vertex in the coastal stroke."""
    # The World Bank lines were generalised against a different shore.
    # Follow water in ESA WorldCover 2021 and valleys in Copernicus DEM
    # GLO-30, checking drainage against HydroRIVERS v1.0 Australasia.
    # Each row identifies the area, old endpoint, number of terminal
    # vertices to replace and the downstream course to the surveyed shore.
    shore = STRtree([LineString(ring) for ring in coasts])
    reaches = endpoints(rivers)
    data = json.loads(Path(__file__).with_suffix('.json').read_text())
    for area, endpoint, trim, course in data['mouths']:
        tail = list(map(vertex,course))
        mouth = tail[-1]
        # Insert the anchor into the chosen surveyed segment before
        # smoothing. The two pens must agree even at overview scales.
        p = Point(mouth)
        i = shore.nearest(p)
        ring = coasts[i]
        # A new surveyed shore may cross the last reviewed segment.
        # Keep the upstream course and cut only at a single crossing.
        if len(tail)>1 and shore.geometries[i].distance(p)>1.5 and len(
                sections.query(p,predicate='dwithin',distance=300)):
            crossing = outlet(Polygon(ring),tail[-2],p)
            if crossing is not None:
                mouth = tail[-1] = round(crossing.x),round(crossing.y)
                p = Point(mouth)
        # Allow a diagonal grid step for independently rounded sources.
        pin(ring,p,fixed,1.5)
        connect(reaches,area,vertex(endpoint),trim,tail)


def plate_paths(data):
    """Decode the Indian plate's source paths in millidegrees."""
    if isinstance(data,dict):
        return {k:plate_paths(v) for k,v in data.items()}
    if isinstance(data,list):
        return [plate_paths(v) for v in data]
    return [[tuple(map(int,p.split(','))) for p in part.rstrip('Z').split()]
            for part in data.split('M')[1:]]


def plate(folder, group):
    def coords(line):
        return [(round(x*10000)/10,round(y*10000)/10) for x,y in line.coords]
    if 'lakePath' in group:
        for kind,name,shape in features(folder,'india'):
            if kind not in ('lake','lagoon'):
                continue
            lakes = group['lakePath']
            outline = coords(shape.exterior)
            if kind=='lagoon':
                lakes.append(outline)
            else:
                if not Polygon(lakes[int(name)]).intersects(Polygon(outline)):
                    raise ValueError('Review lake index '+name)
                lakes[int(name)] = outline
            lakes.extend(coords(r) for r in shape.interiors if Polygon(r).area>.000004)
        return
    # The old Lakshadweep group is both incomplete and displaced.
    # Replace it on the sea mask, national plate and state wash together.
    states = group['states']
    for rings in [group['coast'],group['india'],states['Lakshadweep']]:
        rings[:] = [r for r in rings if not all(71900<x<73900 and 8000<y<11950 for x,y in r)]
    for kind,name,shape in features(folder,'india'):
        if kind in ('lake','lagoon'):
            continue
        if kind=='arc':
            state = {'Mora':'Gujarat','Interu':'Andhra Pradesh','Vijayadurg':'Maharashtra',
                     'Umrat':'Gujarat','Sātpāra':'Odisha'}[name]
            for rings in [group['coast'],group['india'],states[state]]:
                splice(rings,LineString(coords(shape)),1000)
        else:
            for rings in [group['coast'],group['india'],states[kind]]:
                rings.append(coords(shape.exterior))


def bank_islands(features, banks):
    """Keep the surveyed islands inside broad channels."""
    holes = []
    for feature in features:
        for ring in feature['geometry']['rings']:
            poly = Polygon(ring)
            if poly.exterior.is_ccw:
                holes.append(poly)

    # A hole must fit wholly within its drawn parent after simplification.
    # Keep it in the same fill path, with the same reveal time.
    index = STRtree([Polygon(bank) for bank in banks])
    islands = {}
    for hole in holes:
        if hole.area<.00004 or not hole.is_valid:
            continue
        points = grid(hole.simplify(.0003).exterior)
        matches = index.query(Polygon(points),predicate='within')
        if len(matches)==1:
            islands.setdefault(int(matches[0]),[]).append(points)
    return islands


def revise(rings, changes):
    """Replace each directed arc between its two surveyed tie points."""
    changed = {}
    for name,coords in changes:
        arc = list(map(tuple,coords))
        a,b = arc[0],arc[-1]
        matches = [i for i,r in enumerate(rings) if a in r and b in r]
        if len(matches)!=1:
            raise ValueError('Review bank endpoints at '+name)
        i, = matches
        ring = rings[i][:-1]
        u,v = ring.index(a),ring.index(b)
        if u<v:
            ring[u:v+1] = arc
            ring.append(ring[0])
        else:
            # The arc passes the first vertex, or replaces the entire ring.
            ring = arc + ring[v+1:u+1]
        rings[i][:] = ring
        changed[i] = name
    # Test only once both sides of a moving channel have been replaced.
    for i,name in changed.items():
        if not Polygon(rings[i]).is_valid:
            raise ValueError('Review bank outline at '+name)
    return set(changed)


def waterways(folder, coasts, banks, islands, rivers):
    """Apply the reviewed shorelines after ranking the original network."""
    # banks.json uses the chart grid (1e-5 degrees, north positive).
    # Paired banks trace ESA WorldCover 2021 v200 water through each bend,
    # checked against USGS SWBD. Use the SWBD shores at all four estuaries
    # and the river survey at Malinau, Sesayap, Nanga Ela Hilir, Tideng Pale
    # and the confluence at Marabahan.
    data = json.loads(Path(__file__).with_name('banks.json').read_text())
    # Save each contact before changing the outlines. A new shore must
    # still meet the same end of the same river, even if its position moves.
    ends = endpoints(rivers)
    contacts = [(i,line,end) for i,bank in enumerate(banks)
                for point in set(bank) & ends.keys() for line,end in ends[point]]
    revise(coasts,data['shores'])
    changed = revise(banks,data['banks'])
    revise([ring for group in islands.values() for ring in group],data['islands'])

    for name,old,trim,course in data['joins']:
        connect(ends,name,tuple(old),trim,list(map(tuple,course)))

    for kind,name,lake in features(folder,'inland'):
        if kind=='inlet':
            changed.add(splice(banks,LineString(grid(lake)),100000))
            continue
        p = Point(vertex(lake.representative_point().coords[0]))
        i, = [j for j,bank in enumerate(banks) if Polygon(bank).contains(p)]
        bank = grid(lake.exterior)
        # Share an exact vertex with every tributary and outlet, even
        # after rounding and smoothing. Keep the longer Rawa Pening link.
        for contact in sorted(set(banks[i]) & ends.keys()):
            shore = LineString(bank)
            at = shore.project(Point(contact))
            join = tuple(round(x) for x in shore.interpolate(at).coords[0])
            if join not in bank:
                j = min(range(1,len(bank)),key=lambda k: LineString(bank[k-1:k+1]).distance(Point(join)))
                bank.insert(j,join)
            for line,end in ends[contact]:
                if name=='Rawa Pening':
                    line.insert(0 if end==0 else len(line),join)
                else:
                    line[end] = join
        banks[i] = bank
        islands[i] = [grid(r) for r in lake.interiors if Polygon(r).area>.000004]
        changed.add(i)

    for i,line,end in contacts:
        if line[end] not in banks[i]:
            raise ValueError(f'Lost river junction at {line[end]}')
    for i in changed:
        if not Polygon(banks[i],islands.get(i,[])).is_valid:
            raise ValueError(f'Invalid water outline or river island at {i}')
    # Fix both lips of each estuary on the coast and the water polygon.
    mouths = set()
    for name,shore in data['shores']:
        bank = {tuple(p) for label,arc in data['banks'] if label==name for p in arc}
        shared = bank.intersection(map(tuple,shore))
        if len(shared)<2:
            raise ValueError('Review estuary at '+name)
        mouths.update(shared)
    encoded = {i:[[v for x,y in hole for v in (x,-y)] for hole in holes]
               for i,holes in islands.items() if holes}
    return mouths,encoded
