"""Recover named lake outlines where radar and satellite water agree."""
from shapely import Polygon, STRtree, get_parts, set_precision, union_all

import shore
import survey
import worldcover


def basins(folder, names, anchors):
    # Merge only pieces along tile seams. An inland tile can contain
    # thousands of unrelated ponds. A survey edge is never a bank.
    sites = STRtree(anchors)
    seams = []
    for name in names:
        boundary = survey.tile_bounds(name).boundary
        for part in get_parts(survey.tile(folder,name,'BH080')):
            if part.intersects(boundary):
                seams.append(part)
            elif len(sites.query(part,predicate='contains')):
                yield part
    edge = union_all([survey.tile_bounds(n) for n in names]).boundary
    for part in get_parts(union_all(seams)):
        if part.disjoint(edge) and len(sites.query(part,predicate='contains')):
            yield part


def sources(folder, anchors, cached):
    cells = survey.radar_cells(anchors)
    def tiles():
        return sorted(f.stem for f in folder.glob('*.zip') if f.stem[:-1] in cells)
    names = tiles()
    if not cached:
        shore.fetch_tiles(folder,cells-{n[:-1] for n in names})
        names = tiles()
    return basins(folder,names,anchors)


def discover(folder, anchors, land, protected, cached):
    """Yield isolated lakes in degrees. Leave network connections for review."""
    ground = STRtree(land)
    occupied = STRtree(protected)
    sites = [p for p in anchors if len(ground.query(p,predicate='within'))==1
             and not len(occupied.query(p,predicate='intersects'))]
    labels = STRtree(sites)
    for body in sources(folder,sites,cached):
        # Keep a point symbol for small pools. This area is roughly
        # one square kilometre in the latitudes covered by these maps.
        if body.area<.0001:
            continue
        lake = set_precision(body.simplify(.0003),.0001)
        if not isinstance(lake,Polygon) or lake.is_empty or len(lake.interiors)!=len(body.interiors):
            continue
        if (len(ground.query(Polygon(lake.exterior),predicate='within'))!=1
                or len(occupied.query(lake,predicate='intersects'))):
            continue
        # A seasonal reservoir may be much larger in either survey.
        # Check a single connected water body containing the same point.
        bounds,water = worldcover.coverage(folder,body)
        if body.difference(bounds).area>1e-10:
            continue
        wet = get_parts(set_precision(water,1e-7))
        for i in labels.query(lake,predicate='contains'):
            observed = next((p for p in wet if p.contains(sites[i])),None)
            if observed is None:
                continue
            overlap = observed.intersection(lake).area
            if overlap>=.85*lake.area and overlap>=.75*observed.area:
                yield lake
                break
