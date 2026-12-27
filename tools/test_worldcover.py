"""Exercise the actual WorldCover window, clipping and polygon conversion."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from rasterio.errors import RasterioIOError
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely import Point, box

import worldcover


class WaterMask(unittest.TestCase):
    def test_adjacent_windows_cover_their_shared_edge(self):
        # Adding .05 to 41.65 gives a slightly smaller float than
        # subtracting .05 from 41.75. Both pixels cover the same seam.
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for y in (41.65,41.75):
                file = worldcover.window_file(folder,140.45,y)
                file.parent.mkdir(exist_ok=True)
                file.write_bytes(Point().wkb)
            area = box(140.42,41.69,140.48,41.71)
            bounds,_ = worldcover.coverage(folder,area,fetch=False)
            self.assertTrue(bounds.contains_properly(area))

    def test_unpublished_tile_leaves_a_hole_in_the_observations(self):
        # Cross a three-degree tile edge. Only the western cell exists.
        west = box(2.9,0,3,.1)
        zone = box(2.99,.01,3.01,.02)
        missing = RasterioIOError('HTTP response code: 404')
        with TemporaryDirectory() as tmp, patch('worldcover.window') as read:
            read.side_effect = [(west,west), missing]
            bounds,wet = worldcover.coverage(Path(tmp),zone)
            self.assertTrue(bounds.equals(west))
            self.assertTrue(wet.equals(west))
            read.side_effect = RasterioIOError('HTTP response code: 503')
            with self.assertRaises(RasterioIOError):
                worldcover.coverage(Path(tmp),zone)

    def test_enclosed_water_is_not_the_sea(self):
        bounds = box(-1,-1,2,2)
        land = box(0,0,1,1)
        gain = box(0,0,1,.4)
        # The pond covers 30% of the gain. A narrow channel to the sea or
        # the edge of the observation window makes that evidence ambiguous.
        pond = box(.2,.1,.8,.3)
        creek = box(.48,-.1,.52,.2)
        self.assertTrue(worldcover.supports_land(gain,land,bounds,pond))
        self.assertFalse(worldcover.supports_land(gain,land,bounds,pond.union(creek)))
        self.assertFalse(worldcover.supports_land(gain,land,box(0,0,1,.5),box(.3,.1,.7,.5)))
        self.assertFalse(worldcover.supports_land(gain,land,bounds,box(.05,.02,.95,.38)))
        self.assertFalse(worldcover.supports_land(gain,land,box(0,.1,1,1),pond))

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
