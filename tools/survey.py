"""Restore selected USGS/NGA SWBD 2.1 islands, shores and reservoirs.
https://doi.org/10.5066/F79G5K8R. Each survey.json row gives the feature,
a review label, source tiles, a point identifying the survey polygon and,
for a coastal arc, the two crossings with the base drawing. These points
select shapes only. Gazetteer coordinates are never moved.
"""
from functools import lru_cache
import json
from pathlib import Path

import shapefile
from shapely import (LineString, MultiLineString, Point, Polygon, box, build_area,
                     get_parts, node, set_precision, STRtree, union_all)
from shapely.ops import substring

from shore import swbd_archive


@lru_cache(None)
def tile(folder, name, code):
    path = swbd_archive(folder,name)
    x,y = int(name[1:4]), int(name[5:7])*(-1 if name[4]=='s' else 1)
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
    return box(x,y,x+1,y+1).difference(body) if code=='BA040' else body


def features(folder, volume):
    data = json.loads(Path(__file__).with_suffix('.json').read_text())
    for kind,name,tiles,x,y,ends in data[volume]:
        code = 'BH080' if kind in ('lake','lagoon') else 'BA040'
        pieces = union_all([tile(folder,t,code) for t in tiles])
        if kind in ('delta','estuary'):
            # SWBD classifies the channels separating delta islands as
            # rivers (BH140), so the ocean mask alone joins them to land.
            pieces = pieces.difference(union_all([tile(folder,t,'BH140') for t in tiles]))
            kind = 'Andhra Pradesh' if kind=='delta' else 'arc'
        point = Point(x,y)
        shape = min(get_parts(pieces),key=point.distance)
        if kind=='arc':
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
    for kind,name,ring in data['islets'][volume]:
        yield kind,name,Polygon(ring)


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
        return
    raise ValueError('No land outline at '+str(a))


def chart(folder, rings):
    def coords(line):
        return [(round(x*100000), round(y*100000)) for x,y in line.coords]
    polygons = [Polygon(r) for r in rings]
    for kind,name,shape in features(folder,'indonesia'):
        if kind=='arc':
            splice(rings,LineString(coords(shape)),100000)
            continue
        outline = coords(shape.exterior)
        if kind=='island':
            rings.append(outline)
        else:
            island = Polygon(outline)
            matches = [i for i,p in enumerate(polygons) if .35<p.area/island.area<2.5
                       and p.intersection(island).area>.5*min(p.area,island.area)]
            if len(matches)!=1:
                raise ValueError('Review island at '+name)
            rings[matches[0]] = outline

    for i,ring in enumerate(rings):
        rings[i] = [(int(x),int(y)) for x,y in ring]
        if not Polygon(rings[i]).is_valid:
            raise ValueError(f'Invalid shoreline {i}')


def river_mouths(coasts, rivers, fixed):
    """Tie each reviewed channel to a shared vertex in the coastal stroke."""
    # The World Bank lines were generalised against a different shore.
    # Follow water in ESA WorldCover 2021 and valleys in Copernicus DEM
    # GLO-30, checking drainage against HydroRIVERS v1.0 Australasia.
    # Each row identifies the area, old endpoint, number of terminal
    # vertices to replace and the downstream course to the SWBD shore.
    def grid(point):
        return tuple(round(v*100000) for v in point)

    shore = STRtree([LineString(ring) for ring in coasts])
    reaches = {}
    for line in rivers:
        for end in (0,-1):
            reaches.setdefault(line[end],[]).append((line,end))
    data = json.loads(Path(__file__).with_suffix('.json').read_text())
    for area, endpoint, trim, course in data['mouths']:
        matches = reaches.get(grid(endpoint),[])
        if len(matches)!=1:
            raise ValueError('Review river endpoint near '+area)
        line,end = matches[0]
        tail = list(map(grid,course))
        mouth = tail[-1]
        # Insert the anchor into the chosen surveyed segment before
        # smoothing. The two pens must agree even at overview scales.
        p = Point(mouth)
        ring = coasts[shore.nearest(p)]
        if mouth not in ring:
            # Both sources round to a 1e-5 degree grid. Allow a diagonal
            # step for rounding the shore and the independently traced end.
            for i,(a,b) in enumerate(zip(ring,ring[1:])):
                if LineString([a,b]).distance(p)<=1.5:
                    ring.insert(i+1,mouth)
                    break
            else:
                raise ValueError('Review outlet near '+area)
        fixed.add(mouth)
        if end==0:
            line[:trim] = reversed(tail)
        else:
            line[len(line)-trim:] = tail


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


def bank_detail(features, banks):
    """Restore bends near settlements and the islands inside broad channels."""
    # Source FID and settlement anchors where a shortcut crossed the town.
    # Restore original intermediate vertices, keeping the surveyed endpoints.
    bends = {
        472: (117.1957,-.5712), 536: (116.7849,2.6903), 537: (109.9833,-.0833),
        647: (110.5167,-1.25), 985: (139.7075,-3.759), 1247: (101.0152,1.5538),
        1313: (98.7033,2.7342), 1445: (103.8699,-3.4497)
    }
    def grid(ring):
        return [(round(x*100000),round(y*100000)) for x,y in ring]
    holes = []
    for feature in features:
        focus = bends.get(feature['attributes']['FID'])
        for ring in feature['geometry']['rings']:
            poly = Polygon(ring)
            if poly.exterior.is_ccw:
                holes.append(poly)
            elif focus and poly.distance(Point(focus))<.001:
                source = grid(ring)[:-1]
                positions = {p:i for i,p in enumerate(source)}
                x,y = grid([focus])[0]
                for i,bank in enumerate(banks):
                    if not Polygon(bank).contains(Point(x,y)):
                        continue
                    refined = [bank[0]]
                    for a,b in zip(bank,bank[1:]):
                        if a in positions and b in positions and LineString([a,b]).distance(Point(x,y))<500:
                            u,v = positions[a],positions[b]
                            step = 1 if (v-u)%len(source)<len(source)/2 else -1
                            arc = [source[(u+j*step)%len(source)] for j in range(1,((v-u)*step)%len(source))]
                            refined.extend(arc)
                        refined.append(b)
                    if Polygon(refined).is_valid:
                        banks[i] = refined

    # A hole must fit wholly within its drawn parent after simplification.
    # Keep it in the same fill path, with the same reveal time.
    index = STRtree([Polygon(bank) for bank in banks])
    islands = {}
    for hole in holes:
        if hole.area<.00004 or not hole.is_valid:
            continue
        points = grid(hole.simplify(.0003).exterior.coords)
        matches = index.query(Polygon(points),predicate='within')
        if len(matches)==1:
            islands.setdefault(int(matches[0]),[]).append([n for x,y in points for n in (x,-y)])
    return islands
