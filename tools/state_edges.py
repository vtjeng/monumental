"""Compare detached state territories with the Survey of India, in millidegrees."""
from math import dist
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

from shapely import (LineString, MultiPoint, Point, Polygon, STRtree, line_merge, set_precision,
                     snap, transform, union_all)
from shapely.ops import split

import inlets
import survey
import water_edges


def boundaries(folder):
    # National Water Data Portal, https://nwdp.nwic.gov.in/dataset/state-boundary
    # The KMZ edition of this survey uses geographic coordinates.
    path = folder/'state_nwic.kmz'
    if not path.exists():
        url = ('https://nwdp.nwic.gov.in/dataset/dd960900-34cc-4486-a95c-83200d2f2c7b/'
               'resource/b090b02c-db6f-481a-806f-292a87aaa2f3/download/state_nwic.kmz')
        subprocess.run(['curl','-fsSL','--retry','2','--remove-on-error',url,'-o',path],check=True)
    with ZipFile(path) as archive:
        doc = ElementTree.fromstring(archive.read('doc.kml'))

    def ring(node):
        return [tuple(float(v)*1000 for v in p.split(',')[:2])
                for p in node.findtext('.//{*}coordinates').split()]

    names = {'Andaman & Nicobar Island':'Andaman and Nicobar',
             'Arunanchal Pradesh':'Arunachal Pradesh',
             'Dadra & Nagar Havelli and Daman & Diu':'Dadra and Nagar Haveli and Daman and Diu',
             'Jammu & Kashmir':'Jammu and Kashmir'}
    states = {}
    for mark in doc.iterfind('.//{*}Placemark'):
        name = mark.findtext('{*}name')
        parts = []
        for polygon in mark.iterfind('.//{*}Polygon'):
            outer,*holes = map(ring,polygon.iterfind('.//{*}LinearRing'))
            parts.append(Polygon(outer,holes))
        states[names.get(name,name)] = parts
    return states


def pin_border(rings, tips):
    """Insert both ends on the same ring, preserving the exact shared coordinates."""
    for i,ring in enumerate(rings):
        if len(ring)<3:
            continue
        path = LineString(ring)
        if all(path.distance(p)<1e-7 for p in tips):
            revised = list(snap(path,MultiPoint(tips),1e-7).coords)
            if all(p.coords[0] in revised for p in tips):
                rings[i] = revised
                return True
    return False


def divide_shore(folder, group, pair, reference, arcs, barriers, cached):
    """Fit a shared surveyed border to a continuous, independently verified shore."""
    shapes = [Polygon(group['states'][name][i]) for name,i in pair]
    if not all(p.is_valid for p in shapes) or not shapes[0].touches(shapes[1]):
        return
    host = shapes[0].union(shapes[1])
    if not isinstance(host,Polygon) or host.interiors:
        return
    # Match each state in both directions before replacing the old dividing line.
    surveys = []
    for (name,_),shape in zip(pair,shapes):
        matches = [p for p in reference[name] if p.is_valid and
                   p.intersection(shape).area>max(p.area,shape.area)/2]
        if len(matches)!=1:
            return
        surveys.extend(matches)
    border = line_merge(surveys[0].boundary.intersection(surveys[1].boundary))
    if not isinstance(border,LineString) or border.is_empty or border.is_closed:
        return

    # Replace the coast as a unit. Preserve intervening vertices such
    # as river mouths, and only commit once all three layers agree.
    trial = dict(coast=group['coast'].copy(),india=group['india'].copy(),
                 states={'both':[list(host.exterior.coords)]})
    if not water_edges.splice_plate(trial,arcs,[]):
        return
    # An inlet can separate the border from the town's patch. Look for
    # missing ground under the surveyed border before cutting it short.
    approach = transform(border,lambda p:p/1000)
    inlets.dry_headlands(folder,trial,[],barriers,cached,reference,lines=[approach])
    new = Polygon(trial['states']['both'][0])
    if not new.is_valid:
        return
    inside = border.intersection(new)
    if not isinstance(inside,LineString) or inside.is_empty:
        return
    # Trim a survey that runs into the sea, or close a small gap.
    # Use the same 0.0025-degree agreement as for surveyed headlands.
    tips = [new.exterior.interpolate(new.exterior.project(Point(inside.coords[k]))) for k in (0,-1)]
    if any(tip.distance(Point(border.coords[k]))>2.5 for tip,k in zip(tips,(0,-1))):
        return
    for layer in (trial['coast'],trial['india'],trial['states']['both']):
        if not pin_border(layer,tips):
            return
    seam = LineString([tips[0],*inside.simplify(.15).coords[1:-1],tips[1]])
    whole = Polygon(trial['states']['both'][0])
    if not whole.is_valid or not seam.is_simple or not whole.covers(seam):
        return
    parts = list(split(whole,seam).geoms)
    if len(parts)!=2 or any(not p.is_valid or p.interiors for p in parts):
        return
    if parts[0].intersection(surveys[0]).area<parts[0].area/2:
        parts.reverse()
    if any(p.intersection(s).area<.9*max(p.area,s.area) for p,s in zip(parts,surveys)):
        return
    group['coast'],group['india'] = trial['coast'],trial['india']
    for (name,i),part in zip(pair,parts):
        group['states'][name][i] = list(part.exterior.coords)
    return [p.coords[0] for p in tips]


