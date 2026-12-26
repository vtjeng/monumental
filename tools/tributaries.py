"""Recover substantial tributaries omitted from the Natural Earth plate."""
from bisect import bisect_left
from collections import defaultdict

import shapefile
from shapely import LineString, Point, STRtree, distance, line_interpolate_point, prepare
from shapely.ops import substring

from coastal_sections import vertices
from confluences import arm, asia


def discover(folder, home, lines, starts, smooth):
    """Read the major inflows and their feeders in plate millidegrees."""
    network = {}
    candidates = []
    bounds = tuple(x/1000 for x in home.bounds)
    fields = ['HYRIV_ID','NEXT_DOWN','UPLAND_SKM','DIS_AV_CMS']
    with shapefile.Reader(str(asia(folder))) as src:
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
    return attach(network,candidates,home,lines,starts,smooth)


def crossing(network, upstream, down, trunk, branch, rivers):
    # Require a single actual crossing near the surveyed confluence.
    # Both sides of the receiving river must follow the same valley.
    hits = rivers.query(branch,predicate='intersects')
    if len(hits)!=1:
        return
    j = hits[0]
    main = rivers.geometries[j]
    tie = main.intersection(branch)
    if not isinstance(tie,Point) or tie.is_empty or branch.project(tie)>50:
        return
    at = main.project(tie)
    if min(at,main.length-at)<100:
        return
    arms = (arm(network,upstream,trunk),arm(network,upstream,down,True))
    if any(distance(main,line_interpolate_point(path,[50,100,150,200])).mean()>40 for path in arms):
        return
    return j,substring(branch,branch.project(tie),branch.length)


def draw(branch, forks, smooth):
    # Remove half-cell steps in the drainage grid. Work between
    # confluences so neither simplification nor smoothing moves a fork.
    coords = list(branch.coords)
    drawn = []
    first = 0
    for i in range(1,len(coords)):
        if i==len(coords)-1 or coords[i] in forks:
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


def attach(network, candidates, home, lines, starts, smooth):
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

        parent = receivers.get(down)
        if parent is None:
            trunk = max(upstream[down],key=lambda k:network[k][1])
            match = crossing(network,upstream,down,trunk,branch,rivers)
            if not match:
                continue
            j,branch = match
            first = starts[j]
        else:
            first = added[parent][1]

        drawn = draw(branch,forks,smooth)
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
            main = LineString(lines[j])
            coords,offsets = vertices(main)
            k = bisect_left(offsets,main.project(tie))
            if drawn.coords[0] not in (coords[k-1],coords[k]):
                coords.insert(k,drawn.coords[0])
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
