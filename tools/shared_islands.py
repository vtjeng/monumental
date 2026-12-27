"""Recover both shores of an island split by an international boundary."""
import json
from math import dist

from shapely import (LineString, MultiLineString, Polygon, STRtree, get_parts,
                     line_merge, orient_polygons, union_all)
from shapely.ops import split

import big_coast
import openstreetmap
import coastal_sections as sections


def boundaries(folder, island):
    # BIG layer 13 is the land boundary. It can also contain lines
    # continuing into a strait, so check each piece against layer 21.
    area = ','.join(str(round(v,3)) for v in island.bounds)
    path = folder/('boundary-'+area+'.json')
    if not path.exists():
        data = big_coast.request(13,where='1=1',geometry=area,
            geometryType='esriGeometryEnvelope',inSR=4326,spatialRel='esriSpatialRelIntersects',
            outSR=4326,outFields='OBJECTID',geometryPrecision=7)
        if data.get('exceededTransferLimit'):
            raise ValueError('Incomplete land boundary survey')
        path.write_text(json.dumps(data))
    return [LineString(p) for r in json.loads(path.read_bytes())['features']
            for p in r['geometry']['paths'] if len(p)>1]


def divide(island, national, ways):
    # Confirm the division independently of the old atlas. Keep a
    # complete chain with both ends very close to the radar shoreline.
    edge = national.exterior.buffer(.0002)
    borders = get_parts(line_merge(MultiLineString([w for w in ways if edge.covers(w)])))
    if len(borders)!=1:
        return
    line, = borders
    pieces = partition(island,line,.003)
    if pieces:
        home,other = sorted(pieces,key=lambda p:-p.intersection(national).area)
        if home.symmetric_difference(national).area<.02*national.area:
            return home,other


def partition(island, line, reach):
    if line.is_closed or not line.is_simple or not island.buffer(reach).covers(line):
        return

    def extend(p,q):
        return tuple(a+reach*(a-b)/dist(p,q) for a,b in zip(p,q))

    coords = list(line.coords)
    if coords[0]==coords[1] or coords[-1]==coords[-2]:
        return
    # Project the terminal bearings only far enough to cross the
    # slightly different waterline. Split once for identical vertices.
    cut = LineString([extend(coords[0],coords[1]),*coords,extend(coords[-1],coords[-2])])
    hits = cut.intersection(island.exterior)
    if not cut.is_simple or hits.geom_type!='MultiPoint' or len(hits.geoms)!=2:
        return
    pieces = get_parts(split(island,cut))
    if len(pieces)==2:
        return list(pieces)


def realign(folder, rings, neighbours, sites, fixed):
    """Check inland borders against both surveys, leaving the coastline intact."""
    others = STRtree(list(map(sections.polygon,neighbours)))
    for i,ring in enumerate(rings):
        home = sections.polygon(ring)
        for j in others.query(home,predicate='touches'):
            other = sections.polygon(neighbours[j])
            shared = get_parts(line_merge(home.intersection(other)))
            if len(shared)!=1:
                continue
            edge, = shared
            # A misplaced town nominates a boundary for inspection. The
            # position of the town never determines where to draw the line.
            nearby = sites.query(edge,predicate='dwithin',distance=.08)
            if not any(other.contains(sites.geometries[k]) for k in nearby):
                continue
            region = home.union(other)
            if not isinstance(region,Polygon) or region.interiors:
                continue
            area = edge.envelope.buffer(.12)
            traces = get_parts(line_merge(union_all(boundaries(folder,area))))
            matches = [line for line in traces if line.hausdorff_distance(edge)<.08]
            if len(matches)!=1:
                continue
            line, = matches
            if not confirmed(folder,area,line):
                continue
            pieces = partition(region,line.simplify(.00035),.01)
            if not pieces:
                continue
            pieces.sort(key=lambda p:-p.intersection(home).area)
            outlines = [sections.grid(orient_polygons(p,exterior_cw=True).exterior) for p in pieces]
            revised,adjacent = map(sections.polygon,outlines)
            if not revised.is_valid or not adjacent.is_valid or not revised.touches(adjacent):
                continue
            before = set(sites.query(home,predicate='contains'))
            after = set(sites.query(revised,predicate='contains'))
            if not before < after:
                continue
            rings[i],neighbours[j] = outlines
            fixed.update(set(rings[i]).intersection(neighbours[j]))
            home = revised


def confirmed(folder, area, line):
    west,south,east,north = (round(x,3) for x in area.bounds)
    query = f'way["boundary"="administrative"]["admin_level"="2"]({south},{west},{north},{east});'
    ways = openstreetmap.fetch(folder,'national-borders',query)
    borders = [LineString([(p['lon'],p['lat']) for p in w['geometry']]) for w in ways
               if w['tags'].get('maritime')!='yes']
    # Check the complete line, including river bends. A partial match
    # cannot justify choosing one account of a disputed border.
    return any(chain.simplify(.0002).buffer(.005).covers(line)
               for chain in get_parts(line_merge(MultiLineString(borders))))


def reconcile(folder, rings, neighbours, radar, national, land, water, roads, drawing, tips, fixed):
    homes = STRtree([sections.polygon(r) for r in rings])
    others = STRtree([sections.polygon(r) for r in neighbours])
    for trace in radar.geometries:
        if not trace.is_ring or not len(roads.query(trace.envelope)):
            continue
        island = Polygon(trace)
        local = homes.query(island,predicate='intersects')
        foreign = others.query(island,predicate='intersects')
        if len(local)!=1 or len(foreign)!=1:
            continue
        i,j = local[0],foreign[0]
        old,adjacent = homes.geometries[i],others.geometries[j]
        if not old.touches(adjacent) or not old.intersection(adjacent).length:
            continue
        region = old.union(adjacent)
        if (region.symmetric_difference(island).area>.2*island.area or
                len(tips.query(region.union(island),predicate='intersects')) or
                not sections.improves_roads(region,region,island,roads,drawing)):
            continue
        sources = [Polygon(path) for path in national.geometries[national.query(island)]
                   if path.is_ring and old.intersection(Polygon(path)).area>.8*old.area]
        if len(sources)!=1:
            continue
        parts = divide(island.normalize().simplify(.00015),sources[0],boundaries(folder,island))
        if not parts:
            continue
        outlines = [sections.grid(orient_polygons(p,exterior_cw=True).exterior) for p in parts]
        home,other = map(sections.polygon,outlines)
        if not home.is_valid or not other.is_valid or not home.touches(other):
            continue
        whole = home.union(other)
        if (len(homes.query(whole,predicate='intersects'))!=1 or
                len(others.query(whole,predicate='intersects'))!=1 or
                not sections.improves_roads(old,old,home,roads,drawing) or
                len(land.query(region.difference(whole),predicate='intersects')) or
                len(water.query(whole.difference(region),predicate='intersects'))):
            continue
        rings[i],neighbours[j] = outlines
        fixed.update(set(outlines[0]).intersection(outlines[1]))
        yield outlines[0]
