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
