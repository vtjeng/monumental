"""Recover dry roads without erasing real water crossings."""
import unittest
from unittest.mock import patch

from shapely import LineString, Polygon, STRtree, box

import lake_roads
import water_edges


class LakeRoads(unittest.TestCase):
    def setUp(self):
        self.lake = box(0,0,.04,.04)
        # A road follows a bay that the simplified drawing filled in.
        self.road = LineString([(-.01,.01),(.005,.02),(-.01,.03)])
        self.water = Polygon([(0,0),(.04,0),(.04,.04),(0,.04),
                              (-.001,.03),(.009,.025),(.009,.015),(-.001,.01)])
        self.frame = box(-1,-1,1,1)

    def recover(self, roads, *, radar=None, observed=None, coverage=None, rivers=(), ways=()):
        radar = self.water if radar is None else radar
        observed = self.water if observed is None else observed
        coverage = self.frame if coverage is None else coverage
        with patch('survey.radar_tiles',return_value=['cell']), \
             patch('water_edges.masks',return_value=(self.frame,radar)), \
             patch('worldcover.coverage',return_value=(coverage,observed)):
            return list(lake_roads.recover(None,[self.lake],[],roads,rivers,lambda point:STRtree(ways)))

    def test_shared_road_on_dry_bank_and_separate_bridge(self):
        bridge = LineString([(-.01,.035),(.05,.035)])
        (i,lake,changes), = self.recover([self.road,self.road.reverse(),bridge])
        self.assertTrue(lake.disjoint(self.road))
        self.assertEqual(changes,{})
        self.assertTrue(lake.intersection(bridge).equals(self.lake.intersection(bridge)))

    def test_retain_crossings_and_require_independent_land_evidence(self):
        self.assertFalse(self.recover([LineString([(-.01,.02),(.06,.02)])]))
        self.assertFalse(self.recover([self.road],observed=self.lake))
        self.assertFalse(self.recover([self.road],coverage=box(.004,0,.04,.04)))
        self.assertFalse(self.recover([self.road],radar=Polygon()))

    def test_dry_spur_at_a_tidal_inlet(self):
        # The atlas continues an inlet well inland of the surveyed
        # head. The radar tiles classify tidal water as sea.
        self.lake = box(.01,.01,.04,.04).union(box(.024,.04,.026,.055))
        road = LineString([(.02,.05),(.03,.05)])
        water = box(.005,.005,.045,.041)
        frame = box(0,0,1,1)
        def tile(folder,name,code):
            return frame.difference(water) if code=='BA040' else Polygon()

        def recover(observed):
            with patch('survey.radar_tiles',return_value=['e000n00a']), \
                 patch('survey.tile',side_effect=tile), \
                 patch('worldcover.coverage',return_value=(frame,observed)):
                water_edges.masks.cache_clear()
                self.addCleanup(water_edges.masks.cache_clear)
                return list(lake_roads.recover(None,[self.lake],[],[road],[],None))

        (_,lake,_), = recover(water)
        self.assertTrue(road.disjoint(lake))
        self.assertFalse(recover(Polygon()))
        self.assertFalse(recover(self.lake))

    def test_no_detour_around_an_island(self):
        island = box(.002,.012,.008,.028)
        self.assertFalse(self.recover([self.road],radar=self.lake.difference(island)))

    def test_keep_a_submerged_channel_under_the_new_bank(self):
        old = LineString([(.014,.04),(.004,.02),(.014,0)])
        survey = LineString([(.011,.04),(.01,0)])
        alternate = LineString([(.012,.04),(.011,0)])
        def recover(*ways):
            return self.recover([self.road],rivers=[old],ways=ways)
        self.assertFalse(recover())
        self.assertFalse(recover(survey,alternate))
        (_,lake,changes), = recover(survey)
        line = changes[0]
        self.assertTrue(lake.disjoint(self.road))
        self.assertTrue(lake.covers(line))
        self.assertEqual(line.boundary,old.boundary)
