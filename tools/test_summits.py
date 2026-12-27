"""Check terrain-derived hill positions without downloading elevation tiles."""
import unittest
from unittest.mock import patch

import numpy as np

import summits


class Summits(unittest.TestCase):
    def setUp(self):
        self.terrain = np.full((256,256),250)
        # An inland crest with supporting slopes and a higher neighbour
        # beyond the footprint of this summit.
        self.terrain[126:129,120:123] = 300
        self.terrain[127,121] = 350
        self.terrain[126:129,134:137] = 450
        self.terrain[127,135] = 500

    def centre(self,x,y):
        return summits.lonlat(900*256+x+.5,405*256+y+.5)

    def test_nearest_crest_and_survey_precedence(self):
        left = self.centre(121,127)
        right = self.centre(135,127)
        surveyed = (*self.centre(122,127),362)
        with patch('summits.elevations',return_value=self.terrain):
            seeds = [self.centre(x,127) for x in (125,126,134)]
            points = summits.profiles(None,seeds,[])
            self.assertEqual(points,[(*right,500),(*left,350)])
            self.assertEqual(summits.profiles(None,seeds,[surveyed]),[(*right,500),surveyed])

    def test_flat_lake_spike_and_continuing_slope(self):
        seed = self.centre(50,50)
        self.terrain[50,50] += 1
        with patch('summits.elevations',return_value=self.terrain):
            self.assertFalse(summits.profiles(None,[seed],[]))
            self.terrain[50,50] = 2300
            self.assertFalse(summits.profiles(None,[seed],[]))
            self.terrain[:,:] = np.arange(256)*5
            self.assertFalse(summits.profiles(None,[seed],[]))

    def test_cross_a_tile_corner_before_choosing_the_high_point(self):
        def tile(folder,x,y):
            return self.terrain if (x,y)==(901,406) else np.full((256,256),100)
        self.terrain[:3,:3] = 300
        self.terrain[1,1] = 350
        with patch('summits.elevations',side_effect=tile):
            self.assertEqual(summits.profiles(None,[self.centre(254,254)],[]),
                             [(*self.centre(257,257),350)])
