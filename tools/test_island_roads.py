import unittest

from shapely import LineString, STRtree, box

import island_roads


class IslandRoads(unittest.TestCase):
    def setUp(self):
        # An old road runs beyond the island and takes a shortcut across
        # the water. The highway follows a spit to a much shorter bridge.
        self.island = box(0,-.01,.12,.01)
        self.water = box(-.1,-.1,.24,.1).difference(self.island.union(box(.14,.002,.3,.1)))
        self.old = LineString([(-.01,0),(.18,0),(.21,.005),(.5,.006)])
        self.highway = LineString([(.01,0),(.12,.005),(.14,.005),(.25,.005),(.35,.006)])
        self.bridge = LineString([(.12,.005),(.14,.005)])

    def restore(self, *options, branch=None):
        paths = STRtree([self.old] if branch is None else [self.old,branch])
        return island_roads.retrace(self.old,self.island,self.water,options,paths,0)

    def test_keep_the_bridge_and_the_inland_road(self):
        result = self.restore((self.highway.reverse(),self.bridge))
        self.assertEqual(result.coords[0],self.highway.coords[0])
        self.assertEqual(result.coords[-1],self.old.coords[-1])
        self.assertAlmostEqual(result.intersection(self.water).length,.02,places=4)

    def test_require_one_crossing_and_protect_junctions(self):
        choice = self.highway,self.bridge
        wrong = LineString([(.03,0),(.04,0)])
        self.assertIsNone(self.restore((self.highway,wrong)))
        self.assertIsNone(self.restore(choice,choice))
        self.assertIsNone(self.restore(choice,branch=LineString([(.05,0),(.05,-.04)])))
