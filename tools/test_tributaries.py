"""Discover omitted inflows in a synthetic HydroRIVERS catchment."""
import unittest
from shapely import LineString, box

import tributaries


class Tributaries(unittest.TestCase):
    def setUp(self):
        # Millidegrees. A survey tributary crosses the drawn river 1 km
        # before the surveyed fork. Continue up its larger feeder.
        self.network = {
            1:(3,4000,LineString([(0,-400),(0,0)])),
            2:(3,8000,LineString([(-300,0),(0,0)])),
            3:(0,12000,LineString([(0,0),(300,0)])),
            4:(1,700,LineString([(-400,-800),(0,-400)])),
            5:(1,3000,LineString([(0,-800),(0,-400)]))
        }
        self.lines = [[(-350,-10),(350,-10)]]
        self.home = box(-900,-900,900,900)

    def restore(self):
        return tributaries.attach(self.network,[1],self.home,self.lines,
                                  [3.9]*len(self.lines),lambda points:None)

    def test_pin_crossing_and_wait_for_receiving_river(self):
        [(branch,start)] = self.restore()
        self.assertGreaterEqual(start,3.9)
        self.assertIn((0,-10),self.lines[0])
        self.assertEqual(set((branch[0],branch[-1])),{(0,-10),(0,-800)})

    def test_retain_a_major_fork_on_the_new_course(self):
        # Source coordinates at the fork must survive both simplification
        # and smoothing, even if the trunk passes straight through it.
        self.network[4] = (1,3100,LineString([(-600,-1000),(0,-400)]))
        self.network[5] = (1,3500,self.network[5][2])
        self.network[1] = (3,7000,self.network[1][2])
        home = box(-1200,-1200,1200,1200)
        arms = tributaries.attach(self.network,[4,1],home,self.lines,[1],lambda points:None)
        (trunk,early),(feeder,late) = arms
        self.assertIn(feeder[0],trunk[1:-1])
        self.assertGreaterEqual(late,early)

    def test_reject_a_broken_source_chain(self):
        self.network[5] = (1,3000,LineString([(0,-800),(0,-430)]))
        self.assertFalse(self.restore())

    def test_reject_a_loop_in_the_source(self):
        self.network[1] = (3,4000,LineString([(0,-400),(0,-200),(0,-400),(0,0)]))
        self.assertFalse(self.restore())

    def test_a_near_miss_is_not_a_crossing(self):
        self.lines = [[(-350,10),(350,10)]]
        self.assertFalse(self.restore())

    def test_do_not_duplicate_a_displaced_course(self):
        self.lines.append([(20,-800),(20,-10)])
        self.assertFalse(self.restore())

    def test_do_not_cross_a_second_river(self):
        self.lines.append([(-100,-350),(100,-350)])
        self.assertFalse(self.restore())

    def test_a_crossing_without_matching_trunk_is_not_a_join(self):
        self.network[3] = (0,12000,LineString([(0,0),(80,300)]))
        self.assertFalse(self.restore())

    def test_keep_the_source_out_of_unmapped_territory(self):
        self.home = box(-900,-700,900,900)
        self.assertFalse(self.restore())

    def test_do_not_draw_a_trunk_as_a_tributary(self):
        self.network[2] = (3,1200,self.network[2][2])
        self.assertFalse(self.restore())
