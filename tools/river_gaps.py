"""Recover outlet paths from the surveys after drawing the simplified network."""
from bisect import bisect_left
from collections import defaultdict
from math import dist

from shapely import LineString, Point, Polygon, STRtree, get_parts, linestrings, set_precision, union_all
from shapely.ops import substring

import big_coast
import coastal_sections as coast
import river_order
import survey
import worldcover


def drawing(parts):
    return STRtree([LineString([(x/1e5,y/1e5) for x,y in line]) for line in parts])


def plate_mouths(rivers, shores, outlines, source):
    """Finish short approaches on a millidegree plate and pin every shared edge."""
    def grid(p):
        return tuple(round(v*10) for v in p)

    land = STRtree([Polygon(r) for r in shores if len(r)>=4])
    streams = STRtree([LineString(r) if len(r)>1 else LineString() for r in rivers])
    inserts = defaultdict(set)
    fixed = set()
    extensions = []
    for j,line in enumerate(streams.geometries):
        if line.length<10:
            continue
        for end in (0,-1):
            tip = Point(line.coords[end])
            # Check the unsmoothed coast independently. A straightened
            # inlet alone is insufficient evidence of a mouth.
            if not len(source.query(tip,predicate='dwithin',distance=3)):
                continue
            rings = land.query(tip,predicate='within')
            if len(rings)!=1:
                continue
            shore = land.geometries[rings[0]].exterior
            if shore.distance(tip)>3 or line.intersects(shore):
                continue
            previous = line.interpolate(-5 if end else 5)
            dx,dy = tip.x-previous.x,tip.y-previous.y
            span = tip.distance(previous)
            if span<4:
                continue
            ray = LineString([tip,(tip.x+dx,tip.y+dy)])
            hit = ray.intersection(shore)
            if not isinstance(hit,Point) or hit.is_empty:
                continue
            link = LineString([tip,hit])
            if (link.intersection(line).length or any(k!=j for k in streams.query(link,predicate='intersects'))
                    or any(link.intersects(old) for old in extensions)):
                continue
            coords,offsets = coast.vertices(shore)
            k = bisect_left(offsets,shore.project(hit))
            a,b = coords[k-1],coords[k]
            point = hit.coords[0]
            # Reuse a vertex if the contact rounds to it in the encoded drawing.
            point = next((v for v in (a,b) if grid(v)==grid(point)),point)
            if point not in (a,b):
                inserts[tuple(sorted((a,b)))].add(point)
            fixed.add(point)
            rivers[j][end] = point
            extensions.append(link)

    # Existing survey contacts must also survive simplification, including
    # points that coincide only after encoding to tenths of a millidegree.
    tips = {grid(line[end]) for line in rivers for end in (0,-1)}
    fixed.update(p for shore in shores for p in shore if grid(p) in tips)

    split_edges(outlines,inserts)
    return fixed


def bank_contacts(shores, banks):
    """Keep the bank closing a broad river mouth flush with the coast."""
    def edges(rings):
        return [(a,b) for ring in rings for a,b in zip(ring,ring[1:]) if a!=b]

    if not banks or not shores:
        return set()
    coast,water = edges(shores),edges(banks)
    index = STRtree(linestrings(coast))
    sides = linestrings(water)
    inserts = defaultdict(set)
    fixed = set()
    # Independently rounded copies may differ by a grid step. Require a
    # shared span well beyond that uncertainty, not just a crossing.
    for i,j in zip(*index.query(sides,predicate='dwithin',distance=1)):
        pairs = [(coast[j],sides[i]),(water[i],index.geometries[j])]
        ends = {p for edge,line in pairs for p in edge if line.distance(Point(p))<=1}
        if len(ends)!=2 or dist(*ends)<10:
            continue
        fixed.update(ends)
        for edge,_ in pairs:
            inserts[tuple(sorted(edge))].update(ends.difference(edge))

    split_edges(shores+banks,inserts)
    return fixed


def split_edges(outlines, inserts):
    # National borders and state fills can traverse the same edge backwards.
    for outline in outlines:
        if len(outline)<2:
            continue
        expanded = [outline[0]]
        for a,b in zip(outline,outline[1:]):
            points = inserts.get((a,b) if a<b else (b,a))
            if points:
                expanded.extend(sorted(points,key=lambda p:dist(a,p)))
            expanded.append(b)
        outline[:] = expanded


