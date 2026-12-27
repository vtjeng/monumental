"""Compare candidate map positions with radar, WorldCover and long-term water."""
from shapely import Point, STRtree, get_parts, set_precision, union_all

from global_water import occurrence
import survey
import worldcover


MARGIN = .0005  # About five WorldCover pixels at the equator.


def radar_water(folder, cells):
    lakes,open_water = [],[]
    tiles = survey.tiles(folder,cells,False)
    for name in tiles:
        lakes.extend(get_parts(survey.tile(folder,name,'BH080')))
        open_water.extend(get_parts(survey.tile(folder,name,'BH140')))
        # survey.tile returns the land left after subtracting the sea.
        coast = survey.tile(folder,name,'BA040')
        open_water.extend(get_parts(survey.tile_bounds(name).difference(coast)))
    return lakes,open_water,{name[:-1] for name in tiles}


class WaterSurvey:
    def __init__(self, folder, sites):
        folder.mkdir(exist_ok=True)
        self.folder = folder
        cells = survey.radar_cells(p.buffer(MARGIN,cap_style='square') for p in sites)
        lakes,open_water,self.cells = radar_water(folder,cells)
        self.lakes = STRtree(lakes)
        self.open_water = STRtree(open_water)

    def submerged(self, x, y, *, for_search=False):
        point = Point(x,y)
        in_open_water = len(self.open_water.query(point,predicate='covered_by'))>0
        radar = self.open_water if in_open_water else self.lakes
        if not in_open_water and not len(radar.query(point,predicate='covered_by')):
            return False
        # A bank may have shifted since the radar survey. A point inside
        # the old channel is enough to seek a named alternative if the
        # satellite checks below still confirm the full neighbourhood.
        # Discarding an unmatched sample requires the full radar margin.
        area = point.buffer(MARGIN)
        water = union_all(radar.geometries[radar.query(area)])
        if not water.covers(area) and not (for_search and in_open_water and water.contains(point)):
            return False
        if in_open_water:
            # A tidal flat or a moving channel can look wet in both
            # snapshots. Check the entire Landsat neighbourhood too.
            pixels = occurrence(self.folder,x,y)
            # Look for a named replacement if the whole neighbourhood
            # averages 90% and no pixel is predominantly dry. Dropping
            # an unmatched sample still requires 90% in every pixel.
            if len(pixels)!=25 or not all(50<v<=100 for v in pixels):
                return False
            if (sum(pixels)/25 if for_search else min(pixels))<90:
                return False
        bounds,water = worldcover.coverage(self.folder,area)
        if not set_precision(bounds,1e-7).covers(area):
            return False
        if set_precision(water,1e-7).covers(area):
            return True
        if in_open_water:
            return False
        # A seasonal reservoir can look dry in a single year. Accept
        # the radar evidence if every pixel in a five-by-five Landsat
        # neighbourhood was water in most observations. Exclude no-data.
        pixels = occurrence(self.folder,x,y)
        return len(pixels)==25 and all(50<v<=100 for v in pixels)

    def dry(self, x, y):
        area = Point(x,y).buffer(MARGIN)
        if any(len(layer.query(area,predicate='intersects')) for layer in (self.lakes,self.open_water)):
            return False
        # A proposed replacement can fall outside the original sample.
        # Absence of a radar tile cannot establish dry ground.
        missing = survey.radar_cells([area])-self.cells
        if missing:
            lakes,channels,covered = radar_water(self.folder,missing)
            if covered!=missing or any(area.intersects(p) for p in lakes+channels):
                return False
        bounds,water = worldcover.coverage(self.folder,area)
        return set_precision(bounds,1e-7).covers(area) and water.disjoint(area)
