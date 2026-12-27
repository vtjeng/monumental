"""Recover substantial tributaries omitted from the Natural Earth plate."""
from collections import defaultdict
from math import dist

import shapefile
from shapely import LineString, Point, STRtree, distance, get_parts, line_interpolate_point, prepare
from shapely.affinity import scale
from shapely.ops import nearest_points, substring

import worldcover
from confluences import archive, arm, pin


def discover(folder, home, lines, starts, smooth):
    """Read the major inflows and their feeders in plate millidegrees."""
    network = {}
    candidates = []
    bounds = tuple(x/1000 for x in home.bounds)
    fields = ['HYRIV_ID','NEXT_DOWN','UPLAND_SKM','DIS_AV_CMS']
    with shapefile.Reader(str(archive(folder,'as'))) as src:
        for feature in src.iterShapeRecords(bbox=bounds,fields=fields):
            r = feature.record
            # Stop upstream before the many small headwater streams.
            if r.UPLAND_SKM<400:
                continue
            course = LineString([(x*1000,y*1000) for x,y in feature.shape.points])
            network[r.HYRIV_ID] = r.NEXT_DOWN,r.UPLAND_SKM,course
            # Require both a regional catchment and appreciable mean
            # discharge. Area alone favours dry channels in the west.
            if r.UPLAND_SKM>=3000 and r.DIS_AV_CMS>=20:
                candidates.append(r.HYRIV_ID)
    return attach(network,candidates,home,lines,starts,smooth,folder)


def first_contact(branch, outlet, rivers):
    # The two surveys can put the same meander on opposite sides of
    # the fork. Follow at most another 50 millidegrees downstream,
    # and only along the surveyed course, never across a gap.
    hits = rivers.query(branch,predicate='intersects')
    if not len(hits):
        tail = substring(outlet,0,50)
        hits = rivers.query(tail,predicate='intersects')
        if not len(hits):
            # A gap is distinct from an ambiguous or rejected crossing.
            return None,branch
        branch = LineString([*tail.coords[:0:-1],*branch.coords])
    if len(hits)!=1 or not branch.is_simple:
        return
    j = hits[0]
    contacts = branch.intersection(rivers.geometries[j])
    if contacts.geom_type not in ('Point','MultiPoint'):
        return
    # Coordinates run upstream. Stop at the first meeting as water
    # flows downstream, even when the channels cross again later.
    at = max(branch.project(p) for p in get_parts(contacts))
    if at<=50:
        return j,substring(branch,at,branch.length)


def agrees(main, fork, before, after):
    # Both arms must follow opposite sides of the same drawn river,
    # whichever way it was digitised.
    at = main.project(fork)
    if min(at,main.length-at)<100:
        return False
    if (main.project(before.interpolate(150))-at)*(main.project(after.interpolate(150))-at)>=0:
        return False
    return all(distance(main,line_interpolate_point(path,[50,100,150,200])).mean()<=40
               for path in (before,after))


def channel(water, start, end, depth=0):
    direct = LineString([start,end])
    grid = LineString([(round(x*10)/10,round(y*10)/10) for x,y in direct.coords])
    if water.covers(direct) and water.covers(grid):
        return direct
    # Bisect a blocked chord at the centre of the nearest wet span.
    # A link that still needs more than 16 segments is too uncertain.
    if depth==4:
        return
    dx,dy = end.x-start.x,end.y-start.y
    mid = direct.interpolate(.5,normalized=True)
    section = LineString([(mid.x-dy,mid.y+dx),(mid.x+dy,mid.y-dx)])
    spans = [p for p in get_parts(section.intersection(water)) if p.length]
    if not spans:
        return
    bend = min(spans,key=mid.distance).interpolate(.5,normalized=True)
    a = channel(water,start,bend,depth+1)
    b = channel(water,bend,end,depth+1)
    if a and b:
        return LineString([*a.coords,*b.coords[1:]])


def water_link(folder, main, branch):
    fork = Point(branch.coords[0])
    at = main.project(fork)
    # Stay within one HydroRIVERS cell on the main river. A longer
    # detour can draw a second copy of a displaced main channel.
    cell = 1000/240
    receiver = substring(main,at-cell,at+cell)
    # Allow for a stepped survey approach but keep the last three
    # grid cells as the limit of the search up the tributary.
    inlet = substring(branch,0,3*cell)
    _,mask = worldcover.window(folder,round(fork.x/1000,2),round(fork.y/1000,2))
    water = scale(mask,1000,1000,origin=(0,0))
    parts = [part for part in get_parts(water) if part.intersects(inlet) and part.intersects(receiver)]
    if len(parts)!=1:
        return
    body, = parts
    # Keep the endpoints inside the banks after snapping to the grid.
    prepare(body)
    inside = body.buffer(-.15)
    start = receiver.intersection(inside)
    end = inlet.intersection(inside)
    if start.is_empty or end.is_empty:
        return
    a,b = nearest_points(start,end)
    path = channel(body,a,b)
    if path is not None and path.length<=50 and path.length<=2*a.distance(b):
        return substring(branch,branch.project(b),branch.length),path


