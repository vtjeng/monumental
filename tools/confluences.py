"""Identify split courses and confluences on Natural Earth millidegree plates."""
from bisect import bisect_left
from collections import defaultdict
from math import dist, floor
from urllib.request import urlretrieve

import shapefile
from shapely import LineString, MultiPoint, Point, STRtree, distance, line_interpolate_point
from shapely.ops import substring

from coastal_sections import vertices


def retrace(path):
    """A closed stroke collapsed to a point or a straight line by rounding."""
    return path[0]==path[-1] and MultiPoint(path).convex_hull.area==0


def seams(lines, numbers, starts, *, units=1):
    """Two loose ends of a single numbered river can straddle a sheet seam."""
    refs = [(j,e) for j,line in enumerate(lines) if len(line)>1 for e in (0,-1)]
    points = [Point(lines[j][e]) for j,e in refs]
    ends = STRtree(points)
    for i,p in enumerate(points):
        hits = ends.query(p,predicate='dwithin',distance=8*units)
        if len(hits)!=2:
            continue
        j = next(k for k in hits if k!=i)
        a,u = refs[i]
        b,v = refs[j]
        if j<=i or a==b or p.equals(points[j]):
            continue
        if not numbers[a] or numbers[a]!=numbers[b] or starts[a]!=starts[b]:
            continue
        if len(ends.query(points[j],predicate='dwithin',distance=8*units))!=2:
            continue
        # Reject parallel arms of the same river. The two reaches must
        # approach their shared endpoint from different directions.
        middle = LineString([p,points[j]]).interpolate(.5,normalized=True)
        left,right = LineString(lines[a]),LineString(lines[b])
        x,y = [path.interpolate((-15 if e else 15)*units) for path,e in ((left,u),(right,v))]
        if x.distance(y)<.75*(x.distance(middle)+y.distance(middle)):
            continue
        # A one-segment overrun already supplies a shared bend.
        # Moving both tips to the midpoint would leave a short spur.
        if len(lines[a])>2 and lines[a][1 if u==0 else -2]==lines[b][v]:
            lines[a].pop(u)
            continue
        if len(lines[b])>2 and lines[b][1 if v==0 else -2]==lines[a][u]:
            lines[b].pop(v)
            continue
        xy = middle.coords[0]
        lines[a][u] = lines[b][v] = tuple(map(round,xy)) if units>1 else xy


def candidates(lines, starts):
    index = STRtree([LineString(line) if len(line)>1 else LineString() for line in lines])
    for i,line in enumerate(index.geometries):
        if line.length<200:
            continue
        for end in (0,-1):
            tip = Point(line.coords[end])
            # One isolated tip close to the interior of an earlier or
            # simultaneous stroke. Do not choose a branch at a fork.
            near = [j for j in index.query(tip,predicate='dwithin',distance=8) if j!=i]
            if len(near)!=1 or starts[near[0]]>starts[i]:
                continue
            j = near[0]
            main = index.geometries[j]
            at = main.project(tip)
            if min(at,main.length-at)<200 or main.distance(tip)<1:
                continue
            yield i,end,j,tip


def archive(folder, region):
    path = folder/f'HydroRIVERS_v10_{region}_shp.zip'
    if not path.exists():
        partial = path.with_suffix('.part')
        urlretrieve('https://data.hydrosheds.org/file/HydroRIVERS/'+path.name,partial)
        partial.replace(path)
    return path


def network(folder, tips, region, units, margin):
    """Read HydroRIVERS near junctions, in the drawing’s units per degree."""
    # Restrict the large survey to cells within reach of the sampled arms.
    def cells(x,y,u,v):
        for i in range(floor(5*x),floor(5*u)+1):
            for j in range(floor(5*y),floor(5*v)+1):
                yield i,j

    search = set()
    for p in tips:
        x,y = p.x/units,p.y/units
        search.update(cells(x-margin,y-margin,x+margin,y+margin))
    reaches = {}
    with shapefile.Reader(str(archive(folder,region))) as src:
        for shape in src.iterShapes():
            if search.isdisjoint(cells(*shape.bbox)):
                continue
            row = src.record(shape.oid,fields=['HYRIV_ID','NEXT_DOWN','UPLAND_SKM'])
            course = LineString([(units*x,units*y) for x,y in shape.points])
            reaches[row.HYRIV_ID] = row.NEXT_DOWN,row.UPLAND_SKM,course
    return reaches


