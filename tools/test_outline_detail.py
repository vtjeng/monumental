"""Check shared outlines on a synthetic millidegree grid."""
import unittest

from shapely import Polygon

from outline_detail import refine


class OutlineDetail(unittest.TestCase):
    def test_retain_a_tight_bend_on_both_sides_of_a_border(self):
        # Rounding the bend to (5, 2) puts it on the opposite bank of
        # the narrow district. Only one of the two neighbours sees a loop.
        a,b = (0,0),(10,0)
        north = [a,b,(10,2),(0,2),a]
        south = [b,a,(0,-4),(10,-4),b]
        def detail(start,end):
            return [(3.1,1),(5,1.7)] if (start,end)==(a,b) else []
        refine([south,north],detail)
        self.assertEqual(south[:4],north[:4][::-1])
        self.assertIn((5,1.7),north)
        self.assertTrue(Polygon(north).is_valid)

    def test_reject_a_crossing_but_keep_unrelated_detail(self):
        # Even without rounding, the survey runs outside the island.
        a,b,c,d = (0,0),(10,0),(10,2),(0,2)
        coast = [a,b,c,d,a]
        arcs = {(a,b):[(5,3)],(b,c):[(11,1)]}
        refine([coast],lambda x,y:arcs.get((x,y),[]))
        self.assertEqual(coast,[a,b,(11,1),c,d,a])

    def test_skip_an_arc_that_revisits_an_island_corner(self):
        a,b,c = (1,2),(4,3),(5,6)
        coast = [a,b,c,a]
        refine([coast],lambda x,y:[b] if (x,y)==(a,c) else [])
        self.assertEqual(coast,[a,b,c,a])
