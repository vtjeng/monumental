"""Repair gaps in tiled river surveys before ranking the connected reaches."""
from collections import defaultdict
from math import dist

from shapely import LineString, Point, STRtree

from river_order import components

# Degrees on low-latitude sheets. HydroRIVERS uses 15 arc-second cells.
CELL = 15/3600
SHORT = .0005
SEARCH = 2*CELL


def candidates(records, outlets, sheet, source):
    """Find a unique nearby course with an independent path to water."""
    ends = {p for _,line in records for p in (line[0],line[-1])}
    graph = defaultdict(list)
    for i,(_,line) in enumerate(records):
        a = line[0]
        for b in line[1:]:
            if b in ends:
                graph[a].append((b,i))
                graph[b].append((a,i))
                a = b
    groups = {p:group[0] for group in components(graph) for p in group}
    draining = {groups[p] for p in outlets if p in groups}
    for p,edges in graph.items():
        if len(edges)!=1 or groups[p] in draining:
            continue
        _,i = edges[0]
        tip = Point(p)
        near = {j:tip.distance(source.geometries[j])
                for j in source.query(tip,predicate='dwithin',distance=SEARCH) if j!=i}
        if not near:
            continue
        j = min(near,key=near.get)
        radius = SHORT if near[j]<=SHORT else SEARCH
        if not near[j] or sum(d<=radius for d in near.values())!=1:
            continue
        name,line = records[j]
        if groups[line[0]] not in draining:
            continue
        q = min(line,key=lambda v:dist(p,v))
        cuts = [(k,round(v/sheet)*sheet) for k,v in enumerate(p)
                if abs(v-round(v/sheet)*sheet)<=.001]
        # Adjacent sheets can overshoot the cut. Attaching a matching
        # river to its first bend would create a false third arm.
        if cuts and q not in ends and name and name==records[i][0]:
            tips = [end for end,bend in ((line[0],line[1]),(line[-1],line[-2]))
                    if bend==q and dist(p,end)<=SEARCH and len(graph[end])==1
                    and any(abs(end[k]-cut)<=.001 for k,cut in cuts)]
            if len(tips)==1:
                q = tips[0]
        if dist(p,q)>SEARCH:
            continue
        if q in ends:
            if len(graph[q])!=1 or not cuts:
                continue
            if dist(p,q)>SHORT and (not name or name!=records[i][0]):
                continue
        elif not cuts and dist(p,q)>SHORT:
            continue
        yield groups[p],p,q,i,j


def sides(line, at, length):
    return (line.interpolate(max(0,at-length)),line.interpolate(at+length))


def fork(tip, before, main, survey, upstream, nearby):
    # Require the two incoming arms to feed the same downstream reach.
    # Use the finer survey's actual bend, never the coarse grid junction.
    matches = set()
    for key in nearby:
        if len(upstream[key])<2:
            continue
        xy = survey[key][2].coords[0]
        vertex = Point(xy)
        q = min(main.coords,key=lambda v:dist(xy,v))
        if dist(xy,q)>.001 or tip.distance(Point(q))>SEARCH:
            continue
        # Compare all three approaches at the same distance from the fork.
        arms = [key,*upstream[key]]
        def match(point):
            if point.distance(vertex)>CELL:
                return closest(survey,arms,[point],1.5*CELL)

        left,right = sides(main,main.project(Point(q)),3*CELL)
        a,b = match(left),match(right)
        c = match(before(3*CELL-tip.distance(Point(q))))
        if key in (a,b) and None not in (a,b,c) and len({a,b,c})==3:
            matches.add(q)
    if len(matches)==1:
        return matches.pop()


def closest(survey, keys, samples, tolerance):
    """Choose a unique reach that fits every sample within tolerance."""
    def error(k):
        return max(survey[k][2].distance(point) for point in samples)
    matches = sorted((error(k),k) for k in keys)
    if not matches or matches[0][0]>tolerance:
        return
    if len(matches)==1 or matches[0][0]<matches[1][0]:
        return matches[0][1]