def trim_seams(groups, scales, fixed):
    """Trim a short overhang when a survey seam splits it into two strokes."""
    land = STRtree([Polygon(r) for r in groups[1]])
    obstacles = STRtree([Polygon(r) for r in groups[0]+groups[6]])
    ids = [(k,j) for k in (2,4) for j,z in enumerate(scales[k]) if z]
    rivers = [groups[k][j] for k,j in ids]
    lines = STRtree([LineString(r) for r in rivers])
    ends = survey.endpoints(rivers)
    for n,tail in enumerate(lines.geometries):
        if len(tail.coords)!=2 or tail.length>=300:
            continue
        start,finish = rivers[n]
        if len(ends[start])==1:
            start,finish = finish,start
        if len(ends[start])!=2 or len(ends[finish])!=1:
            continue
        if len(land.query(tail,predicate='intersects')) or len(obstacles.query(
                tail,predicate='dwithin',distance=20)):
            continue
        line,end = next(pair for pair in ends[start] if pair[0] is not rivers[n])
        tip = Point(start)
        hits = land.query(tip,predicate='dwithin',distance=300-tail.length)
        if len(hits)!=1:
            continue
        i, = hits
        other = line[1 if end==0 else -2]
        ring = groups[1][i]
        mouth = survey.outlet(Polygon(ring),other,tip)
        if mouth is None or tip.distance(mouth)+tail.length>300 or (round(mouth.x),round(mouth.y))==other:
            continue
        removed = LineString([mouth,start,finish])
        if (len(lines.query(removed,predicate='dwithin',distance=20))!=2 or
                len(obstacles.query(removed,predicate='dwithin',distance=20))):
            continue
        line[end] = survey.pin(ring,mouth,fixed)
        # Keep stroke indices stable for captions and other references.
        k,j = ids[n]
        scales[k][j] = 0


def coastal_gaps(islands, lines, groups):
    """Search from the seaward end of each isolated group, never a fork."""
    for group in groups:
        ends = []
        for j in group:
            line = lines.geometries[j]
            for end in (0,-1):
                p = Point(line.coords[end])
                if len(lines.query(p,predicate='dwithin',distance=.0002))!=1:
                    continue
                for i in islands.query(p,predicate='within'):
                    gap = islands.geometries[i].exterior.distance(p)
                    if gap<.05:
                        ends.append((gap,i,j,end,p))
        if ends:
            _,i,j,end,p = min(ends)
            yield i,j,end,p


def shore_options(folder, shore, targets, sources, lines):
    """Only a surveyed cut between two coastal ties can reveal a missing inlet."""
    tips = STRtree([p for _,_,p in targets])
    for source in sources:
        indices = source.query(tips.geometries,predicate='dwithin',distance=.001)[1]
        near = STRtree(source.geometries[sorted(set(indices))])
        for a,b,arc in coast.crossings(shore,near):
            if b>shore.length or not .0001<b-a<3*arc.length:
                continue
            hits = tips.query(arc,predicate='dwithin',distance=.001)
            if not len(hits):
                continue
            before = substring(shore,a,b)
            boundary = [*arc.coords,*list(before.coords)[-2:0:-1]]
            if len(boundary)<3:
                continue
            cut = Polygon(boundary)
            if not cut.is_valid or not cut.exterior.is_ccw:
                continue
            if coast.deep_inlet(arc,b-a):
                # Long detours around a bay need an exact survey tie plus
                # one continuous body of water reaching the old coast.
                hits = tips.query(arc,predicate='dwithin',distance=.00002)
                if not len(hits):
                    continue
                bounds,water = worldcover.coverage(folder,cut)
                if cut.difference(bounds).area>1e-10:
                    continue
                pool = max(get_parts(cut.intersection(water)),key=lambda p:p.area,default=None)
                if pool is None or pool.area<.75*cut.area or pool.distance(before)>1e-7:
                    continue
                hits = [k for k in hits if pool.distance(tips.geometries[k])<=.001]
            edge = arc.simplify(.00015)
            for k in hits:
                j,end,tip = targets[k]
                gap = edge.distance(tip)
                if gap>.001:
                    continue
                # Trim an overhang, but extend only in the direction of flow
                # indicated by the final reach. Do not cross another channel.
                prev = Point(lines.geometries[j].coords[1 if end==0 else -2])
                if gap>.0002 and not cut.covers(tip) and not coast.extension(edge,tip,prev):
                    continue
                mouth = edge.interpolate(edge.project(tip))
                if len(lines.query(LineString([tip,mouth]),predicate='crosses')):
                    continue
                yield gap,j,end,tip,edge,b-a,cut


