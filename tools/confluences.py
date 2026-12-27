"""Identify split courses and confluences on Natural Earth millidegree plates."""
from bisect import bisect_left
from collections import defaultdict
from math import dist, floor
from urllib.request import urlretrieve

import shapefile
import worldcover
from shapely import LineString, MultiPoint, Point, STRtree, distance, line_interpolate_point
from shapely.ops import substring

from coastal_sections import vertices


def retrace(path):
    """A closed stroke collapsed to a point or a straight line by rounding."""
    return path[0]==path[-1] and MultiPoint(path).convex_hull.area==0


def folded(tail, approach):
    # A hook runs away from its own approach before turning back.
    start = approach.distance(Point(tail.coords[0]))
    return any(approach.distance(Point(p))>start for p in tail.coords[1:])


def straighten(lines, pair, arms, tails, folder, units):
    """Replace a folded seam only where the whole new line fits between the banks."""
    # Keep the tie and both shoulders on the grid the reader sees.
    def grid(p):
        return tuple(round(x,1) if units==1 else round(x) for x in p)
    x,y = [grid(t.coords[-1]) for t in tails]
    tie = grid(LineString([x,y]).interpolate(.5,normalized=True).coords[0])
    chord = LineString([x,tie,y])
    if chord.length<8*units:
        return
    changed = chord.union(tails[0]).union(tails[1])
    (a,_),(b,_) = pair
    if any(changed.intersects(LineString(line)) for j,line in enumerate(lines)
           if j not in (a,b) and len(line)>1):
        return
    # Preserve the original coordinates, including integer types for packing.
    parts = []
    for (j,end),arm,point in zip(pair,arms,(x,y)):
        path = lines[j][::-1] if end else lines[j]
        count = len(substring(arm,8*units,arm.length).coords)-1
        parts.append([tie,point,*path[-count:]])
    if not LineString([*reversed(parts[0]),*parts[1][1:]]).is_simple:
        return
    scale = 1000*units
    if covered(folder,LineString([(p/scale,q/scale) for p,q in chord.coords])):
        for (j,end),part in zip(pair,parts):
            lines[j][:] = part[::-1] if end else part


def seams(lines, numbers, starts, folder, *, units=1):
    """Two loose ends of a single numbered river can straddle a sheet seam."""
    refs = [(j,e) for j,line in enumerate(lines) if len(line)>1 for e in (0,-1)]
    points = [Point(lines[j][e]) for j,e in refs]
    ends = STRtree(points)
    for i,p in enumerate(points):
        hits = ends.query(p,predicate='dwithin',distance=8*units)
        a,u = refs[i]
        same = [k for k in hits if k!=i and numbers[refs[k][0]]==numbers[a]]
        if len(same)!=1:
            continue
        j, = same
        b,v = refs[j]
        if j<=i or a==b or p.equals(points[j]):
            continue
        if not numbers[a] or starts[a]!=starts[b]:
            continue
        other = ends.query(points[j],predicate='dwithin',distance=8*units)
        if any(k not in (i,j) and numbers[refs[k][0]]==numbers[a] for k in other):
            continue
        # Reject parallel arms of the same river. The two reaches must
        # approach their shared endpoint from different directions.
        middle = LineString([p,points[j]]).interpolate(.5,normalized=True)
        pair = (a,u),(b,v)
        arms = [LineString(lines[k][::-1] if e else lines[k]) for k,e in pair]
        x,y = [r.interpolate(15*units) for r in arms]
        if x.distance(y)<.75*(x.distance(middle)+y.distance(middle)):
            continue
        # Another river nearby rules out the ordinary midpoint join.
        isolated = len(hits)==len(other)==2
        # A one-segment overrun already supplies a shared bend.
        # Moving both tips to the midpoint would leave a short spur.
        if isolated and len(lines[a])>2 and lines[a][1 if u==0 else -2]==lines[b][v]:
            lines[a].pop(u)
            continue
        if isolated and len(lines[b])>2 and lines[b][1 if v==0 else -2]==lines[a][u]:
            lines[b].pop(v)
            continue
        if min(r.length for r in arms)>=30*units:
            tails = [substring(r,0,8*units) for r in arms]
            if folded(tails[0],x) or folded(tails[1],y):
                straighten(lines,pair,arms,tails,folder,units)
                continue
        if not isolated:
            continue
        xy = middle.coords[0]
        lines[a][u] = lines[b][v] = tuple(map(round,xy)) if units>1 else xy


def facing_ends(rivers, tolerance):
    """Find two loose ends approaching the gap from opposite sides, in degrees."""
    # Compare the last 2 km of each approach. This leaves small headwaters
    # and braids to surveys with explicit flow directions.
    span = .02
    ends = []
    for j,line in enumerate(rivers.geometries):
        if line.length<2*span:
            continue
        for end in (0,-1):
            p = Point(line.coords[end])
            if len(rivers.query(p,predicate='dwithin',distance=tolerance))==1:
                ends.append((j,end,p,line.interpolate(-span if end else span)))
    tips = STRtree([p for _,_,p,_ in ends])
    for k,(i,e,p,a) in enumerate(ends):
        for m in tips.query(p,predicate='dwithin',distance=.025):
            j,f,q,b = ends[m]
            if m<=k or i==j:
                continue
            gap = p.distance(q)
            if gap<=tolerance or min(a.distance(q),b.distance(p))<span+.6*gap:
                continue
            if a.distance(b)<.8*(2*span+gap):
                continue
            link = LineString([p,q])
            if (len(rivers.query(link,predicate='intersects'))==2
                    and link.intersection(rivers.geometries[i]).equals(p)
                    and link.intersection(rivers.geometries[j]).equals(q)):
                yield i,e,j,f,link


def covered(folder, path, *, fetch=True):
    bounds,wet = worldcover.coverage(folder,path,fetch=fetch)
    return bounds.covers(path) and wet.covers(path)


def join_over_water(lines, numbers, starts, folder, *, units=1):
    """Close wider gaps only along observed water on one numbered river."""
    scale = 1000*units
    def degrees(points):
        return LineString([(x/scale,y/scale) for x,y in points])

    rivers = STRtree([degrees(r) if len(r)>1 else LineString() for r in lines])
    options = []
    for i,e,j,f,link in facing_ends(rivers,.001/units):
        if not numbers[i] or numbers[i]!=numbers[j] or starts[i]!=starts[j]:
            continue
        if covered(folder,link):
            options.append((i,e,j,f,link))

    def approach(i,e,other):
        # Some records double back into the gap before following the river.
        # Omit that hook only when the straighter approach is itself wet.
        path = lines[i][::-1] if e else lines[i][:]
        tip = path[0]
        gap = dist(tip,other)
        k = 1
        while k<len(path) and dist(path[k],other)<gap and dist(path[k],tip)<gap:
            k += 1
        if k>1:
            if k==len(path) or dist(path[k],other)<gap:
                return
            chord = degrees([tip,path[k]])
            if (not covered(folder,chord) or
                    any(m!=i for m in rivers.query(degrees(path[:k+1]).union(chord),predicate='intersects'))):
                return
            path[1:k] = []
        return path

    # Reject competing links even when both look plausible in isolation.
    links = STRtree([link for *_,link in options])
    for i,e,j,f,link in options:
        if len(links.query(link,predicate='intersects'))!=1:
            continue
        a = approach(i,e,lines[j][f])
        b = approach(j,f,lines[i][e])
        if a and b and LineString([*reversed(a),*b]).is_simple:
            a.insert(0,b[0])
            lines[i][:] = a[::-1] if e else a
            lines[j][:] = b[::-1] if f else b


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
