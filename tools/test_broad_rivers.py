"""Where the map can change from a river stroke to surveyed banks."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import broad_rivers as broad
import estuaries
import coastal_sections as coast
import river_gaps


class BroadRivers(unittest.TestCase):
    def setUp(self):
        # The surveyed banks extend above the end of the mapped reach.
        # A small island remains downstream of the change of pen.
        self.land = box(-1,0,1,1)
        self.course = LineString([(0,.2),(0,-.001)])
        self.tip = Point(0,.1)
        self.water = box(-.001,-.001,.001,.2).difference(box(.0003,.04,.0006,.05))
        self.empty = STRtree([])

    def test_open_at_the_coast_and_keep_the_island(self):
        result = broad.lower_bank(self.water,self.course,self.tip,self.land)
        self.assertIsNotNone(result)
        bank,head = result
        self.assertFalse(bank.contains(Point(.0004,.045)))
        self.assertFalse(bank.contains(Point(0,.15)))
        self.assertTrue(bank.exterior.contains(head))
        self.assertTrue(self.land.covers(bank))
        shores = [coast.grid(self.land.exterior)]
        rings = [coast.grid(bank.exterior)]
        pins = river_gaps.bank_contacts(shores,rings)
        self.assertEqual(len(pins),2)

    def test_reject_a_course_running_across_a_river_island(self):
        body = self.water.difference(box(-.0001,.04,.0001,.05))
        self.assertIsNone(broad.lower_bank(body,self.course,self.tip,self.land))

    def test_reject_a_single_contact_or_no_contact(self):
        for y in (0,.0001):
            body = Polygon([(-.001,.2),(-.001,.01),(0,y),(.001,.01),(.001,.2)])
            self.assertIsNone(broad.lower_bank(body,self.course,self.tip,self.land))

    def test_join_estuary_records_only_with_one_way_out(self):
        upper = LineString([(0,.2),(0,.02)])
        lower = LineString([(0,.02),(.001,.01)])
        mouth = LineString([(.001,.01),(0,-.05)])
        sea = STRtree([LineString([(-1,-.05),(1,-.05)])])
        def recover(*parts):
            return broad.to_sea(upper,STRtree([upper,*parts]),sea)
        path = recover(lower.reverse(),mouth)
        self.assertEqual(path.coords[-1],(0,-.05))
        self.assertIn((.001,.01),list(path.coords))
        self.assertIsNone(recover(mouth))
        self.assertIsNone(recover(lower,mouth,LineString([(0,.02),(.04,-.05)])))
        # A crossing through the interior of a record cannot join it.
        self.assertIsNone(recover(LineString([(0,.05),(0,-.05)])))

    def test_tidal_channel_stops_at_the_first_undivided_opening(self):
        channel = LineString([(0,.2),(0,0)])
        body = self.water.union(box(-.001,-.05,.001,0))
        result = broad.lower_bank(body,channel,self.tip,self.land,tidal=True)
        self.assertIsNotNone(result)
        bank,_ = result
        self.assertTrue(self.land.covers(bank))
        self.assertEqual(len(bank.interiors),1)
        split = body.difference(box(.0003,-.005,.0006,.009))
        self.assertIsNone(broad.lower_bank(split,channel,self.tip,self.land,tidal=True))

    def test_restore_split_surveys_only_across_continuous_water(self):
        # The old stroke drifts east below its last crossing of the
        # survey. The chart shows open water before the survey does.
        old = LineString([(-.002,.151),(.003,.149),(.002,.1)])
        upper = LineString([(0,.2),(0,.02)])
        lower = LineString([(0,.02),(0,-.05)])
        sea = [LineString([(-1,-.05),(1,-.05)])]
        body = self.water.union(box(-.001,-.05,.001,0))
        # A neighbouring river can cross the survey upstream and then
        # curl back towards it. Never lop off that long intervening reach.
        detour = LineString([*old.coords[:-1],(.12,.12),old.coords[-1]])
        gap = body.difference(box(-1,.03,1,.06))
        # The section being replaced can already dip into the new banks.
        overlap = LineString([*old.coords[:-1],(.0004,.12),old.coords[-1]])
        # A bend upstream of the tie must stay clear of the new bank.
        retained = LineString([(-.01,.12),(-.0004,.12),*old.coords])
        for stroke,water,expected in [(old,body,1),(old,gap,0),(detour,body,0),
                                      (overlap,body,1),(retained,body,0)]:
            groups = [[],[coast.grid(self.land.exterior)],[coast.grid(stroke)],[],[],[],[]]
            scales = {2:[30],4:[],6:[]}
            holes = {}
            with patch('big_coast.coastlines',return_value=sea), \
                 patch('big_rivers.windows',return_value={}), \
                 patch('big_rivers.network',return_value=[lower]), \
                 patch('big_rivers.areas',return_value=[water]), \
                 patch('worldcover.coverage',return_value=(self.land,body)):
                count = broad.restore(None,groups,scales,holes,set(),self.empty,self.empty,STRtree([upper]))
            self.assertEqual(count,expected,str(stroke))
            if expected:
                self.assertIn(groups[2][0][-1],groups[6][0])
                self.assertEqual(len(holes[0]),1)
                self.assertEqual(len(river_gaps.bank_contacts(groups[1],groups[6])),2)
            else:
                self.assertEqual(groups[2],[coast.grid(stroke)])
                self.assertFalse(groups[6])

    def test_keep_the_last_upstream_intersection(self):
        upper = LineString([(-.01,.15),(0,.1)])
        lower = LineString([(0,.1),(0,0)])
        old = LineString([(-.008,.14),(-.0002,.102),(-.002,.101)])
        head = Point(0,.0995)
        change = broad.approach(old,lower,head,STRtree([upper]),self.water)
        self.assertIsNotNone(change)
        line,removed,added = change
        self.assertEqual(line.coords[-1],head.coords[0])
        self.assertEqual(removed.coords[-1],old.coords[-1])
        self.assertIn((0,.1),list(added.coords))
        self.assertIsNone(broad.approach(old,lower,head,self.empty,self.water))

    def test_road_requires_an_observed_bridge(self):
        crossing = LineString([(-.1,.02),(.1,.02)])
        with patch('bridges.survey',return_value={'roads':self.empty}):
            self.assertFalse(estuaries.verified_bridges(None,self.water,STRtree([crossing])))
        with patch('bridges.survey',return_value={'roads':STRtree([crossing])}):
            self.assertTrue(estuaries.verified_bridges(None,self.water,STRtree([crossing])))

    def restore(self, *, places=(), wet=True, reverse=False, other=None, cover_inlet=False, dry=False):
        # One connected area runs from well upstream to the sea.
        # Neither end of the drawn river currently touches water.
        old = [(0,.18),(0,.1)]
        course = self.course
        if reverse:
            old.reverse()
            course = course.reverse()
        groups = [[],[coast.grid(self.land.exterior)],[coast.grid(LineString(old))],[],[],[],[]]
        scales = {2:[30],4:[],6:[]}
        holes = {}
        sea = [LineString([(-1,-.001),(1,-.001)])]
        network = STRtree([course] if other is None else [course,other])
        water = self.water if wet else Polygon()
        bounds = self.land
        if cover_inlet:
            # The drawn shore cuts across a shallow bay. The sea survey
            # shares both lips with the river bank, 100 m farther inland.
            groups[1] = [coast.grid(box(-1,-.002,1,1).exterior)]
            sea = [LineString([(-1,-.003),(-.01,-.003),(-.001,-.001),
                               (.001,-.001),(.01,-.003),(1,-.003)])]
            bounds = box(-1,-1,1,1)
            if not dry:
                water = water.union(box(-1,-1,1,-.001))
        with patch('big_coast.coastlines',return_value=sea), \
             patch('big_rivers.windows',return_value={}), \
             patch('big_rivers.areas',return_value=[self.water]), \
             patch('worldcover.coverage',return_value=(bounds,water)):
            count = broad.restore(None,groups,scales,holes,set(),STRtree(places),self.empty,network)
        return count,groups,scales,holes

    def test_reopen_a_surveyed_inlet_hidden_by_the_shore(self):
        count,groups,_,_ = self.restore(cover_inlet=True)
        self.assertEqual(count,1)
        self.assertEqual(len(river_gaps.bank_contacts(groups[1],groups[6])),2)
        self.assertFalse(coast.polygon(groups[1][0]).covers(Point(0,-.0015)))

    def test_keep_the_shore_if_the_bay_is_dry_or_occupied(self):
        for kwargs in ({'dry':True},{'places':[Point(.002,-.0018)]}):
            count,groups,_,_ = self.restore(cover_inlet=True,**kwargs)
            self.assertEqual(count,0)
            self.assertTrue(coast.polygon(groups[1][0]).covers(Point(0,-.0015)))

    def test_restore_the_bank_from_either_direction(self):
        for reverse in (True,False):
            count,groups,scales,holes = self.restore(reverse=reverse)
            self.assertEqual(count,1)
            self.assertIn(groups[2][0][0 if reverse else -1],groups[6][0])
            self.assertEqual(len(holes[0]),1)
            self.assertEqual(len(scales[6]),1)

    def test_do_not_flood_a_place_or_draw_an_unconfirmed_channel(self):
        for kwargs in ({'places':[Point(0,.025)]},{'wet':False}):
            count,groups,scales,holes = self.restore(**kwargs)
            self.assertFalse(count)
            self.assertFalse(groups[6] or holes or scales[6])
            self.assertEqual(groups[2][0][-1],(0,10000))

    def test_leave_competing_approaches_unchanged(self):
        # Two surveyed centrelines propose different ties into one bank.
        other = LineString([(-.0003,.2),(-.0003,-.001)])
        count,groups,_,_ = self.restore(other=other)
        self.assertFalse(count)
        self.assertEqual(groups[2][0][-1],(0,10000))
