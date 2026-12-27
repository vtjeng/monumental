import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import coastal_roads
import transport


class CoastalRoads(unittest.TestCase):
    def setUp(self):
        # A road dips beyond the straight baseline. Two surveys put
        # the missing headland in slightly different places.
        self.island = box(0,0,.1,.1)
        self.road = LineString([(.02,.095),(.05,.102),(.08,.095)])
        self.bounds = box(-1,-1,1,1)
        self.radar = self.sea(.108)
        self.satellite = self.sea(.105)

    def sea(self,tip):
        return box(-1,.099,1,1).difference(Polygon([(.03,.098),(.05,tip),(.07,.098)]))

    def restore(self,protected=(),islands=(),other=(),sites=()):
        with patch('survey.radar_tiles',return_value=['tile']), \
             patch('water_edges.masks',return_value=(self.bounds,self.radar)), \
             patch('worldcover.coverage',return_value=(self.bounds,self.satellite)):
            roads = [self.road,*other] if self.road else list(other)
            return dict(coastal_roads.headlands(None,[self.island,*islands],roads,protected,sites=sites))

    def test_resolve_the_coast_near_a_site_without_a_road(self):
        self.road = None
        site = Point(.05,.09)
        self.assertTrue(self.restore(sites=[site])[0].contains(Point(.05,.103)))
        self.assertFalse(self.restore(sites=[Point(.05,.04)]))
        # A channel in either survey must still reach the sea.
        inlet = box(.049,.099,.051,.11)
        self.satellite = self.satellite.union(inlet)
        self.assertFalse(any(body.contains(Point(.05,.102))
                             for body in self.restore(sites=[site]).values()))

    def test_follow_the_land_both_surveys_show(self):
        revised = self.restore()[0]
        self.assertTrue(revised.contains(self.road))
        # The smoothed tip must stay within one radar cell of the
        # nearer survey, well short of the more distant radar tip.
        self.assertAlmostEqual(revised.bounds[3],.105,delta=1/3600)
        self.assertEqual(revised.exterior.is_ccw,self.island.exterior.is_ccw)

    def test_protect_river_mouths_and_neighbouring_islands(self):
        self.assertFalse(self.restore(protected=[LineString([(.05,.08),(.05,.1)])]))
        self.assertFalse(self.restore(islands=[box(.049,.103,.051,.104)]))

    def test_do_not_fill_a_neighbouring_crossing(self):
        # Both surveys show a small lagoon under the second road. Its
        # area alone is too small to rule out the proposed headland.
        lagoon = box(.0495,.103,.0505,.104)
        self.satellite = self.satellite.union(lagoon)
        self.radar = self.radar.union(lagoon)
        road = LineString([(.04,.098),(.05,.1035),(.06,.098)])
        self.assertFalse(self.restore(other=[road]))

    def test_leave_a_real_crossing_and_an_incomplete_survey_alone(self):
        self.satellite = self.sea(.101)
        self.assertFalse(self.restore())
        self.satellite = self.sea(.105)
        self.bounds = box(0,0,.05,.2)
        self.assertFalse(self.restore())


