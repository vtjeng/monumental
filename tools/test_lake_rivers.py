"""A through river must remain connected at both banks of a revised lake."""
import unittest

from shapely import LineString, Point, Polygon, STRtree, box

import lake_rivers


class LakeRivers(unittest.TestCase):
    def setUp(self):
        self.old = box(-.02,-.01,.02,.01)
        self.new = box(-.015,-.012,.016,.011)
        # The national drawing crosses the basin on a straight chord.
        # The river survey ties into each arm beyond the old shore.
        self.lines = [LineString([(x,0),(y,0)]) for x,y in
                      [(-.08,-.02),(-.02,.02),(.02,.08)]]
        self.survey = LineString([(-.06,-.001),(-.03,.002),(.03,.002),(.06,-.001)])

    def trace(self, *ways, protected=()):
        return lake_rivers.trace(self.old,self.new,STRtree(self.lines),STRtree(protected),
                                 lambda point: STRtree(ways))

    def test_new_banks_have_exact_junctions_and_no_line_exposed(self):
        for way in (self.survey,self.survey.reverse()):
            body,changes,_ = self.trace(way)
            before,inside,after = (changes[i] for i in range(3))
            self.assertEqual(before.coords[0],(-.08,0))
            self.assertEqual(after.coords[-1],(.08,0))
            for a,b in [(before,inside),(inside,after)]:
                self.assertEqual(a.coords[-1],b.coords[0])
                self.assertIn(b.coords[0],body.exterior.coords)
            self.assertTrue(body.covers(inside))
            self.assertEqual(before.intersection(body).length+after.intersection(body).length,0)

    def test_no_inferred_route_across_land_or_an_island(self):
        self.assertIsNone(self.trace())
        self.assertIsNone(self.trace(self.survey,LineString([(-.06,.001),(0,-.002),(.06,.001)])))
        self.new = self.new.difference(box(-.002,.001,.002,.004))
        self.assertIsNone(self.trace(self.survey))

    def test_preserve_crossings_and_junctions(self):
        road = LineString([(-.03,.001),(-.03,.005)])
        self.assertIsNone(self.trace(self.survey,protected=[road]))
        self.lines.append(LineString([(-.03,0),(-.03,-.05)]))
        self.assertIsNone(self.trace(self.survey))

    def test_larger_lake_can_cover_the_end_of_a_single_river(self):
        self.lines = self.lines[:1]
        self.new = box(-.031,-.01,.015,.01)
        body,changes,_ = self.trace()
        self.assertIn(changes[0].coords[-1],body.exterior.coords)
        self.assertEqual(changes[0].intersection(body).geom_type,'Point')

    def test_two_contacts_on_the_same_sloping_bank(self):
        # Rounding the first crossing shifts the segment under the second.
        lake = Polygon([(0,0),(.03,.01),(0,.02)])
        hits = [Point(x,x/3) for x in (.01001,.02002)]
        outline = lake_rivers.pinned(lake,hits[::-1])
        self.assertTrue(outline.is_valid)
        self.assertIn((.01001,.00334),outline.exterior.coords)
        self.assertIn((.02002,.00667),outline.exterior.coords)

    def test_shortening_both_ends_between_lakes(self):
        west,east = box(-.05,-.01,-.02,.01),box(.02,-.01,.05,.01)
        changes = [(0,box(-.05,-.01,-.014,.01)),(1,box(.012,-.01,.05,.01))]
        for order in (changes,changes[::-1]):
            results = list(lake_rivers.connected(order,[west,east],[self.lines[1]],[],None))
            self.assertEqual(len(results),2)
            self.assertEqual(list(results[-1][2][0].coords),[(-.014,0),(.012,0)])

    def test_old_tip_can_match_the_submerged_part_of_the_same_channel(self):
        # The new west bank is more than .01 degrees from the old
        # river end, while the survey follows it through the reservoir.
        self.new = box(-.033,-.012,.016,.011)
        body,changes,_ = self.trace(self.survey)
        self.assertEqual(changes[0].coords[-1][0],-.033)
        self.assertTrue(body.covers(changes[1]))

    def test_reject_the_wrong_side_of_a_winding_lake(self):
        # Both arms tie to the survey, which misses the old west
        # contact by more than .01 degrees throughout the approach.
        self.new = box(-.033,-.021,.016,.021)
        far = LineString([(-.06,-.001),(-.04,.003),(-.033,.017),(-.01,.017),
                          (.01,.002),(.03,.002),(.06,-.001)])
        self.assertIsNone(self.trace(far))