def shared_coast(folder, group, reference, arcs, barriers, cached):
    """Group dry sections that cross the same pair of state outlines."""
    if not arcs:
        return []
    owners = [(name,i) for name,parts in group['states'].items() for i,r in enumerate(parts) if len(r)>3]
    edges = STRtree([LineString(group['states'][name][i]) for name,i in owners])
    pairs = {}
    for arc in arcs:
        ties = [edges.query(Point(x*1000,y*1000),predicate='dwithin',distance=.2)
                for x,y in (arc.coords[0],arc.coords[-1])]
        if all(len(ids)==1 for ids in ties):
            pair = tuple(sorted(owners[ids[0]] for ids in ties))
            if pair[0][0]!=pair[1][0]:
                pairs.setdefault(pair,[]).append(arc)
    pins = []
    for pair,sections in pairs.items():
        pins.extend(divide_shore(folder,group,pair,reference,sections,barriers,cached) or [])
    return pins


def displaced(parts, reference):
    # A different coastline or an omitted islet is common. Look only
    # for whole districts far from any territory of the same state.
    index = STRtree(reference)
    for i,part in enumerate(parts):
        if part.area>40 and not len(index.query(part,predicate='dwithin',distance=100)):
            yield i


def coastal_district(group, host, region, pieces, routes):
    # One contiguous stretch on the open coast, possibly accompanied by
    # inland enclaves. Keep both ends of the adjacent shoreline on land.
    district = union_all(pieces)
    waterline = line_merge(district.boundary.difference(region))
    if not isinstance(waterline,LineString) or waterline.is_empty or waterline.is_closed:
        return
    # A polygon union can put the ring start halfway along the district.
    # Cut the ring well away from the waterfront before projecting.
    coords = list(host.exterior.coords)[:-1]
    first = waterline.coords[0]
    k = max(range(len(coords)),key=lambda i:dist(coords[i],first))
    coast = LineString(coords[k:]+coords[:k+1])
    start,end = Point(first),Point(waterline.coords[-1])
    u,v = coast.project(start),coast.project(end)
    if u>v:
        u,v,waterline = v,u,waterline.reverse()
    margin = 3*max(start.distance(coast),end.distance(coast))
    if margin>30 or u<margin or v+margin>coast.length or v-u>2*waterline.length:
        return
    # Taper the offset into the adjacent coast on each side. Keep the
    # district's own waterfront exactly as shared with the state fill.
    def approach(at,step,tip):
        if not step:
            return []
        foot = coast.interpolate(at)
        points = []
        for i in range(6,0,-1):
            t = i/6
            p = coast.interpolate(at+t*step)
            f = 1-t*t*(3-2*t)
            points.append((p.x+f*(tip[0]-foot.x),p.y+f*(tip[1]-foot.y)))
        return points

    arc = LineString([*approach(u,-margin,waterline.coords[0]),*waterline.coords,
                      *reversed(approach(v,margin,waterline.coords[-1]))])
    a,b = Point(arc.coords[0]),Point(arc.coords[-1])
    # Work on copies. Either the fills and ink share every new vertex
    # or the whole revision is discarded.
    layers = [group['coast'].copy(),group['india'].copy(),[list(coast.coords)]]
    for layer in layers:
        if not any(len(r)>2 and max(LineString(r).distance(p) for p in (a,b))<.2 for r in layer):
            return
        survey.splice(layer,arc,1000)
    new = Polygon(layers[2][0])
    if (not new.is_valid or not new.covers(district)
            or len(routes.query(new.symmetric_difference(host),predicate='intersects'))):
        return
    rest = new.difference(district)
    if isinstance(rest,Polygon) and rest.is_valid:
        return layers[0],layers[1],[list(h.coords) for h in (rest.exterior,*rest.interiors)],new


