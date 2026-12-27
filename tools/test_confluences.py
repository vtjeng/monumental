"""River connections on a synthetic millidegree plate."""
import unittest
from unittest.mock import patch

from shapely import LineString, STRtree, box

import confluences


class Confluences(unittest.TestCase):
    def setUp(self):
        # A north-flowing tributary joins an east-flowing river. The
        # cartographic strokes stop four grid units short of contact.
        self.branch = [(0,-240),(0,-4)]
        self.trunk = [(-240,0),(240,0)]
        self.network = {
            1:(3,600,LineString([(0,-240),(0,0)])),
            2:(3,800,LineString([(-240,0),(0,0)])),
            3:(0,1400,LineString([(0,0),(240,0)]))
        }

    def join(self):
        with patch.object(confluences,'network',return_value=self.network):
            return confluences.join([self.branch,self.trunk],[1,0],None,[1,2])

    def test_follow_three_arms_in_either_drawing_direction(self):
        self.trunk.reverse()
        self.branch.reverse()
        self.assertEqual(self.join(),{(0,0)})
        self.assertEqual(self.branch[0],self.trunk[1])

    def test_stop_at_the_crossing_if_the_last_segment_overshoots(self):
        self.branch[-1] = (0,3)
        self.assertEqual(self.join(),{(0,0)})
        self.assertEqual(self.branch[-1],self.trunk[1])

    def test_require_evidence_for_the_downstream_course(self):
        self.network[3] = (0,1400,LineString([(0,0),(0,240)]))
        self.assertFalse(self.join())
        self.assertEqual(self.branch[-1],(0,-4))

    def test_reject_a_competing_receiver(self):
        other = [(-240,-2),(240,-2)]
        self.assertFalse(confluences.join([self.branch,self.trunk,other],[1,0,0],None,[1,2,3]))

    def split_receiver(self, water, *, ids=(2,2), crossing=False):
        # An inflow drawn towards the wrong bank, with a seam on
        # the receiving river. The surveyed junction is at the origin.
        self.branch[:] = [(0,-240),(0,-32),(6,-4)]
        pieces = [self.branch,[(-240,0),(0,0)],[(240,0),(0,0)]]
        if crossing:
            pieces.append([(-10,-18),(1,-18)])
        with patch.object(confluences,'network',return_value=self.network), \
             patch('worldcover.coverage',return_value=(water,water)):
            return confluences.join(pieces,[1,0,0,0],None,[1,*ids,3])

    def test_follow_a_displaced_inflow_across_a_split_receiver(self):
        water = box(-.001,-.05,.001,.001)
        self.assertEqual(self.split_receiver(water),{(0,0)})
        self.assertEqual(self.branch[-1],(0,0))
        self.assertNotIn((6,-4),self.branch)
        self.assertTrue(all(abs(x)<=1 for x,y in self.branch))

    def test_realign_a_displaced_receiver_between_its_wet_bends(self):
        # The lower channel meets the river in a broad pool. Its drawn
        # receiver bows onto dry land between two surveyed bends.
        self.branch[:] = [(0,-240),(0,-32),(6,-4)]
        self.trunk[:] = [(-240,0),(-12,0),(-3,2),(3,2),(12,0),(240,0)]
        water = box(-.001,-.045,.001,.001).union(box(-.02,-.001,.02,.001))
        with patch('worldcover.coverage',return_value=(water,water)):
            fixed = self.join()
        self.assertEqual(len(fixed),1)
        self.assertIn(self.branch[-1],self.trunk)
        self.assertNotIn((3,2),self.trunk)
        self.assertLess(abs(self.branch[-1][1]),1)

    def test_leave_crossings_and_unproven_forks_alone(self):
        water = box(-.001,-.05,.001,.001)
        self.assertFalse(self.split_receiver(water,ids=(2,4)))
        self.assertFalse(self.split_receiver(water,crossing=True))
        self.assertFalse(self.split_receiver(water.difference(box(-.002,-.02,.002,-.019))))
        self.assertEqual(self.branch[-1],(6,-4))

    def test_only_drop_closed_retraces_at_drawing_precision(self):
        # Rounding can collapse a narrow channel loop to a point or
        # leave a stroke running back and forth along the same line.
        for path in [[(1,1),(1,1)],[(1,1),(-3,-3),(2,2),(1,1)]]:
            self.assertTrue(confluences.retrace(path))
        # Open channels, narrow islands and figure eights survive.
        # Signed area alone cannot distinguish the last from a retrace.
        for path in [[(1,1),(2,2)],[(0,0),(1,50),(1,51),(0,0)],
                     [(0,0),(2,2),(0,2),(2,0),(0,0)]]:
            self.assertFalse(confluences.retrace(path))

    def test_rejoin_a_split_course_only_with_the_same_source_number(self):
        pieces = [[(-100,-50),(0,0)],[(6,0),(40,100)]]
        confluences.seams(pieces,[1,2],[0,0],None)
        self.assertNotEqual(pieces[0][-1],pieces[1][0])
        confluences.seams(pieces,[1,1],[0,0],None)
        self.assertEqual(pieces[0][-1],pieces[1][0])

    def test_fine_grid_preserves_a_shared_bend(self):
        # The fine grid has 100 units per millidegree. The second pair
        # already meets just inside a short overhang on the first line.
        pieces = [[(-4000,0),(0,0)],[(601,0),(3000,0)]]
        confluences.seams(pieces,[1,1],[0,0],None,units=100)
        self.assertEqual(pieces[0][-1],(300,0))
        self.assertEqual(pieces[0][-1],pieces[1][0])
        pieces = [[(-4000,0),(0,0),(30,20)],[(0,0),(3000,0)]]
        confluences.seams(pieces,[1,1],[0,0],None,units=100)
        self.assertEqual(pieces,[[(-4000,0),(0,0)],[(0,0),(3000,0)]])

    def test_cut_back_a_hook_in_observed_water(self):
        # The eastern reach has turned back on itself within the seam.
        # A different river ends nearby on one plate, clear of both arms.
        wet = box(-.02,-.005,.02,.005)
        for u in (1,100):
            pieces = [[(-60,0),(2,1)],[(60,0),(-2,-1),(0,0)]]
            if u==1:
                pieces.append([(0,60),(0,4)])
            lines = [[(x*u,y*u) for x,y in r] for r in pieces]
            with patch('worldcover.coverage',return_value=(wet,wet)):
                confluences.seams(lines,[1,1,2],[0]*len(lines),None,units=u)
            self.assertEqual(lines[0][-1],lines[1][-1])
            path = lines[0]+lines[1][-2::-1]
            self.assertTrue(all(p[0]<q[0] for p,q in zip(path,path[1:])))
            if u==1:
                self.assertEqual(lines[2],pieces[2])
            else:
                self.assertTrue(all(isinstance(x,int) for p in path for x in p))

    def test_no_shortcut_across_an_island_or_a_junction(self):
        wet = box(-.02,-.005,.02,.005)
        island = box(-.001,-.002,.001,.002)
        for water,end,number in [(wet.difference(island),4,2),(wet.difference(island),20,2),
                                 (wet,0,2),(wet,4,1)]:
            lines = [[(-60,0),(2,1)],[(60,0),(-2,-1),(0,0)],[(0,60),(0,end)]]
            before = [r[:] for r in lines]
            with patch('worldcover.coverage',return_value=(wet,water)):
                confluences.seams(lines,[1,1,number],[0,0,0],None)
            self.assertEqual(lines,before)

    def test_follow_a_continuous_water_surface_across_a_longer_gap(self):
        wet = box(-.2,-.002,.2,.002)
        for units in (1,100):
            # The second course begins with a short overrun back into
            # the missing stretch. Keep its tip but avoid a hairpin.
            reaches = [[(-100,0),(0,0)],[(100,0),(15,2),(18,0)]]
            lines = [[(x*units,y*units) for x,y in r] for r in reaches]
            with patch('worldcover.coverage',return_value=(wet,wet)):
                confluences.join_over_water(lines,[1,1],[0,0],None,units=units)
            self.assertEqual(lines[0][-1],lines[1][-1])
            self.assertNotIn((15*units,2*units),lines[1])

    def test_keep_unrelated_or_unverified_ends_separate(self):
        wet = box(-.2,-.002,.2,.002)
        dry = wet.difference(box(.005,-.01,.006,.01))
        for ids,starts,water in [([1,2],[0,0],wet),([1,1],[0,1],wet),([1,1],[0,0],dry)]:
            lines = [[(-100,0),(0,0)],[(18,0),(100,0)]]
            with patch('worldcover.coverage',return_value=(wet,water)):
                confluences.join_over_water(lines,ids,starts,None)
            self.assertNotEqual(lines[0][-1],lines[1][0])

    def test_do_not_cross_two_proposed_joins(self):
        wet = box(-.2,-.2,.2,.2)
        # Each matched pair has an uninterrupted route across water.
        # Survey numbering cannot establish the junction in the middle.
        lines = [[(-100,0),(-9,0)],[(9,0),(100,0)],[(0,-100),(0,-9)],[(0,9),(0,100)]]
        original = [r[:] for r in lines]
        with patch('worldcover.coverage',return_value=(wet,wet)):
            confluences.join_over_water(lines,[1,1,2,2],[0]*4,None)
        self.assertEqual(lines,original)

    def test_facing_ends_exclude_forks_and_parallel_rivers(self):
        west = LineString([(-.1,0),(0,0)])
        east = LineString([(.018,0),(.1,0)])
        def gaps(*lines):
            return list(confluences.facing_ends(STRtree([west,*lines]),.0002))
        self.assertEqual(len(gaps(east)),1)
        self.assertFalse(gaps(east,LineString([(.009,.01),(.009,-.01)])))
        self.assertFalse(gaps(east,LineString([(.018,0),(.018,.1)])))
        self.assertFalse(gaps(LineString([(.018,0),(-.1,.1)])))

    def test_parallel_channels_can_share_a_river_number(self):
        pieces = [[(0,0),(0,100)],[(6,0),(6,100)]]
        confluences.seams(pieces,[1,1],[0,0],None)
        self.assertEqual(pieces,[[(0,0),(0,100)],[(6,0),(6,100)]])

    def test_keep_a_fork_ambiguous_when_both_surveys_fit(self):
        self.network.update({4:(6,600,self.network[1][2]),
                             5:(6,800,self.network[2][2]),
                             6:self.network[3]})
        self.assertFalse(self.join())
