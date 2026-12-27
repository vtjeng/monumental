"""Exercise outlet discovery on drawings independent of the review inventory."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import big_rivers
import coastal_sections as coast
import river_gaps
import survey


class OutletDiscovery(unittest.TestCase):
    def test_recover_a_headland_at_an_offshore_river_end(self):
        # The chart clips the last kilometre of river. The radar trace
        # passes three metres from its tip and rejoins the original coast.
        base = box(0,0,.1,.1).exterior.reverse()
        end = (.05,.11)
        radar = LineString([(.025,.095),(.05,.11003),(.075,.095)])
        empty = STRtree([])
        def recover(water=Polygon(),ports=(),edge=radar,others=()):
            rings = [coast.grid(base)]
            pins = set()
            river = [(5000,2000),(5000,11000)]
            lines = river_gaps.drawing([river,*others])
            with patch('survey.radar_shores',return_value=STRtree([edge])), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),water)):
                big_rivers.restore_headlands(None,rings,[],lines,STRtree(ports),empty,pins,True)
            self.assertEqual(coast.polygon(rings[0]).covers(Point(end)),bool(pins))
            return pins
        self.assertIn((5000,11000),recover())
        self.assertFalse(recover(box(0,.1,.1,.12)))
        self.assertFalse(recover(ports=[Point(.05,.105)]))
        self.assertFalse(recover(others=[[(4800,4000),(4800,10000)]]))
        # Missing the second real tie makes this an incomplete outline.
        self.assertFalse(recover(edge=LineString([(.025,.095),(.05,.11003)])))

    def test_trim_a_mouth_split_at_an_offshore_tile_seam(self):
        # On this grid 100 units are about 110 metres. Only the short
        # final stroke lies wholly beyond the bank.
        def draw(extra=()):
            stem = [(500,500),(500,1100)]
            tail = [(500,1150),(500,1100)]
            groups = [[],[list(box(0,0,1000,1000).exterior.coords)],[stem],[],[tail,*extra],[],[]]
            scales = {2:[1],4:[2]*len(groups[4])}
            fixed = set()
            river_gaps.trim_seams(groups,scales,fixed)
            return stem[-1],scales[4][0],fixed
        self.assertEqual(draw(),((500,1000),0,{(500,1000)}))
        # Another reach meeting the seam or crossing the tail vetoes the cut.
        for branch in [[(500,1100),(900,700)],[(300,1120),(710,1120)]]:
            self.assertEqual(draw([branch]),((500,1100),2,set()))

    def test_deep_inlet_requires_water_and_a_surveyed_mouth(self):
        # The two banks are much longer than the line across the opening.
        # Both cross the old coast, with the river at the head of the bay.
        shore = box(0,0,.1,.1).exterior.reverse()
        arc = LineString([(.045,.2),(.045,.06),(.055,.06),(.055,.2)])
        wet = box(.045,.06,.055,.1)
        def find(water, y=.06):
            tip = Point(.05,y)
            river = LineString([(.05,.02),tip])
            with patch('worldcover.coverage',return_value=(box(0,0,.1,.1),water)):
                return list(river_gaps.shore_options(None,shore,[(0,-1,tip)],
                                                      [STRtree([arc])],STRtree([river])))
        self.assertEqual(len(find(wet)),1)
        self.assertFalse(find(box(.045,.06,.055,.07)))  # A pool beside the tip.
        self.assertFalse(find(wet,.0595))  # A nearby end on dry land.

    def test_share_both_ends_of_a_broad_mouth(self):
        shore = [(0,0),(100,1),(100,80),(0,80),(0,0)]
        bank = [(120,1),(30,0),(60,20),(120,1)]
        pins = river_gaps.bank_contacts([shore],[bank])
        self.assertEqual(pins,{(30,0),(100,1)})
        self.assertEqual(shore[:3],[(0,0),(30,0),(100,1)])
        self.assertEqual(bank[:3],[(120,1),(100,1),(30,0)])
        self.assertEqual(river_gaps.bank_contacts([shore],[bank]),pins)
        self.assertTrue(Polygon(shore).is_valid and Polygon(bank).is_valid)

    def test_leave_distinct_shores_and_single_point_contacts_alone(self):
        shore = [(0,0),(100,0),(100,80),(0,80),(0,0)]
        banks = [[(10,2),(50,2),(20,10),(10,2)],[(60,0),(70,20),(50,20),(60,0)]]
        self.assertFalse(river_gaps.bank_contacts([shore],banks))
        self.assertEqual(len(shore),5)

    def test_follow_a_short_approach_and_pin_both_shore_copies(self):
        # Distances on this plate are in millidegrees. A state outline
        # shares the coast in reverse. A canal runs parallel to the sea.
        shore = [(0,0),(100,0),(100,100),(0,100),(0,0)]
        state = [(100,0),(0,0)]
        rivers = [[(20,30),(20,2)],[(80,2),(60,2)],[(40,20),(40,7)]]
        source = STRtree([LineString([(0,0),(100,0)])])
        pins = river_gaps.plate_mouths(rivers,[shore],[shore,state],source)
        self.assertEqual(pins,{(20,0)})
        self.assertEqual(shore[1],(20,0))
        self.assertEqual(state[1],(20,0))
        self.assertEqual(rivers[0][-1],(20,0))
        self.assertEqual(rivers[1],[(80,2),(60,2)])
        self.assertEqual(rivers[2][-1],(40,7))

    def test_an_existing_mouth_does_not_block_the_other_end(self):
        shore = [(0,0),(100,0),(100,100),(0,100),(0,0)]
        rivers = [[(20,0),(20,98)],[(60,98),(60,0)],[(80,98),(80,-5)]]
        source = STRtree([LineString(shore)])
        river_gaps.plate_mouths(rivers,[shore],[shore],source)
        self.assertEqual(rivers[0][-1],(20,100))
        self.assertEqual(rivers[1][0],(60,100))
        # A crossing still calls for review of the entire channel.
        self.assertEqual(rivers[2][0],(80,98))

    def test_fine_grid_pins_a_mouth_without_opening_an_inland_border(self):
        # At 100 units per millidegree the shore is about 150 m away.
        # An adjoining country shares the second river's target edge.
        west = [(0,0),(5000,0),(5000,5000),(0,5000),(0,0)]
        east = [(5000,0),(10000,0),(10000,5000),(5000,5000),(5000,0)]
        rivers = [[(2000,3000),(2040,140)],[(3000,200),(4860,200)]]
        source = STRtree([LineString([(0,0),(10000,0)])])
        pins = river_gaps.plate_mouths(rivers,[west,east],[west,east],source,units=100)
        self.assertEqual(pins,{(2042,0)})
        self.assertEqual(west[1],rivers[0][-1])
        self.assertEqual(rivers[1][-1],(4860,200))

    def test_retrace_a_river_that_runs_past_the_shore(self):
        # Across the last few kilometres the atlas cuts through the bend
        # and ends 200 m offshore. The measured river continues into a bay.
        trace = LineString([(.05,.06),(.05,.04),(.054,.025),(.056,-.012)])
        def redraw(ways=(trace,),water=None,extra=(),reverse=False):
            shore = [(0,0),(100,0),(100,100),(0,100),(0,0)]
            state = [(100,0),(0,0)]
            course = [(49,90),(49,60),(50,40),(50,-2)]
            stream = course[::-1] if reverse else course[:]
            wet = trace.buffer(.001) if water is None else water
            with patch('openstreetmap.rivers',return_value=ways), \
                 patch('worldcover.coverage',return_value=(box(0,-1,1,1),wet)):
                pins = river_gaps.retrace_mouths(None,[stream,*extra],[shore],[shore],
                                                  [shore,state],STRtree([]))
            if not pins:
                self.assertEqual(stream[::-1] if reverse else stream,course)
                self.assertEqual(len(state),2)
                return False
            path = stream[::-1] if reverse else stream
            self.assertEqual(pins,{state[1]})
            self.assertEqual(shore[1],state[1])
            self.assertEqual(path[-1],shore[1])
            self.assertIn((54,25),path)
            self.assertEqual(path[:2],course[:2])
            return True
        self.assertTrue(redraw())
        self.assertTrue(redraw(reverse=True))
        self.assertFalse(redraw(water=box(0,-1,1,.005)))
        self.assertFalse(redraw(ways=(trace,trace)))
        # No new intersection or abandoned tributary at the old course.
        self.assertFalse(redraw(extra=[[(53,15),(60,15)]]))
        self.assertFalse(redraw(extra=[[(45,15),(50,15)]]))

    def test_replace_a_straight_chord_only_when_the_survey_tracks_it(self):
        # A river about 300 m east of the single long final segment.
        # A similar but diverging course only comes close at its start.
        old = LineString([(.04,.1),(.05,.08),(.05,-.002)])
        shore = LineString([(0,0),(.1,0)])
        for x,expected in [(.053,True),(.064,False)]:
            way = LineString([(.053,.07),(x,.04),(x,-.005)])
            with patch('openstreetmap.rivers',return_value=[way]), \
                 patch('worldcover.coverage',return_value=(box(-1,-1,1,1),way.buffer(.002))):
                self.assertEqual(bool(river_gaps.outlet_course(None,old,shore)),expected)

    def test_seasonal_evidence_stays_within_the_reported_channel(self):
        # A 400 m channel extends six whole 30 m pixels either side
        # of its axis. A neighbouring water body lies beyond its bank.
        line = LineString([(0,.04),(0,0)])
        def observed(column,width):
            def pixels(folder,x,y,*,radius):
                return bytes(30 if i==column else 0 for i in range(-radius,radius+1)
                             for j in range(-radius,radius+1))
            with patch('global_water.occurrence',side_effect=pixels):
                return river_gaps.seasonal(None,line,Polygon(),width)
        self.assertTrue(observed(5,400))
        self.assertFalse(observed(5,0))
        self.assertFalse(observed(6,400))
        self.assertFalse(observed(7,400))

    def test_require_seasonal_evidence_above_a_permanently_wet_mouth(self):
        line = LineString([(0,.08),(0,0)])
        water = box(-1,-1,1,.045)
        with patch('worldcover.coverage',return_value=(box(-1,-1,1,1),water)):
            for sample,expected in [(b'',False),(bytes([0,255,100]),False),(bytes([40]*25),True)]:
                with patch('global_water.occurrence',return_value=sample):
                    self.assertEqual(river_gaps.observed_channel(None,line),expected)

    def test_high_water_coverage_cannot_hide_a_dry_detour(self):
        # Two consecutive half-kilometre samples on land in a long wet reach.
        line = LineString([(0,.1),(0,0)])
        wet = box(-1,-1,1,1).difference(box(-1,.039,1,.046))
        with patch('global_water.occurrence',return_value=bytes(25)):
            self.assertFalse(river_gaps.follows_water(None,line,wet))

    def test_no_outlet_across_a_channel_or_without_survey_support(self):
        shore = [(0,0),(100,0),(100,100),(0,100),(0,0)]
        rivers = [[(20,30),(20,2)],[(10,1),(30,1)],[(50,2),(50,20)]]
        source = STRtree([LineString([(0,0),(30,0)])])
        self.assertFalse(river_gaps.plate_mouths(rivers,[shore],[shore],source))
        self.assertEqual(rivers[0][-1],(20,2))
        self.assertEqual(rivers[2][0],(50,2))

    def inlet(self, places=(), roads=(), alternative=()):
        # The chart runs straight across the bay. A survey fixes its head
        # almost exactly at a river ending well inside the old mainland.
        island = Polygon([(0,0),(0,1),(1,1),(1,0)])
        arc = LineString([(.1,1.1),(.5,.96),(.9,1.1)])
        rivers = [[(50000,76000),(50000,95996)]]
        rings = [coast.grid(island.exterior)]
        fixed = set()
        lines = river_gaps.drawing(rivers)
        land = STRtree([island])
        empty = STRtree([])
        groups = list(survey.isolated(land,empty,lines))
        with patch('big_coast.coastlines',return_value=[arc]), \
             patch('survey.radar_shores',return_value=STRtree(alternative)):
            river_gaps.recover_shores(None,rings,[],rivers,fixed,land,lines,groups,
                                      empty,STRtree(places),STRtree(roads),True)
        return rivers[0][-1],rings[0],fixed

    def test_judge_competing_mouths_over_the_entire_bank(self):
        # Radar meets the tip exactly but takes a much wider bite out
        # of the land. Prefer the national survey if that strip is dry.
        radar = LineString([(.1,1.1),(.3,.96),(.5,.95996),(.7,.96),(.9,1.1)])
        bounds = box(0,0,1,1)
        for water,expected in [(Polygon(),96000),(bounds,95996)]:
            with patch('worldcover.coverage',return_value=(bounds,water)):
                tip,_,_ = self.inlet(alternative=[radar])
                self.assertEqual(tip,(50000,expected))
        # A survey gap supplies no evidence against the closer match.
        with patch('worldcover.coverage',return_value=(box(0,0,.5,1),Polygon())):
            self.assertEqual(self.inlet(alternative=[radar])[0],(50000,95996))

    def test_share_one_fixed_vertex(self):
        tip,ring,fixed = self.inlet()
        self.assertEqual(tip,(50000,96000))
        self.assertIn(tip,ring)
        self.assertIn(tip,fixed)

    def test_preserve_towns_and_routes_beside_the_inlet(self):
        for p in (Point(.5,.98),Point(.5,1.002)):
            self.assertFalse(self.inlet(places=[p])[2])
        self.assertFalse(self.inlet(roads=[LineString([(.4,.99),(.6,.99)])])[2])

    def recover(self, start=.4999, other=.5001, fork=False, outlet=True):
        # The two middle reaches are below the chart's selection threshold.
        parts = [[(.3,.8),(start,.7)],[(other,.7),(.6,.6)],[(.6,.6),(.7,.4)],[(.7,.4),(.8,0)]]
        if fork:
            parts.append([(.5002,.7001),(.6,.8)])
        channels = [('',LineString(line)) for line in parts]
        shown = [0,3] if outlet else [0]
        rivers = [coast.grid(channels[j][1]) for j in shown]
        return list(river_gaps.recover_links(channels,set(shown),[],rivers,[[0]],
                                             STRtree([box(0,0,1,1)]),STRtree([]),[]))

    def test_restore_only_the_unique_path_to_an_outlet(self):
        path,body,_ = self.recover()[0]
        self.assertEqual(len(path),3)
        self.assertIsNone(body)
        self.assertFalse(self.recover(fork=True))
        self.assertFalse(self.recover(outlet=False))
        self.assertFalse(self.recover(.45,.4502))  # Not on a sheet boundary.
        self.assertFalse(self.recover(other=.502))

    def test_require_an_unobstructed_surface_to_sea(self):
        sea = STRtree([box(0,0,1,1)])
        bank = box(.49,0,.51,.3)
        def match(water,obstacles=()):
            return river_gaps.missing_bank((.5,.3001),STRtree([water]),sea,obstacles)
        self.assertTrue(match(bank).equals(bank))
        self.assertIsNone(match(box(.49,.1,.51,.3)))
        self.assertIsNone(match(bank,[STRtree([Point(.5,.1)])]))
        self.assertIsNone(match(Polygon(bank.exterior,[box(.495,.1,.505,.2).exterior])))
