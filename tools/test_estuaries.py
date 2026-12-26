"""Artificial channels exercise estuary discovery without naming any outlet."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import coastal_sections as coast
import estuaries
import river_gaps


class Estuary(unittest.TestCase):
    def setUp(self):
        # The drawn inlet covers both banks of the actual river. The
        # national coast and the water polygon share the two lips.
        self.island = Polygon([(0,-.01),(.25,0),(.45,.01),(.45,.3),(.55,.3),
                               (.55,.01),(.75,0),(1,-.01),(1,1),(0,1)])
        self.edge = LineString([(0,0),(.48,0),(.5,0),(1,0)])
        self.bank = box(.48,0,.5,.35)
        self.feeder = LineString([(.72,.21),(.7,.2),(.5,.196)])
        self.old = LineString([(.75,.2),(.508,.2)])
        self.empty = STRtree([])

    def restore(self, *, bank=None, wet=None, feeder=None, routes=(), decks=(), reverse=False,
                other=None, sites=()):
        bank = self.bank if bank is None else bank
        wet = self.bank if wet is None else wet
        feeder = self.feeder if feeder is None else feeder
        rows = {1:{'geometry':{'rings':[list(r.coords) for r in (bank.exterior,*bank.interiors)]}},
                2:{'geometry':{'paths':[list(self.feeder.coords)]}}}
        if other is not None:
            rows[3] = {'geometry':{'paths':[list(other.coords)]}}
        old = self.old.reverse() if reverse else self.old
        groups = [[],[coast.grid(self.island.exterior)],[coast.grid(old)],[],[],[],[]]
        scales = {2:[100],4:[],6:[]}
        pins = set()
        with patch('big_coast.coastlines',return_value=[self.edge]), \
             patch('big_rivers.windows',return_value=rows), \
             patch('openstreetmap.rivers',return_value=[feeder]), \
             patch('worldcover.coverage',return_value=(box(-1,-1,2,2),wet)), \
             patch('bridges.survey',return_value={'roads':STRtree(decks)}):
            count = estuaries.restore(None,groups,scales,pins,(STRtree(sites),self.empty),STRtree(routes))
        if count:
            self.assertEqual(len(groups[6]),len(scales[6]))
            self.assertEqual(len(groups[6]),1)
            self.assertTrue({(48000,0),(50000,0)}.issubset(groups[1][0]))
            self.assertTrue({(48000,0),(50000,0)}.issubset(groups[6][0]))
            contact = groups[2][0][0 if reverse else -1]
            self.assertIn(contact,groups[6][0])
            self.assertIn(contact,pins)
            self.assertEqual(contact,(50000,19600))
            self.assertTrue(coast.polygon(groups[1][0]).covers(river_gaps.drawing(groups[2]).geometries[0]))
        else:
            self.assertEqual(groups[1],[coast.grid(self.island.exterior)])
            self.assertEqual(groups[2],[coast.grid(old)])
            self.assertFalse(groups[6] or scales[6] or pins)
        return count

    def test_recover_both_banks_and_attach_the_tributary(self):
        for reverse in (False,True):
            self.assertEqual(self.restore(reverse=reverse),1)

    def test_inland_water_and_unconfirmed_changes_are_not_estuaries(self):
        self.assertFalse(self.restore(bank=box(.48,.002,.5,.35)))
        self.assertFalse(self.restore(wet=Polygon()))
        self.assertFalse(self.restore(wet=box(.44,0,.56,.35)))
        self.assertFalse(self.restore(feeder=LineString([(.7,.2),(.5,.205)])))

    def test_do_not_submerge_an_island_or_a_settlement(self):
        island = box(.485,.06,.49,.07)
        self.assertFalse(self.restore(bank=self.bank.difference(island)))
        self.assertFalse(self.restore(sites=[Point(.49,.32)]))

    def test_preserve_a_competing_channel_for_review(self):
        other = LineString([(.72,.21),(.7,.2),(.5,.198)])
        self.assertFalse(self.restore(other=other))

    def test_road_must_cross_on_a_surveyed_bridge(self):
        road = LineString([(.4,.32),(.6,.32)])
        deck = LineString([(.479,.32),(.501,.32)])
        self.assertFalse(self.restore(routes=[road]))
        self.assertEqual(self.restore(routes=[road],decks=[deck]),1)


class LongMouth(unittest.TestCase):
    # The coast follows the northern bank instead of crossing the
    # channel. The independent survey crosses the river farther inland.
    shore = Polygon([(-.5,-.3),(.4,-.3),(.4,0),(.2,.025),(0,.025),
                     (0,.065),(.4,.065),(.4,.3),(-.5,.3)])
    river = Polygon([(-.35,0),(.2,0),(.2,.025),(0,.025),(-.35,.025)])
    survey = LineString([(.07,.06),(.03,.07),(-.02,.06),(-.02,.025),
                         (-.02,0),(.10,.03),(.2,-.01),(.25,.04)])
    islet = box(.055,.042,.065,.052)

    def run_fit(self, *, reverse=False, pins=(), barriers=(), permanent=True, holes=None):
        edge = self.survey.reverse() if reverse else self.survey
        shore = coast.grid(self.shore.exterior)
        bank = coast.grid(self.river.exterior)
        groups = [[],[shore],[],[],[],[],[bank]]
        contacts = river_gaps.bank_contacts(groups[1],groups[6])
        wet = Polygon([*self.survey.coords,(.35,.04),(.35,.06)]).difference(self.islet)
        with patch('big_coast.coastlines',return_value=[edge,self.islet.exterior]), \
             patch('worldcover.coverage',return_value=(box(-1,-1,1,1),wet if permanent else Polygon())):
            n = estuaries.realign(None,groups,holes or {},contacts,set(pins),STRtree(barriers))
        if n:
            self.assertEqual(len(groups[1]),2)
            self.assertTrue(self.islet.equals(coast.polygon(groups[1][1])))
            revised = coast.polygon(groups[6][0])
            self.assertTrue(revised.equals(box(-.35,0,-.02,.025)))
            self.assertTrue(coast.polygon(groups[1][0]).covers(revised))
        else:
            self.assertEqual(groups[1],[shore])
            self.assertEqual(groups[6],[bank])
        return n

    def test_shorten_opening_and_recover_surveyed_island(self):
        for reverse in (False,True):
            self.assertEqual(self.run_fit(reverse=reverse),1)

    def test_leave_conflicting_surveys_for_review(self):
        self.assertFalse(self.run_fit(permanent=False))
        self.assertFalse(self.run_fit(pins=[(20000,2500)]))
        self.assertFalse(self.run_fit(barriers=[LineString([(-.15,.04),(.01,.04)])]))
        self.assertFalse(self.run_fit(holes={0:[[500,-500,1000,-500,1000,-1500,500,-500]]}))