class BridgeCrossings(unittest.TestCase):
    def setUp(self):
        # The coarser road cuts diagonally across a broad part of the
        # inlet. A bridge farther south crosses its narrowest part.
        self.old = LineString([(-.08,0),(-.03,0),(-.02,.009),(.02,.009),(.03,0),(.08,0)])
        self.gap = LineString([(-.02,.009),(.02,.009)])
        self.highway = LineString([(-.04,-.002),(-.02,0),(-.005,0),(.005,0),(.04,0)])
        self.deck = LineString([(-.005,0),(.005,0)])
        self.bounds = box(-.15,-.15,.15,.15)
        self.water = box(-.005,-.04,.005,.04).union(box(-.02,.005,.02,.04))

    def trace(self, highway=None, deck=None, water=None, bounds=None):
        from shapely.ops import substring
        deck = deck or self.deck
        change = coastal_roads.approaches(self.old,self.gap,highway or self.highway,deck)
        if change:
            a,b,new = change
            if coastal_roads.confirmed(substring(self.old,a,b),new,deck,bounds or self.bounds,water or self.water):
                return change

    def test_replace_a_flooded_dead_end_only_along_a_continuing_road(self):
        # An isolated spur runs into a reservoir. A newer road leaves
        # a nearby fork, passes the lake and follows the same dry valley.
        old = LineString([(0,0),(.3,0)])
        lake = box(.01,-.03,.14,.03)
        bypass = LineString([(0,.01),(.012,.04),(.14,.04),(.16,0),(.22,-.001)])
        fork = [LineString([(0,.01),(.001,.012)]),LineString([(0,.01),(-.001,.012)])]
        bounds = box(-1,-1,1,1)
        def draw(highway=bypass,arms=fork,wet=lake,others=(),coverage=bounds):
            lines = [old,*others]
            with patch('coastal_roads.highways',return_value=(STRtree([highway,*arms]),STRtree([]))), \
                 patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(bounds,lake)), \
                 patch('worldcover.coverage',return_value=(coverage,wet)):
                coastal_roads.reservoir_roads(None,lines,[lake])
            return lines[0]
        for road in [bypass,bypass.reverse()]:
            result = draw(road)
            self.assertTrue(result.disjoint(lake))
            self.assertEqual(result.coords[0],bypass.coords[0])
            self.assertEqual(result.coords[-1],old.coords[-1])
        self.assertEqual(draw(arms=[]),old)
        self.assertEqual(draw(wet=box(.04,-.04,.13,.05)),old)
        self.assertEqual(draw(wet=box(.2,.1,.3,.2)),old)
        self.assertEqual(draw(coverage=box(-.1,-.1,.1,.1)),old)
        self.assertEqual(draw(others=[LineString([(.08,0),(.08,-.1)])]),old)
        self.assertEqual(draw(others=[LineString([(0,0),(-.2,0)])]),old)
        # A road that merely crosses the approach is unrelated.
        self.assertEqual(draw(LineString([*bypass.coords[:-1],(.16,-.12)])),old)

    def test_follow_a_highway_around_the_same_bank(self):
        # Both approaches meet the finer road. Its shallow bend clears
        # a bank that the straight national road crosses for 200 m.
        road = LineString([(-.04,0),(.04,0)])
        bank = box(-.001,-.03,.001,.0001)
        trace = LineString([(-.02,-.0002),(-.005,.0003),(.005,.0003),(.02,-.0002)])
        def draw(route, *, decks=(), bounds=self.bounds, satellite=bank, branches=()):
            lines = [road,*branches]
            with patch('worldcover.water',return_value=(bounds,satellite)), \
                 patch('coastal_roads.highways',return_value=(STRtree([route]),STRtree(decks))):
                coastal_roads.follow_banks(None,lines,STRtree([bounds]),STRtree([bank]))
            return lines[0]
        for route in (trace,trace.reverse()):
            revised = draw(route)
            self.assertTrue(revised.disjoint(bank))
            self.assertTrue(road.boundary.equals(revised.boundary))
        self.assertEqual(draw(trace,decks=[road.intersection(bank)]),road)
        self.assertEqual(draw(trace,bounds=box(-.003,-.03,.003,.03)),road)
        self.assertEqual(draw(trace,satellite=box(-.001,-.03,.001,.001)),road)
        self.assertEqual(draw(trace,branches=[LineString([(.004,0),(.004,.02)])]),road)
        self.assertEqual(draw(LineString(trace.coords[:-1])),road)
        # A bypass connects the same two approaches farther inland.
        self.assertEqual(draw(LineString([(-.02,-.001),(0,.003),(.02,-.001)])),road)

    def test_a_crossing_to_the_far_bank_needs_no_riverside_road_search(self):
        channel = box(-.001,-.03,.001,.03)
        crossing = LineString([(-.04,0),(.04,0)])
        with patch('worldcover.water') as observe:
            gaps = coastal_roads.bank_gaps(None,[crossing],STRtree([channel]))
            self.assertEqual(list(gaps),[])
            observe.assert_not_called()

    def test_retrace_both_approaches_and_protect_junctions(self):
        branch = LineString([(-.02,.009),(-.02,.06)])
        for road in (self.highway,self.highway.reverse()):
            change = self.trace(road)
            self.assertIsNotNone(change)
            result = transport.revise(self.old,[change],STRtree([self.old]),0)
            self.assertAlmostEqual(result.intersection(self.water).length,.01)
            self.assertEqual(result.coords[0],self.old.coords[0])
            self.assertEqual(result.coords[-1],self.old.coords[-1])
            self.assertIsNone(transport.revise(self.old,[change],STRtree([self.old,branch]),0))

    def test_reject_flyover_missing_coverage_and_wet_tie(self):
        self.assertIsNone(self.trace(deck=LineString([(.022,0),(.033,0)])))
        self.assertIsNone(self.trace(bounds=box(-.031,-.05,.05,.05)))
        self.assertIsNone(self.trace(water=self.water.union(box(-.033,-.01,-.030,.01))))

    def test_continue_a_renumbered_approach_through_a_fork(self):
        # The highway number now follows a bypass. Only the old number
        # connects the town approach and bridge across a change of class.
        def way(a,b,kind='trunk',number='A',bridge='no'):
            return {'tags':{'highway':kind,'ref:old':number,'bridge':bridge},
                    'geometry':[{'lon':x,'lat':y} for x,y in (a,b)]}
        west,_,a,b,east = self.highway.coords
        fork = (.009,0)
        ways = [way(west,a),way(a,b,bridge='yes'),way(b,fork),
                way(fork,(.011,.001)),way(fork,east,'primary')]
        def trace():
            return [edit for road,deck in coastal_roads.crossings(ways,.003)
                    if (edit:=self.trace(road,deck))]
        self.assertEqual(len(trace()),1)
        ways[-1] = way(fork,east,'primary','B')
        self.assertFalse(trace())

    def test_discover_a_numbered_branch_only_at_a_shared_vertex(self):
        def way(a,b,ref='A',bridge='no'):
            return dict(tags=dict(ref=ref,bridge=bridge),
                        geometry=[dict(lon=x,lat=y) for x,y in (a,b)])
        through = [way((-.08,0),(-.01,0)),way((-.01,0),(.01,0),bridge='yes'),
                   way((.01,0),(.02,0)),way((.02,0),(.09,0))]
        def candidates(point):
            return list(coastal_roads.surveyed_junctions(through+[way(point,(.02,.08),'B')]))
        deck,arms = candidates((.02,0))[0]
        self.assertTrue(arms[0].covers(deck))
        self.assertEqual({arm.coords[0] for arm in arms},{(.02,0)})
        self.assertFalse(candidates((.019,0)))
        self.assertFalse(candidates((.02,-.01)))

    def test_relocate_a_bridge_junction_only_with_all_three_approaches(self):
        # The old junction is on the bank. Moving only the bridge road
        # would detach it from the two roads on the far side.
        node = (.014,.01)
        a,b,c = (-.09,0),(.09,0),(.02,.09)
        old = [LineString([a,(-.035,0),node]),LineString([node,(.045,0),b]),
               LineString([c,(.02,.04),node])]
        centre = (.02,0)
        deck = LineString([(-.01,0),(.01,0)])
        arms = tuple(LineString([centre,end]) for end in (a,b,c))
        water = box(-.009,-.015,.009,.015)
        options = [(deck,arms)]

        def draw(candidates=options,lines=old,mask=water):
            result = list(lines)
            with patch('coastal_roads.surveyed_junctions',return_value=candidates), \
                 patch('worldcover.coverage',return_value=(self.bounds,mask)):
                coastal_roads.restore_junctions(None,result,[(0,old[0].intersection(water))],[])
            return result

        revised = draw()
        self.assertTrue(revised[0].covers(deck))
        for line,end in zip(revised,(a,b,c)):
            self.assertEqual({line.coords[0],line.coords[-1]},{centre,end})
        self.assertEqual(draw([(deck,(arms[0],arms[1],arms[1]))]),old)
        other = (deck,(*arms[:2],LineString([centre,(.024,.015),(.02,.04),c])))
        self.assertNotEqual(draw([other]),old)
        self.assertEqual(draw(options+[other]),old)
        spur = LineString([(.02,.026),(.04,.026)])
        self.assertEqual(draw(lines=old+[spur]),old+[spur])
        self.assertEqual(draw(mask=water.union(box(.018,.02,.023,.03))),old)

    def test_find_a_displaced_highway_without_a_coastal_crossing(self):
        # A generalised road runs through a reservoir well inland.
        # Both halves of the bypass must belong to the same highway.
        original = LineString([(-.09,0),(.09,0)])
        shore = self.bounds.boundary
        lake = box(-.012,-.02,.012,.004)
        def way(i,points,ref):
            return dict(id=i,tags=dict(ref=ref),geometry=[dict(lon=x,lat=y) for x,y in points])
        def draw(ref):
            ways = [way(1,[(-.08,-.001),(-.05,0),(-.02,.01)],'A'),
                    way(2,[(-.02,.01),(.02,.01),(.05,0),(.08,-.001)],ref)]
            def tile(folder,name,code):
                return {'BA040':self.bounds,'BH080':lake,'BH140':lake.difference(lake)}[code]
            lines = [original]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile_bounds',return_value=self.bounds),patch('survey.tile',tile), \
                 patch('openstreetmap.fetch',return_value=ways), \
                 patch('worldcover.coverage',return_value=(self.bounds,lake)):
                coastal_roads.restore(None,lines,shore,shore.union(box(.3,.3,.4,.4).boundary))
            return lines[0]

        self.assertTrue(draw('A').disjoint(lake))
        self.assertEqual(draw('B'),original)

    def test_follow_a_numbered_road_past_the_survey_to_avoid_an_inlet(self):
        # The surveyed road follows the drawing in the west, bends
        # round the inlet, then meets it again outside the first query.
        old = LineString([(-.1,0),(.1,0)])
        inlet = box(-.004,-.04,.004,.009)
        approach = [(-.09,.0001),(-.04,0),(-.015,.01)]
        continuation = [approach[-1],(.015,.01),(.04,0),(.09,-.001)]

        def way(i,points,ref):
            return dict(id=i,tags=dict(ref=ref),geometry=[dict(lon=x,lat=y) for x,y in points])

        def draw(ref='A',water=inlet,other=()):
            lines = [old,*other]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(self.bounds,inlet)), \
                 patch('openstreetmap.fetch',return_value=[way(2,continuation,ref)]), \
                 patch('worldcover.coverage',return_value=(self.bounds,water)):
                coastal_roads.follow_highways(None,lines,[way(1,approach,'A')])
            return lines[0]

        revised = draw()
        self.assertTrue(revised.disjoint(inlet))
        self.assertEqual(revised.boundary,old.boundary)
        self.assertEqual(draw(ref='B'),old)
        self.assertEqual(draw(water=box(-.004,-.04,.004,.04)),old)
        self.assertEqual(draw(water=box(-.004,.02,.004,.04)),old)
        self.assertEqual(draw(other=[LineString([(.02,0),(.02,.04)])]),old)

    def test_wider_detour_needs_a_chain_of_confirmed_bridges(self):
        # A long bend crosses two arms upstream. The first intersection
        # on the left is on a flyover, so rejoin farther out on dry land.
        old = LineString([(-.15,0),(.15,0)])
        channel = box(-.008,-.01,.008,.02)
        gap = old.intersection(channel)
        west,east = (-.10,0),(.10,0)
        flyover = LineString([(-.065,-.002),(-.055,.002)])
        a = LineString([(-.033,.04),(-.027,.04)])
        b = LineString([(.027,.04),(.033,.04)])
        route = LineString([(-.12,.001),west,*flyover.coords,*a.coords,*b.coords,east,(.12,-.002)])
        arms = box(-.032,.035,-.028,.045).union(box(.028,.035,.032,.045))
        with patch('worldcover.coverage',return_value=(self.bounds,channel.union(arms))):
            for road in (route,route.reverse()):
                result = transport.detour(None,old,gap,road,[flyover,a,b],channel)
                self.assertIsNotNone(result)
                self.assertEqual(result[2].coords[0],west)
                self.assertEqual(result[2].coords[-1],east)
                self.assertIsNone(transport.detour(None,old,gap,road,[flyover,a],channel))
        with patch('worldcover.coverage',return_value=(self.bounds,channel)):
            self.assertIsNone(transport.detour(None,old,gap,route,[flyover,a,b],channel))

    def test_do_not_rejoin_just_before_another_water_crossing(self):
        old = LineString([(-.10,0),(.1,0)])
        inlet = box(-.006,-.03,.006,.004)
        water = inlet.union(box(.038,-.02,.041,.0005))
        route = LineString([(-.08,-.001),(-.06,0),(0,.006),(.03,0),(.05,.004),(.08,0),(.09,-.001)])
        with patch('worldcover.coverage',return_value=(self.bounds,water)):
            for line in (old,old.reverse()):
                change = transport.detour(None,line,old.intersection(inlet),route,[],water)
                self.assertIsNotNone(change)
                self.assertTrue(change[2].disjoint(water))
                self.assertIn((.08,0),change[2].coords)
