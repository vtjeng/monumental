"""Recover named lake outlines where radar and satellite water agree."""
from shapely import Polygon, STRtree, get_parts, set_precision, union_all

import shore
import survey
import worldcover


def tiles(folder, cells, cached):
    def available():
        return sorted(f.stem for f in folder.glob('*.zip') if f.stem[:-1] in cells)
    names = available()
    missing = cells-{n[:-1] for n in names}
    if missing and not cached:
        shore.fetch_tiles(folder,missing)
        names = available()
    return names


def sources(folder, anchors, cached):
    # Follow only named basins across seams. The label can be on the
    # seam itself, so require a strict interior point only after joining.
    sites = STRtree(anchors)
    pending = survey.radar_cells(anchors)
    tried = set()
    bounds,edges = [],[]
    while pending:
        tried.update(pending)
        for name in tiles(folder,pending,cached):
            cell = survey.tile_bounds(name)
            bounds.append(cell)
            border = cell.boundary
            for part in get_parts(survey.tile(folder,name,'BH080')):
                if part.intersects(border):
                    edges.append(part)
                elif len(sites.query(part,predicate='contains')):
                    yield part
        # Keep the unlabelled pieces too. A long inlet can turn back
        # into a previously visited cell on the far side of a peninsula.
        limit = union_all(bounds).boundary
        pending = set()
        pieces = get_parts(union_all(edges))
        edges = []
        for part in pieces:
            if part.disjoint(limit):
                if len(sites.query(part,predicate='contains')):
                    yield part
                continue
            edges.append(part)
            if len(sites.query(part,predicate='covers')):
                # Sample both sides of the edge at survey precision.
                cut = part.intersection(limit)
                pending.update(survey.radar_cells([cut.buffer(1e-6)]))
        pending -= tried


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