def candidates(parts, reference):
    missing = list(displaced(parts,reference))
    if len(missing)==1:
        yield missing[0],None
    # Match a severely truncated district in both directions. A state
    # survey may group several coastal islands under a single outline.
    index = STRtree(reference)
    drawn = STRtree(parts)
    for i,part in enumerate(parts):
        if part.area<=40 or not part.is_valid:
            continue
        ids = index.query(part,predicate='intersects')
        if len(ids)!=1:
            continue
        district = reference[ids[0]]
        if (district.is_valid and district.area>2*part.area
                and len(drawn.query(district,predicate='intersects'))==1
                and district.intersection(part).area>part.area/2):
            yield i,district


def reconcile(folder, group, reference, routes):
    """Move an isolated district only with agreement on its sole neighbour."""
    states = group['states']
    if missing:=states.keys()-reference.keys():
        raise ValueError('Missing state survey for '+', '.join(sorted(missing)))
    paths = STRtree(routes)
    for name,rings in states.items():
        if len(rings)<2:
            continue
        parts = [Polygon(r) if len(r)>=4 else Polygon() for r in rings]
        options = list(candidates(parts,reference[name]))
        if len(options)!=1:
            continue
        (i,district), = options
        old = parts[i]
        if not old.is_valid:
            continue
        neighbours = [(owner,j,p) for owner,lines in states.items() if owner!=name
                      for j,r in enumerate(lines) if len(r)>=4 and (p:=Polygon(r)).boundary.intersection(old).length]
        if len(neighbours)!=1:
            continue
        owner,j,near = neighbours[0]
        if not near.is_valid or not near.touches(old):
            continue
        host = near.union(old)
        if not isinstance(host,Polygon) or host.interiors:
            continue
        if district is None:
            matches = [p for p in reference[owner] if p.contains(old.representative_point())
                       and p.intersection(old).area>.9*old.area]
            pieces = [set_precision(reference[name][k],.1) for k in displaced(reference[name],parts)
                      if near.contains(reference[name][k])]
        else:
            matches = [p for p in reference[owner] if p.boundary.intersection(district.boundary).length]
            pieces = [set_precision(district,.1)]
        if len(matches)!=1:
            continue
        if not pieces or any(not isinstance(p,Polygon) or p.interiors for p in pieces):
            continue
        plan = coastal_district(group,host,set_precision(matches[0],.1),pieces,paths)
        if plan:
            coast,india,adjacent,new = plan
            if district is not None:
                # A state boundary can include tidal waters. Check both
                # the land gained and the land lost before adopting it.
                change = new.symmetric_difference(host)
                if change.is_empty or not inlets.confirmed(folder,transform(host,lambda p:p/1000),
                                                          transform(change,lambda p:p/1000)):
                    continue
            group['coast'],group['india'] = coast,india
            states[owner][j:j+1] = adjacent
            rings[i:i+1] = [list(p.exterior.coords) for p in pieces]
            print('Reconciled detached territory:',name,'within',owner)
