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
    # Sulawesi 12893/12895/13367, Bima 4465/4533/4534, Semarang 75/79/411/1940/1941.
    for name,points in data['coastalArcs'].get(volume,[]):
        yield 'arc',name,LineString(points)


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


def vertex(point):
    return tuple(round(v*100000) for v in point)


def grid(line):
    return list(map(vertex,line.coords))


def chart(folder, rings, volume='indonesia'):
    polygons = [Polygon(r) for r in rings]
    for kind,name,shape in features(folder,volume):
        if kind=='arc':
            splice(rings,LineString(grid(shape)),100000)
            continue
        outline = grid(shape.exterior)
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
        if not Polygon(rings[i]).is_valid:
            raise ValueError(f'Invalid shoreline {i}')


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


def river_mouths(coasts, rivers, fixed):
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
        connect(reaches,area,vertex(endpoint),trim,tail)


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
        1445: (103.8699,-3.4497)
    }
    holes = []
    for feature in features:
        focus = bends.get(feature['attributes']['FID'])
        for ring in feature['geometry']['rings']:
            poly = Polygon(ring)
            if poly.exterior.is_ccw:
                holes.append(poly)
            elif focus and poly.distance(Point(focus))<.001:
                source = grid(poly.exterior)[:-1]
                positions = {p:i for i,p in enumerate(source)}
                x,y = vertex(focus)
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