def rank_shores(folder, options):
    # An exact match at a mouth can replace kilometres of better banks.
    # Compare only the strips on which the surveys disagree. At each
    # tip try the least misclassified area first, then the shortest join.
    groups = defaultdict(list)
    for option in options:
        groups[option[1]].append(option)
    ranked = []
    for choices in groups.values():
        scores = [0]*len(choices)
        if len(choices)>1:
            first = choices[0][-1]
            delta = union_all([first.symmetric_difference(cut) for *_,cut in choices[1:]])
            if delta.area:
                bounds,water = worldcover.coverage(folder,delta)
                if delta.difference(bounds).area<1e-10:
                    wet = delta.intersection(water)
                    scores = [cut.intersection(delta).symmetric_difference(wet).area
                              for *_,cut in choices]
        for score,option in zip(scores,choices):
            ranked.append((score-min(scores),option))
    for _,option in sorted(ranked,key=lambda pair:(pair[0],pair[1][0])):
        yield option[:-1]


def preserves_land(current, candidate, roads, banks, places):
    lost = current.difference(candidate)
    if any(len(t.query(lost,predicate='intersects')) for t in (roads,banks,places)):
        return False
    # Some coastal towns already sit slightly offshore. Do not increase
    # that discrepancy, even when the cut misses the town.
    return all(p.distance(candidate)<=p.distance(current)+.0002 for p in
               places.geometries[places.query(lost,predicate='dwithin',distance=.01)])


def recover_shores(folder, rings, neighbours, rivers, fixed, islands, lines, groups,
                   banks, places, roads, cached):
    targets = defaultdict(list)
    for i,j,end,p in coastal_gaps(islands,lines,groups):
        targets[i].append((j,end,p))
    if not targets:
        return
    windows = [p.buffer(.01) for group in targets.values() for _,_,p in group]
    sources = STRtree(big_coast.coastlines(folder)),survey.radar_shores(folder,windows,cached)
    for i,group in targets.items():
        current = islands.geometries[i]
        options = shore_options(folder,current.exterior,group,sources,lines)
        others = STRtree([*neighbours,*(p for j,p in enumerate(islands.geometries) if j!=i)])
        done = set()
        for _,j,end,tip,edge,length in rank_shores(folder,options):
            if j in done:
                continue
            fit = coast.fit(current.exterior,[(i,edge,length)],fixed.intersection(rings[i]),others,roads)
            if not fit:
                continue
            candidate = coast.polygon(fit[0])
            if not preserves_land(current,candidate,roads,banks,places):
                continue
            lost = current.difference(candidate)
            if any(lines.geometries[k].intersection(lost).length>(.001 if k==j else .00015)
                   for k in lines.query(lost,predicate='intersects')):
                continue
            shore = candidate.exterior
            mouth = shore.interpolate(shore.project(tip))
            if mouth.distance(tip)>.001:
                continue
            rings[i] = fit[0]
            rivers[j][end] = survey.pin(rings[i],Point(mouth.x*1e5,mouth.y*1e5),fixed)
            done.add(j)
            current = coast.polygon(rings[i])


def reachable(start, graph, lengths, targets):
    """Follow recorded reaches, returning the shortest route to a target."""
    parents,costs = river_order.drainage(start,graph,lengths)
    hits = costs.keys() & targets
    if not hits:
        return
    node = min(hits,key=lambda p:(costs[p],p))
    path = []
    while node!=start:
        node,i = parents[node]
        path.append(i)
    return path


def continuation(p, i, source, graph, lengths, drains, drawn):
    # Join the nearest recorded vertex, including at a T junction.
    line = source.geometries[i]
    q = min(line.coords,key=lambda a:dist(a,p))
    if dist(q,p)>.0006:
        return
    tie = LineString([p,q])
    if q in drains:
        return [tie]
    if i in drawn:
        return
    at = line.project(Point(q))
    options = []
    for end,d in ((line.coords[0],0),(line.coords[-1],line.length)):
        ids = reachable(end,graph,lengths,drains)
        if ids is None or i in ids or drawn.intersection(ids):
            continue
        path = [tie]
        if at!=d:
            path.append(substring(line,at,d))
        path.extend(source.geometries[k] for k in ids)
        options.append(path)
    if options:
        return min(options,key=lambda path:sum(part.length for part in path))


