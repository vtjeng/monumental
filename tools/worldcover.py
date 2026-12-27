"""Permanent water from small windows of ESA WorldCover 2021 v200."""
from functools import lru_cache
from math import floor

from shapely import box, from_wkb, get_parts, union_all
from shapely.geometry import shape


def window_file(folder, x, y):
    return folder/'worldcover-2021'/f'{x:.2f}_{y:.2f}.wkb'


@lru_cache(maxsize=32)
def window(folder, x, y):
    # The COGs use a three-degree grid. Never treat a tile boundary
    # as a bank. Return the actual coverage with the water mask.
    west,south = floor(x/3)*3,floor(y/3)*3
    tile = f'{"S" if south<0 else "N"}{abs(south):02}{"W" if west<0 else "E"}{abs(west):03}'
    # Match the hundredth-degree grid of the window centres. Both
    # neighbours must produce exactly the same coordinate at the seam.
    extent = box(round(x-.05,2),round(y-.05,2),round(x+.05,2),round(y+.05,2))
    bounds = extent.intersection(box(west,south,west+3,south+3))
    file = window_file(folder,x,y)
    file.parent.mkdir(exist_ok=True)
    if file.exists():
        return bounds,from_wkb(file.read_bytes())

    import rasterio
    from rasterio.features import shapes
    url = ('https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/'
           f'ESA_WorldCover_10m_2021_v200_{tile}_Map.tif')
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='2',
                      GDAL_HTTP_RETRY_DELAY='2',GDAL_HTTP_TIMEOUT='60'):
        with rasterio.open(url) as src:
            area = src.window(*bounds.bounds).round_lengths().round_offsets()
            pixels = src.read(1,window=area)
            transform = src.window_transform(area)
    # Retain the unsmoothed outline and its islands. Ignore isolated
    # patches smaller than one hectare at the equator.
    parts = (shape(g) for g,_ in shapes(pixels,mask=pixels==80,transform=transform))
    water = union_all([p.buffer(0) for p in parts if p.area>1e-6])
    file.write_bytes(water.wkb)
    return bounds,water


def water(folder, reach):
    return window(folder,round(reach.centroid.x,2),round(reach.centroid.y,2))


def along(folder, reach):
    # Adjacent windows overlap, leaving room to check both approaches.
    x,y,u,v = reach.bounds
    tiles = [window(folder,round(i*.05,2),round(j*.05,2))
             for i in range(round(x*20),round(u*20)+1)
             for j in range(round(y*20),round(v*20)+1)]
    return union_all([a for a,_ in tiles]),union_all([b for _,b in tiles])


def coverage(folder, region, *, fetch=True):
    """Cover a coastal revision with adjacent windows, omitting empty cells."""
    west,south,east,north = region.bounds
    cells = [((i+.5)/10,(j+.5)/10)
             for i in range(floor(west*10),floor(east*10)+1)
             for j in range(floor(south*10),floor(north*10)+1)
             if region.intersects(box(i/10,j/10,(i+1)/10,(j+1)/10))]
    tiles = []
    for x,y in cells:
        if not fetch and not window_file(folder,x,y).exists():
            continue
        try:
            tiles.append(window(folder,x,y))
        except OSError as error:
            # Some ocean tiles are absent from the catalogue. Leave
            # their footprints out of both masks. Fail on read errors.
            if not fetch or str(error) != 'HTTP response code: 404':
                raise
    return union_all([b for b,_ in tiles]),union_all([w for _,w in tiles])


def supports_land(gain, land, bounds, water):
    """Check a surveyed coast against the permanent water mask."""
    if gain.difference(bounds).area>1e-10:
        return False
    wet = gain.intersection(water).area
    if wet<=.25*gain.area:
        return True
    # Require a majority of dry ground even on a coast dotted with
    # ponds. Exclude only whole bodies clear of both the surveyed
    # shoreline and the window edge, where a channel could continue.
    if wet>=.5*gain.area:
        return False
    interior = bounds.buffer(-.00001)
    enclosed = sum(pool.intersection(gain).area for pool in get_parts(water)
                   if pool.intersects(gain) and interior.contains(pool) and land.contains_properly(pool))
    return wet-enclosed<=.25*(gain.area-enclosed)
