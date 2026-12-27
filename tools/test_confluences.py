"""River connections on a synthetic millidegree plate."""
import unittest
from unittest.mock import patch

from shapely import LineString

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
            return confluences.join([self.branch,self.trunk],[1,0],None)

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
        self.assertFalse(confluences.join([self.branch,self.trunk,other],[1,0,0],None))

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
        confluences.seams(pieces,[1,2],[0,0])
        self.assertNotEqual(pieces[0][-1],pieces[1][0])
        confluences.seams(pieces,[1,1],[0,0])
        self.assertEqual(pieces[0][-1],pieces[1][0])

    def test_fine_grid_preserves_a_shared_bend(self):
        # The fine grid has 100 units per millidegree. The second pair
        # already meets just inside a short overhang on the first line.
        pieces = [[(-4000,0),(0,0)],[(601,0),(3000,0)]]
        confluences.seams(pieces,[1,1],[0,0],units=100)
        self.assertEqual(pieces[0][-1],(300,0))
        self.assertEqual(pieces[0][-1],pieces[1][0])
        pieces = [[(-4000,0),(0,0),(30,20)],[(0,0),(3000,0)]]
        confluences.seams(pieces,[1,1],[0,0],units=100)
        self.assertEqual(pieces,[[(-4000,0),(0,0)],[(0,0),(3000,0)]])

    def test_parallel_channels_can_share_a_river_number(self):
        pieces = [[(0,0),(0,100)],[(6,0),(6,100)]]
        confluences.seams(pieces,[1,1],[0,0])
        self.assertEqual(pieces,[[(0,0),(0,100)],[(6,0),(6,100)]])

    def test_keep_a_fork_ambiguous_when_both_surveys_fit(self):
        self.network.update({4:(6,600,self.network[1][2]),
                             5:(6,800,self.network[2][2]),
                             6:self.network[3]})
        self.assertFalse(self.join())
