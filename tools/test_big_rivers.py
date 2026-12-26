"""Survey matching tests use artificial rivers, independent of the review inventory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import big_rivers
import coastal_sections as coast
import river_gaps
import roads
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

    def test_follow_across_a_record_boundary_or_confluence(self):
        approach = LineString([(.5,.04),(.5,.003)])
        lower = [(.5,.003),(.51,0)]
        for way in (LineString(lower),LineString([(.49,.01),*lower]).reverse()):
            _,path,coastal = self.match(approach,way)
            self.assertTrue(coastal)
            self.assertEqual(list(path.coords)[-2:],lower)
        fork = LineString([(.5,.003),(.49,0)])
        self.assertIsNone(self.match(approach,LineString(lower),fork))
        self.assertIsNone(self.match(approach,LineString([(.5,.003),(.51,.001)])))

    def test_distant_confluence_needs_upstream_agreement(self):
        # Both surveys cross the river near its outlet and follow
        # the approach. Only one agrees across the preceding valley.
        body = box(.014,-.03,.03,.03)
        river = LineString([(-.2,0),(0,0)])
        def join(source):
            way = LineString([source,(-.02,0),(-.01,.0005),(.015,.004)])
            return big_rivers.inland_course(river,STRtree([way]),body)
        self.assertIsNotNone(join((-.2,-.002)))
        self.assertIsNone(join((-.2,-.035)))

    def test_follow_a_unique_upstream_match_past_a_displaced_last_bend(self):
        # The last kilometre of the old chart went straight to a side
        # channel. The main survey agrees over the preceding four.
        bend = LineString([(.5,.06),(.5,.017),(.508,.005),(.51,0)])
        rival = LineString([(.5,.06),(.5,.017),(.492,.005),(.49,0)])
        for way in (bend,bend.reverse()):
            trim,path,_ = self.match(way)
            self.assertGreater(trim,.01)
            self.assertEqual(path.coords[-1],(.51,0))
        self.assertIsNone(self.match(bend,rival))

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
                count,_ = big_rivers.recover(None,groups,{2:[1],4:[]},pins,(self.empty,self.empty),roads,True)
            self.assertEqual(count,int(not blocked))
            land = STRtree([coast.polygon(groups[1][0])])
            gaps = list(survey.isolated(land,self.empty,river_gaps.drawing(groups[2])))
            self.assertEqual(bool(gaps),blocked)
            if not blocked:
                mouth = groups[2][0][-1]
                self.assertIn(mouth,groups[1][0])
                self.assertIn(mouth,pins)

    def test_extend_shore_only_with_independent_land_and_no_marine_markers(self):
        # The river continues half a kilometre past the old, straight coast.
        edge = LineString([(.48,.001),(.5,-.005),(.52,.001)])
        record = {'geometry':{'paths':[[[.5,.04],[.5,-.005]]]}}
        old = box(0,0,1,1)
        dry = box(0,-.01,1,1)
        reef = STRtree([Point(.5,-.003)])
        for radar,marine,expected in [(old,self.empty,0),(dry,reef,0),(dry,self.empty,1)]:
            groups = [[],[coast.grid(old.exterior)],[coast.grid(self.line)],[],[],[],[]]
            with patch('big_rivers.windows',return_value={1:record}), \
                 patch('big_coast.coastlines',return_value=[edge]), \
                 patch('survey.radar_tiles',return_value=['sample']), \
                 patch('survey.tile',return_value=radar):
                count,_ = big_rivers.recover(None,groups,{2:[1],4:[]},set(),
                                              (self.empty,marine),self.empty,True)
            self.assertEqual(count,expected)
            if expected:
                self.assertIn((50000,-500),groups[1][0])
                self.assertEqual(groups[2][0][-1],(50000,-500))
            else:
                self.assertEqual(groups[1][0],coast.grid(old.exterior))
                self.assertEqual(groups[2][0],coast.grid(self.line))

    def test_long_offset_shore_with_an_obstruction_beyond_the_mouth(self):
        # The two coasts meet far beyond the search around the mouth.
        # A town in the western part of the cut rules out using all of it.
        shore = box(0,0,1,1).exterior
        edge = LineString([(.24,-.01),(.26,.01),(.74,.01),(.76,-.01)])
        mouth = Point(.5,.01)
        town = Point(.29,.005)
        approach = LineString([(.5,.06),(.5,.015)])
        record = {'geometry':{'paths':[[[.5,.01],[.5,.06]]]}}
        for protected in (False,True):
            groups = [[],[coast.grid(shore)],[coast.grid(approach)],[],[],[],[]]
            places = STRtree([town]) if protected else self.empty
            with patch('big_rivers.windows',return_value={1:record}), \
                 patch('big_coast.coastlines',return_value=[edge]):
                count,changes = big_rivers.recover(None,groups,{2:[1],4:[]},set(),(places,self.empty),self.empty,True)
            self.assertEqual(count,1)
            land = coast.polygon(groups[1][0])
            self.assertEqual(land.contains(town),protected)
            self.assertTrue(land.boundary.covers(mouth))
            self.assertTrue(shore.covers(changes.geometries[0].boundary))

    def test_displaced_tributary_requires_bends_and_a_receiving_channel(self):
        # Two surveys follow the same bends a few hundred metres apart
        # without ever crossing. The new course ends in a mapped channel.
        body = box(-.01,-.001,.01,.001)
        trunk = LineString([(-.02,0),(.02,0)])
        old = LineString([(-.003,.06),(-.003,.025),(-.001,.016),(-.003,.009),(-.003,.002)])
        way = LineString([(x+.003,y) for x,y in old.coords]+[(0,0)])
        def join(line,*others):
            return big_rivers.inland_course(line,STRtree(others),body)
        revised,tail = join(old,way.reverse(),trunk)
        self.assertTrue(revised.is_simple)
        self.assertLess(body.boundary.distance(Point(tail.coords[-1])),1e-12)
        self.assertIsNone(join(old,way))
        self.assertIsNone(join(old,way,way,trunk))
        straight = LineString([(-.003,.06),(-.003,.002)])
        self.assertIsNone(join(straight,LineString([(0,.06),(0,0)]),trunk))

    def test_meander_does_not_double_back_at_the_join(self):
        # The first part of the national reach overlaps the approach
        # upstream of the nominal tie by about a hundred metres.
        approach = LineString([(0,.04),(0,.01)])
        course = LineString([(.0001,.01),(-.0003,.011),(.001,.012),(.002,0)])
        change = big_rivers.splice(approach,0,course)
        self.assertIsNotNone(change)
        self.assertTrue(change[0].is_simple)
        self.assertEqual(change[0].coords[-1],(.002,0))

    def test_one_rounding_seam_but_never_a_fork(self):
        left = LineString([(0,0),(.25,0)])
        right = LineString([(.5,0),(.250004,0)])
        branch = LineString([(.25,0),(.35,.02)])
        for ways in ([left,right,branch],[left,branch]):
            self.assertEqual(big_rivers.join_seams(left,STRtree(ways)),left)
        joined = big_rivers.join_seams(left,STRtree([left,right]))
        self.assertEqual(list(joined.coords),[(0,0),(.25,0),(.5,0)])

    def test_rounding_cannot_cut_a_corner_across_an_inlet(self):
        # The straight road segments stay dry. A curve through their
        # midpoints could shortcut the right angle and enter the bay.
        stroke = [(0,0),(1000,0),(1000,1000)]
        bay = LineString([(.008,.004),(.009,.001),(.006,.004)])
        pins = list(roads.shore_bends(stroke,STRtree([bay])))
        self.assertEqual(pins,[stroke[1]])
        self.assertFalse(list(roads.shore_bends(stroke,self.empty)))
        # An inland bank can fall inside the bend too. Keep the corner
        # only if both approaches were dry before rounding.
        inland = STRtree([box(.008,.001,.009,.002)])
        bridge = STRtree([box(.008,-.001,.009,.002)])
        self.assertEqual(list(roads.shore_bends(stroke,inland)),[stroke[1]])
        self.assertFalse(list(roads.shore_bends(stroke,bridge)))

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

        points = [(0,0),(1,0)]
        with TemporaryDirectory() as folder, patch('big_coast.request',side_effect=query):
            result = big_rivers.windows(Path(folder),points,(566,673))
            self.assertEqual(len(result),2)
            self.assertEqual(result,big_rivers.windows(Path(folder),points[::-1],(566,673)))
            self.assertEqual(len(calls),6)

    def test_bank_surveys_preserve_islands_and_share_search_windows(self):
        gaps = [LineString([(x,-.01),(x,.01)]) for x in (.001,.002)]
        ring = box(-.005,-.02,.005,.02)
        island = box(-.002,-.003,.002,.003)
        def query(layer,**params):
            self.assertIn(layer,(598,707))
            rings = [list(p.exterior.coords) for p in (ring,island)]
            return {'features':[{'attributes':{'OBJECTID':1},'geometry':{'rings':rings}}]}
        with TemporaryDirectory() as folder, patch('big_coast.request',side_effect=query) as request:
            banks = big_rivers.banks(Path(folder),gaps)
            self.assertEqual(request.call_count,2)
            self.assertEqual(len(banks.query(Point(0,0),predicate='within')),0)
            self.assertTrue(len(banks.query(Point(0,.01),predicate='within')))
