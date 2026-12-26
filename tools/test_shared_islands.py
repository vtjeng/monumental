"""Reconcile a two-country island without treating its border as coast."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import coastal_sections as sections
import shared_islands


class SharedIslands(unittest.TestCase):
    def setUp(self):
        self.whole = box(0,0,.2,.2)
        self.national = box(0,0,.2,.1)
        # The survey stops slightly short of the physical shore.
        self.boundary = LineString([(.001,.1),(.12,.1),(.199,.1)])

    def test_both_fills_share_the_surveyed_line_in_either_direction(self):
        for border in (self.boundary,self.boundary.reverse()):
            home,other = shared_islands.divide(self.whole,self.national,[border])
            self.assertTrue(home.equals(self.national))
            self.assertTrue(home.union(other).equals(self.whole))
            self.assertTrue(home.intersection(other).covers(border))

    def test_reject_unconfirmed_or_incomplete_borders(self):
        short = LineString([(.01,.1),(.19,.1)])
        offset = LineString([(0,.11),(.2,.11)])
        fork = LineString([(.001,.1001),(.199,.1001)])
        for ways in ([],[short],[offset],[self.boundary,fork]):
            self.assertIsNone(shared_islands.divide(self.whole,self.national,ways))
        wrong = box(0,0,.2,.15)
        self.assertIsNone(shared_islands.divide(self.whole,wrong,[self.boundary]))

    def test_find_a_shared_island_and_commit_both_sides_or_neither(self):
        # The drawing omits the western headland where a road runs.
        # A third shore, a lost anchor or a river tip precludes the edit.
        south,north = box(.02,0,.2,.09),box(.02,.09,.2,.2)
        road = LineString([(.005,.05),(.15,.05)])
        def attempt(neighbour=None,ports=(),tips=(),route=road):
            home = [sections.grid(south.exterior)]
            other = [sections.grid(north.exterior)]
            if neighbour:
                other.append(sections.grid(neighbour.exterior))
            tracks = STRtree([route])
            fixed = set()
            with patch.object(shared_islands,'boundaries',return_value=[self.boundary]):
                edits = list(shared_islands.reconcile(None,home,other,STRtree([self.whole.exterior]),
                    STRtree([self.national.exterior]),STRtree([]),STRtree(ports),tracks,tracks,
                    STRtree(tips),fixed))
            if not edits:
                self.assertEqual(sections.polygon(home[0]),south)
                self.assertEqual(sections.polygon(other[0]),north)
                return False
            self.assertTrue(sections.polygon(home[0]).covers(road))
            self.assertTrue(sections.polygon(home[0]).union(sections.polygon(other[0])).equals(self.whole))
            self.assertEqual(fixed,set(home[0]).intersection(other[0]))
            return True
        self.assertTrue(attempt())
        self.assertFalse(attempt(neighbour=box(.001,.01,.002,.02)))
        self.assertFalse(attempt(ports=[Point(.01,.05)]))
        self.assertFalse(attempt(tips=[Point(.02,.03)]))
        self.assertFalse(attempt(route=LineString([(.1,.05),(.15,.05)])))
