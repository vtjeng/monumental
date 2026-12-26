"""High-resolution shores from USGS/NGA SRTM Water Body Data (2000).
Source https://doi.org/10.5066/F79G5K8R. Mirror of USGS version 2.1 tiles.
"""
from pathlib import Path
import subprocess
import re

import shapefile
from shapely import box, build_area, MultiLineString, Point, Polygon, get_parts, set_precision, union_all
from shapely.ops import substring

SOURCE = 'https://srtm.kurviger.de/SWBD/SWBDeast/'

def archive_url(name):
    return SOURCE if name.startswith('e') else SOURCE.replace('SWBDeast','SWBDwest')


def fetch_tiles(folder, cells):
    # A cell can have a different regional suffix from its neighbour.
    # Use only listed files. Open ocean can be absent from the archive.
    for half in sorted({cell[0] for cell in cells}):
        index = subprocess.check_output(['curl','-fsSL','--retry','2',archive_url(half)],text=True)
        names = set(re.findall(r'([ew]\d{3}[ns]\d{2}[a-z])\.zip',index))
        if not names:
            raise ValueError('Empty SWBD index for '+half)
        for name in sorted(names):
            if name[:-1] in cells:
                swbd_archive(folder,name)


def swbd_archive(folder, name):
    path = Path(folder)/(name+'.zip')
    if not path.exists():
        temp = path.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','2',archive_url(name)+path.name,'-o',str(temp)],check=True)
        temp.replace(path)
    return path


def landmask(folder, bounds):
    """Dissolve BA040 (ocean) before extracting complete island outlines."""
    west, south, east, north = bounds
    ocean = []
    for x in range(west,east):
        for y in range(south,north):
            # No SWBD file for tiles containing only open sea.
            if (y == -9 and 105 <= x < 110) or (y == -6 and x in (109,111,113,115)):
                ocean.append(box(x,y,x+1,y+1))
                continue
            path = swbd_archive(folder,f'e{x:03d}s{-y:02d}e')
            with shapefile.Reader(str(path)) as src:
                for row in src.iterShapeRecords():
                    if row.record['FACC_code'] == 'BA040':
                        # Some SWBD rings have reversed winding. Reconstruct holes
                        # by containment and snap away roundoff at tile edges.
                        pts = row.shape.points
                        cuts = list(row.shape.parts) + [len(pts)]
                        rings = [pts[a:b] for a,b in zip(cuts,cuts[1:])]
                        poly = build_area(MultiLineString(rings))
                        ocean.append(set_precision(poly,1e-7))
    tile = box(*bounds)
    return tile.difference(union_all(ocean))

def islands(folder,bounds):
    tile = box(*bounds)
    land = landmask(folder,bounds)
    return [p for p in get_parts(land)
            if p.area > .00004 and p.disjoint(tile.boundary)]

def bengkulu(folder, sumatra):
    """Join the two charts at actual coastline crossings inside the tile."""
    bounds = (102,-4,103,-3)
    inside = box(*bounds).buffer(-.001)
    old = sumatra.exterior
    new = max(get_parts(landmask(folder,bounds)),key=lambda p: p.area).exterior
    crossings = sorted((old.project(p),new.project(p))
                       for p in get_parts(old.intersection(new)) if inside.contains(p))
    if len(crossings) < 2:
        raise ValueError("No common endpoints along the Bengkulu coast")
    a,u = crossings[0]
    b,v = crossings[-1]
    polygon = Polygon([*substring(old,0,a).coords[:-1],
                       *substring(new,u,v).coords,
                       *substring(old,b,old.length).coords[1:]], sumatra.interiors)
    if not polygon.is_valid or b-a > 1 or abs(v-u) > 1.5:
        raise ValueError('Unexpected shoreline at Bengkulu')
    return polygon

def shorelines(folder):
    """Match islands by area overlap. After matching, append leftover Banda islets."""
    complete = islands(folder,(105,-9,116,-5))
    complete.extend(islands(folder,(122,-6,124,-4)))  # Buton and Muna
    banda = islands(folder,(129,-5,130,-4))
    def replace(part):
        if part.contains(Point(102.5,-3.5)):
            return bengkulu(folder,part)
        for group in (complete,banda):
            for candidate in group:
                if not .4 < candidate.area / part.area < 2.5: continue
                if part.intersection(candidate).area > .5*min(part.area,candidate.area):
                    group.remove(candidate)
                    return candidate
        return part
    return replace,banda