def supported(p, q, branch, main, survey, upstream, nearby):
    tip,receiver = Point(p),Point(q)
    def before(length):
        return branch.interpolate(length if p==branch.coords[0] else -length)

    if q in (main.coords[0],main.coords[-1]):
        # A short gap can still separate two parallel headwaters.
        a = before(CELL)
        b = main.interpolate(CELL if q==main.coords[0] else -CELL)
        if a.distance(b)<.75*(a.distance(tip)+b.distance(receiver)):
            return
        # At a confluence the closest reach to the tip can be a side
        # channel. Match the full approach on both sides of the seam.
        k = closest(survey,nearby,[a,tip,receiver,b],SEARCH)
        if k is None:
            return
        flow = survey[k][2]
        # Both arms must agree independently. Comparing a to b alone
        # can hide a reversed reach on one side of a long gap.
        if flow.project(a)>=flow.project(tip) or flow.project(b)<=flow.project(receiver):
            return
        if flow.project(b)-flow.project(a)<CELL/2:
            return
        if dist(p,q)>SHORT and flow.project(receiver)<=flow.project(tip):
            return
        if max(flow.distance(tip),flow.distance(receiver))<=1.5*CELL:
            return q
    elif dist(p,q)<=SHORT:
        # For an almost touching tributary the grid often misses the
        # exact fork. Require the surveyed stem to pass through the gap.
        k = closest(survey,nearby,[tip,receiver],SHORT)
        if k is None:
            return
        flow = survey[k][2]
        a,b = sides(main,main.project(receiver),CELL)
        if (abs(flow.project(a)-flow.project(b))>CELL
                and before(CELL).distance(main)>CELL/2):
            return q
    else:
        return fork(tip,before,main,survey,upstream,nearby)


def attachment(line, tip, target):
    # A cut can overshoot a bend on either sheet. Keep the previous
    # vertex only if it gives a shorter crossing within the same gap.
    if len(line)>2:
        bend = line[1] if line[0]==tip else line[-2]
        if max(dist(bend,tip),dist(bend,target))<dist(tip,target):
            return bend
    return tip


def connect(line, joins):
    """Apply the same seam geometry that was tested for crossings."""
    for end in (0,-1):
        tip = line[end]
        if tip not in joins:
            continue
        target = joins[tip]
        if attachment(line,tip,target)!=tip:
            line[end] = target
        else:
            line.insert(0 if end==0 else len(line),target)


def joins(records, outlets, load_survey, sheet):
    """Return only unambiguous extensions, without chaining inferred links."""
    source = STRtree([LineString(line) for _,line in records])
    gaps = list(candidates(records,outlets,sheet,source))
    if not gaps:
        return {}
    survey = load_survey([Point(p) for _,p,_,_,_ in gaps])
    if not survey:
        return {}
    keys = list(survey)
    flows = STRtree([survey[k][2] for k in keys])
    upstream = defaultdict(list)
    for key,(down,_,_) in survey.items():
        upstream[down].append(key)
    options = defaultdict(list)
    for group,p,q,i,j in gaps:
        branch,main = source.geometries[i],source.geometries[j]
        hits = flows.query(Point(p),predicate='dwithin',distance=SEARCH)
        target = supported(p,q,branch,main,survey,upstream,[keys[k] for k in hits])
        if target is None:
            continue
        start = attachment(records[i][1],p,target)
        link = LineString([start,target])
        radius = max(SHORT,dist(p,target))
        if (len(source.query(Point(target),predicate='dwithin',distance=radius))==2
                and len(source.query(link,predicate='intersects'))==2
                and link.intersection(branch).equals(Point(start))
                and link.intersection(main).equals(Point(target))):
            options[group].append((p,target))
    return dict(rows[0] for rows in options.values() if len(rows)==1)
