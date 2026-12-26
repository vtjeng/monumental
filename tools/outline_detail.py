"""Restore survey vertices without folding an outline back on itself."""
from itertools import pairwise

from shapely import LineString, STRtree, linestrings


def conflicts(points, owners):
    if len(points)<3 or LineString(points).is_simple:
        return
    segments = linestrings(list(pairwise(points)))
    for i,j in zip(*STRtree(segments).query(segments,predicate='intersects')):
        if i>=j:
            continue
        # Neighbours should share exactly one endpoint.
        if j==i+1 or (i==0 and j==len(segments)-1):
            if segments[i].intersection(segments[j]).length==0:
                continue
        yield owners[i]
        yield owners[j]


def refine(outlines, detail):
    """Make one choice per edge, even when neighbours trace it in reverse."""
    outlines = list(outlines)
    survey = {}
    arcs = {}
    for ring in outlines:
        anchors = set(ring)
        for a,b in pairwise(ring):
            if a==b:
                continue
            edge = min(a,b),max(a,b)
            if edge not in arcs:
                survey[edge] = detail(*edge)
                arcs[edge] = [(round(x),round(y)) for x,y in survey[edge]]
            # The other way round a small island can also fit the corridor.
            if any(p in anchors and p!=a and p!=b for p in arcs[edge]):
                arcs[edge] = []

    def trace(ring):
        points = [ring[0]]
        owners = []
        for a,b in pairwise(ring):
            if a==b:
                continue
            edge = min(a,b),max(a,b)
            interior = arcs[edge]
            for p in [*(interior if a<b else reversed(interior)),b]:
                if points[-1]!=p:
                    points.append(p)
                    owners.append(edge)
        return points,owners

    # Retry a crossing at the finest grid the atlas can store. If the
    # bend still crosses, keep the original chord and recheck its neighbours.
    precise = set()
    while True:
        failed = {edge for ring in outlines for edge in conflicts(*trace(ring)) if arcs[edge]}
        if not failed:
            break
        for edge in failed:
            if edge in precise:
                arcs[edge] = []
            else:
                arcs[edge] = [(round(x,1),round(y,1)) for x,y in survey[edge]]
                precise.add(edge)
    for ring in outlines:
        ring[:] = trace(ring)[0]
