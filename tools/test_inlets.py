"""Survey order and independent water evidence at narrow inlets."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import inlets


class Inlets(unittest.TestCase):
    def test_restore_the_whole_inlet_in_either_tracing_direction(self):
        # Two meandering banks cross in opposite orders. An edit
        # stopping at one of the inner ties would double back.
        old = LineString([(0,0),(.12,0)])
        bank = LineString([(0,-.01),(.02,.01),(.08,.01),(.08,-.01),
                           (.04,-.01),(.04,.005),(.03,.005),(.03,-.02),(.1,-.02),(.12,.02)])
        for survey in [bank,bank.reverse()]:
            (before,after), = inlets.sections(old,survey)
            self.assertAlmostEqual(before.length,.1)
            self.assertTrue(after.is_simple)
            self.assertEqual(list(after.coords)[1:-1],list(bank.coords)[1:-1])

    def test_ignore_ordinary_bends_and_unbounded_edits(self):
        old = LineString([(0,0),(.12,0)])
        normal = LineString([(0,-.01),(.03,.01),(.06,-.01),(.09,.01),(.12,-.01)])
        unbounded = LineString([(0,-.01),(.02,.01),(.08,.01),(.08,-.01),(.04,-.01),(.04,.02)])
        for survey in [normal,unbounded]:
            self.assertFalse(list(inlets.sections(old,survey)))

    def test_skip_the_inner_tip_if_the_old_bank_turns_back(self):
        old = LineString([(0,0),(.1,0)])
        new = LineString([(0,0),(.07,.01),(.06,0),(.05,-.01),(.1,0)])
        self.assertFalse(inlets.aligned(old,new,.06,new.length/2))
        self.assertTrue(inlets.aligned(old,new,.02,.02))

    def test_follow_only_the_shared_coast_even_in_reverse(self):
        country = [(0,0),(20,0),(20,20),(0,20),(0,0)]
        land = [(20,20),(20,0),(0,0),(-20,0),(-20,40),(20,40),(20,20)]
        coast, = inlets.mainland_coasts(country,land)
        self.assertEqual(list(coast.coords),[(0,0),(.02,0),(.02,.02)])

    def test_follow_a_promontory_until_the_two_coasts_converge(self):
        shore = LineString([(-.2,0),(.2,0)])
        source = LineString([(-.2,0),(-.02,0),(0,.008),(.02,0),(.2,0)])
        site = Point(0,.004)
        for line in (source,source.reverse()):
            before,gain = inlets.headland(shore,line,site)
            self.assertTrue(gain.contains(site))
            self.assertTrue(shore.covers(before))
        # A survey that stops offshore supplies no second join.
        self.assertIsNone(inlets.headland(shore,LineString(list(source.coords)[:3]),site))

    def test_keep_the_observed_rim_and_reject_a_detached_island(self):
        old = LineString([(-.01,0),(.01,0)])
        gain = box(-.01,0,.01,.01)
        point = Point(0,.005)
        # A rounding gap between adjacent water masks must not turn
        # into a needle of dry land when the outline is encoded.
        water = box(-.02,.007,0,.02).union(box(1e-14,.007,.02,.02))
        def trace(sea,protected=()):
            return inlets.dry_rim(old,gain,point,sea,STRtree(protected))
        arc = trace(water)
        self.assertAlmostEqual(arc.bounds[3],.007)
        self.assertTrue(arc.is_simple)
        self.assertIsNone(trace(box(-.02,.002,.02,.003)))
        self.assertIsNone(trace(box(-.02,.004,.02,.006)))
        self.assertIsNone(trace(water,[LineString([(-.02,.003),(.02,.003)])]))

    def test_demand_evidence_for_both_water_and_land(self):
        old = box(0,0,.2,.1)
        # The survey removes a broad strip but adds a small spit.
        sea = box(.02,.08,.18,.1)
        spit = box(.08,.1,.09,.11)
        def accepts(coverage,water):
            with patch('worldcover.coverage',return_value=(coverage,water)):
                return inlets.confirmed(None,old,sea.union(spit))
        bounds = box(0,0,.2,.2)
        self.assertTrue(accepts(bounds,sea))
        self.assertFalse(accepts(bounds,sea.union(spit)))
        self.assertFalse(accepts(old,sea))
        self.assertFalse(accepts(bounds,Polygon()))