def missing_bank(p, surfaces, islands, obstacles):
    # A river can stop at a broad channel that was dropped because the
    # separately digitised banks missed its endpoint by a drawing pixel.
    hits = surfaces.query(Point(p),predicate='dwithin',distance=.0002)
    if len(hits)!=1:
        return
    body = surfaces.geometries[hits[0]]
    if any(len(t.query(body,predicate='intersects')) for t in obstacles):
        return
    island = islands.geometries[islands.nearest(Point(p))]
    if body.distance(island.exterior)>.0002:
        return
    clipped = set_precision(body.intersection(island),.00001)
    if not isinstance(clipped,Polygon) or clipped.is_empty or clipped.interiors:
        return
    if clipped.exterior.distance(Point(p))<=.0002:
        return clipped


def recover_links(channels, drawn, features, rivers, groups, islands, banks, obstacles):
    """Restore omitted courses only if the far end has a known outlet."""
    source = STRtree([line for _,line in channels])
    isolated = {i for group in groups for i in group}
    drains = {(x/1e5,y/1e5) for j,line in enumerate(rivers) if j not in isolated
              for x,y in (line[0],line[-1])}
    # Keep holes as separate obstacles. Restoring complex island groups
    # requires the full bank treatment in the initial drawing pass.
    surfaces,holes = [],[]
    for feature in features:
        for ring in feature['geometry']['rings']:
            body = Polygon(ring)
            if body.is_valid:
                (holes if body.exterior.is_ccw else surfaces).append(body)
    surfaces = STRtree(surfaces)
    obstacles = [banks,*obstacles,STRtree(holes)]
    component = {}
    graph,lengths = river_order.channel_graph(channels)
    for nodes in river_order.components(graph):
        for p in nodes:
            component[p] = nodes
            if len(banks.query(Point(p),predicate='dwithin',distance=.0002)):
                drains.add(p)

    for group in groups:
        starts = {(x/1e5,y/1e5) for j in group for x,y in (rivers[j][0],rivers[j][-1])}
        nodes = {p for start in starts for p in component.get(start,())}
        if not nodes or nodes & drains:
            continue
        options = []
        for p in sorted(nodes):
            # Survey seams at half-degree intervals can separate a pair
            # of endpoints. Require a unique receiver within about 55 m.
            if len(graph[p])==1 and min(abs(2*v-round(2*v)) for v in p)<=.002:
                hits = [i for i in source.query(Point(p),predicate='dwithin',distance=.0005)
                        if source.geometries[i].coords[0] not in nodes]
                if len(hits)==1:
                    tail = continuation(p,hits[0],source,graph,lengths,drains,drawn)
                    if tail:
                        options.append((p,tail,None))
            if p not in starts:
                body = missing_bank(p,surfaces,islands,obstacles)
                if body is not None:
                    options.append((p,[],body))
        if len(options)!=1:
            continue
        p,tail,body = options[0]
        ids = reachable(p,graph,lengths,starts)
        if ids is not None and not drawn.intersection(ids):
            yield [source.geometries[i] for i in ids]+tail,body,p


def restore(folder, groups, scales, channels, drawn, features, sites, routes, fixed, cached):
    rivers = [line for k in (2,4) for line,z in zip(groups[k],scales[k]) if z]
    lines = drawing(rivers)
    islands = STRtree(list(map(coast.polygon,groups[1])))
    banks = STRtree(list(map(coast.polygon,groups[6])))
    isolated = list(survey.isolated(islands,banks,lines))
    places,_ = survey.chart_points(sites)
    roads = STRtree([*routes,*drawing(groups[3]+groups[5]).geometries])
    recover_shores(folder,groups[1],list(map(coast.polygon,groups[0])),rivers,fixed,
                   islands,lines,isolated,banks,places,roads,cached)

    # A corrected shore may already drain more than one group.
    islands = STRtree(list(map(coast.polygon,groups[1])))
    isolated = list(survey.isolated(islands,banks,drawing(rivers)))
    pins = set()
    for path,body,p in recover_links(channels,drawn,features,rivers,isolated,islands,banks,[places,roads]):
        if body is not None:
            shore = body.exterior
            point = shore.interpolate(shore.project(Point(p)))
            ring = coast.grid(shore)
            survey.pin(ring,Point(point.x*1e5,point.y*1e5),pins)
            groups[6].append(ring)
            scales[6].append(river_order.zoom(body.length/2,body.length>.5))
        for part in path:
            line = coast.grid(part.simplify(.00035))
            groups[4].append(line)
            scales[4].append(river_order.zoom(part.length,False))
            pins.update((line[0],line[-1]))
    return pins
