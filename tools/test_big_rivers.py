"""Survey matching tests use artificial rivers, independent of the review inventory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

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

    def test_recognise_one_approach_across_multiple_survey_records(self):
        # No single record covers the last two kilometres. The fork
        # divides the surveyed trunk but both side arms turn inland.
        upper = LineString([(.5,.016),(.5,.06)])
        mid = LineString([(.5,.016),(.5,.011)])
        lower = LineString([(.503,0),(.502,.005),(.5,.011)])
        branch = LineString([(.5,.011),(.53,.02)])
        other = LineString([(.5,.016),(.46,.015)])
        ways = [upper,branch,lower,mid,other]
        for records in (ways,[way.reverse() for way in reversed(ways)]):
            result = self.match(*records)
            self.assertIsNotNone(result)
            _,path,coastal = result
            self.assertTrue(coastal)
            self.assertEqual(path.coords[-1],(.503,0))
            self.assertIn((.502,.005),list(path.coords))
        # A second mouth is ambiguous even where the upstream segments
        # coincide. No bridge across a missing survey record either.
        rival = LineString([(.5,.011),(.501,.004),(.502,0)])
        self.assertIsNone(self.match(*ways,rival))
        self.assertIsNone(self.match(upper,lower,branch,other))

    def test_reject_a_split_outline_returning_to_the_sea(self):
        # A bank can run inland along the mapped reach and return to a
        # second mouth outside the local search window.
        lower = LineString([(.503,0),(.502,.005),(.5,.011)])
        loop = LineString([(.5,.011),(.5,.06),(.58,0)])
        self.assertIsNone(self.match(lower,loop))

    def test_keep_only_the_common_course_below_a_fork(self):
        # The last two kilometres fit either upstream arm. Both agree
        # on the same channel from the junction to the sea.
        fork = (.5006,.019)
        lower = LineString([(.503,0),(.502,.005),fork])
        left = LineString([fork,(.499,.023),(.499,.05)])
        right = LineString([fork,(.5001,.024),(.501,.05)])
        for ways in ((left,right,lower),(lower,right,left)):
            result = self.match(*ways)
            self.assertIsNotNone(result)
            trim,path,_ = result
            self.assertAlmostEqual(trim,.014)
            self.assertTrue(path.equals_exact(lower.reverse(),1e-10))

    def test_do_not_turn_an_interior_crossing_into_a_survey_junction(self):
        upper = LineString([(.5,.013),(.5,.06)])
        cross = LineString([(.499,.013),(.501,.013),(.502,.005),(.503,0)])
        self.assertIsNone(self.match(upper,cross))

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

    def test_find_the_approach_between_two_displaced_bends(self):
        # Only the middle five kilometres align. Moving the comparison
        # upstream by another bend would miss the common approach.
        line = LineString([(.5,.12),(.5,.005)])
        way = LineString([(.52,.11),(.5,.068),(.5,.018),(.508,0)])
        sea = STRtree([self.shore])
        course = big_rivers.match(line,STRtree([way]),sea,self.empty,offshore=True)
        self.assertIsNotNone(course)
        self.assertEqual(course[1].coords[-1],(.508,0))
        # Two genuine outlets sharing that approach remain ambiguous.
        other = LineString([(.5,.068),(.5,.018),(.492,0)])
        self.assertIsNone(big_rivers.match(line,STRtree([way,other]),sea,self.empty,offshore=True))

    def test_duplicate_surveys_do_not_create_a_fork(self):
        points = [(0,0),(0,.01),(.01,.02)]
        rows = {i:{'geometry':{'paths':[path]}} for i,path in enumerate([points,points[::-1]])}
        self.assertEqual(list(big_rivers.network(rows)),[LineString(points)])

    def test_inlet_that_bends_back_past_its_opening(self):
        # The nearest point on the old straight shore lies west of both
        # crossings. Only the complete surveyed arc has two real ties.
        mouth = Point(.39,-.03)
        edge = LineString([(.4,.01),(.4,0),mouth,(.43,-.06),(.6,0),(.6,.01)])
        for trace in (edge,edge.reverse()):
            (arc,span), = big_rivers.wider_inlets(self.shore,trace,mouth)
            self.assertAlmostEqual(span,.2)
            self.assertTrue(arc.equals(LineString(edge.coords[1:-1])))

    def folded_bank(self):
        return LineString([(.3,.01),(.3,-.06),(.35,-.06),(.398,.001),
                           (.4,0),(.39,-.03),(.43,-.06),(.6,0),(.6,.01)])

    def test_follow_both_banks_where_a_shortcut_cuts_across_a_narrow_inlet(self):
        # The old coast at y=0 crosses both sides of the neck. Stopping
        # at the nearer crossing leaves an artificial point at x=.4.
        mouth = Point(.39,-.03)
        edge = self.folded_bank()
        for trace in (edge,edge.reverse()):
            arc,span = next(big_rivers.headlands(self.shore,STRtree([trace]),mouth))
            self.assertAlmostEqual(span,.3)
            self.assertEqual(arc.coords[0],(.3,0))
            self.assertIn(mouth.coords[0],arc.coords)
            self.assertTrue(arc.is_simple)

    def test_require_observed_water_before_cutting_a_neck(self):
        # The old shore cuts straight across an inlet. Only the small
        # triangle between the banks moves from land to water.
        trace = self.folded_bank()
        tip = (39000,-3000)
        channel = river_gaps.drawing([[(50000,10000),tip]])
        wet = box(.395,-.0001,.401,.002)
        road = LineString([(.39,.0005),(.41,.0005)])
        for water,routes,expected in [(wet,[],True),(Polygon(),[],False),(wet,[road],False)]:
            rings = [coast.grid(box(0,0,1,1).exterior.reverse())]
            fixed = set()
            with patch('survey.radar_shores',return_value=STRtree([trace])), \
                 patch('worldcover.coverage',return_value=(box(-1,-1,2,2),water)):
                big_rivers.restore_headlands(None,rings,[],channel,self.empty,STRtree(routes),fixed,True)
            self.assertEqual(tip in fixed,expected)
            self.assertEqual(tip in rings[0],expected)

    def test_keep_the_unobstructed_bank_when_one_end_is_blocked(self):
        # A neighbouring mouth at .41 prevents replacing the full span.
        # The opposite bank can still use the measured crossing at .6.
        edge = LineString([(.4,.01),(.4,0),(.5,-.005),(.6,0),(.6,.01)])
        for trace in (edge,edge.reverse()):
            spans = big_rivers.wider_inlets(self.shore,trace,Point(.5,-.005))
            self.assertTrue(any(arc.coords[0][0]>.41 and arc.coords[-1]==(.6,0)
                                for arc,_ in spans))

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
                count,_,_ = big_rivers.recover(None,groups,{2:[1],4:[]},pins,(self.empty,self.empty),roads,True)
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
                count,_,_ = big_rivers.recover(None,groups,{2:[1],4:[]},set(),
                                              (self.empty,marine),self.empty,True)
            self.assertEqual(count,expected)
            if expected:
                self.assertIn((50000,-500),groups[1][0])
                self.assertEqual(groups[2][0][-1],(50000,-500))
            else:
                self.assertEqual(groups[1][0],coast.grid(old.exterior))
                self.assertEqual(groups[2][0],coast.grid(self.line))

    def test_continue_a_delta_only_into_verified_bays(self):
        # The two bays meet the surveyed delta at x=.4 and .6. The
        # eastern bay ends at a road, so only the western one can move.
        old = box(0,0,1,1)
        arc = LineString([(.4,0),(.5,-.05),(.6,0)])
        edge = LineString([(.1,-.01),(.2,0),(.3,.04),*arc.coords,(.7,.04),(.8,0),(.9,-.01)])
        ring = coast.grid(old.union(Polygon(arc.coords)).exterior.reverse())
        road = STRtree([LineString([(.7,.02),(.7,.1)])])
        pins = {coast.vertex((.5,-.05))}
        bounds = box(-1,-1,2,2)
        for wet,expected in [(bounds,1),(Polygon(),0)]:
            with patch('worldcover.coverage',return_value=(bounds,wet)):
                revised,changes = big_rivers.adjacent_bays(None,old,arc.boundary,STRtree([edge]),ring,pins,
                                                            self.empty,road,self.empty,self.empty)
            self.assertEqual(len(changes),expected)
            self.assertTrue(pins.issubset(revised))
            self.assertTrue(coast.polygon(revised).contains(Point(.7,.02)))
            self.assertEqual(coast.polygon(revised).contains(Point(.3,.02)),not expected)

    def test_bays_along_the_old_segments_beside_a_new_headland(self):
        # The dry survey and the coastal survey cross the same straight
        # segment at different points. A third bay lies beyond a bend.
        arc = LineString([(.4,0),(.5,-.05),(.6,0)])
        shore = LineString([(0,0),(.2,0),*arc.coords,(1,0),(1,1),(0,1),(0,0)])
        edge = LineString([(0,-.01),(.1,.04),(.18,-.01),(.3,.04),(.38,-.01),
                           (.62,-.01),(.7,.04),(.8,-.01)])
        road = STRtree([LineString([(.7,.02),(.7,.1)])])
        bounds = box(-1,-1,2,2)
        for frame,water,expected in [(bounds,bounds,True),(bounds,Polygon(),False),
                                     (box(.3,0,1,1),bounds,False)]:
            rings = [coast.grid(shore)]
            with patch('big_coast.coastlines',return_value=[edge]), \
                 patch('worldcover.coverage',return_value=(frame,water)):
                big_rivers.restore_bays(None,rings,[],[arc],road,self.empty,self.empty,set())
            land = coast.polygon(rings[0])
            self.assertEqual(land.contains(Point(.3,.02)),not expected)
            self.assertTrue(land.contains(Point(.1,.02)))
            self.assertTrue(land.contains(Point(.7,.02)))
            self.assertTrue(land.boundary.covers(arc))

    def test_a_river_outline_is_not_a_downstream_course(self):
        outline = LineString([(.49,0),(.49,.06),(.51,.06),(.51,0)])
        self.assertFalse(big_rivers.single_outlet(outline,STRtree([self.shore])))

    def test_follow_a_second_outlet_without_extending_an_inland_source(self):
        # One arm already reaches the coast. A second runs towards it
        # but stops inland. Its headwater also starts close to the shore.
        trunk = LineString([(.5,.08),(.4,0)])
        branch = LineString([(.5,.08),(.5,.02),(.502,.004)])
        source = LineString([(.6,.02),(.57,.01),(.5,.08)])
        revised = LineString([(.5,.08),(.5,.025),(.5,0)])
        shore = box(0,0,1,1).exterior
        records = {1:{'geometry':{'paths':[list(revised.coords)]}}}
        for observed in (True,False):
            groups = [[],[coast.grid(shore)],list(map(coast.grid,[trunk,branch,source])),[],[],[],[]]
            paths = river_gaps.drawing(groups[2])
            islands = STRtree([box(0,0,1,1)])
            self.assertEqual([(j,end) for _,j,end,_ in big_rivers.unfinished_arms(islands,self.empty,paths)],
                             [(1,-1)])
            water = revised.buffer(.001) if observed else Polygon()
            with patch('big_rivers.windows',return_value=records), \
                 patch('big_coast.coastlines',return_value=[self.shore]), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),water)), \
                 patch('river_gaps.seasonal',return_value=True):
                count,_,_ = big_rivers.recover(None,groups,{2:[1]*3,4:[]},set(),
                                               (self.empty,self.empty),self.empty,True,retrace=True)
            self.assertEqual(count,int(observed))
            self.assertEqual(groups[2][1][-1],(50000,0) if observed else (50200,400))
            self.assertEqual(groups[2][0],coast.grid(trunk))
            self.assertEqual(groups[2][2],coast.grid(source))

    def test_retrace_offshore_course_only_when_water_favours_the_survey(self):
        # The old river runs past the coast. The survey shares its approach,
        # turns east, then meets a point of land missing from the drawing.
        shore = box(0,0,1,1).exterior
        edge = LineString([(.48,.001),(.504,-.005),(.52,.001)])
        new = LineString([(.5,.06),(.5,.01),(.504,-.005)])
        old = LineString([(.5,.06),(.5,-.003)])
        record = {'geometry':{'paths':[list(new.coords)]}}
        bounds = box(-1,-1,2,2)
        # A road that only the old course crosses must keep its bridge.
        road = STRtree([LineString([(.49,.001),(.501,.001)])])
        for wet,routes,expected in [(old,self.empty,0),(new.union(old),self.empty,0),
                                    (new,road,0),(new,self.empty,1)]:
            for line in (old,old.reverse()):
                groups = [[],[coast.grid(shore)],[coast.grid(line)],[],[],[],[]]
                fixed = set()
                with patch('big_rivers.windows',return_value={1:record}), \
                     patch('big_coast.coastlines',return_value=[edge]), \
                     patch('survey.radar_tiles',return_value=['sample']), \
                     patch('survey.tile',return_value=bounds), \
                     patch('worldcover.coverage',return_value=(bounds,wet.buffer(.0002))):
                    count,_,_ = big_rivers.recover(None,groups,{2:[1],4:[]},fixed,
                                                  (self.empty,self.empty),routes,True,retrace=True)
                self.assertEqual(count,expected)
                if expected:
                    self.assertIn((50400,-500),fixed)
                    self.assertIn((50400,-500),groups[1][0])
                    self.assertIn((50400,-500),groups[2][0])
                else:
                    self.assertEqual(groups[1][0],coast.grid(shore))
                    self.assertEqual(groups[2][0],coast.grid(line))
                    self.assertFalse(fixed)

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
                count,changes,_ = big_rivers.recover(None,groups,{2:[1],4:[]},set(),(places,self.empty),self.empty,True)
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
