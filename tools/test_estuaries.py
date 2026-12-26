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
