"""Survey matching tests use artificial rivers, independent of the review inventory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import big_rivers
import coastal_sections as coast
import river_gaps
import survey


class RiverSurvey(unittest.TestCase):
    def setUp(self):
        self.shore = LineString([(0,0),(1,0)])
        self.line = LineString([(.5,.06),(.5,.005)])
        self.bend = LineString([(.508,0),(.501,.003),(.501,.04)])
        self.empty = STRtree([])

    def match(self, *ways):
        return big_rivers.match(self.line,STRtree(ways),STRtree([self.shore]),self.empty)

    def test_follow_the_course_past_a_closer_canal(self):
        canal = LineString([(.49,0),(.5,.005),(.52,.02)])
        for way in (self.bend,self.bend.reverse()):
            _,path,coastal = self.match(canal,way)
            self.assertTrue(coastal)
            self.assertEqual(path.coords[-1],(.508,0))
            self.assertIn((.501,.003),list(path.coords))

    def test_ambiguous_outlets_and_unfinished_surveys(self):
        rival = LineString([(.499,.04),(.499,.004),(.49,0)])
        self.assertIsNone(self.match(self.bend,rival))
        self.assertIsNone(self.match(LineString([(.5,.003),(.5,.06)])))

    def test_nearby_channel_must_have_a_unique_interior_contact(self):
        receiver = LineString([(.503,0),(.5,.0045),(.496,.004)])
        self.assertIsNotNone(self.match(receiver))
        self.assertIsNone(self.match(receiver,LineString([(.5,.006),(.52,.006)])))
        self.assertIsNone(self.match(LineString([(.503,0),(.5,.0045)])))

    def test_recover_an_inlet_without_losing_a_road(self):
        # A low headland hides the outlet. The national coastline cuts
        # through the chart twice and meets the river at the head of the bay.
        edge = LineString([(.49,-.001),(.508,.001),(.525,-.001)])
        record = {'geometry':{'paths':[[[.508,.001],[.501,.003]],
                                      [[.501,.04],[.501,.003]]]}}
        for blocked in (True,False):
            ring = coast.grid(box(0,0,1,1).exterior)
            groups = [[],[ring],[coast.grid(self.line)],[],[],[],[]]
            roads = STRtree([LineString([(.507,.0005),(.51,.0005)])]) if blocked else self.empty
            pins = set()
            with patch('big_rivers.windows',return_value={1:record}), \
                 patch('big_coast.coastlines',return_value=[edge]):
                count = big_rivers.recover(None,groups,{2:[1],4:[]},pins,self.empty,roads)
            self.assertEqual(count,int(not blocked))
            land = STRtree([coast.polygon(groups[1][0])])
            gaps = list(survey.isolated(land,self.empty,river_gaps.drawing(groups[2])))
            self.assertEqual(bool(gaps),blocked)
            if not blocked:
                mouth = groups[2][0][-1]
                self.assertIn(mouth,groups[1][0])
                self.assertIn(mouth,pins)

    def test_stop_at_the_visible_bank(self):
        # The surveyed centreline continues across a lake. Only its
        # approach, up to the first bank, belongs in the drawing.
        lake = box(.45,.02,.55,.03)
        way = LineString([(.5,.05),(.5,.02)])
        tail = big_rivers.outlet(way,lake.exterior,coastal=False)
        self.assertEqual(tail.coords[-1],(.5,.03))
        self.assertIsNone(big_rivers.outlet(way,lake.exterior))

    def test_split_incomplete_queries_and_reuse_cache(self):
        calls = []
        def query(layer,**params):
            calls.append(layer)
            if calls.count(layer)==1:
                return {'exceededTransferLimit':True}
            return {'features':[{'attributes':{'OBJECTID':1}}]}

        tips = [(None,0,0,Point(x,0)) for x in (0,1)]
        with TemporaryDirectory() as folder, patch('big_coast.request',side_effect=query):
            result = big_rivers.windows(Path(folder),tips)
            self.assertEqual(len(result),2)
            self.assertEqual(result,big_rivers.windows(Path(folder),tips[::-1]))
            self.assertEqual(len(calls),6)
