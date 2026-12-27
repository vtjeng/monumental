"""Guard the inferred connections with small, independent drawings."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, STRtree, box

import coastal_sections as sections
import river_order
import roads
import survey
import water_edges


class RiverDrawing(unittest.TestCase):
    def test_prefer_the_broad_channel_to_a_longer_delta_branch(self):
        # The narrow branch is the longest and would appear first on
        # its own. Both sides of the main stem must already be visible.
        lines = [[(-80000,0),(0,0)],[(0,0),(60000,0)],[(0,120000),(0,0)]]
        wet = box(-1,-.004,1,.004).union(box(-.001,0,.001,2))
        with patch('worldcover.coverage',return_value=(box(-2,-2,2,2),wet)):
            a,b,c = river_order.regional_scales(lines,None)
        self.assertTrue(a>0 and b>0 and c<0)
        self.assertEqual(a,b)
        self.assertLessEqual(a,abs(c))

    def test_a_loop_cannot_take_both_heavy_strokes_at_a_fork(self):
        branch = [(0,0),(50000,0),(0,50000),(0,0)]
        a,b = river_order.regional_scales([branch,[(-60000,0),(0,0)]],None)
        self.assertTrue(a<0<b)

    def test_paint_a_repeated_stroke_once_at_the_first_reveal(self):
        # A later trunk traces the same path in reverse. Negative starts
        # switch the pen, so the trunk is stored in the tributary group.
        line = [(0,0),(100,50),(200,0)]
        fork = [(0,0),(100,49),(200,0)]
        parts = {2:[line],4:[line[::-1],line,fork]}
        scales = {2:[-60],4:[-90,0,120]}
        river_order.merge_strokes(parts,scales)
        self.assertEqual(scales,{2:[0],4:[-60,0,120]})

    def test_leave_independent_arms_and_their_shared_segments(self):
        left = [(0,0),(100,50),(200,0)]
        right = [(0,0),(100,50),(200,80)]
        parts = {2:[left,right],4:[left[:2]]}
        scales = {2:[70,60],4:[110]}
        river_order.merge_strokes(parts,scales)
        self.assertEqual(scales,{2:[70,60],4:[110]})

    def test_keep_a_rounded_meander(self):
        # The coarse tolerance collapses a rounded meander into a point.
        # The shallow bend farther downstream can still be simplified.
        line = LineString([(0,0),(.004,0),(.0046,.0003),(.005,.001),
                           (.0046,.0017),(.004,.002),(0,.002),(0,.006),(.0004,.010),(0,.014)])
        coarse = line.simplify(.001,preserve_topology=False)
        refined = river_order.simplify_course(line,.001)
        self.assertGreater(len(refined.coords),len(coarse.coords))
        self.assertEqual(refined.coords[0],line.coords[0])
        self.assertEqual(refined.coords[-1],line.coords[-1])
        self.assertNotIn((.0004,.010),refined.coords)
        self.assertLess(refined.hausdorff_distance(line),.0005)
        self.assertEqual(list(river_order.simplify_course(line.reverse(),.001).coords),
                         list(refined.coords)[::-1])


class Timing(unittest.TestCase):
    def test_unbranched_link_and_spur(self):
        lines = [LineString([(x,0),(x+1,0)]) for x in range(4)]
        lines.append(LineString([(4,0),(5,0)]))
        self.assertEqual(roads.connected_ranks(lines,[0,2,2,1,2]),[0,1,1,1,2])
        lines.append(LineString([(2,0),(2,1)]))
        self.assertEqual(roads.connected_ranks(lines,[0,2,2,1,2,2]),[0,2,2,1,2,2])

    def test_lake_with_an_outlet_and_a_closed_lake(self):
        # The first lake has a newly mapped outlet. The second has
        # no route to sea, so its tributary only needs the lake itself.
        # Grid units are about a metre. Keep both lakes well outside
        # the 500-unit coastal tolerance, with only the outlet inside.
        parts = {0:[],1:[[(0,0),(0,1000)]],2:[[(300,300),(1200,300)]],
                 4:[[(1200,300),(1400,300)],[(1600,300),(1700,300)],[(1500,800),(1700,800)]],
                 6:[list(box(1400,200,1600,300).exterior.coords),
                    list(box(1400,700,1500,800).exterior.coords)]}
        scales = {2:[-80],4:[60,90,50],6:[20,70]}
        river_order.final_reveals(parts,scales)
        self.assertEqual(scales,{2:[-20],4:[20,90,50],6:[20,50]})

    def test_only_the_missing_reaches_advance(self):
        # A branch joins mid-channel. The sign selects the drawing pen.
        parts = {0:[],1:[[(0,0),(0,1000)]],2:[[(0,300),(600,300)]],
                 4:[[(300,300),(300,500)],[(600,300),(700,400)],[(800,200),(800,500)]],6:[]}
        scales = {2:[-60],4:[20,70,10],6:[]}
        river_order.final_reveals(parts,scales)
        self.assertEqual(scales,{2:[-20],4:[20,70,10],6:[]})


class WaterEdges(unittest.TestCase):
    def test_follow_one_bank_until_the_road_is_clear(self):
        # The discrepancy runs the full length of the lake. The same
        # road disappears twice. Further west a tributary stops short
        # of the surveyed bank and a genuine bridge spans the lake.
        lake = box(0,0,.4,.1)
        radar = box(0,0,.4,.08)
        road = LineString([(.1,.12),(.15,.09),(.22,.12),(.3,.09),(.37,.12)])
        river = LineString([(.025,.09),(.025,.15)])
        bridge = LineString([(.055,-.02),(.055,.12)])
        bounds = box(-1,-1,1,1)
        with patch('survey.radar_tiles',return_value=['tile']), \
             patch('water_edges.masks',return_value=(bounds,radar)), \
             patch('worldcover.coverage',return_value=(bounds,radar)):
            revised = water_edges.lake_bank(None,lake,STRtree([road,bridge]),STRtree([river]),False)
        self.assertTrue(revised.disjoint(road))
        self.assertTrue(river.intersection(lake).equals(river.intersection(revised)))
        self.assertTrue(bridge.intersection(lake).equals(bridge.intersection(revised)))

    def test_move_both_lake_banks_without_breaking_a_distant_river_contact(self):
        # The mapped lake arm lies north of the surveyed one. Moving
        # just its north bank would put it south of the old south bank.
        lake = box(0,0,.4,.012)
        # The channel returns to the old alignment either side of the bend.
        south = [(0,0),(.08,0),(.11,-.014),(.19,-.014),(.22,0),(.4,0)]
        radar = Polygon(south+[(x,y+.012) for x,y in reversed(south)])
        river = LineString([(.02,.01),(.02,.08)])
        road = LineString([(.04,.018),(.15,.006),(.26,.018)])
        bounds = box(-1,-1,1,1)
        def draw(observed=radar,extra=()):
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(bounds,radar)), \
                 patch('worldcover.coverage',return_value=(bounds,observed)):
                return water_edges.lake_bank(None,lake,STRtree([road,*extra]),STRtree([river]),False)
        revised = draw()
        self.assertIsNotNone(revised)
        self.assertTrue(revised.disjoint(road))
        self.assertTrue(revised.contains(Point(.15,-.01)))
        self.assertTrue(river.intersection(lake).equals(river.intersection(revised)))
        self.assertIsNone(draw(lake))
        self.assertIsNone(draw(Polygon()))
        self.assertIsNone(draw(extra=[LineString([(.12,-.01),(.18,-.01)])]))

    def test_recover_only_the_lakeshore_that_floods_a_route(self):
        # The two dry bays are separate. Only one contains a road,
        # and the other still carries the end of a river.
        lake = box(0,0,.1,.1)
        bay = box(.028,.08,.06,.11)
        inlet = box(.08,.09,.09,.11)
        source = lake.difference(bay.union(inlet))
        road = LineString([(.045,.085),(.045,.12)])
        river = LineString([(.085,.095),(.085,.13)])
        bounds = box(-1,-1,1,1)
        def draw(radar=source,wet=source,coverage=bounds,protected=()):
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(bounds,radar)), \
                 patch('worldcover.coverage',return_value=(coverage,wet)):
                return water_edges.lake_bank(None,lake,STRtree([road]),STRtree([river,*protected]),False)
        self.assertTrue(draw().equals(lake.difference(bay)))
        self.assertIsNone(draw(protected=[Point(.05,.09)]))
        self.assertIsNone(draw(radar=lake))
        self.assertIsNone(draw(wet=lake))
        self.assertIsNone(draw(coverage=box(.03,0,.09,.2)))
        self.assertIsNone(draw(radar=lake.difference(box(.03,.08,.05,.095))))

    def test_keep_separate_island_rings_inside_the_lake(self):
        # The plate stores the lake and its islands as separate rings
        # in millidegrees. A cut on dry land must leave the island intact.
        lake = list(box(0,0,100,100).exterior.coords)
        island = list(box(40,85,50,95).exterior.coords)
        def draw(bay):
            rings = [lake,island]
            revised = box(0,0,.1,.1).difference(bay)
            with patch('water_edges.lake_bank',side_effect=[revised,None]):
                water_edges.plate_lakes(None,rings,[],[],False)
            return rings
        self.assertEqual(draw(box(.035,.08,.055,.11)),[lake,island])
        changed,retained = draw(box(.06,.08,.08,.11))
        self.assertEqual(retained,island)
        self.assertAlmostEqual(Polygon(changed).area,9600)

    def test_keep_the_surveyed_crossing_when_simplifying_a_headland(self):
        # Two shallow points both fall below the simplification tolerance.
        # Keep the one crossed by a road, without tracing every pixel.
        shore = Polygon([(0,0),(0,.5),(1,.5),(1,0)])
        radar = Polygon([(0,0),(0,.48),(.3,.51),(.4,.5102),(.5,.51),
                         (.6,.5102),(.7,.51),(1,.48),(1,0)])
        road = LineString([(.45,.49),(.45,.52)])
        frame = box(-1,-1,2,2)
        land = STRtree([shore])
        with patch('survey.radar_tiles',return_value=['tile']), \
             patch('water_edges.masks',return_value=(frame,Polygon())), \
             patch('survey.tile',return_value=radar), \
             patch('worldcover.coverage',return_value=(frame,Polygon())):
            options = water_edges.dry_sections(None,land,land,[Point(.5,.504)],[],[],True,routes=[road])
        (_,arc,_,_), = options
        self.assertAlmostEqual(arc.intersection(road).y,.5101)
        self.assertNotIn((.6,.5102),arc.coords)

    def test_retrace_only_the_dry_part_of_a_headland(self):
        shore = Polygon([(0,0),(0,.5),(1,.5),(1,0)])
        town = Point(.5,.504)
        road = LineString([(.48,.495),(.5,.505),(.52,.495)])
        radar = Polygon([(0,0),(0,.48),(.5,.51),(1,.48),(1,0)])
        sea = box(0,.506,1,1)
        def draw(sites=(),routes=(),water=sea,inland=Polygon(),blocked=(),frame=box(0,0,1,1)):
            rings = [sections.grid(shore.exterior)]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,inland)), \
                 patch('survey.tile',return_value=radar), \
                 patch('worldcover.coverage',return_value=(frame,water)):
                water_edges.dry_shores(None,rings,[],sites,routes,blocked,set(),True)
            return sections.polygon(rings[0])
        # Radar omits the bay north of the town. Stop at the observed sea.
        revised = draw([town])
        self.assertTrue(revised.contains(town))
        self.assertFalse(revised.contains(Point(.5,.508)))
        self.assertTrue(draw(routes=[road]).covers(road))
        self.assertEqual(draw(),shore)
        self.assertEqual(draw([town],blocked=[LineString([(.49,.502),(.49,.51)])]),shore)
        self.assertEqual(draw([town],water=box(0,.501,1,1)),shore)
        # The marker is dry by only half a WorldCover pixel.
        self.assertEqual(draw([town],water=box(0,.50405,1,1)),shore)
        self.assertEqual(draw([town],inland=box(0,.501,1,1)),shore)
        self.assertEqual(draw([town],frame=box(.48,0,.52,1)),shore)

    def test_keep_enclosed_water_on_a_recovered_approach(self):
        shore = Polygon([(0,0),(0,.5),(1,.5),(1,0)])
        route = LineString([(.46,.495),(.49,.505),(.51,.505),(.54,.495)])
        radar = Polygon([(0,0),(0,.48),(.5,.51),(1,.48),(1,0)])
        frame = box(0,0,1,1)
        pool = box(.499,.504,.501,.506)
        def draw(neighbours=(),ponds=None,sites=()):
            rings = [sections.grid(shore.exterior)]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,Polygon())), \
                 patch('survey.tile',return_value=radar), \
                 patch('worldcover.coverage',return_value=(frame,pool)):
                water_edges.dry_shores(None,rings,neighbours,sites,[route],[],set(),True,ponds=ponds)
            return sections.polygon(rings[0])
        # A renderer with no inland layer must keep the old crossing.
        self.assertTrue(draw().equals(shore))
        ponds = []
        self.assertTrue(draw(ponds=ponds).covers(route))
        self.assertEqual(len(ponds),1)
        self.assertTrue(ponds[0].equals(pool))
        # The original outline can cut right through a closed pool.
        pool = box(.499,.499,.501,.506)
        ponds = []
        self.assertTrue(draw(ponds=ponds).covers(route))
        self.assertEqual(len(ponds),1)
        self.assertTrue(ponds[0].equals(pool))
        # Reject a pool that would flood a town on the old land.
        ponds = []
        self.assertTrue(draw(ponds=ponds,sites=[Point(.5,.4995)]).equals(shore))
        self.assertFalse(ponds)
        # A nearby island prevents this edit. No pond should be emitted.
        ponds = []
        self.assertTrue(draw([box(.48,.501,.482,.502)],ponds).equals(shore))
        self.assertFalse(ponds)

    def test_restore_land_over_a_former_basin_only_with_recent_dry_observations(self):
        # A lake straddles the old coastline. Its part on the seaward
        # side covers more than the allowance for survey differences.
        shore = Polygon([(0,0),(0,.5),(1,.5),(1,0)])
        headland = Polygon([(0,0),(0,.485),(.5,.51),(1,.485),(1,0)])
        basin = box(.445,.496,.47,.505)
        site = Point(.5,.505)
        frame = box(0,0,1,1)

        def draw(loss=basin,wet=Polygon(),river=Polygon(),protected=()):
            rings = [sections.grid(shore.exterior)]
            sources = {'BA040':headland,'BH080':basin,'BH140':river}
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,basin.union(river))), \
                 patch('survey.tile',side_effect=lambda _,n,code:sources[code]), \
                 patch('worldcover.coverage',return_value=(frame,wet)), \
                 patch('global_water.lost_water',return_value=loss):
                water_edges.dry_shores(None,rings,[],[site],[],protected,set(),True)
            return sections.polygon(rings[0]).contains(site)

        self.assertTrue(draw())
        self.assertFalse(draw(loss=Polygon()))
        self.assertFalse(draw(loss=box(.445,.496,.449,.505)))
        self.assertFalse(draw(wet=basin))
        self.assertFalse(draw(river=box(.45,.48,.46,.497)))
        self.assertFalse(draw(protected=[LineString([(.44,.501),(.46,.501)])]))

    def test_trace_both_sides_of_a_narrow_spit(self):
        # The coast turns back almost to its starting point. The
        # surveyed line is much longer than the neck it replaces.
        old = Polygon([(0,0),(0,.5),(1,.5),(1,0)])
        site = Point(.5,.512)
        promontory = box(.499,.49,.501,.514)
        frame = box(.45,.45,.55,.55)

        def draw(water=Polygon(),barriers=()):
            rings = [sections.grid(old.exterior)]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('water_edges.masks',return_value=(frame,Polygon())), \
                 patch('survey.tile',return_value=promontory), \
                 patch('worldcover.coverage',return_value=(frame,water)):
                water_edges.dry_shores(None,rings,[],[site],[],barriers,set(),True)
            return sections.polygon(rings[0])

        self.assertTrue(draw().equals(old.union(promontory)))
        self.assertTrue(draw(barriers=[LineString([(.49,.51),(.51,.51)])]).equals(old))
        # The same silhouette can be an island across a narrow inlet.
        self.assertTrue(draw(box(.49,.504,.51,.506)).equals(old))
        # One pixel joining a detached bank is not evidence of a neck.
        water = box(.49,.504,.51,.506).difference(box(.5,.50,.50008,.51))
        self.assertTrue(draw(water).equals(old))

    def test_follow_a_headland_to_its_second_tie(self):
        site = Point(.49,.506)
        radar = Polygon([(0,0),(0,.48),(.5,.51),(1,.48),(1,0)])
        # These sloping shores meet between grid points. Keep the
        # crossing exact after dissolving the survey window seam.
        shore = Polygon([(0,0),(0,.4983),(1,.5019),(1,0)])
        west = box(0,0,.55,1)
        whole = box(0,0,1,1)
        def compare(folder,zone):
            return (whole if zone.bounds[2]>.55 else west),Polygon()
        rings = [sections.grid(shore.exterior)]
        with patch('survey.radar_tiles',return_value=['tile']), \
             patch('water_edges.masks',return_value=(whole,Polygon())), \
             patch('survey.tile',return_value=radar), \
             patch('worldcover.coverage',side_effect=compare):
            water_edges.dry_shores(None,rings,[],[site],[],[],set(),True)
        self.assertTrue(sections.polygon(rings[0]).contains(site))
        self.assertTrue(sections.polygon(rings[0]).contains(Point(.59,.501)))

    def test_restore_dry_village_bank_without_moving_outlets(self):
        # The plate extends this lake 200 metres beyond both surveys.
        lake = Polygon([(.1,.1),(.2,.1),(.2,.2),(.15,.2),(.1,.2)])
        bank = box(.1,.1,.2,.198)
        village = Point(.15,.199)
        bounds = box(0,0,1,1)
        def draw(radar=bank,observed=bank,barriers=(),pins=()):
            rings = [sections.grid(lake.exterior)]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch.object(water_edges,'masks',return_value=(bounds,radar)), \
                 patch('worldcover.water',return_value=(bounds,observed)):
                water_edges.site_banks(None,rings,{},[village],barriers,set(pins),True)
            return sections.polygon(rings[0])
        revised = draw()
        self.assertFalse(revised.covers(village))
        self.assertLess(revised.symmetric_difference(bank).area,lake.symmetric_difference(bank).area)
        self.assertTrue(draw(radar=lake).equals(lake))
        self.assertTrue(draw(observed=lake).equals(lake))
        self.assertTrue(draw(pins=[(15000,20000)]).equals(lake))
        outlet = LineString([(.15,.2),(.15,.23)])
        self.assertTrue(draw(barriers=[outlet]).equals(lake))
        self.assertTrue(draw(barriers=[LineString([(.1,.1),(.05,.05)])]).equals(revised))

    def test_only_a_single_unambiguous_mouth(self):
        for end,expected in [(3000,0),(9900,100)]:
            # If either end might meet the sea, leave both for review.
            shore = list(box(0,0,10000,10000).exterior.coords)
            reach = [(100,5000),(end,5000)]
            survey.complete_outlets([shore],[],[reach],set())
            self.assertEqual(reach[0][0],expected)
            self.assertEqual(reach[-1][0],end)
            if expected==0:
                self.assertIn(reach[0],shore)

    def test_exact_shore_contact_on_a_close_scale_map(self):
        # A one-grid-step gap is invisible on the regional sheet but
        # opens at close zoom. A parallel reach is just as close.
        shore = list(box(0,0,10000,10000).exterior.coords)
        stream = [(2000,6000),(2000,1)]
        parallel = [(1,2000),(1,3000)]
        pins = set()
        survey.complete_outlets([shore],[],[stream,parallel],pins)
        self.assertFalse(pins)
        survey.complete_outlets([shore],[],[stream,parallel],pins,coast_tolerance=0)
        self.assertEqual(pins,{(2000,0)})
        self.assertIn(stream[-1],shore)
        self.assertEqual(parallel,[(1,2000),(1,3000)])

    def test_no_second_outlet_upstream_of_a_junction(self):
        shore = list(box(0,0,10000,10000).exterior.coords)
        branch = [(100,5000),(7000,5000)]
        survey.complete_outlets([shore],[],[branch,[(5000,5000),(5000,0)]],set())
        self.assertEqual(branch[0],(100,5000))

    def test_port_only_within_drawing_precision(self):
        shore = Polygon([(0,0),(.01,0),(.01,.01),(.006,.01),(.005,.0104),(.004,.01),(0,.01)])
        port = Point(.005,.0102)
        revised = sections.harbour_chord(shore,port)
        self.assertFalse(revised.covers(port))
        self.assertTrue(revised.covers(Point(.005,.0099)))
        self.assertIsNone(sections.harbour_chord(shore,Point(.005,.008)))

    def test_a_real_crossing_can_hide_a_missing_approach(self):
        old = list(box(0,0,100,100).exterior.coords)
        # The route leaves the drawn mainland. The survey shows a
        # headland, then open water along the last part of the route.
        shore = LineString([(.015,.02),(.015,.095),(.035,.115),(.065,.115),(.085,.095),(.085,.02)])
        land = box(0,0,.1,.1).union(Polygon(shore.coords))
        for start in (.035,.076):
            group = {'coast':[old],'india':[old],'states':{'one':[old]}}
            road = LineString([(start,.09),(start,.105),(.09,.105)])
            with patch.object(survey,'radar_tiles',return_value=['tile']), \
                 patch.object(survey,'tile',return_value=land), \
                 patch.object(survey,'shore_parts',return_value=STRtree([shore])), \
                 patch.object(water_edges,'masks',return_value=(None,Polygon())):
                water_edges.plate_shores(None,group,[road],[],True)
            for layer in (group['coast'],group['india'],group['states']['one']):
                result = Polygon(layer[0])
                self.assertEqual(result.contains(Point(50,105)),start==.035)
                self.assertFalse(result.contains(Point(89,105)))

    def test_a_displaced_route_can_expose_a_misplaced_coast(self):
        # The old map shows a railway on a headland. Independent surveys
        # put the headland under water and the railway farther inland.
        old = list(box(0,0,100,100).exterior.coords)
        trace = LineString([(.02,.14),(.02,.08),(.08,.08),(.08,.14)])
        land = box(0,0,.1,.1).difference(Polygon(trace.coords))
        retired = LineString([(.03,.09),(.07,.09)])
        inland = LineString([(.03,.06),(.07,.06)])
        for route in (retired,inland):
            group = {'coast':[old],'india':[old],'states':{'one':[old]}}
            with patch.object(survey,'radar_tiles',return_value=['tile']), \
                 patch.object(survey,'tile',return_value=land), \
                 patch.object(survey,'shore_parts',return_value=STRtree([trace])), \
                 patch.object(water_edges,'masks',return_value=(None,Polygon())):
                water_edges.plate_shores(None,group,[route],[],True,[retired])
            for layer in (group['coast'],group['india'],group['states']['one']):
                self.assertEqual(Polygon(layer[0]).contains(Point(50,90)),route is retired)

    def test_measure_the_whole_bend_before_rejecting_a_short_bank(self):
        # The surveyed bank cuts across a long indentation. It then
        # crosses the old bank twice on its way farther inland.
        old = LineString([(0,0),(.02,0),(.02,.09),(.08,.09),(.08,0),(.13,0)])
        source = LineString([(.005,-.01),(.005,.01),(.02,.01),(.08,.01),(.10,.01),
                             (.10,.05),(.05,.05),(.05,.12),(.12,.12),(.12,-.02)])
        for trace in (source,source.reverse()):
            candidates = list(water_edges.inlet_crossings(old,STRtree([trace])))
            self.assertTrue(any(b-a>3*arc.length for a,b,arc in candidates))
            a,b,_ = max(candidates,key=lambda c:c[1]-c[0])
            patches = water_edges.inlet_patches(old,trace,a,b)
            self.assertTrue(patches)
            self.assertGreater(patches[0][1],b)

    def test_an_enclosed_reach_of_water_does_not_change_sides(self):
        # A hairpin in the new shore crosses the old one four times.
        # Compare the change with the two complete land polygons.
        old = LineString([(0,0),(.12,0)])
        new = LineString([(0,0),(.02,.02),(.08,.02),(.08,-.01),(.06,-.01),
                          (.06,.01),(.04,.01),(.04,-.02),(.1,-.02),(.12,0)])
        def land(edge):
            return Polygon([*edge.coords,(.12,-.1),(0,-.1)])
        expected = land(old).symmetric_difference(land(new))
        self.assertTrue(water_edges.changed_area(old,new).equals(expected))

    def test_recover_separate_dry_islands_in_a_redrawn_bay(self):
        # The older survey joins two islands. Keep the channel the
        # finer survey shows between them and reject a clipped shore.
        bay = box(0,0,.06,.06)
        radar = box(.01,.01,.05,.05)
        a,b = box(.011,.011,.022,.049),box(.028,.011,.049,.049)
        frame = bay.buffer(.02)
        for land,count in [(a.union(b),2),(a,0),(frame,0)]:
            with patch('worldcover.coverage',return_value=(frame,frame.difference(land))):
                found = list(water_edges.bay_islands(None,bay,radar))
            self.assertEqual(len(found),count)
            if count:
                self.assertTrue(all(any(p.equals(q) for p in found) for q in (a,b)))

    def test_include_the_returning_arm_of_an_inlet(self):
        # The trace doubles back between the first two crossings.
        # Stopping at .08 would cut across the second arm.
        shore = LineString([(0,0),(.12,0)])
        trace = LineString([(.02,-.01),(.02,.02),(.08,.02),(.08,-.01),
                            (.06,-.01),(.06,.01),(.04,.01),(.04,-.02),
                            (.1,-.02),(.1,.01)])
        for source in (trace,trace.reverse()):
            (a,b,arc), = water_edges.inlet_patches(shore,source,.02,.08)
            self.assertAlmostEqual(a,.02)
            self.assertAlmostEqual(b,.1)
            self.assertTrue(arc.intersects(Point(.04,.01)))

    def test_shift_both_banks_past_an_old_bend(self):
        # The returning bank crosses the old outgoing bank twice. Both
        # crossings disappear only when the outgoing bank moves as well.
        shore = LineString([(0,0),(.10,0),(.10,.01),(0,.01)])
        trace = LineString([(.01,.002),(.02,0),(.04,-.01),(.07,-.01),(.08,0),
                            (.5,.002),(.5,.04),(.08,.01),(.06,-.004),
                            (.04,-.004),(.02,.01),(.01,.012)])
        for source in (trace,trace.reverse()):
            # The long upstream loop lies outside the matching reach.
            # The first dry approach starts at the leftmost crossing
            # of y=0 and runs to the north bank.
            a = .04-.02*.004/.014
            patches = water_edges.inlet_patches(shore,source,a,.19)
            self.assertEqual(len(patches),2)
            joined = LineString(sections.join(shore,patches))
            self.assertTrue(joined.is_simple)
            self.assertTrue(joined.covers(Point(.04,-.01)))
            self.assertTrue(joined.covers(Point(.04,-.004)))

    def test_no_partial_move_across_a_state_line(self):
        ring = list(box(0,0,100,100).exterior.coords)
        state = list(box(0,0,50,100).exterior.coords)
        group = {'coast':[ring],'india':[ring],'states':{'one':[state]}}
        left = LineString([(.02,.1),(.025,.08),(.04,.1)])
        right = LineString([(.06,.1),(.065,.08),(.08,.1)])
        water_edges.splice_plate(group,[left,right],[])
        self.assertEqual(group['coast'],[ring])
        self.assertEqual(group['india'],[ring])
        self.assertEqual(group['states']['one'],[state])

    def test_estuary_includes_islands_on_all_three_layers(self):
        old = list(box(0,0,100,100).exterior.coords)
        # Some coast records collapse to a single point after rounding.
        group = {'coast':[old,[(5,5)]],'india':[old],'states':{'one':[old]}}
        inlet = LineString([(.02,.1),(.025,.08),(.035,.08),(.04,.1)])
        island = box(.028,.085,.032,.091)
        water_edges.splice_plate(group,[inlet],[island])
        for layer in [group['coast'],group['india'],group['states']['one']]:
            mainland,restored = [Polygon(r) for r in layer if len(r)>2]
            self.assertTrue(restored.contains(Point(30,88)))
            self.assertTrue(mainland.disjoint(restored))

    def test_leave_a_disputed_state_boundary_alone(self):
        old = list(box(0,0,100,100).exterior.coords)
        group = {'coast':[old],'india':[old],'states':{'one':[old],'two':[old]}}
        inlet = LineString([(.02,.1),(.03,.08),(.04,.1)])
        water_edges.splice_plate(group,[inlet],[])
        self.assertEqual(group['coast'],[old])
        self.assertEqual(group['india'],[old])

    def test_only_remove_empty_retraces_from_lakes(self):
        collapsed = [(0,0),(1,0),(5,0),(0,0)]
        spur = [(0,0),(1,0),(1,1),(1,0),(1,-1),(0,-1),(0,0)]
        crossing = [(0,0),(1,1),(1,0),(0,1),(0,0)]
        repaired,review = water_edges.lake_outlines([collapsed,spur,crossing])
        self.assertTrue(Polygon(repaired).is_valid)
        self.assertTrue(Polygon(repaired).equals(box(0,-1,1,0)))
        self.assertEqual(review,crossing)

    def test_pin_the_bend_that_would_cut_a_channel_in_two(self):
        # The inside bank passes close to the outer corner. A rounded
        # stroke at (0,0) would cut across both arms of the channel.
        ring = [(0,0),(100,0),(100,8),(8,8),(8,100),(0,100),(0,0)]
        self.assertEqual(set(water_edges.bank_bends(ring)),{(0,0)})
        self.assertEqual(set(water_edges.bank_bends(ring[::-1])),{(0,0)})
        wide = [(0,0),(100,0),(100,32),(32,32),(32,100),(0,100),(0,0)]
        self.assertFalse(list(water_edges.bank_bends(wide)))

    def test_reconnect_a_single_inlet_along_the_surveyed_approach(self):
        # An old lake reaches the river at x=0. Its surveyed bank is
        # 500 chart units farther east. A source confirms the last bend.
        earlier = sections.grid(box(0,-.05,.04,.05).exterior)
        revised = box(.005,-.05,.04,.05)
        inlet = [(-5000,0),(-2000,0),(0,0)]
        course = LineString([(-.04,.001),(-.015,0),(-.002,-.001),(.006,.002)])
        rival = LineString([(-.04,-.001),(-.015,0),(-.002,.001),(.006,-.002)])
        def attempt(sources,extra=()):
            rings = [earlier.copy()]
            rivers = [inlet.copy(),*extra]
            pending = {0:(sections.grid(revised.exterior),revised,{(0,0)})}
            with patch('big_rivers.windows',return_value={}), \
                 patch('big_rivers.network',return_value=sources):
                water_edges.reconnect_banks(None,rings,rivers,pending,set())
            return rings[0],rivers[0]

        for source in (course,course.reverse()):
            shore,line = attempt([source])
            self.assertIn(line[-1],shore)
            self.assertEqual(line[-1][0],500)
            self.assertIn((-200,-100),line)
            self.assertEqual(line[:2],inlet[:2])
        # A short shore reach can continue the same stem.
        stub = [(0,0),(0,20)]
        with patch('big_rivers.windows',return_value={}), \
             patch('big_rivers.network',return_value=[course]):
            rings,rivers = [earlier.copy()],[inlet.copy(),stub.copy()]
            pending = {0:(sections.grid(revised.exterior),revised,set(stub))}
            water_edges.reconnect_banks(None,rings,rivers,pending,set())
            self.assertEqual(rivers[0][-1],rivers[1][0])
            self.assertIn(rivers[1][-1],rings[0])
        # The last stretch may occupy a separate survey record.
        with patch('big_rivers.windows',return_value={}), \
             patch('big_rivers.network',return_value=[course]):
            for fork in (False,True):
                last = [(0,0),(-1000,0)]
                rivers = [inlet[:2]+[last[-1]],last.copy()]
                if fork:
                    rivers.append([last[-1],(-900,500)])
                rings = [earlier.copy()]
                pending = {0:(sections.grid(revised.exterior),revised,{(0,0)})}
                water_edges.reconnect_banks(None,rings,rivers,pending,set())
                self.assertEqual(rivers[0][-1],rivers[1][-1])
                self.assertEqual(rivers[1][0][0],0 if fork else 500)
        crossing = LineString([(-.015,.04),(-.015,0),(.006,-.03)])
        for sources,extra in [([],[]),([crossing],[]),([course,rival],[]),
                              ([course],[[(0,0),(0,500)]]),
                              ([course],[[(-900,500),(-900,-500)]])]:
            self.assertEqual(attempt(sources,extra),(earlier,inlet))

    def test_all_inlets_must_follow_a_changed_bank(self):
        old = sections.grid(box(0,-.05,.04,.05).exterior)
        bank = box(.005,-.05,.04,.05)
        left,right = (0,-1000),(0,1000)
        originals = [[(-5000,-1000),left],[right,(-5000,1000)]]
        ways = [LineString([(-.04,y+.001),(-.015,y),(.006,y-.001)]) for y in (-.01,.01)]
        for available in (ways[:1],ways):
            rings,lines = [old.copy()],[q.copy() for q in originals]
            pending = {0:(sections.grid(bank.exterior),bank,{left,right})}
            with patch('big_rivers.windows',return_value={}), \
                 patch('big_rivers.network',return_value=available):
                water_edges.reconnect_banks(None,rings,lines,pending,set())
            if len(available)==1:
                self.assertEqual((rings,lines),([old],originals))
            else:
                for pt in (lines[0][-1],lines[1][0]):
                    self.assertIn(pt,rings[0])
                    self.assertEqual(pt[0],500)

    def test_follow_the_whole_road_only_with_independent_bank_evidence(self):
        # A road bends away from the old channel and back into it.
        # Both surveys put the river east of the entire road.
        road = LineString([(0,-.035),(-.004,0),(0,.035)])
        old = box(-.002,-.1,.002,.1)
        island = box(.0035,-.005,.0045,.005)
        surveyed = box(.003,-.1,.006,.1).difference(island)
        def attempt(radar,source=surveyed):
            with patch.object(survey,'radar_tiles',return_value=[]), \
                 patch.object(water_edges,'masks',return_value=(box(-1,-1,1,1),radar)):
                return water_edges.along_river(None,old,STRtree([road]),STRtree([source]),
                                               STRtree([]),set(),True)
        _,corrected = attempt(surveyed)
        self.assertTrue(corrected.disjoint(road))
        self.assertFalse(corrected.covers(island.centroid))
        self.assertTrue(corrected.covers(Point(.005,0)))
        self.assertIsNone(attempt(old))
        self.assertIsNone(attempt(surveyed,old))

    def test_open_water_under_a_bridge_but_keep_the_approach(self):
        # Radar sees the road as a solid strip between an inland body
        # and the sea. The satellite also sees a short dry approach.
        dry = box(-.1,-.002,.1,.1)
        lake = box(-.016,-.001,.01,.08).difference(box(-.01,-.001,.01,.002))
        gap = LineString([(-.03,0),(.03,0)])
        bridge = LineString([(-.01,0),(.01,0)])
        bounds = box(-.05,-.05,.05,.05)
        channel = box(-.01,-.05,.01,.05).union(box(-.016,.01,.011,.05))
        approach = box(-.016,-.001,-.01,.01)
        def plan(seen,coverage=bounds):
            return water_edges.bridge_opening(dry,lake,bridge,gap,coverage,seen)
        opened,land = plan(channel)
        self.assertTrue(opened.covers(bridge))
        self.assertTrue(land.covers(approach))
        self.assertIsNone(plan(channel.difference(box(-.05,.001,.05,.002))))
        self.assertIsNone(plan(channel,box(-.01,-.05,.05,.05)))

    def test_follow_the_route_to_a_hidden_bridge_at_the_end_of_a_gap(self):
        # The drawn mainland covers the west channel. A single deck
        # on the east would also fit a peninsula.
        route = LineString([(-.05,0),(.05,0)])
        gap = LineString([(-.009,0),(.02,0)])
        island = box(-.01,-.01,.01,.01)
        mask = island.union(box(-.06,-.03,-.02,.03)).union(box(.02,-.03,.06,.03))
        bounds = box(-.07,-.04,.07,.04)
        west = LineString([(-.021,0),(-.009,0)])
        east = LineString([(.009,0),(.021,0)])

        def evidence(decks,water=bounds.difference(mask),lines=(route,)):
            with patch('bridges.survey',return_value={'roads':STRtree(decks)}):
                return water_edges.island_bridges(None,gap,island,mask,water,STRtree(lines))

        self.assertIsNotNone(evidence([west,east]))
        self.assertIsNone(evidence([east]))
        self.assertIsNone(evidence([west,east],water=box(0,-.03,.05,.03)))
        self.assertIsNone(evidence([west,east],lines=[gap]))

        # Restore both the bank and the island in a single revision.
        # A second road on the old bank still blocks the cut.
        old = list(box(-60,-50,-9,50).exterior.coords)
        bank = LineString([(-.008,-.13),(-.009,-.024),(-.02,-.02),
                           (-.02,.02),(-.009,.024),(-.008,.13)])
        def redraw(extra=(),land=mask):
            group = dict(india=[old],coast=[old],states={'one':[old]})
            with patch('bridges.survey',return_value={'roads':STRtree([west,east])}), \
                 patch('worldcover.coverage',return_value=(bounds,bounds.difference(land))):
                water_edges.crossing_islands(None,group,[gap],bounds,land,STRtree([bank]),
                                             {'one':[box(-60,-50,60,50)]},STRtree([route,*extra]))
            return group
        revised = redraw()
        self.assertEqual(len(revised['coast']),2)
        self.assertEqual(revised['coast'],revised['india'])
        self.assertEqual(revised['coast'],revised['states']['one'])
        # A second island off the route lies inside the cut.
        nearby = box(-.017,.012,-.013,.016)
        self.assertEqual(len(redraw(land=mask.union(nearby))['coast']),3)
        self.assertEqual(redraw([LineString([(-.03,.008),(0,.008)])])['coast'],[old])

    def test_collapsed_bank_changes_no_land(self):
        chord = LineString([(.02,.05),(.03,.05)])
        self.assertTrue(water_edges.changed_area(chord,chord).is_empty)

    def test_restore_land_between_crossings_even_if_a_bank_clips_the_island(self):
        # A north-south track crosses two channels. The drawn bank
        # obscures the eastern tip of the intervening island.
        frame = box(-.1,-.1,.1,.1)
        body = box(-.012,-.004,.012,.004)
        bank = LineString([(.008,-.15),(.009,-.012),(.018,-.01),(.018,.01),(.009,.012),(.008,.15)])
        route = LineString([(0,-.02),(0,.02)])
        mainland = box(.009,-.05,.05,.05)
        shore = list(box(9,-50,50,50).exterior.coords)
        observed = frame.difference(body.union(mainland.difference(Polygon(list(bank.coords)[1:-1]))))

        def restore(mask=observed, protected=(), state='one', road=route):
            group = dict(india=[shore],coast=[shore],states={'one':[shore]})
            with patch('worldcover.coverage',return_value=(frame,mask)):
                water_edges.crossing_islands(None,group,[road],frame,body,STRtree([bank]),
                                             {state:[box(-15,-10,15,10)]},STRtree(protected))
            return group

        result = restore()
        self.assertEqual(len(result['coast']),2)
        self.assertEqual(result['coast'],result['india'])
        self.assertEqual(result['coast'],result['states']['one'])
        self.assertTrue(Polygon(result['india'][0]).disjoint(Polygon(result['india'][1])))
        for other in (restore(mask=frame),restore(state='other'),restore(protected=[Point(.015,0)]),
                      restore(road=LineString([(0,0),(0,.02)]))):
            self.assertEqual(other['coast'],[shore])

    def test_recover_a_dry_island_within_a_surveyed_state(self):
        # The plate and state boundaries are millidegrees. A new bank
        # leaves room for an island outside the original mainland.
        old = list(box(0,0,40,100).exterior.coords)
        coast = {'coast':[old],'india':[old],'states':{'one':[old]}}
        island = box(.05,.04,.06,.05)
        channel = box(.04,.03,.08,.07).difference(island)
        radar = box(0,0,.1,.1)
        recovered, = water_edges.channel_islands(channel,radar,channel)
        self.assertTrue(recovered.equals(island))
        self.assertEqual(water_edges.channel_islands(channel,radar,radar),[])
        self.assertEqual(water_edges.channel_islands(channel,channel,channel),[])
        borders = {'one':[box(0,0,70,100)]}
        water_edges.add_islands(coast,borders,[island,box(.01,.01,.02,.02),box(.08,.08,.09,.09)])
        for layer in (coast['coast'],coast['india'],coast['states']['one']):
            self.assertEqual(len(layer),2)
            self.assertTrue(Polygon(layer[-1]).equals(box(50,40,60,50)))

    def test_widen_a_channel_only_along_a_continuously_wet_deck(self):
        dry = box(-.1,-.1,.1,.1)
        radar = box(-.002,-.08,.002,.08)
        deck = LineString([(-.005,0),(.005,0)])
        road = LineString([(-.03,0),(.03,0)])
        coverage = box(-.05,-.05,.05,.05)
        observed = box(-.004,-.01,.004,.01).union(radar)
        def plan(water):
            return water_edges.bridge_opening(dry,radar,deck,road,coverage,water)
        widened,land = plan(observed)
        self.assertTrue(radar.union(widened).equals(observed))
        self.assertTrue(land.is_empty)
        self.assertIsNone(plan(observed.difference(box(-.0001,-.01,.0001,.01))))
        self.assertIsNone(plan(box(-.004,-.05,.004,.05)))

    def test_bank_repairs_are_independent_of_road_order(self):
        # The surveyed road and its simplified version disagree on
        # where the road enters and leaves the old river channel.
        routes = [LineString([(.0008,-.012),(x,-.006),(-.004,0),(x,.006),(.0008,.012)])
                  for x in (0,.0006)]
        original = box(-.001,-.08,.001,.08)
        moved = box(.002,-.08,.004,.08)
        def draw(lines):
            rings = [sections.grid(original.exterior)]
            with patch('big_rivers.banks',return_value=STRtree([moved])), \
                 patch('worldcover.water',return_value=(box(-1,-1,1,1),moved)):
                water_edges.refine_banks(None,rings,{},lines,STRtree([]),set(),False)
            return sections.polygon(rings[0])
        revised = draw(routes)
        self.assertLess(revised.symmetric_difference(moved).area,original.symmetric_difference(moved).area)
        self.assertEqual(revised,draw(routes[::-1]))

    def test_isolated_short_crossing_needs_a_confirmed_parallel_channel(self):
        # A bend puts 450 m of road in the old river. The alternative
        # course has to appear in both surveys before we move either bank.
        old = box(-.001,-.08,.001,.08)
        river = box(.002,-.08,.004,.08)
        road = LineString([(-.004,-.008),(0,0),(-.004,.008)])
        def draw(banks,water):
            rings = [sections.grid(old.exterior)]
            with patch('big_rivers.banks',return_value=STRtree([banks])), \
                 patch('worldcover.water',return_value=(box(-1,-1,1,1),water)):
                water_edges.refine_banks(None,rings,{},[road],STRtree([]),set(),False)
            return sections.polygon(rings[0])
        revised = draw(river,river)
        self.assertTrue(revised.disjoint(road))
        self.assertTrue(revised.covers(Point(.003,0)))
        for banks,water in [(river,old),(old,river),(river,Polygon()),(Polygon(),river)]:
            self.assertEqual(draw(banks,water),old)

    def test_follow_a_displaced_reach_until_both_banks_rejoin(self):
        # The road is only 650 m long, but the displaced channel runs
        # for several kilometres. Both banks agree beyond the bends.
        original = box(-.001,-.08,.001,.08)
        centre = LineString([(0,-.08),(0,-.029),(.008,-.024),
                             (.008,.024),(0,.029),(0,.08)])
        river = centre.buffer(.001,cap_style='flat')
        road = LineString([(0,-.003),(0,.003)])
        extent = box(-.05,-.05,.05,.05)
        def repair(coverage):
            rings = [sections.grid(original.exterior)]
            with patch('big_rivers.banks',return_value=STRtree([river])), \
                 patch('worldcover.water',return_value=(coverage,river)):
                water_edges.refine_banks(None,rings,{},[road],STRtree([]),set(),False)
            return sections.polygon(rings[0])
        new = repair(extent)
        self.assertTrue(new.disjoint(road))
        self.assertTrue(new.covers(centre))
        self.assertTrue(new.symmetric_difference(original).within(extent))
        # A short window cannot verify the joins at the ends.
        self.assertEqual(repair(box(-.02,-.02,.02,.02)),original)

    def test_one_bank_can_retreat_without_moving_the_opposite_shore(self):
        # A road runs through a spurious bulge. Both surveys put the
        # bank between the road and the island in midstream.
        river = box(-.002,-.08,.002,.08)
        island = box(-.001,-.001,.001,.001)
        old = river.union(box(.001,-.003,.005,.003)).difference(island)
        road = LineString([(.004,-.004),(.004,.004)])
        bank = Polygon([(-.002,-.08),(.002,-.08),(.002,-.006),(.0015,0),
                        (.002,.006),(.002,.08),(-.002,.08)]).difference(island)
        gap = road.intersection(old)
        def repair(seen=bank,streams=(),pins=()):
            with patch('worldcover.water',return_value=(box(-1,-1,1,1),seen)):
                return water_edges.confirm_banks(None,old,gap,STRtree([bank]),set(pins),
                                                 STRtree([]),STRtree([road]),STRtree(streams),extended=True)
        _,_,new = repair()
        self.assertTrue(new.disjoint(road))
        self.assertEqual(new.interiors[0],old.interiors[0])
        self.assertEqual(new.bounds,river.bounds)
        self.assertIsNone(repair(seen=old))
        self.assertIsNone(repair(seen=box(.02,0,.03,.01)))
        self.assertIsNone(repair(streams=[LineString([(.006,0),(.005,0)])]))
        self.assertIsNone(repair(pins=[(500,300)]))

    def test_do_not_cut_a_river_short_to_uncover_a_road(self):
        # A different course crosses both banks near the old mouth.
        # The short tie between them would amputate the last kilometre.
        old = box(-.001,-.06,.001,.012)
        bend = box(-.02,0,.02,.002)
        gap = LineString([(-.001,.009),(.001,.009)])
        with patch('worldcover.water',return_value=(box(-1,-1,1,1),bend)):
            self.assertIsNone(water_edges.confirm_banks(
                None,old,gap,STRtree([bend]),set(),STRtree([]),STRtree([gap]),STRtree([]),
                extended=True))

    def test_repeated_road_crossings_need_two_sources(self):
        # An intermittent overlap adds up to more than a kilometre, but
        # neither section alone would trigger the long crossing check.
        road = LineString([(0,-.012),(0,-.006),(-.004,0),(0,.006),(0,.012)])
        roads = STRtree([road])
        original = box(-.001,-.08,.001,.08)
        moved = box(.002,-.08,.004,.08)
        gaps = list(water_edges.short_crossings(original,roads))
        self.assertEqual(len(gaps),2)
        extent = box(-1,-1,1,1)
        def repair(banks,seen):
            with patch('worldcover.water',return_value=(extent,seen)):
                return water_edges.confirm_banks(None,original,gaps[0],STRtree([banks]),
                                                 set(),STRtree([]),roads,STRtree([]))
        self.assertIsNone(repair(moved,original))
        self.assertIsNone(repair(original,moved))
        self.assertIsNone(repair(moved,box(.01,-.08,.015,.08)))
        _,_,revised = repair(moved,moved)
        self.assertTrue(revised.disjoint(gaps[0]))
        self.assertTrue(revised.contains(Point(.003,-.008)))

    def test_bank_transition_cannot_create_a_shorter_false_crossing(self):
        original = box(-.001,-.02,.001,.02)
        surveyed = box(.003,-.02,.005,.02)
        # A taper in the proposed bank reaches a road beyond the
        # surveyed river. The road it would uncover is much longer.
        taper = surveyed.union(box(.002,-.001,.004,.001))
        gap = LineString([(0,-.01),(0,.01)])
        spur = LineString([(.0025,-.005),(.0025,.005)])
        option = gap.length-spur.intersection(taper).length,sections.grid(taper.exterior),taper
        with patch.object(water_edges,'bank_options',return_value=[option]), \
             patch('worldcover.water',return_value=(box(-1,-1,1,1),surveyed)):
            def plan(routes):
                return water_edges.confirm_banks(None,original,gap,STRtree([surveyed]),set(),
                                                 STRtree([]),STRtree(routes),STRtree([]))
            self.assertIsNotNone(plan([gap]))
            self.assertIsNone(plan([gap,spur]))

    def test_move_both_banks_and_keep_true_crossings(self):
        # A road follows the old channel for 2 km. The second survey
        # places the channel just east of the road.
        road = LineString([(0,-.01),(0,.01)])
        original = sections.grid(box(-.001,-.08,.001,.08).exterior)
        moved = box(.002,-.08,.004,.08)
        def draw(water,towns=(),banks=(),pins=()):
            rings = [original]
            with patch('big_rivers.banks',return_value=STRtree(banks)), \
                 patch('worldcover.water',return_value=(None,Polygon())), \
                 patch.object(survey,'radar_tiles',return_value=[]), \
                 patch.object(water_edges,'masks',return_value=(box(-1,-1,1,1),water)):
                water_edges.refine_banks(None,rings,{},[road],STRtree(towns),set(pins),False)
            return sections.polygon(rings[0])
        revised = draw(moved)
        self.assertTrue(revised.disjoint(road))
        self.assertTrue(revised.contains(Point(.003,0)))
        for other in [Polygon(),sections.polygon(original),moved.union(box(-.004,-.08,-.003,.08))]:
            self.assertEqual(draw(other),sections.polygon(original))
        self.assertEqual(draw(moved,[Point(.003,0)]),sections.polygon(original))
        # An absent radar channel does not prove the road is on dry land.
        # A complete bank survey can establish the river's actual course.
        self.assertEqual(draw(Polygon(),banks=[moved]),revised)
        self.assertEqual(draw(Polygon(),banks=[moved],towns=[Point(.003,0)]),sections.polygon(original))
        split = moved.difference(box(.0022,-.006,.0038,.006))
        self.assertEqual(draw(Polygon(),banks=[split]),sections.polygon(original))

    def test_side_contact_cannot_leave_the_old_tip_as_a_spur(self):
        # The survey crosses the east bank twice, leaving the southern
        # end of the old river intact if we take that pair of crossings.
        old = box(-.001,.04,.001,.20)
        side = box(0,.078,.003,.082)
        cuts = water_edges.outer_banks(old,side,Point(0,0).buffer(.10))
        self.assertEqual(list(cuts),[])

    def test_join_fragments_only_where_one_survey_spans_both_pairs_of_banks(self):
        # Two fragments touch at the road. Farther north a third piece
        # resumes after a gap. The surveyed river bypasses the road.
        south = Polygon([(0,0),(-.001,-.01),(-.001,-.2),(.001,-.2),(.001,-.01)])
        middle = Polygon([(0,0),(-.001,.01),(-.001,.025),(.001,.025),(.001,.01)])
        north = box(-.001,.04,.001,.2)
        road = LineString([(0,-.02),(0,.02)])
        # Both pairs of banks cross where the surveyed channel narrows.
        side = [(.0005,-.11),(.0015,-.06),(.0015,-.04),(.005,-.025),
                (.005,.03),(.0015,.05),(.0015,.06),(.0005,.11)]
        other = [(-x,y) if x<.005 else (.003,y) for x,y in side]
        source = Polygon(side+other[::-1])
        def draw(banks,towns=()):
            rings = [sections.grid(p.exterior) for p in (middle,north,south)]
            scales = [90,40,35]
            with patch('big_rivers.banks',return_value=STRtree(banks)), \
                 patch('worldcover.water',return_value=(None,Polygon())), \
                 patch.object(survey,'radar_tiles',return_value=[]), \
                 patch.object(water_edges,'masks',return_value=(None,Polygon())):
                water_edges.refine_banks(None,rings,{},[road],STRtree(towns),set(),False,
                                         scales=scales)
            return list(map(sections.polygon,rings)),scales

        for survey_body in (source,source.reverse()):
            (joined,),scales = draw([survey_body])
            self.assertEqual(scales,[35])
            self.assertTrue(joined.is_valid and joined.disjoint(road))
            for y in (-.19,.19):
                self.assertTrue(joined.contains(Point(0,y)))
        self.assertEqual(len(draw([source],[Point(.004,0)])[0]),3)
        self.assertEqual(len(draw([source,source])[0]),3)
        self.assertEqual(len(draw([source.intersection(box(-1,-1,1,.035))])[0]),3)

    def test_water_pixels_can_restore_banks_but_cannot_erase_an_island(self):
        road = LineString([(0,-.009),(0,.009)])
        original = box(-.001,-.1,.001,.1)
        moved = box(.002,-.1,.004,.1)
        # The survey and satellite agree on the course. Their opposite
        # banks need not agree to the nearest pixel.
        banks = STRtree([box(.0025,-.1,.0045,.1)])
        def attempt(water,source=banks):
            with patch('worldcover.water',return_value=(box(-1,-1,1,1),water)):
                return water_edges.satellite_banks(None,original,road,source,
                                                   set(),STRtree([]),STRtree([road]))
        _,updated = attempt(moved)
        self.assertTrue(updated.disjoint(road))
        self.assertIsNone(attempt(original))
        self.assertIsNone(attempt(moved,STRtree([])))
        self.assertIsNone(attempt(moved,STRtree([original])))
        island = box(.0025,-.005,.0035,.005)
        self.assertIsNone(attempt(moved.difference(island)))
        channel = moved.difference(island)
        _,revised = attempt(channel,STRtree([channel]))
        self.assertEqual(len(revised.interiors),1)
        self.assertFalse(revised.covers(island.centroid))

    def test_follow_a_surveyed_estuary_through_to_the_coast(self):
        # A broad mouth follows the road in the old drawing. On the
        # survey the road crosses a narrow channel just once.
        shore = box(-1,0,1,1)
        river = box(-.0005,-.01,.0005,.1)
        old = Polygon([(0,.025),(-.002,.015),(-.002,.006),
                       (-.01,.005),(-.01,0),(.002,0),(.002,.015)])
        road = LineString([(-.03,.003),(.01,.003)])
        tip = (0,2500)
        def attempt(*sources,land=(),pins=(tip,)):
            return water_edges.estuary_banks(old,road.intersection(old),STRtree(sources),
                                             shore,set(pins),STRtree(land),STRtree([road]))
        for source in (river,river.reverse()):
            ring,bank = attempt(source)
            self.assertIn(tip,ring)
            self.assertAlmostEqual(bank.intersection(road).length,.001)
            self.assertAlmostEqual(bank.intersection(shore.boundary).length,.001)
        unrelated = box(.005,-.01,.006,.1)
        self.assertIsNone(attempt(unrelated))
        self.assertIsNone(attempt(river,river))
        self.assertIsNone(attempt(river.intersection(box(-1,.001,1,1))))
        self.assertIsNone(attempt(river,pins=(tip,(-1000,500))))

    def test_recover_an_island_joined_to_the_mainland_by_the_old_outline(self):
        # A spur of the old mainland includes both the bridge and island.
        # Most of the island is in the spur. The surveyed tip extends beyond it.
        spur = box(0,-.02,.16,.02)
        shore = LineString([(0,-.02),(0,.02)])
        island = box(.02,-.01,.17,.01)
        rail = LineString([(-.1,0),(.08,0)])
        road = LineString([(-.1,.001),(.15,.001)])
        def attempt(routes=(rail,road),ends=(),pieces=(island,)):
            return water_edges.bridged_island(spur,shore,STRtree(pieces),STRtree(routes),
                                               STRtree(ends),STRtree([box(-1,-1,.16,1)]))
        self.assertEqual(attempt(),island)
        self.assertIsNone(attempt(ends=[Point(.01,.001)]))
        self.assertIsNone(attempt(routes=[rail,LineString([(-.1,.001),(.01,.001)])]))
        self.assertIsNone(attempt(pieces=[island,box(.007,0,.009,.008)]))

    def test_short_crossings_need_dry_land_across_the_whole_gap(self):
        old = list(box(0,0,100,100).exterior.coords)
        # The route projects about 400 m beyond the old coast. Only
        # the first survey places the entire extension safely inland.
        route = LineString([(.05,.08),(.05,.104)])
        for height in (.11,.1041,.102):
            trace = LineString([(.02,.02),(.02,.09),(.03,height),(.07,height),(.08,.09),(.08,.02)])
            land = box(0,0,.1,.1).union(Polygon(trace.coords))
            group = {'coast':[old],'india':[old],'states':{'one':[old]}}
            with patch.object(survey,'radar_tiles',return_value=['tile']), \
                 patch.object(survey,'tile',return_value=land), \
                 patch.object(survey,'shore_parts',return_value=STRtree([trace])), \
                 patch.object(water_edges,'masks',return_value=(None,Polygon())):
                water_edges.plate_shores(None,group,[route],[],True)
            self.assertEqual(Polygon(group['india'][0]).contains(Point(50,104)),height==.11)

    def test_shift_a_mouth_only_with_one_continuous_wet_course(self):
        # The original tip is a kilometre inland on a more detailed
        # coast. A measured river crosses the drawing upstream and
        # follows the observed water to the new shoreline.
        old = LineString([(-.04,0),(0,0)])
        shore = LineString([(.01,-.1),(.01,.1)])
        river = LineString([(-.04,-.001),(-.01,0),(.003,.002),(.0105,.002)])
        def match(*ways,water=None,other=()):
            return water_edges.surveyed_mouth(old,shore,ways,
                river.buffer(.0004) if water is None else water,STRtree(other))
        for course in (river,river.reverse()):
            path,edge = match(course)
            self.assertIn(path.coords[-1],edge.coords)
            self.assertEqual(path.coords[0],old.coords[0])
            self.assertTrue(river.buffer(.0004).covers(LineString(path.coords[1:])))
        self.assertIsNone(match(river,river))
        self.assertIsNone(match(river,water=box(-.1,-.1,0,.1)))
        self.assertIsNone(match(river,other=[LineString([(-.005,0),(-.005,.01)])]))
        self.assertIsNone(match(LineString([(-.04,.0001),(.012,.001)])))

    def test_a_rounded_tip_just_inland_can_reach_the_revised_shore(self):
        # The chart stores millidegrees. The survey gives degrees.
        # Keep both the terminal vertex and the original junction precision.
        old = [(0,0),(-23.1234,0),(-40,0)]
        previous = LineString([(.0004,-.1),(.0004,.1)])
        shore = LineString([(.01,-.1),(.01,.1)])
        river = LineString([(-.04,-.001),(-.01,0),(.003,.002),(.0105,.002)])
        data = [{'geometry':[dict(lon=x,lat=y) for x,y in river.coords]}]
        with patch('openstreetmap.fetch',return_value=data), \
             patch('worldcover.window',return_value=(None,river.buffer(.0004))):
            edge,original,new = water_edges.plate_outlet(None,[old],0,previous,shore,box(.0004,-.1,.01,.1))
        self.assertEqual(new[-2:],old[-2:])
        self.assertEqual(new[0],(10,2))
        self.assertIn(new[0],[(round(x*10000)/10,round(y*10000)/10) for x,y in edge.coords])
        self.assertIs(original,old)

    def test_rounding_at_a_bend_cannot_allow_a_second_mouth(self):
        # The rounded bend cuts across the shore and returns just
        # before the final contact. Keep only the first intersection.
        course = [(-20,0),(.1,.8),(-.3,.9),(0,1)]
        shore = LineString([(0,-.01),(0,.001),(0,.01)])
        edge,points = water_edges.first_contact(course,shore)
        self.assertEqual(points,[(-20,0),(0,.8)])
        self.assertIn((0,.0008),edge.coords)
        course[1] = (.1,-5)
        self.assertIsNone(water_edges.first_contact(course,shore))
