"""Check the joint interpretation of the JRC change and seasonality grids."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely import Point, box

import global_water


class FormerWater(unittest.TestCase):
    def test_require_both_water_loss_and_a_dry_year(self):
        # Lost permanent, lost seasonal, continuing water, a wet month,
        # no change observation and no seasonality observation.
        change = [3,6,1,3,255,6]
        months = [0,0,0,1,0,255]
        with TemporaryDirectory() as tmp, MemoryFile() as first, MemoryFile() as last:
            for data,values,offset in [(first,change,0),(last,months,1e-13)]:
                with data.open(driver='GTiff',width=6,height=1,count=1,dtype='uint8',nodata=255,
                               transform=from_origin(offset,.01,.01,.01)) as src:
                    src.write(np.array([values],dtype='uint8'),1)

            def layer(url):
                return (first if '/transitions/' in url else last).open()

            basin = box(0,0,.06,.01)
            with patch('rasterio.open',side_effect=layer) as fetch:
                dry = global_water.lost_water(Path(tmp),basin)
                self.assertEqual([i for i in range(6) if dry.contains(Point(.005+i*.01,.005))],[0,1])
                self.assertTrue(global_water.lost_water(Path(tmp),basin).equals(dry))
                # A partial tile cannot show whether a basin has dried up.
                self.assertTrue(global_water.lost_water(Path(tmp),box(9.99,0,10.01,.01)).is_empty)
                self.assertEqual(fetch.call_count,2)


class Occurrence(unittest.TestCase):
    def test_join_neighbouring_tiles_only_when_their_pixels_align(self):
        # The four 10-degree tiles meet at the equator. The central
        # sample is the southeast corner of the northwest tile.
        pixels = np.arange(100,dtype='uint8').reshape(10,10)
        shift = 0

        def layer(url):
            x = 0 if '_0E_' in url else 5
            y = 0 if '_10N_' in url else 5
            origin = from_origin(2*x,10-2*y+(shift if y else 0),2,2)
            data = MemoryFile()
            self.addCleanup(data.close)
            with data.open(driver='GTiff',width=5,height=5,count=1,dtype='uint8',
                           transform=origin) as src:
                src.write(pixels[y:y+5,x:x+5],1)
            return data.open()

        with TemporaryDirectory() as tmp, patch('rasterio.open',side_effect=layer) as fetch:
            folder = Path(tmp)
            read = global_water.occurrence
            shift = .5
            self.assertEqual(read(folder,9,1),b'')
            self.assertEqual(read(folder,9,1,fetch=False),b'')
            shift = 1e-13  # Published grid origins differ by roundoff.
            expected = pixels[2:7,2:7].tobytes()
            self.assertEqual(read(folder,9,1),expected)
            # A larger request from the opposite tile must preserve
            # no-data bytes and the order of all rows and columns.
            pixels[4,4] = 255
            self.assertEqual(read(folder,11,-1,radius=3),pixels[2:9,2:9].tobytes())
            fetch.reset_mock()
            self.assertEqual(read(folder,9,1,fetch=False),expected)
            self.assertEqual(read(folder,5,5),pixels[:5,:5].tobytes())
            self.assertEqual(fetch.call_count,1)
