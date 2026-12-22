"""Exercise shoreline discovery without the Indonesian review list or survey cache."""
import unittest

from shapely import LineString, Point, Polygon, STRtree, box

import coastal_sections
import roads
import survey


class CoastalSections(unittest.TestCase):
    # The survey crosses an island's northern edge four times. Each
    # headland contains a different clue, with an inlet between them.
    base = Polygon([(0,0),(0,1),(1,1),(1,0)])
    trace = LineString([(.02,.95),(.2,1.1),(.4,.95),(.6,1.1),(.9,.95)])
    town = Point(.2,1.03)
    road = LineString([(.55,1.03),(.65,1.03)])
    bay = Point(.4,.98)

    def draw(self, *, trace=None, towns=(), roads=(), water=(), tips=(), reviewed=None, others=()):
        candidates = coastal_sections.discover([self.base],STRtree([trace or self.trace]),
                                                STRtree(towns),STRtree(water),STRtree(roads),STRtree(tips))
        rings = [survey.grid((reviewed or self.base).exterior)]
        coastal_sections.refine(rings,others,candidates,set())
        outline = survey.polygon(rings[0])
        self.assertTrue(outline.is_valid)
        return outline

    def test_independent_evidence(self):
        self.assertTrue(self.draw().equals(self.base))
        east = self.draw(roads=[self.road])
        self.assertTrue(east.contains(self.road))
        self.assertFalse(east.contains(self.town))
        both = self.draw(trace=self.trace.reverse(),towns=[self.town],roads=[self.road],water=[self.bay])
        self.assertTrue(both.contains(self.town))
        self.assertTrue(both.contains(self.road))
        self.assertFalse(both.contains(self.bay))

    def test_protect_reviewed_section_only(self):
        edited = self.base.union(box(.1,.9,.3,1.2))
        result = self.draw(towns=[self.town],roads=[self.road],reviewed=edited)
        self.assertTrue(result.covers(edited))
        self.assertTrue(result.contains(self.road))

    def test_conflicting_evidence(self):
        for conflict in (dict(water=[Point(.2,1.02)]),dict(tips=[Point(.2,1.04)]),
                         dict(others=[box(.195,1.05,.205,1.06)])):
            self.assertTrue(self.draw(towns=[self.town],**conflict).equals(self.base))

    def test_alternative_survey_finds_road_shortcut(self):
        # The survey road fits inside the first headland. Its simplified
        # chord clips a bay. A second survey covers both versions.
        primary = LineString([(.1,.9),(.3,1.2),(.5,1.01),(.7,1.2),(.9,.9)])
        road = LineString([(.3,1.1),(.5,.99),(.7,1.1)])
        sketch = LineString([road.coords[0],road.coords[-1]])
        alternate = LineString([(.1,.9),(.3,1.2),(.7,1.2),(.9,.9)])
        def radar(lines):
            self.assertEqual(len(list(lines)),1)
            return STRtree([alternate])
        options = coastal_sections.discover(
            [self.base],STRtree([primary]),STRtree([]),STRtree([]),STRtree([road]),STRtree([]),
            drawing=STRtree([sketch]),radar=radar)
        rings = [survey.grid(self.base.exterior)]
        coastal_sections.refine(rings,[],options,set())
        self.assertTrue(survey.polygon(rings[0]).contains(sketch))

    def test_no_trade_between_roads(self):
        # The longer road would gain more than the short one loses.
        left = box(0,0,.4,1).exterior.reverse()
        right = box(.4,0,1,1).exterior.reverse()
        primary = [(0,1,left,Polygon(left))]
        alternative = [(0,1,right,Polygon(right))]
        routes = STRtree([LineString([(.1,.2),(.2,.2)]),LineString([(.5,.2),(.9,.2)])])
        selected = coastal_sections.choose_sections(primary,alternative,self.base,STRtree([]),routes,STRtree([]))
        self.assertEqual(selected,primary)

    def test_small_gain_closes_a_gap(self):
        # Both proposed changes recover 80 m. Only the first brings
        # the entire road onto land, including the final approach.
        old = box(.1,1,.5,1.1)
        new = box(.1,1,.5,1.10072)
        for end,expected in [(1.1007,True),(1.2,False)]:
            road = LineString([(.3,.9),(.3,end)])
            self.assertEqual(coastal_sections.improves_roads(
                self.base,old,new,STRtree([road]),STRtree([])),expected)

    def test_rounding_near_an_adjacent_replacement(self):
        # A reviewed neighbour has shifted the first crossing by
        # less than a chart grid step. The rest of this span survives.
        edited = Polygon([(0,0),(0,1.000005),(.4,1),(1,1),(1,0)])
        result = self.draw(towns=[self.town],reviewed=edited)
        self.assertTrue(result.contains(self.town))

    def test_road_bends_and_real_crossings(self):
        # Both roads cross the bay when simplified. Only one runs
        # around its head in the original road survey.
        islands = STRtree([self.base.difference(box(.4,.6,.6,1.1))])
        sketch = LineString([(.2,.8),(.8,.8)])
        inland = LineString([(.2,.8),(.5,.4),(.8,.8)])
        bridge = LineString([(.2,.8),(.5,.7),(.8,.8)])
        self.assertEqual(roads.coastal_bends(inland,sketch,islands),inland)
        self.assertEqual(roads.coastal_bends(bridge,sketch,islands),sketch)

    def test_open_end_is_not_a_crossing(self):
        fragment = LineString([(.03,.85),(.2,1.1),(.4,1.02)])
        self.assertTrue(self.draw(trace=fragment,towns=[self.town]).equals(self.base))

    def test_section_across_ring_start(self):
        # The southwest headland replaces the original closing vertex.
        trace = LineString([(.25,.1),(.15,-.2),(-.2,.15),(.1,.25)])
        town = Point(.1,-.02)
        result = self.draw(trace=trace,towns=[town])
        self.assertTrue(result.contains(town))
        self.assertTrue(result.contains(Point(0,0)))

    def test_nearest_closed_island(self):
        town = STRtree([Point(.5,1.005)])
        island = self.base.exterior
        closer = LineString([(0,1.004),(1,1.004)])
        self.assertEqual(survey.nearby_islands(STRtree([island]),town,STRtree([])),{0})
        self.assertFalse(survey.nearby_islands(STRtree([island,closer]),town,STRtree([])))
        self.assertFalse(survey.nearby_islands(STRtree([island]),town,STRtree([self.base.buffer(.01)])))

    def test_cut_only_at_revised_shore(self):
        # Chart coordinates are in units of 1e-5 degrees. Only the
        # western river ends beside a revised part of this shore.
        island = survey.grid(self.base.exterior)
        rivers = [[(x,99000),(x,100100)] for x in (20000,80000)]
        sections = STRtree([LineString([(10000,100000),(30000,100000)])])
        fixed = set()
        survey.trim_outlets([island],rivers,fixed,sections)
        self.assertEqual(rivers[0][-1],(20000,100000))
        self.assertIn(rivers[0][-1],island)
        self.assertIn(rivers[0][-1],fixed)
        self.assertEqual(rivers[1][-1],(80000,100100))

    def test_multiple_crossings_need_review(self):
        # The terminal segment crosses a spit on the way to sea.
        coast = box(0,0,500,500).difference(box(100,200,600,300))
        self.assertIsNone(survey.outlet(coast,(250,100),Point(250,525)))
