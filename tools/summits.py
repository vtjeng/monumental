"""Place unlabelled mountain profiles using surveyed summits and local relief."""
from functools import lru_cache
import math

import numpy as np
from PIL import Image
from shapely import Point, STRtree

from survey import distance, metres
from town_links import archive_path


# Mapzen Terrarium at zoom 10, in global pixel coordinates.
WORLD = 256 * 2**10
RADIUS = 3  # Sample the same slopes as the close-up relief drawing.


@lru_cache(maxsize=32)
def elevations(folder, x, y):
    url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/10/{x}/{y}.png'
    with Image.open(archive_path(folder/'summits'/str(x), url)) as image:
        rgb = np.asarray(image, dtype=np.int32)
        return rgb[:,:,0]*256 + rgb[:,:,1] - 32768


def lonlat(u, v):
    lon = u/WORLD*360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi*(1-2*v/WORLD))))
    return round(lon,5), round(lat,5)


def window(folder, u, v, radius):
    # Include the slopes on the other side of a tile boundary.
    x, left = divmod(u-radius, 256)
    y, top = divmod(v-radius, 256)
    size = 2*radius + 1
    rows = [np.hstack([elevations(folder,i,j) for i in range(x,(u+radius)//256+1)])
            for j in range(y,(v+radius)//256+1)]
    return np.vstack(rows)[top:top+size, left:left+size]


def crest(folder, lon, lat):
    """Find the nearest supported high point within a rounded gazetteer cell."""
    u = (lon+180)/360*WORLD
    v = (1-math.asinh(math.tan(math.radians(lat)))/math.pi)*WORLD/2
    spacing = 40075017*math.cos(math.radians(lat))/WORLD
    # Many coordinates were rounded to whole arcminutes. Half the
    # diagonal of a one-minute square is at most 1.32 km.
    reach = math.ceil(1320/spacing)
    heights = window(folder, math.floor(u), math.floor(v), reach+RADIUS)
    side = 2*RADIUS+1
    neighbourhoods = np.lib.stride_tricks.sliding_window_view(heights,(side,side))
    offsets = np.arange(-reach,reach+1) + .5
    separation = np.hypot(offsets[None,:]-u%1, offsets[:,None]-v%1)*spacing
    centres = heights[RADIUS:-RADIUS,RADIUS:-RADIUS]
    potential = (separation<=1320) & (centres==neighbourhoods.max(axis=(2,3)))
    for a,b in sorted(np.argwhere(potential), key=lambda p: separation[tuple(p)]):
        patch = neighbourhoods[a,b]
        high = int(centres[a,b])
        # Flat lakes have metre-scale noise. At a coast the join to
        # bathymetry can produce spikes thousands of metres high. Require
        # support within a pixel's rise along both axes of the crest.
        near = patch[RADIUS-1:RADIUS+2,RADIUS-1:RADIUS+2]
        support = min(max(near[0,1],near[2,1]),max(near[1,0],near[1,2]))
        if near.min()<=0 or high-np.median(patch)<=10 or high-support>spacing:
            continue
        return (*lonlat(math.floor(u)+b-reach+.5,math.floor(v)+a-reach+.5), high)


def profiles(folder, seeds, surveyed):
    """Keep the survey intact. Use other locations only to sample nearby terrain."""
    index = STRtree([Point(x,y) for x,y,_ in surveyed])
    peaks = set(surveyed)
    for seed in sorted(seeds):
        hill = crest(folder, *seed)
        if hill is None:
            continue
        # A surveyed summit and its grid maximum can be a few pixels
        # apart. Give that part of the ridge one profile.
        nearby = index.query(Point(hill[:2]), predicate='dwithin', distance=400/metres(hill[1])[0])
        if any(distance(hill[:2],surveyed[i][:2])<=400 for i in nearby):
            continue
        peaks.add(hill)
    return sorted(peaks, key=lambda p: (-p[2],p[0],p[1]))
