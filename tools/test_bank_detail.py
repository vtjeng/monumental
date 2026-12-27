"""Discover land lost when a riverbank is simplified."""
import unittest

from shapely import LineString, Point

import survey
import water_edges


class BankDetail(unittest.TestCase):
    def setUp(self):
        # A straight chord across the bend submerges a village that
        # the original right bank leaves about 40 metres inland.
        self.bank = [(0,0),(0,.02),(.01,.02),(.01,0),(0,0)]
        self.source = [*self.bank[:3],(.0092,.01),*self.bank[3:]]
        self.town = Point(.0096,.01)

    def draw(self,sites,ring=None,barriers=()):
        banks = [survey.grid(LineString(self.bank))]
        features = [dict(geometry=dict(rings=[ring or self.source]))]
        water_edges.restore_bank_bends(features,banks,{},sites,barriers)
        return survey.polygon(banks[0])

    def test_recover_a_bend_in_either_direction_without_an_id(self):
        # Additional vertices on the near bank outnumber those on the
        # far side of the channel. Follow the bank even on the longer arc.
        ring = [*self.bank[:3],(.0098,.013),(.0092,.01),(.0098,.007),*self.bank[3:]]
        for _ in range(2):
            bank = self.draw([self.town],ring)
            self.assertTrue(bank.disjoint(self.town))
            self.assertTrue(bank.exterior.covers(Point(.0092,.01)))
            self.bank.reverse()

    def test_source_water_and_an_already_dry_site_do_not_move_a_bank(self):
        for p in (Point(.009,.01),Point(.0101,.01)):
            self.assertEqual(list(self.draw([p]).exterior.coords),self.bank)

    def test_a_different_nearby_bank_cannot_supply_the_curve(self):
        other = [(x-.0001,y) for x,y in self.source]
        self.assertEqual(list(self.draw([self.town],other).exterior.coords),self.bank)

    def test_a_restored_bend_must_leave_neighbouring_towns_on_land(self):
        # Restoring both turns together would put another settlement
        # in the channel. Leave the disputed stretch for review.
        ring = [self.bank[0],(0,.01),*self.bank[1:3],(.0102,.0106),(.0092,.01),*self.bank[3:]]
        other = Point(.0101,.0106)
        self.assertEqual(list(self.draw([self.town,other],ring).exterior.coords),self.bank)
        street = LineString([other,(.02,.0106)])
        self.assertEqual(list(self.draw([self.town],ring,[street]).exterior.coords),self.bank)

    def test_a_long_straight_segment_does_not_require_replacing_the_whole_bank(self):
        # A separate bend far along this same shortcut would flood a road.
        for y in (.018,.014):
            ring = [*self.bank[:3],(.0108,y),(.0092,.01),*self.bank[3:]]
            road = LineString([(.0104,y),(.02,y)])
            new = self.draw([self.town],ring,[road])
            self.assertTrue(new.disjoint(self.town))
            self.assertTrue(new.disjoint(road))
