"""Exercise shoreline discovery without the Indonesian review list or survey cache."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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

    def test_coastal_tile_can_have_a_different_regional_suffix(self):
        with TemporaryDirectory() as tmp, patch('shore.fetch_tiles') as fetch:
            folder = Path(tmp)
            (folder/'e000n00a.zip').touch()
            seam = LineString([(.99,.5),(1.01,.5)])
            self.assertEqual(survey.radar_tiles(folder,[seam],True),['e000n00a'])
            fetch.assert_not_called()
            self.assertEqual(survey.radar_tiles(folder,[seam],False),['e000n00a'])
            fetch.assert_called_once_with(folder,{'e001n00'})

    def test_prefer_a_single_nearby_crossing_on_the_last_reach(self):
        coast = STRtree([LineString([(0,1),(1,1)])])
        course = [(.5,.99),(.5,1.001)]
        self.assertTrue(survey.crosses_shore(course,coast))
        self.assertFalse(survey.crosses_shore(course[-1:],coast))
        self.assertFalse(survey.crosses_shore([(.5,.99),(.5,1.01)],coast))
        # The intersection would collapse the reach on the chart grid.
        self.assertFalse(survey.crosses_shore([(.5,.99999),(.5,1.001)],coast))
        inlet = STRtree([LineString([(.4,1),(.6,1),(.4,.999)])])
        self.assertFalse(survey.crosses_shore(course,inlet))

    def draw(self, *, trace=None, towns=(), roads=(), water=(), tips=(), reviewed=None, others=()):
        candidates,_ = coastal_sections.discover(None,[self.base],STRtree([trace or self.trace]),
                                                STRtree(towns),STRtree(water),STRtree(roads),STRtree(tips),
                                                STRtree([]),lambda _: STRtree([]))
        rings = [survey.grid((reviewed or self.base).exterior)]
        coastal_sections.refine(rings,others,candidates,set())
        outline = survey.polygon(rings[0])
        self.assertTrue(outline.is_valid)
        return outline

    def test_extend_only_along_the_last_reach(self):
        # A surveyed headland strands the tip about 110 m inland.
        shore = LineString([(.2,1.01),(.8,1.01)])
        tip = Point(.5,1.009)
        self.assertEqual(coastal_sections.extension(shore,tip,Point(.5,1)),Point(.5,1.01))
        for previous in (Point(.5,1.0095),Point(.5,1.02),Point(.49,1.009)):
            # The gap exceeds the last reach, points back, or turns sideways.
            self.assertIsNone(coastal_sections.extension(shore,tip,previous))
        self.assertIsNone(coastal_sections.extension(shore,Point(.5,1.005),Point(.5,.99)))

    def test_headland_requires_a_viable_outlet(self):
        # A road supports the headland but cannot justify burying a river.
        trace = LineString([(.1,.99),(.2,1.01),(.8,1.01),(.9,.99)])
        road = LineString([(.3,1.005),(.7,1.005)])
        tip = Point(.5,1.009)
        empty = STRtree([])
        def match(previous):
            options,_ = coastal_sections.discover(
                None,[self.base],empty,empty,empty,STRtree([road]),STRtree([tip]),
                empty,lambda _: STRtree([trace]),{tip:previous})
            return options
        self.assertTrue(match(Point(.5,.99)))
        self.assertFalse(match(Point(.49,1.009)))

    def test_join_only_a_single_revised_shore(self):
        # Both ends face the sea. The second faces two possible banks.
        rings = [survey.grid(self.base.exterior)]
        approaches = {Point(x,.999):Point(x,.99) for x in (.2,.8)}
        rivers = [[(20000,99000),(20000,99900)],[(80000,99900),(80000,99000)]]
        fixed = set()
        revised = STRtree([LineString([(0,1),(1,1)]),LineString([(.7,1.001),(.9,1.001)])])
        survey.extend_outlets(rings,survey.endpoints(rivers),approaches,revised,fixed)
        self.assertEqual(fixed,{(20000,100000)})
        self.assertIn(rivers[0][-1],rings[0])
        self.assertEqual(rivers[1][0],(80000,99900))

    def test_outlet_identifies_detailed_port_edge(self):
        # The shallow bend at the outlet disappears at normal chart precision.
        trace = LineString([(.1,.99),(.2,1.01),(.3,1.0098),(.4,1.01),(.5,.99)])
        mouth = Point(.3,1.0098)
        empty = STRtree([])
        sections = list(coastal_sections.contact_sections(
            [self.base],STRtree([trace]),[mouth],lambda _: empty,empty,empty,empty,empty,[mouth]))
        self.assertEqual(len(sections),1)
        self.assertTrue(sections[0][1].covers(mouth))

    def test_harbour_cut_between_two_surveys(self):
        # Only the older survey connects to the chart. It supports the
        # road but fills the harbour. A newer fragment traces its banks.
        old = LineString([(.1,.99),(.2,1.01),(.8,1.01),(.9,.99)])
        newer = LineString([(.25,1.011),(.35,1.009),(.65,1.009),(.75,1.011)])
        harbour = Point(.5,1.0098)
        road = LineString([(.25,1.005),(.75,1.005)])
        empty = STRtree([])
        def match(trace):
            return list(coastal_sections.replacements(
                self.base.exterior,STRtree([old]),empty,STRtree([harbour]),
                STRtree([road]),empty,national=STRtree([trace])))
        for trace in (newer,newer.reverse()):
            (_,_,line,area), = match(trace)
            self.assertTrue(area.contains(road))
            self.assertFalse(area.covers(harbour))
            self.assertAlmostEqual(line.coords[0][0],.15)
            self.assertAlmostEqual(line.coords[-1][0],.85)
        self.assertFalse(match(LineString(newer.coords[:-1])))
        # A deeper cut would sever the existing approach road.
        self.assertFalse(match(LineString([(.25,1.011),(.5,1.003),(.75,1.011)])))

    def test_round_shore_crossing_away_from_road(self):
        # Nearest rounding takes a half-grid bite out of the road.
        points = [(49000,100100),(50000,100000),(51000,100100),(49000,100100)]
        ties = {points[1]:(.5,1.000004)}
        road = LineString([(.49995,1.000002),(.50005,1.000002)])
        coastal_sections.round_ties(points,ties,STRtree([road]))
        self.assertEqual(points[1],(50000,100001))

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
        bounds = box(0,0,1,2)
        for cover,observed,expected in [(bounds,Polygon(),True),(bounds,bounds,False),
                                        (self.base,Polygon(),False)]:
            with patch('worldcover.coverage',return_value=(cover,observed)):
                options,_ = coastal_sections.discover(
                    None,[self.base],STRtree([primary]),STRtree([]),STRtree([]),STRtree([road]),STRtree([]),
                    drawing=STRtree([sketch]),radar=radar)
            rings = [survey.grid(self.base.exterior)]
            coastal_sections.refine(rings,[],options,set())
            self.assertEqual(survey.polygon(rings[0]).contains(sketch),expected)

    def test_radar_island_does_not_change_with_mosaic_start(self):
        empty = STRtree([])
        vertices = [(0,0),(0,.01),(.01,.01),(.01,0),(.005,.001)]
        def outline(offset):
            ring = Polygon(vertices[offset:]+vertices[:offset]).exterior
            return next(survey.island_surveys(empty,STRtree([ring]),empty,empty,empty,empty)).outline
        self.assertEqual(outline(0),outline(3))

    def test_search_when_the_national_trace_has_no_crossing_pair(self):
        # The national shore stops inside the headland. Either a town
        # or a road there warrants checking a second survey.
        fragment = LineString([(.1,.98),(.2,1.03),(.25,1.02)])
        alternate = LineString([(.05,.97),(.2,1.06),(.35,.97)])
        empty = STRtree([])
        for feature in [self.town,LineString([(.19,1.03),(.21,1.03)])]:
            def radar(sites):
                self.assertIn(feature,sites)
                return STRtree([alternate])
            towns = STRtree([feature]) if isinstance(feature,Point) else empty
            routes = empty if isinstance(feature,Point) else STRtree([feature])
            options,_ = coastal_sections.discover(
                None,[self.base],STRtree([fragment]),towns,empty,routes,empty,empty,radar)
            rings = [survey.grid(self.base.exterior)]
            coastal_sections.refine(rings,[],options,set())
            self.assertTrue(survey.polygon(rings[0]).contains(feature))

    def test_simplification_must_keep_the_bay_in_water(self):
        # At normal chart detail, a shallow indentation would vanish
        # and the bay label would end up on the new headland.
        trace = LineString([(.1,.99),(.2,1.04),(.3,1.0397),(.4,1.04),(.5,.99)])
        bay = Point(.3,1.0399)
        result = self.draw(trace=trace,towns=[Point(.3,1.01)],water=[bay])
        self.assertTrue(result.contains(Point(.3,1.01)))
        self.assertFalse(result.covers(bay))

    def estuary(self, *, town=True, road=None, channel=True, wet=None, split=True):
        # The chart draws a broad inlet. The ocean survey bridges
        # it, while the river layer follows two arms farther inland.
        island = Polygon([(0,0),(0,.8),(.38,.8),(.4,.4),(.6,.4),(.62,.8),(1,.8),(1,0)])
        coast = LineString([(0,.78),(.32,.78),(.36,.82),(.64,.82),(.68,.78),(1,.78)])
        mask = Polygon([(0,0),*coast.coords,(1,0)])
        arms = [(.52,.45),(.52,.1),(.54,.1)] if split else [(.54,.45)]
        river = Polygon([(.46,.82),(.46,.1),(.48,.1),(.48,.45),*arms,(.54,.82)])
        def tile(folder,name,code):
            self.assertEqual(name,'e000n00e')
            return mask if code=='BA040' else river
        banks = [survey.grid(box(.46,.1,.48,.45).exterior)] if channel else []
        rings = [survey.grid(island.exterior)]
        land = STRtree([Point(.44,.6)] if town else [])
        roads = STRtree([road] if road else [])
        water = STRtree([wet] if wet else [])
        empty = STRtree([])
        with patch.object(survey,'tile',tile), patch('survey.tiles',return_value=['e000n00e']):
            changed = list(survey.restore_estuaries(
                None,rings,STRtree([coast]),banks,land,water,roads,empty,empty,
                set(),empty,False))
        return changed,survey.polygon(rings[0])

    def test_retrace_both_estuary_banks(self):
        changed,island = self.estuary()
        self.assertEqual(changed,[0])
        self.assertTrue(island.contains(Point(.44,.6)))
        self.assertTrue(island.contains(Point(.56,.6)))
        self.assertTrue(island.covers(Point(.5,.4)))
        self.assertFalse(island.intersects(LineString([(.5,.41),(.5,.9)])))

    def test_estuary_restores_an_approach_road(self):
        road = LineString([(.35,.6),(.44,.6)])
        changed,island = self.estuary(town=False,road=road)
        self.assertEqual(changed,[0])
        self.assertTrue(island.contains(road))

    def test_leave_ambiguous_or_unsupported_estuaries_alone(self):
        for options in [dict(split=False),dict(channel=False),dict(town=False),dict(wet=Point(.56,.6))]:
            changed,island = self.estuary(**options)
            self.assertFalse(changed)
            self.assertFalse(island.covers(Point(.44,.6)))

    def test_inland_bank_can_restore_an_approach_but_not_cover_a_channel(self):
        # A drawn estuary reaches inland past the ocean survey. A dry
        # bend on one side of the river carries a road behind the bank.
        bank = LineString([(.3,.95),(.5,1.1),(.7,.95)])
        road = LineString([(.47,1.02),(.53,1.02)])
        empty = STRtree([])
        def options(ground,tip=None):
            contacts = STRtree([tip] if tip else [])
            return list(coastal_sections.inland_banks(
                self.base.exterior,STRtree([bank]),ground,empty,empty,STRtree([road]),contacts))
        land = Polygon([(0,0),(0,.95),*bank.coords,(1,.95),(1,0)])
        self.assertEqual(len(options(land)),1)
        self.assertFalse(options(land,Point(.5,1.04)))
        self.assertFalse(options(land.difference(box(.48,1,.52,1.07))))

    def test_open_a_strait_only_if_both_shores_support_the_road(self):
        # A surveyed island overlaps the old mainland. The replacement
        # cuts a bay, leaving the road on the island across the strait.
        island = box(.45,.95,.55,1.2)
        bank = LineString([(.1,1.1),(.5,.8),(.9,1.1)])
        def facing(road,ties=()):
            return coastal_sections.facing_shore(
                self.base,island,STRtree([bank]),set(),STRtree([island]),[STRtree([road])],ties)
        safe = LineString([(.5,.96),(.5,1.1)])
        ring = facing(safe)
        self.assertIsNone(facing(safe,[Point(.35,1)]))
        self.assertTrue(survey.polygon(ring).disjoint(island))
        self.assertIsNone(facing(LineString([(.5,.7),(.5,.96)])))

    def test_strait_can_have_a_short_bridge_between_two_dry_approaches(self):
        # The old shore cuts across the channel. The new survey separates
        # the islands by about 300 m, with a straight road on both banks.
        island = box(.45,.803,.55,1.2)
        bank = LineString([(.1,1.1),(.3,.8),(.7,.8),(.9,1.1)])
        def facing(road):
            return coastal_sections.facing_shore(
                self.base,island,STRtree([bank]),set(),STRtree([island]),[STRtree([road])],[])
        bridge = LineString([(.5,.79),(.5,.82)])
        self.assertIsNotNone(facing(bridge))
        self.assertIsNotNone(facing(bridge.reverse()))
        self.assertIsNone(facing(LineString([(.5,.79),(.5,.802)])))
        self.assertIsNone(facing(LineString([(.5,.79),(.5,.801),(.54,.801),(.54,.82)])))

    def test_offshore_group_needs_a_mapped_place(self):
        # A larger island stands beside the tiny one nearest the town.
        # Only closed survey paths can supply the surrounding islands.
        home = box(.1,.1,.11,.11)
        neighbour = box(.13,.1,.16,.12)
        fragment = LineString([(.09,.11),(.06,.12)])
        empty = STRtree([])
        shores = STRtree([home.exterior,neighbour.exterior,fragment])
        def context(points):
            return [item.outline for item in survey.island_surveys(
                shores,empty,STRtree(points),empty,empty,empty) if item.nearby]
        self.assertIn(neighbour,context([Point(.105,.105)]))
        self.assertFalse(context([]))

    def test_moving_a_town_inland_keeps_the_surrounding_islands(self):
        # The town moves across the ten-kilometre radius of the base
        # map. The island's far shore remains isolated in both cases.
        home = box(.09,.1,.113,.12)
        neighbour = box(.12,.08,.14,.09)
        mainland = box(-.2,0,0,.3)
        shores = STRtree([home.exterior,neighbour.exterior])
        empty = STRtree([])
        for town in (Point(.114,.11),Point(.096,.11)):
            surveys = survey.island_surveys(shores,empty,STRtree([town]),empty,empty,STRtree([mainland]))
            self.assertIn(neighbour,[item.outline for item in surveys if item.nearby])

    def test_small_island_detail_is_independent_of_the_town_marker(self):
        # Both markers are well clear of the shoreline. Moving a town
        # onto the island should not cost the surrounding beach its bends.
        island = Point(0,0).buffer(.01)
        empty = STRtree([])
        def outline(point):
            return survey.island_outline(island,None,STRtree([point]),empty,empty,empty,False)
        self.assertIsNotNone(outline(Point(0,0)))
        self.assertEqual(outline(Point(0,0)),outline(Point(.012,0)))

    def test_no_trade_between_roads(self):
        # The longer road would gain more than the short one loses.
        left = box(0,0,.4,1).exterior.reverse()
        right = box(.4,0,1,1).exterior.reverse()
        primary = [(0,1,left,Polygon(left))]
        alternative = [(0,1,right,Polygon(right))]
        routes = STRtree([LineString([(.1,.2),(.2,.2)]),LineString([(.5,.2),(.9,.2)])])
        selected = coastal_sections.choose_sections(None,primary,alternative,self.base,STRtree([]),routes,STRtree([]))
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
        lake = STRtree([box(.4,.6,.6,.9)])
        # Apply the same rule at an inland shore and at the sea.
        for land,water in [(islands,STRtree([])),(STRtree([self.base]),lake)]:
            self.assertEqual(roads.restore_bends(inland,sketch,land,water),inland)
            self.assertEqual(roads.restore_bends(bridge,sketch,land,water),sketch)

    def test_bridge_cannot_slide_along_a_river_when_the_road_is_simplified(self):
        # Both versions cross the same width of water. Only the survey
        # follows the bridge, about 45 metres east of the shortcut.
        bridge = LineString([(.5,.48),(.5004,.499),(.5004,.501),(.5,.52)])
        sketch = LineString([bridge.coords[0],bridge.coords[-1]])
        channel = box(.48,.4993,.52,.5007)
        for land,water in [(STRtree([self.base.difference(channel)]),STRtree([])),
                           (STRtree([self.base]),STRtree([channel]))]:
            def draw(decks):
                with patch('bridges.survey',return_value={'roads':STRtree(decks)}):
                    return roads.align_crossings(None,{0:(bridge,sketch)},land,water)[0]
            deck = bridge.intersection(channel)
            self.assertLess(draw([deck]).intersection(channel).hausdorff_distance(deck),.0001)
            self.assertEqual(draw([]),sketch)
            self.assertEqual(draw([sketch.intersection(channel)]),sketch)

    def test_restore_the_approach_with_a_real_crossing(self):
        # The shortcut crosses much more of the inlet than the surveyed
        # road, which turns inland before crossing the narrow end.
        inlet = box(.4,.6,.6,1.1)
        source = LineString([(.2,.8),(.38,.59),(.6,.61),(.8,.8)])
        sketch = LineString([source.coords[0],source.coords[-1]])
        for land,water in [(STRtree([self.base.difference(inlet)]),STRtree([])),
                           (STRtree([self.base]),STRtree([inlet]))]:
            result = roads.restore_bends(source,sketch,land,water)
            self.assertEqual(result,source)
            self.assertGreater(result.intersection(inlet).length,0)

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

    def test_shared_mouth_and_port_contacts(self):
        # Two mouths share a headland. A survey stops at the edge
        # of the first tile, so the trace must request the next one.
        source = LineString([(.05,.98),(.2,1.02),(.4,1.02),(.6,.98)])
        contacts = [Point(.2,1.02),Point(.3,1.02)]
        def radar(coverage):
            self.assertTrue(any(line.bounds[2]>.4 for line in coverage))
            return STRtree([source])
        empty = STRtree([])
        sections = list(coastal_sections.contact_sections(
            [self.base],STRtree([source]),contacts,radar,empty,empty,empty,empty))
        self.assertEqual(len(sections),1)
        self.assertTrue(all(sections[0][1].covers(p) for p in contacts))

    def test_port_can_cross_a_bay(self):
        # One end of the port meets the inlet. A road justifies
        # restoring the eastern headland. The western one stays put.
        empty = STRtree([])
        sections = list(coastal_sections.contact_sections(
            [self.base],empty,[Point(.4,.95)],lambda _: STRtree([self.trace]),
            empty,empty,STRtree([self.road]),empty))
        self.assertEqual(len(sections),2)
        self.assertTrue(all(line.bounds[0]>.2 for _,line in sections))

    def test_mouth_already_on_shore(self):
        # A crossing alone is no reason to replace either adjacent span.
        trace = LineString([(.05,.98),(.25,1.02),(.45,.98)])
        empty = STRtree([])
        self.assertFalse(list(coastal_sections.contact_sections(
            [self.base],empty,[Point(.15,1)],lambda _: STRtree([trace]),
            empty,empty,empty,empty)))

    def test_inland_hole_touching_a_tile_seam(self):
        # A narrow hole touches the shore at the seam. It must neither
        # interrupt the coastline nor become part of the coastal stroke.
        island = box(100,0,102,1).difference(box(100,0,102,.25))
        hole = Polygon([(101,.25),(101.1,.5),(100.9,.5)])
        land = island.difference(hole)
        def tile(folder,name,code):
            return land.intersection(survey.tile_bounds(name))
        trace = LineString([(100.5,.25),(101.5,.25)])
        with TemporaryDirectory() as tmp, patch.object(survey,'tile',tile):
            for cell in ('e100n00e','e101n00a'):
                (Path(tmp)/(cell+'.zip')).touch()
            index = survey.radar_shores(Path(tmp),[trace],True)
        self.assertEqual(len(index.geometries),1)
        self.assertTrue(index.geometries[0].equals(LineString([(100,.25),(102,.25)])))

    def test_nearest_closed_island(self):
        town = STRtree([Point(.5,1.005)])
        island = self.base.exterior
        closer = LineString([(0,1.004),(1,1.004)])
        self.assertEqual(survey.nearby_islands(STRtree([island]),town,STRtree([])),{0})
        self.assertFalse(survey.nearby_islands(STRtree([island,closer]),town,STRtree([])))
        self.assertFalse(survey.nearby_islands(STRtree([island]),town,STRtree([self.base.buffer(.01)])))

    def test_preserve_mouth_contact_without_cutting_a_border_river(self):
        # Both rivers approach the top edge of the same polygon. Only
        # the western half faces water. The eastern half is a border.
        island = survey.grid(self.base.exterior)
        neighbour = survey.grid(box(.5,1,1,2).exterior)
        rivers = [[(20000,99000),(20000,99990)],[(80000,99000),(80000,100100)]]
        fixed = set()
        survey.trim_outlets([island],rivers,fixed,neighbours=[neighbour])
        self.assertEqual(rivers[0][-1],(20000,100000))
        self.assertIn(rivers[0][-1],island)
        self.assertIn(rivers[0][-1],fixed)
        self.assertEqual(rivers[1][-1],(80000,100100))

    def test_preserve_a_river_ending_in_a_coastal_lake(self):
        island = survey.grid(self.base.exterior)
        river = [(20000,99000),(20000,99990)]
        bank = list(box(19800,99900,20200,99995).exterior.coords)
        survey.trim_outlets([island],[river],set(),banks=[bank])
        self.assertEqual(river[-1],(20000,99990))

    def test_a_glancing_crossing_can_be_far_upstream(self):
        # The tip is only 100 grid units offshore. Following the line
        # back to the crossing would erase half a kilometre of river.
        island = survey.grid(self.base.exterior)
        river = [(20000,99900),(21000,100100)]
        survey.trim_outlets([island],[river],set())
        self.assertEqual(river[-1],(21000,100100))

    def test_river_stops_where_it_first_follows_the_coast(self):
        # Rounding puts one copy of the shore just inside, one just outside.
        island = [(0,0),(1000,0),(1000,1001),(0,1000),(0,0)]
        west = [(100,500),(100,1001),(200,1000)]
        east = [(800,1001),(900,1000),(900,500)]
        survey.coastal_tails([island],[west,east],[])
        self.assertEqual(west,[(100,500),(100,1001)])
        self.assertEqual(east,[(900,1000),(900,500)])
        self.assertIn(west[-1],island)
        self.assertIn(east[0],island)

    def test_do_not_cut_across_an_inlet_or_past_another_feature(self):
        shore = [(0,0),(1000,0),(1000,1000),(600,1000),(500,900),(400,1000),(0,1000),(0,0)]
        for start,end,other,obstacles in [
                (400,600,[],[]),
                (100,300,[[(200,500),(200,1000)]],[]),
                (700,900,[],[LineString([(800,990),(800,1010)])])]:
            river = [(start,500),(start,1000),(end,1000)]
            survey.coastal_tails([shore],[river,*other],obstacles)
            self.assertEqual(len(river),3)

    def test_two_outlets_on_one_sloping_edge(self):
        # The first rounded mouth shifts the edge under the second.
        island = [(0,0),(1000,0),(1000,1001),(0,1000),(0,0)]
        rivers = [[(x,500),(x,1100)] for x in (200,800)]
        fixed = set()
        survey.trim_outlets([island],rivers,fixed)
        self.assertEqual(fixed,{(200,1000),(800,1001)})
        for line in rivers:
            self.assertIn(line[-1],island)
            self.assertIn(line[-1],fixed)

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
        self.assertIsNone(survey.outlet(coast,(250,100),Point(250,490)))