def arm(network, upstream, key, down=False):
    # Follow the largest catchment through intermediate tributaries.
    points = []
    length = 0
    while key in network and length<320:
        following,_,line = network[key]
        coords = line.coords if down else line.coords[::-1]
        if points and points[-1]!=coords[0]:
            break
        points.extend(coords[1:] if points else coords)
        length += line.length
        if not down and not upstream[key]:
            break
        key = following if down else max(upstream[key],key=lambda k:network[k][1])
    return LineString(points)


def placements(network, upstream, key, approaches):
    # The two inflows must lead to the same NEXT_DOWN reach. Check the
    # receiving river in either orientation, since the drawing is undirected.
    # Ignore minor side channels when comparing arms tens of kilometres
    # long. UPLAND_SKM is the upstream catchment area in square kilometres.
    branches = [k for k in upstream[key] if network[k][1]>=300]
    if len(branches)<2:
        return
    outlet = arm(network,upstream,key,True)
    tributary,left,right = approaches
    paths = {k:arm(network,upstream,k) for k in branches}
    for i,branch in paths.items():
        for j,trunk in paths.items():
            if i==j:
                continue
            for before,after in ((left,right),(right,left)):
                errors = [distance(path,samples).mean() for path,samples in
                          ((branch,tributary),(trunk,before),(outlet,after))]
                if max(errors)<=40:
                    yield sum(errors),key


def pin(main, at, xy):
    """Reuse an existing bend if it rounds to the same plate vertex."""
    coords,offsets = vertices(main)
    k = bisect_left(offsets,at)
    def grid(p):
        return tuple(round(v*10) for v in p)
    for v in (coords[k-1],coords[k]):
        if grid(v)==grid(xy):
            return coords,v
    coords.insert(k,xy)
    return coords,xy


def join(lines, starts, folder):
    """Pin a confluence only when all three arms have a unique survey match."""
    targets = list(candidates(lines,starts))
    if not targets:
        return set()
    survey = network(folder,[p for _,_,_,p in targets],'as',1000,.35)
    upstream = defaultdict(list)
    for key,(down,_,_) in survey.items():
        upstream[down].append(key)
    forks = sorted(k for k in survey if len(upstream[k])>=2)
    locations = STRtree([Point(survey[k][-1].coords[0]) for k in forks])
    fixed = set()
    for i,end,j,tip in targets:
        branch = LineString(lines[i] if end else lines[i][::-1])
        main = LineString(lines[j])
        at = main.project(tip)
        # Compare roughly 5–22 km of each approach so local meanders and
        # systematic differences in the two surveys do not decide the match.
        samples = range(50,201,30)
        approaches = [line_interpolate_point(branch,[-d for d in samples])]
        for sign in (-1,1):
            approaches.append(line_interpolate_point(main,[at+d*sign for d in samples]))
        nearby = locations.query(tip,predicate='dwithin',distance=150)
        matches = sorted(m for n in nearby for m in placements(survey,upstream,forks[n],approaches))
        if not matches or (len(matches)>1 and matches[1][0]-matches[0][0]<20):
            continue
        vertex = survey[matches[0][1]][-1].coords[0]
        point = main.interpolate(at)
        # An overshoot already supplies the junction. Trim only a short,
        # unbranched tail beyond a single crossing.
        if main.intersects(branch):
            point = main.intersection(branch)
            if not isinstance(point,Point):
                continue
            stop = branch.project(point)
            if branch.length-stop>10:
                continue
            branch = substring(branch,0,stop)
            at = main.project(point)
        elif dist(vertex,tip.coords[0])<=8 and dist(vertex,point.coords[0])<=3:
            point = Point(vertex)
        coords,xy = pin(main,at,point.coords[0])
        revised = [*branch.coords[:-1],xy]
        if not isinstance(LineString(revised).intersection(LineString(coords)),Point):
            continue
        if not LineString(revised).is_simple and branch.is_simple:
            continue
        lines[i][:] = revised if end else revised[::-1]
        lines[j][:] = coords
        fixed.add(xy)
    return fixed
