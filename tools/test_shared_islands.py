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

    def test_move_the_shared_edge_only_with_a_complete_second_survey(self):
        south,north = box(0,0,.2,.07),box(0,.07,.2,.2)
        site = Point(.1,.08)
        def compare(check, maritime=False, gap=False):
            home = [sections.grid(south.exterior)]
            other = [sections.grid(north.exterior)]
            fixed = set()
            way = dict(tags={'maritime':'yes'} if maritime else {},
                       geometry=[dict(lon=x,lat=y) for x,y in check.coords])
            ways = [way]
            if gap:
                # The two ends are close enough for their buffers to
                # overlap, yet no boundary joins them.
                ways = [dict(way,geometry=[dict(lon=x,lat=.1) for x in part])
                        for part in [(0,.099),(.101,.2)]]
            with patch('shared_islands.boundaries',return_value=[self.boundary]), \
                 patch('openstreetmap.fetch',return_value=ways):
                shared_islands.realign(None,home,other,STRtree([site]),fixed)
            a,b = sections.polygon(home[0]),sections.polygon(other[0])
            self.assertTrue(a.union(b).equals(self.whole))
            self.assertTrue(a.touches(b))
            if fixed:
                self.assertEqual(fixed,set(home[0]).intersection(other[0]))
            return a
        self.assertTrue(compare(self.boundary.reverse()).equals(self.national))
        # Neither a gap nor agreement at just the two ends suffices.
        for check in (LineString([(0,.1),(.16,.1)]),
                      LineString([(0,.1),(.1,.08),(.2,.1)])):
            self.assertTrue(compare(check).equals(south))
        self.assertTrue(compare(self.boundary,maritime=True).equals(south))
        self.assertTrue(compare(self.boundary,gap=True).equals(south))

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