def crossing(network, upstream, down, trunk, branch, rivers, folder):
    fork = Point(branch.coords[0])
    near = rivers.query(fork,predicate='dwithin',distance=50)
    if not len(near):
        return
    before = arm(network,upstream,trunk)
    after = arm(network,upstream,down,True)
    if before.coords[0]!=branch.coords[0] or after.coords[0]!=branch.coords[0]:
        return
    contact = first_contact(branch,after,rivers)
    if not contact:
        return
    j,branch = contact
    if j is not None:
        if agrees(rivers.geometries[j],Point(branch.coords[0]),before,after):
            return j,branch,None
        return

    matches = [j for j in near if agrees(rivers.geometries[j],fork,before,after)]
    if len(matches)==1:
        j, = matches
        link = water_link(folder,rivers.geometries[j],branch)
        if link:
            return j,*link


def draw(branch, forks, smooth):
    # Remove half-cell steps in the drainage grid. Work between
    # confluences so neither simplification nor smoothing moves a fork.
    coords = list(branch.coords)
    drawn = []
    first = 0
    for i in range(1,len(coords)):
        # Keep the approach angle. A chord past the first bend can
        # cross the receiver again just upstream of the junction.
        # Below one plate grid step rounding can reverse that angle.
        approach = i==1 and dist(coords[0],coords[1])>=.1
        if approach or i==len(coords)-1 or coords[i] in forks:
            part = LineString(coords[first:i+1]).simplify(2)
            points = list(part.coords)
            smooth(points)
            drawn.extend(points[:-1])
            first = i
    return LineString([*drawn,coords[-1]])


def course(key, network, upstream, feeders):
    # Walk up the largest catchment and remember the exact start of
    # every reach that can receive another branch.
    coords = [network[key][2].coords[-1]]
    forks = {}
    while True:
        _,area,reach = network[key]
        if coords[-1]!=reach.coords[-1]:
            return
        coords.extend(reach.coords[-2::-1])
        if not upstream[key]:
            return LineString(coords),forks
        if any(child in feeders for child in upstream[key]):
            forks[coords[-1]] = key
        key = max(upstream[key],key=lambda k:network[k][1])
        if network[key][1]>=area:
            return


def attach(network, candidates, home, lines, starts, smooth, folder):
    upstream = defaultdict(list)
    for key,(down,_,_) in network.items():
        upstream[down].append(key)
    rivers = STRtree([LineString(line) if len(line)>1 else LineString() for line in lines])
    prepare(home)
    added = []
    receivers = {}
    feeders = {}
    for key in candidates:
        down,area,_ = network[key]
        if down in network and any(network[i][1]>area for i in upstream[down]):
            feeders[key] = down

    # Process the larger basins first. An accepted course can carry
    # further tributaries at its own surveyed junctions.
    for key in sorted(feeders,key=lambda k:-network[k][1]):
        down = feeders[key]
        if not home.covers(Point(network[key][2].coords[-1])):
            continue
        source = course(key,network,upstream,feeders)
        if not source:
            continue
        branch,forks = source
        # A genuinely missing course spends at least 50 km and most
        # of its length over 5 km from any drawn channel.
        samples = line_interpolate_point(branch,range(0,int(branch.length),50))
        _,gaps = rivers.query_nearest(samples,return_distance=True,all_matches=False)
        missing = sum(gaps>50)
        if missing<10 or 2*missing<=len(samples) or not branch.is_simple or not home.covers(branch):
            continue

        link = None
        parent = receivers.get(down)
        if parent is None:
            trunk = max(upstream[down],key=lambda k:network[k][1])
            match = crossing(network,upstream,down,trunk,branch,rivers,folder)
            if not match:
                continue
            j,branch,link = match
            main = LineString(lines[j])
            tip = link.coords[0] if link else branch.coords[0]
            coords,xy = pin(main,main.project(Point(tip)),tip)
            if not link:
                branch = LineString([xy,*branch.coords[1:]])
            first = starts[j]
        else:
            first = added[parent][1]

        drawn = draw(branch,forks,smooth)
        if link:
            # Keep the verified bends out of the grid smoothing pass.
            drawn = LineString([xy,*link.coords[1:-1],*drawn.coords])
        if not drawn.is_simple or not home.covers(drawn):
            continue
        tie = Point(drawn.coords[0])
        hits = rivers.query(drawn,predicate='intersects')
        if parent is not None:
            if len(hits) or not drawn.intersection(added[parent][0]).equals(tie):
                continue
        elif any(i!=j for i in hits):
            continue
        if any(drawn.intersects(other) for i,(other,_) in enumerate(added) if i!=parent):
            continue
        if parent is None:
            if not drawn.intersection(LineString(coords)).equals(tie):
                continue
            lines[j][:] = coords

        for p in drawn.coords[1:-1]:
            if p in forks:
                receivers[forks[p]] = len(added)
        # Extend the plate's length-based fade schedule into the close-ups.
        start = round(2+3.6/(1+drawn.length/1000),2)
        added.append((drawn,max(first,start)))
    return [(list(line.coords),start) for line,start in added]
