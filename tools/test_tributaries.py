"""Discover omitted inflows in a synthetic HydroRIVERS catchment."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, box
from shapely.affinity import scale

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

    def restore(self, water=None):
        # Plate distances use millidegrees. WorldCover uses degrees.
        mask = Polygon() if water is None else scale(water,.001,.001,origin=(0,0))
        with patch('worldcover.window',return_value=(None,mask)):
            return tributaries.attach(self.network,[1],self.home,self.lines,
                                      [3.9]*len(self.lines),lambda points:None,folder='survey')

    def test_pin_crossing_and_wait_for_receiving_river(self):
        [(branch,start)] = self.restore()
        self.assertGreaterEqual(start,3.9)
        self.assertIn((0,-10),self.lines[0])
        self.assertEqual(set((branch[0],branch[-1])),{(0,-10),(0,-800)})

    def test_reuse_a_bend_that_rounds_to_the_junction(self):
        # A duplicate vertex would have a different zoom threshold.
        self.lines = [[(-350,-10),(.02,-10),(350,-10)]]
        [(branch,_)] = self.restore()
        self.assertEqual(len(self.lines[0]),3)
        self.assertEqual(branch[0],self.lines[0][1])

    def test_retain_a_major_fork_on_the_new_course(self):
        # Source coordinates at the fork must survive both simplification
        # and smoothing, even if the trunk passes straight through it.
        self.network[4] = (1,3100,LineString([(-600,-1000),(0,-400)]))
        self.network[5] = (1,3500,self.network[5][2])
        self.network[1] = (3,7000,self.network[1][2])
        home = box(-1200,-1200,1200,1200)
        arms = tributaries.attach(self.network,[4,1],home,self.lines,[1],lambda points:None,folder='survey')
        (trunk,early),(feeder,late) = arms
        self.assertIn(feeder[0],trunk[1:-1])
        self.assertGreaterEqual(late,early)

    def test_reject_a_broken_source_chain(self):
        self.network[5] = (1,3000,LineString([(0,-800),(0,-430)]))
        self.assertFalse(self.restore())

    def test_reject_a_loop_in_the_source(self):
        self.network[1] = (3,4000,LineString([(0,-400),(0,-200),(0,-400),(0,0)]))
        self.assertFalse(self.restore())

    def test_follow_the_receiving_channel_to_the_first_contact(self):
        # The two surveys disagree for a short meander. Two crossings
        # of the same channel should leave only one junction.
        self.lines = [[(350,10),(-350,10)]]
        self.network[3] = (6,12000,LineString([(0,0),(10,0)]))
        self.network[6] = (0,12300,LineString([(10,0),(20,20),(30,0),(300,0)]))
        [(branch,_)] = self.restore()
        self.assertEqual(branch[0],(15,10))
        self.assertIn(branch[0],self.lines[0])
        self.assertEqual(LineString(branch).intersection(LineString(self.lines[0])),Point(15,10))

    def test_do_not_follow_a_jump_in_the_survey(self):
        self.lines = [[(-350,10),(350,10)]]
        self.network[3] = (6,12000,LineString([(0,0),(10,0)]))
        self.network[6] = (0,12300,LineString([(20,20),(300,20)]))
        self.assertFalse(self.restore())

    def test_do_not_follow_the_survey_across_another_river(self):
        self.lines = [[(-350,10),(350,10)],[(-150,15),(200,15)]]
        self.network[3] = (0,12000,LineString([(0,0),(20,20),(300,20)]))
        self.assertFalse(self.restore())

    def test_do_not_join_a_channel_that_turns_back_upstream(self):
        self.lines = [[(-350,10),(350,10)]]
        self.network[3] = (0,12000,LineString([(0,0),(20,20),(-260,20)]))
        self.assertFalse(self.restore())

    def test_a_distant_crossing_cannot_substitute_for_the_mouth(self):
        self.lines = [[(-350,10),(350,10)]]
        self.network[3] = (0,12000,LineString([(0,0),(100,20),(300,20)]))
        self.assertFalse(self.restore())

    def test_ignore_a_bend_smaller_than_one_grid_step_at_the_join(self):
        # Rounding the second point to (0.1,0) would put it on the
        # opposite side of a sloping receiver.
        source = LineString([(0,0),(.06,.04),(-5,4),(-5,20)])
        drawn = tributaries.draw(source,{},lambda points:None)
        self.assertNotIn((.06,.04),drawn.coords[:])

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

    def test_follow_a_bend_around_land_to_the_drawn_river(self):
        self.lines = [[(-350,10),(350,10)]]
        path = LineString([(0,-2),(0,2),(5,6),(5,12)])
        water = path.buffer(1)
        [(branch,start)] = self.restore(water)
        self.assertIn(branch[0],self.lines[0])
        self.assertGreaterEqual(start,3.9)
        self.assertTrue(water.covers(LineString(branch[:branch.index((0,0))+1])))
        self.assertEqual(branch[-1],(0,-800))

    def test_reject_a_dry_gap_in_a_bend(self):
        self.lines = [[(-350,10),(350,10)]]
        self.assertFalse(self.restore(box(-1,-3,1,5).union(box(-1,5.2,1,12))))

    def test_do_not_follow_the_main_river_back_upstream(self):
        self.lines = [[(-350,10),(350,10)]]
        path = LineString([(0,-2),(0,2),(-30,3),(-32,12)])
        self.assertFalse(self.restore(path.buffer(1)))

    def test_do_not_choose_between_two_plausible_receivers(self):
        self.lines = [[(-350,10),(350,10)],[(-350,20),(350,20)]]
        self.assertFalse(self.restore(box(-1,-3,1,25)))

    def test_a_narrow_wet_path_must_survive_plate_rounding(self):
        # The survey passes through water but both vertices round onto land.
        water = box(-1,.01,5,.05)
        self.assertIsNone(tributaries.channel(water,Point(0,.03),Point(4,.03)))
