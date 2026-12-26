"""EC JRC/Google Global Surface Water, https://global-surface-water.appspot.com/download.
Pekel et al., Nature 540, 418–422 (2016), https://doi.org/10.1038/nature20584.
"""
from math import floor


def occurrence(folder, x, y, *, fetch=True):
    """Global Surface Water v1.5 occurrence around a village, 1984–2024."""
    cache = folder/'occurrence-2024'
    file = cache/f'{x:.4f}_{y:.4f}.bin'
    if file.exists():
        return file.read_bytes()
    if not fetch:
        return b''

    import rasterio
    from rasterio.windows import Window

    west,south = floor(x/10)*10,floor(y/10)*10
    north = south+10
    tile = f'{abs(west)}{"E" if west>=0 else "W"}_{abs(north)}{"N" if north>=0 else "S"}'
    url = ('https://s3.waw4-1.cloudferro.com/swift/v1/global-surface-water/'
           f'download2024/Aggregated/VER1-5/occurrence/occurrence_{tile}_v1_5_2024.tif')
    cache.mkdir(exist_ok=True)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='60',
                      GDAL_HTTP_MAX_RETRY='2',GDAL_HTTP_RETRY_DELAY='2'):
        with rasterio.open(url) as src:
            row,col = src.index(x,y)
            # A truncated window at a tile edge cannot establish open water.
            if row<2 or col<2 or row+2>=src.height or col+2>=src.width:
                return b''
            pixels = src.read(1,window=Window(col-2,row-2,5,5)).tobytes()
    file.write_bytes(pixels)
    return pixels
