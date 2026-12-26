"""Compare detached state territories with the Survey of India, in millidegrees."""
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

from shapely import LineString, Point, Polygon, STRtree, line_merge, set_precision, union_all

import survey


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
    coast = host.exterior
    start,end = Point(waterline.coords[0]),Point(waterline.coords[-1])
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
        return layers[0],layers[1],[list(h.coords) for h in (rest.exterior,*rest.interiors)]


def reconcile(group, reference, routes):
    """Move an isolated district only with agreement on its sole neighbour."""
    states = group['states']
    if missing:=states.keys()-reference.keys():
        raise ValueError('Missing state survey for '+', '.join(sorted(missing)))
    paths = STRtree(routes)
    for name,rings in states.items():
        if len(rings)<2:
            continue
        parts = [Polygon(r) if len(r)>=4 else Polygon() for r in rings]
        missing = list(displaced(parts,reference[name]))
        if len(missing)!=1:
            continue
        i, = missing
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
        matches = [p for p in reference.get(owner,[]) if p.contains(old.representative_point())
                   and p.intersection(old).area>.9*old.area]
        if len(matches)!=1:
            continue
        pieces = [set_precision(reference[name][k],.1) for k in displaced(reference[name],parts)
                  if near.contains(reference[name][k])]
        if not pieces or any(not isinstance(p,Polygon) or p.interiors for p in pieces):
            continue
        plan = coastal_district(group,host,set_precision(matches[0],.1),pieces,paths)
        if plan:
            group['coast'],group['india'],adjacent = plan
            states[owner][j:j+1] = adjacent
            rings[i:i+1] = [list(p.exterior.coords) for p in pieces]
            print('Reconciled detached territory:',name,'within',owner)
