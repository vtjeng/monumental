"""EC JRC/Google Global Surface Water, https://global-surface-water.appspot.com/download.
Pekel et al., Nature 540, 418–422 (2016), https://doi.org/10.1038/nature20584.
"""
from math import ceil, floor


def product(layer, x, y):
    west,north = floor(x/10)*10,floor(y/10)*10+10
    tile = f'{abs(west)}{"E" if west>=0 else "W"}_{abs(north)}{"N" if north>=0 else "S"}'
    return ('https://s3.waw4-1.cloudferro.com/swift/v1/global-surface-water/'
            f'download2024/Aggregated/VER1-5/{layer}/{layer}_{tile}_v1_5_2024.tif')


def lost_water(folder, basin):
    """Former permanent or seasonal water with no wet month in 2024."""
    from shapely import Polygon, from_wkb, union_all
    from shapely.geometry import shape

    x,y,u,v = basin.bounds
    # Require full coverage. Do not extrapolate at a tile boundary.
    if product('transitions',x,y)!=product('transitions',u,v):
        return Polygon()
    bounds = floor(x*100)/100,floor(y*100)/100,ceil(u*100)/100,ceil(v*100)/100
    cache = folder/'lost-water-2024'
    file = cache/('_'.join(f'{a:.2f}' for a in bounds)+'.wkb')
    if file.exists():
        return from_wkb(file.read_bytes())

    import rasterio
    from rasterio.features import shapes

    def read(layer):
        with rasterio.open(product(layer,x,y)) as src:
            window = src.window(*bounds).round_lengths().round_offsets()
            return src.read(1,window=window,masked=True).filled(255),src.window_transform(window)

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='60',
                      GDAL_HTTP_MAX_RETRY='2',GDAL_HTTP_RETRY_DELAY='2'):
        change,transform = read('transitions')
        months,grid = read('seasonality')
    # The two published origins differ by floating-point roundoff.
    if not transform.almost_equals(grid,precision=1e-10) or change.shape!=months.shape:
        raise ValueError('Unaligned Global Surface Water grids')
    # JRC transition classes 3 and 6 record loss of permanent and
    # seasonal water. Zero months alone could be a dry year.
    dry = ((change==3)|(change==6)) & (months==0)
    result = union_all([shape(g).buffer(0) for g,_ in shapes(change,mask=dry,transform=transform)])
    cache.mkdir(exist_ok=True)
    file.write_bytes(result.wkb)
    return result


def occurrence(folder, x, y, *, fetch=True, radius=2):
    """Global Surface Water v1.5 occurrence around a point, 1984–2024."""
    cache = folder/'occurrence-2024'
    suffix = '' if radius==2 else f'_r{radius}'
    file = cache/f'{x:.4f}_{y:.4f}{suffix}.bin'
    if file.exists():
        return file.read_bytes()
    if not fetch:
        return b''

    import rasterio
    from rasterio.windows import Window

    url = product('occurrence',x,y)
    cache.mkdir(exist_ok=True)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='60',
                      GDAL_HTTP_MAX_RETRY='2',GDAL_HTTP_RETRY_DELAY='2'):
        with rasterio.open(url) as src:
            row,col = src.index(x,y)
            # A truncated window at a tile edge cannot establish open water.
            if row<radius or col<radius or row+radius>=src.height or col+radius>=src.width:
                return b''
            side = 2*radius+1
            pixels = src.read(1,window=Window(col-radius,row-radius,side,side)).tobytes()
    file.write_bytes(pixels)
    return pixels
