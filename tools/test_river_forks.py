"""Recover displaced forks in a synthetic Natural Earth drawing."""
import unittest
from unittest.mock import patch

from shapely import LineString, STRtree, box, union_all

import river_forks


class RiverForks(unittest.TestCase):
    def setUp(self):
        # The fork is drawn 25 millidegrees too far north. The missing
        # arm and the two branches meet their surveys well beyond the gap.
        self.lines = [[(0,0),(-80,-25),(-160,-28)],
                      [(160,-28),(80,-25),(0,0)],
                      [(4,6),(0,70),(-2,160)]]
        self.ways = [LineString([(0,-.025),tip])
                     for tip in ((-.16,-.025),(.16,-.025),(0,.16))]
        self.water = union_all(self.ways).buffer(.002)

    def restore(self, units=1, numbers=None, starts=None):
        pieces = [[(x*units,y*units) for x,y in line] for line in self.lines]
        with patch('openstreetmap.rivers',return_value=self.ways), \
             patch('worldcover.coverage',return_value=(box(-1,-1,1,1),self.water)):
            river_forks.restore(pieces,numbers or [1]*len(pieces),starts or [0]*len(pieces),None,units=units)
        return pieces

    def test_follow_each_arm_in_either_direction_and_at_both_precisions(self):
        for units in (1,100):
            a,b,c = self.restore(units)
            self.assertEqual(a[0],(0,-25*units))
            self.assertEqual(a[0],b[-1])
            self.assertEqual(a[0],c[0])
            self.assertEqual(c[-1],(-2*units,160*units))
            if units==100:
                self.assertTrue(all(isinstance(x,int) for p in a+b+c for x in p))

    def test_keep_short_sections_between_split_records(self):
        self.lines.append([(0,0),(1,3)])
        a,b,c,stub = self.restore()
        self.assertEqual(a[0],(0,-25))
        self.assertEqual(stub[0],a[0])
        self.assertEqual(stub[-1],c[0])
        self.assertNotEqual(stub[0],stub[-1])

    def test_keep_a_separate_tributary_with_its_own_short_section(self):
        # A different numbered tributary joins the fork from the south.
        self.lines.extend([[(0,0),(0,-1)],[(0,-1),(4,-36),(0,-90),(-3,-160)]])
        self.ways.append(LineString([(0,-.025),(0,-.16)]))
        self.water = union_all(self.ways).buffer(.002)
        a,b,c,stub,tributary = self.restore(numbers=[1,1,1,2,2])
        self.assertEqual(a[0],(0,-25))
        self.assertEqual(a[0],stub[0])
        self.assertEqual(stub[-1],tributary[0])

    def test_choose_the_surveyed_arm_around_an_island(self):
        # The western course splits. Only its upper channel meets
        # the existing drawing on the far side of the island.
        self.ways[0] = LineString([(0,-.025),(-.02,-.025),(-.08,-.045),(-.15,-.038)])
        self.ways.append(LineString([(-.02,-.025),(-.08,-.025),(-.15,-.038)]))
        self.water = union_all(self.ways).buffer(.002)
        a,b,c = self.restore()
        self.assertEqual(a[0],(0,-25))
        self.assertIn((-80,-25),a)

    def test_avoid_ambiguous_or_unproven_joins(self):
        self.assertEqual(self.restore(numbers=[1,1,2]),self.lines)
        self.assertEqual(self.restore(starts=[0,0,2]),self.lines)
        self.ways.pop()
        self.assertEqual(self.restore(),self.lines)

    def test_leave_all_arms_intact_if_one_would_cross_land(self):
        self.water = self.water.difference(box(.04,-.03,.045,-.02))
        self.assertEqual(self.restore(),self.lines)

    def test_require_a_shared_survey_node_and_distinct_approaches(self):
        # An unconnected crossing of two survey ways does not prove a fork.
        self.ways = [LineString([(-.16,-.025),(.16,-.025)]),self.ways[2]]
        self.assertEqual(self.restore(),self.lines)

    def test_only_a_crossing_deck_can_explain_a_short_dry_patch(self):
        # Roughly one WorldCover pixel separates the two wet stretches.
        self.water = self.water.difference(box(.04,-.03,.0401,-.02))
        with patch('bridges.survey',return_value={}) as survey:
            self.assertEqual(self.restore(),self.lines)
            survey.assert_called_once()
        deck = LineString([(.04005,-.03),(.04005,-.02)])
        with patch('bridges.survey',return_value={'roads':STRtree([deck])}):
            self.assertEqual(self.restore()[0][0],(0,-25))

    def test_a_second_loose_end_makes_the_match_ambiguous(self):
        self.lines.append([(-4,6),(0,70),(-8,160)])
        self.assertEqual(self.restore(),self.lines)

    def test_keep_existing_approach_vertices_at_their_original_precision(self):
        self.lines[0][-1] = (-160.135,-28.14)
        self.assertEqual(self.restore()[0][-1],self.lines[0][-1])

    def test_keep_a_neighbouring_junction(self):
        self.lines.append([(40,-12.5),(40,.0),(30,130)])
        self.assertEqual(self.restore(numbers=[1,1,1,2]),self.lines)
