"""Exercise the actual WorldCover window, clipping and polygon conversion."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely import Point, box

import worldcover


class WaterMask(unittest.TestCase):
    def test_clip_at_tile_edge_and_keep_dry_islands(self):
        # The requested window straddles the equator. The north tile
        # covers just the northern part, with a small island in the river.
        pixels = np.zeros((100,100),dtype='uint8')
        pixels[10:90,40:60] = 80
        pixels[50:55,45:55] = 10
        with TemporaryDirectory() as temp, MemoryFile() as data:
            with data.open(driver='GTiff',width=100,height=100,count=1,dtype='uint8',
                           transform=from_origin(0,.1,.001,.001)) as raster:
                raster.write(pixels,1)
            with patch('rasterio.open',side_effect=lambda url:data.open()) as fetch:
                folder = Path(temp)
                bounds,water = worldcover.window(folder,.05,.02)
                self.assertTrue(bounds.equals(box(0,0,.1,.07)))
                self.assertTrue(water.contains(Point(.05,.04)))
                self.assertFalse(water.contains(Point(.05,.048)))
                self.assertFalse(water.contains(Point(.05,.08)))
                worldcover.window.cache_clear()
                self.assertTrue(worldcover.window(folder,.05,.02)[1].equals(water))
                fetch.assert_called_once()
