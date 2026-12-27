"""Survey order and independent water evidence at narrow inlets."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import inlets


class Inlets(unittest.TestCase):
    def test_follow_a_neighbouring_route_beyond_the_first_survey_window(self):
        # The road is over six km long between the crossings. The
        # surveyed headland continues well past both ends of the road.
        coast = [(0,0),(0,500),(1000,500),(1000,0),(0,0)]
        route = LineString([(.45,.49),(.46,.505),(.54,.505),(.55,.49)])
        shore = Polygon([(0,0),(0,.48),(.2,.48),(.3,.51),(.7,.51),(.8,.48),(1,.48),(1,0)])
        frame = box(0,0,1,1)
        def draw(wet=Polygon(),limit=frame,protected=()):
            group = dict(coast=[coast],countries=[coast],india=[])
            def coverage(folder,zone):
                area = limit.intersection(zone.envelope)
                return area,wet.intersection(area)
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,Polygon())), \
                 patch('survey.tile',return_value=shore), \
                 patch('worldcover.coverage',side_effect=coverage):
                inlets.dry_headlands(None,group,[],protected,True,{},routes=[route])
            self.assertEqual(group['coast'],group['countries'])
            return Polygon([(x/1000,y/1000) for x,y in group['coast'][0]])

        self.assertTrue(draw().covers(route))
        self.assertFalse(draw(limit=box(.35,0,1,1)).covers(route))
        self.assertFalse(draw(protected=[Point(.4,.505)]).covers(route))
        # A real strait still interrupts the road.
        revised = draw(wet=box(.49,.45,.51,.6))
        self.assertFalse(revised.intersects(Point(.5,.505)))
        self.assertTrue(revised.contains(Point(.47,.505)))

    def test_follow_both_estuary_banks_and_join_the_river_at_their_head(self):
        # The coarse inlet covers a town. The radar survey crosses its
        # banks, but the two outer shoreline crossings bound the full edit.
        # The banks run over 10 km inland. A search confined to the
        # neighbourhood of the town would miss the marine ties.
        coast = [(0,0),(0,200),(80,200),(80,60),(88,60),(110,60),
                 (110,200),(200,200),(200,0),(0,0)]
        ground = Polygon([(-.2,-.2),(-.2,.19),(0,.19),(.05,.205),(.15,.205),(.2,.19),(.2,-.2)])
        bank = box(.095,.065,.105,.205)
        town = Point(.09,.08)
        river = [(88,10),(88,60)]
        way = LineString([(.08,.03),(.1,.05),(.1,.22)])
        extent = box(-1,-1,1,1)

        def trace(ways=(way,),obstacles=(),seasonal=True,mask=bank,reverse=False):
            group = dict(india=[coast],coast=[coast],states={'a':[coast]})
            stream = river[::-1] if reverse else river.copy()
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile_bounds',return_value=extent), \
                 patch('survey.tile',side_effect=lambda _,n,code:ground if code=='BA040' else bank), \
                 patch('worldcover.coverage',return_value=(extent,mask)), \
                 patch('openstreetmap.river_surveys',return_value=[(w,0) for w in ways]), \
                 patch('river_gaps.seasonal',return_value=seasonal):
                inlets.river_inlets(None,group,[town],[stream],obstacles,True)
            if reverse:
                stream.reverse()
            self.assertEqual(group['coast'],group['india'])
            self.assertEqual(group['coast'],group['states']['a'])
            if stream==river:
                self.assertEqual(group['coast'],[coast])
                return False
            land = Polygon(group['coast'][0])
            self.assertTrue(land.contains(Point(90,80)))
            self.assertFalse(land.contains(Point(100,80)))
            self.assertEqual(stream[-1],(100,65))
            self.assertIn(stream[-1],group['coast'][0])
            self.assertTrue(land.covers(LineString(stream)))
            return True

        self.assertTrue(trace())
        self.assertTrue(trace(reverse=True))
        self.assertFalse(trace(ways=[way,way]))
        self.assertFalse(trace(seasonal=False))
        self.assertFalse(trace(mask=extent))
        self.assertFalse(trace(obstacles=[LineString([(.085,.047),(.11,.047)])]))

    def test_follow_a_wide_river_to_a_single_course_inland(self):
        # An inlet extends well beyond the marine survey. The old banks
        # flood a town and cut across an island where they pinch together.
        coast = [(-200,-150),(-20,-150),(-5,-45),(-15,0),(-15,25),(3,25),(15,25),
                 (15,0),(5,-45),(20,-150),(200,-150),(200,200),(-200,200),(-200,-150)]
        town = Point(.012,0)
        island = box(-.006,-.052,.006,-.035)
        banks = box(-.01,-.2,.01,.2)
        water = banks.difference(island)
        survey = LineString([(0,.08),(0,-.08)])
        river = [(-12,90),(-3,31),(3,25)]
        extent = box(-1,-1,1,1)

        def trace(ways=(survey,),radar=water,wet=water,obstacles=(),reverse=False):
            ring = coast[::-1] if reverse else coast
            group = dict(india=[ring],coast=[ring],states={'a':[ring]})
            stream = river[::-1] if reverse else river.copy()
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile',side_effect=lambda _,n,code:extent if code=='BA040' else radar), \
                 patch('worldcover.coverage',return_value=(extent,wet)), \
                 patch('openstreetmap.river_surveys',return_value=[(w,0) for w in ways]):
                inlets.river_inlets(None,group,[town],[stream],obstacles,True)
            self.assertEqual(group['coast'],group['india'])
            self.assertEqual(group['coast'],group['states']['a'])
            if reverse:
                stream.reverse()
            if stream==river:
                self.assertEqual(group['coast'],[ring])
                return False
            mainland,bar = map(Polygon,group['coast'])
            self.assertTrue(mainland.contains(Point(12,0)))
            self.assertTrue(bar.contains(Point(0,-40)))
            self.assertTrue(mainland.disjoint(bar))
            self.assertTrue(mainland.covers(LineString(stream)))
            self.assertIn(stream[-1],group['coast'][0])
            return True

        self.assertTrue(trace())
        self.assertTrue(trace(reverse=True))
        self.assertFalse(trace(ways=[survey,survey]))
        self.assertFalse(trace(ways=[survey.reverse()]))
        self.assertFalse(trace(wet=water.difference(box(-.02,.025,.02,.026))))
        self.assertFalse(trace(radar=banks))
        self.assertFalse(trace(obstacles=[LineString([(.011,.005),(.013,.005)])]))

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

    def test_recover_an_island_shore_in_all_three_fills(self):
        # The island, unlike the mainland, ends just short of the town.
        mainland = list(box(2000,0,5000,3000).exterior.coords)
        island = [(0,0),(0,500),(1000,500),(1000,0),(0,0)]
        radar = Polygon([(0,0),(0,.48),(.5,.51),(1,.48),(1,0)])
        extent = box(0,0,1,1)
        def draw(extra=(),barriers=()):
            group = dict(india=[mainland,island],coast=[mainland,island,*extra],
                         states={'mainland':[mainland],'isles':[island]})
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(extent,Polygon())), \
                 patch('survey.tile',return_value=radar), \
                 patch('worldcover.coverage',return_value=(extent,Polygon())):
                inlets.dry_headlands(None,group,[Point(.5,.504)],barriers,True,{})
            self.assertEqual(group['coast'][1],group['india'][1])
            self.assertEqual(group['coast'][1],group['states']['isles'][0])
            self.assertEqual(group['india'][0],mainland)
            return Polygon(group['india'][1])
        self.assertTrue(draw().contains(Point(500,504)))
        # Respect both a charted river and a foreign islet across a channel.
        # Include a river that touches the old shore at its last point.
        for end in (.5,.505):
            self.assertEqual(draw(barriers=[LineString([(.5,.49),(.5,end)])]),Polygon(island))
        islet = list(box(505,502,510,508).exterior.coords)
        self.assertEqual(draw([islet]),Polygon(island))

    def test_rounded_islet_keeps_bastions_on_the_grid(self):
        # Two narrow projections vanish at the ordinary coast tolerance.
        body = Polygon([(0,0),(.001,0),(.001,.001),(.0008,.001),(.0008,.0011),
                        (.0006,.0011),(.0006,.001),(.0004,.001),(.0004,.0011),
                        (.0002,.0011),(.0002,.001),(0,.001)])
        ring = inlets.islet_ring(body,Point(.0007,.00105))
        self.assertTrue(Polygon([(x/1000,y/1000) for x,y in ring]).equals(body))

    def test_retrace_a_neighbouring_town_only_with_its_country_outline(self):
        # The town is on a surveyed headland 440 m beyond the drawing.
        # Both copies of the old shore must be replaced, even in reverse.
        coast = [(0,0),(0,500),(1000,500),(1000,0),(0,0)]
        home = [(2000,0),(2000,500),(3000,500),(3000,0),(2000,0)]
        town = Point(.5,.504)
        ground = Polygon([(0,0),(0,.48),(.5,.51),(1,.48),(1,0)])
        frame = box(-1,-1,4,1)
        def draw(countries,barriers=(),routes=(),water=Polygon()):
            group = dict(india=[home],coast=[home,coast],countries=countries,states={'a':[home]})
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,Polygon())), \
                 patch('survey.tile',return_value=ground), \
                 patch('worldcover.coverage',return_value=(frame,frame.difference(ground).union(water))):
                inlets.dry_headlands(None,group,[town],barriers,True,{},routes=routes)
            self.assertEqual(group['india'],[home])
            self.assertEqual(group['states']['a'],[home])
            return group

        revised = draw([coast[::-1]])
        self.assertTrue(Polygon(revised['coast'][1]).contains(Point(500,504)))
        self.assertEqual(revised['countries'][0][::-1],revised['coast'][1])
        # A road that reaches the town over dry ground is compatible
        # with the same shoreline. An inlet or charted river is not.
        road = LineString([(.5,.49),town])
        self.assertEqual(draw([coast[::-1]],routes=[road]),revised)
        # A small pond on the approach would be lost even though almost
        # all the land around the town agrees with the survey.
        pond = box(.49,.501,.51,.502)
        self.assertEqual(draw([coast],routes=[road],water=pond)['coast'][1],coast)
        self.assertEqual(draw([coast],barriers=[road])['coast'][1],coast)
        self.assertEqual(draw([])['coast'][1],coast)
        self.assertEqual(draw([coast],[town])['coast'][1],coast)

    def test_preserve_verified_fort_islands_without_crossing_a_state_border(self):
        coast = [(0,0),(0,500),(1000,500),(1000,0),(0,0)]
        site = Point(.5,.506)
        island = box(.499,.505,.501,.507)
        def draw(state,other):
            group = dict(india=[coast],coast=[coast],states={'a':[coast],'b':[]})
            with patch('water_edges.dry_sections',return_value=[]), \
                 patch('fort_islands.outline',return_value=(state,island)):
                inlets.dry_headlands(None,group,[site],[],True,{'b':other},
                                     forts=[('Fort',site.x,site.y)])
            return group

        plate = draw('a',[])
        self.assertEqual(len(plate['india']),2)
        self.assertEqual(plate['coast'],plate['india'])
        self.assertEqual(plate['states']['a'],plate['india'])
        self.assertEqual(len(draw('unknown',[])['india']),1)
        self.assertEqual(len(draw('a',[box(490,502,510,510)])['india']),1)

    def test_recover_a_detached_island_only_in_its_surveyed_state(self):
        # An occupied islet across a channel must stay detached from
        # the mainland in the ink, national fill and state wash.
        coast = [(0,0),(0,500),(1000,500),(1000,0),(0,0)]
        islet = box(.49,.502,.51,.51)
        town = Point(.5,.506)
        state = box(0,0,1000,600)
        frame = box(0,0,1,1)

        def count(owners,water=Polygon(),blocks=(),bounds=frame):
            group = dict(india=[coast],coast=[coast],states={'a':[coast],'b':[]})
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,Polygon())), \
                 patch('survey.tile',return_value=islet), \
                 patch('worldcover.coverage',return_value=(bounds,water)):
                inlets.dry_headlands(None,group,[town,Point(.502,.506)],blocks,True,owners)
            self.assertEqual(group['coast'],group['india'])
            self.assertEqual(group['india'],group['states']['a'])
            self.assertEqual(group['india'][0],coast)
            if len(group['coast'])==2:
                self.assertTrue(Polygon(group['coast'][1]).equals(box(490,502,510,510)))
            return len(group['coast'])

        owner = {'a':[state]}
        self.assertEqual(count(owner),2)
        self.assertEqual(count({}),1)
        self.assertEqual(count({**owner,'b':[state]}),1)
        self.assertEqual(count(owner,water=islet),1)
        self.assertEqual(count(owner,blocks=[LineString([(.5,.5),(.5,.508)])]),1)
        self.assertEqual(count(owner,bounds=box(0,0,1,.508)),1)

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
