"""Exercise the shared geography review on small, invented drawings."""
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shapely import LineString, Polygon, STRtree, box

import bridges
import geography as geo


def rings(*polygons):
    return geo.shapes([list(p.exterior.coords) for p in polygons])


class Geography(unittest.TestCase):
    def test_river_outside_land_even_when_it_has_an_outlet(self):
        # The first stroke reaches an island after crossing open sea.
        # A second ends offshore. Ignore a rounding nick and a lake.
        land = [list(p.exterior.coords) for p in (box(0,0,1,1),box(1.01,0,2,1))]
        data = dict(land=land,home=land,lakes=[list(box(.1,.2,.3,.7).exterior.coords)],
                    rivers=[[(.2,.5),(1.5,.5)],[(.2,.3),(-.01,.3)],
                            [(.2,.8),(-.0001,.8)],[(.2,.4),(.6,.4)]],
                    routes={},issues=[])
        geo.analyse(data)
        span,end = data['issues']
        self.assertEqual((span['kind'],end['kind']),('offshore span','offshore end'))
        self.assertEqual(span['path'],[(1,.5),(1.01,.5)])
        self.assertAlmostEqual(end['xy'][0],-.005)
        self.assertNotIn('crossing',end)  # Never request bridge data for rivers.
        self.assertIn('w001n00',geo.missing_tiles(data['issues'],{}))

    def test_find_a_missing_reach_even_when_both_ends_have_other_outlets(self):
        land = [list(box(0,0,1,1).exterior.coords)]
        data = dict(land=land,home=land,lakes=[],rivers=[[(0,.5),(.49,.5)],[(.51,.5),(1,.5)]],
                    routes={},issues=[])
        layers = geo.analyse(data)
        self.assertFalse(data['issues'])
        wet = box(0,.49,1,.51)
        def gaps(water):
            with patch('worldcover.coverage',return_value=(wet,water)):
                return list(geo.surveyed_river_gaps(None,layers,.001,False))
        gap, = gaps(wet)
        self.assertEqual(gap['path'],[(.49,.5),(.51,.5)])
        self.assertEqual(gap['region'],'home')
        self.assertFalse(gaps(wet.difference(box(.498,0,.502,1))))
        layers['lakes'] = rings(wet)
        self.assertFalse(gaps(wet))

    def test_clip_a_diagonal_at_the_actual_shore(self):
        # Subtracting the rounded land portion from the original line
        # can spuriously report the entire oblique segment as offshore.
        route = LineString([(0,0),(5,3)])
        land = rings(box(-1,-1,2,4))
        (kind,path), = geo.crossings(route,land,rings())
        self.assertEqual(kind,'open water')
        self.assertAlmostEqual(path[0][0],2)
        self.assertAlmostEqual(path[0][1],1.2)

    def test_inland_island_and_shared_boundary(self):
        land = rings(box(0,0,5,10),box(5,0,10,10))
        lakes = rings(box(1,1,9,9),box(4,4,6,6))
        parts = list(geo.crossings(LineString([(0,5),(10,5)]),land,lakes))
        self.assertEqual(sorted((k,round(LineString(p).length)) for k,p in parts),
                         [('inland water',3),('inland water',3)])

    def test_local_crossing_includes_spans_over_water_but_not_a_flyover(self):
        # The fork is wholly offshore. A different road crosses it
        # without a common endpoint and the railway shares no road link.
        rows = [dict(mode='roads',kind='open water',region='home',path=[(0,0),(1,0)]),
                dict(mode='roads',kind='open water',region='surroundings',path=[(2,0),(3,0)]),
                dict(mode='roads',kind='open water',region='surroundings',path=[(1,0),(2,0)]),
                dict(mode='roads',kind='open water',region='surroundings',path=[(2,0),(2,1)]),
                dict(mode='roads',kind='open water',region='surroundings',path=[(1.5,-1),(1.5,1)]),
                dict(mode='railways',kind='open water',region='surroundings',path=[(1,0),(1,1)])]
        geo.join_crossings(rows)
        self.assertEqual([r['region'] for r in rows],['home']*4+['surroundings']*2)
        self.assertEqual(len({r['crossing'] for r in rows}),3)

    def test_bridge_review_runs_without_network_or_cached_decks(self):
        rows = [dict(crossing=1,path=[(0,0),(.003,0)])]
        with tempfile.TemporaryDirectory() as tmp, patch('subprocess.check_output') as download:
            decks = bridges.decks(Path(tmp),rows)
            download.assert_not_called()
            self.assertIsNone(bridges.match(LineString(rows[0]['path']),decks['roads']))

    def test_bridge_cache_survives_changes_to_other_crossings(self):
        a = dict(crossing=1,path=[(0,0),(.003,0)])
        b = dict(crossing=2,path=[(1,0),(1.003,0)])
        bridge = dict(id=1,tags=dict(highway='primary'),
                      geometry=[dict(lon=x,lat=y) for x,y in b['path']])
        with tempfile.TemporaryDirectory() as tmp:
            with patch('openstreetmap.fetch',return_value=[bridge]):
                bridges.decks(Path(tmp),[a,b],fetch=True)
            with patch('subprocess.check_output') as download:
                decks = bridges.decks(Path(tmp),[b])
                self.assertIsNotNone(bridges.match(LineString(b['path']),decks['roads']))
                self.assertIsNone(bridges.match(LineString(b['path']),decks['railways']))
                download.assert_not_called()

    def test_bridge_must_follow_the_route(self):
        route = LineString([(0,0),(.003,0)])
        # A transverse bridge passes the midpoint, and a short bridge
        # at one end cannot account for the whole crossing.
        for bridge in [LineString([(.0015,-.01),(.0015,.01)]),
                       LineString([(0,0),(.0006,0)]),LineString([(-.001,0),(-.0001,0)])]:
            self.assertIsNone(bridges.match(route,STRtree([bridge])))
        span = LineString([(.0027,.0001),(0,.0001)])
        overlap,trace = bridges.match(route,STRtree([span]))
        self.assertEqual(overlap,90)
        self.assertEqual(trace,span)

    def test_grouping_stops_at_the_review_radius(self):
        # Adjacent marks are 2.2 km apart at the equator. The third
        # should start a new area even though it is close to the second.
        rows = [dict(region='home',kind='near',mode='roads',metres=50,xy=(x,0))
                for x in (0,.02,.04)]
        rows.append(dict(rows[0],region='surroundings'))
        self.assertEqual([len(g) for g in geo.groups(rows)],[2,1,1])
        self.assertAlmostEqual(geo.distance((0,60),(1,60)),geo.distance((0,0),(1,0))/2)

    def test_compare_only_complete_survey_coverage(self):
        tiles = {'west':box(0,0,1,1),'east':box(1,0,2,1)}
        issue = dict(mode='railways',kind='open water',path=[(.5,.4),(1.5,.4)])
        def tile(folder,name,code):
            return tiles[name] if code=='BA040' else geo.Polygon()
        with patch.object(geo.survey,'tile',tile):
            geo.compare(issue,{'west':tiles['west']},None)
            self.assertNotIn('survey',issue)
            geo.compare(issue,tiles,None)
            self.assertEqual(issue['survey'],'100% on land')

    def test_find_hidden_crossings_on_both_sides_of_a_tile_seam(self):
        # Neither tile alone shows a kilometre. The existing lake on
        # the right and the foreign part of the road are out of scope.
        tiles = {'west':box(0,0,1,1),'east':box(1,0,2,1)}
        land = box(.5,0,1.02,1)
        lake = box(1.006,0,1.008,1)
        lines = [LineString([(.98,y),(1.1,y)]) for y in (.2,.5)]
        layers = dict(home=rings(land),land=rings(box(0,0,2,1)),lakes=rings(lake),
                      roads=STRtree(lines[:1]),railways=STRtree(lines[1:]))
        def tile(folder,name,code):
            wet = box(.994,0,1.009,1).union(box(1.03,0,1.06,1)).intersection(tiles[name])
            if code=='BA040':
                return tiles[name]
            return wet
        with patch.object(geo.survey,'tile',tile):
            routes = list(geo.home_routes(layers))
            rows = list(geo.surveyed_routes(routes,tiles,None))
            self.assertFalse(list(geo.surveyed_routes(routes,{'west':tiles['west']},None)))
        self.assertEqual([row['mode'] for row in rows],['roads','railways'])
        for row in rows:
            self.assertEqual(row['kind'],'survey crossing')
            self.assertEqual(row['metres'],1334)
            self.assertAlmostEqual(row['xy'][0],1)
            self.assertAlmostEqual(row['path'][-1][0],1.006)
        geo.join_crossings(rows)
        self.assertNotEqual(rows[0]['crossing'],rows[1]['crossing'])

    def test_do_not_turn_a_road_along_a_bank_into_a_water_crossing(self):
        tile = box(0,0,1,1)
        routes = [('roads',LineString([(.1,.5),(.9,.5)]))]
        with patch('survey.tile',side_effect=lambda f,n,k:tile if k=='BA040' else box(.2,.5,.8,.8)):
            self.assertFalse(list(geo.surveyed_routes(routes,{'west':tile},None)))

    def test_a_second_survey_requires_complete_local_coverage(self):
        path = [(1.09,1.02),(1.11,1.02)]
        row = dict(mode='roads',kind='survey crossing',path=path)
        with tempfile.TemporaryDirectory() as tmp, patch('worldcover.window') as load:
            geo.route_water(row,Path(tmp),False)
            load.assert_not_called()
            self.assertNotIn('waterMetres',row)
            load.return_value = (box(1,1,1.1,1.1),box(1,1,1.1,1.1))
            geo.route_water(row,Path(tmp),True)
            self.assertNotIn('waterMetres',row)
            load.return_value = (box(1,1,1.2,1.1),box(1,1,1.1,1.1))
            geo.route_water(row,Path(tmp),True)
            self.assertEqual(row['waterMetres'],1112)

    def test_check_short_drawn_crossings_using_the_cached_satellite_window(self):
        # The build centred a window on the crossing. Neither standard
        # tile straddling the seam is in the offline gallery's cache.
        path = [(1.099,1.02),(1.101,1.02)]
        with tempfile.TemporaryDirectory() as tmp, patch('worldcover.window') as load:
            folder = Path(tmp)
            file = geo.worldcover.window_file(folder,1.1,1.02)
            file.parent.mkdir()
            file.touch()
            for mode,kind in [('roads','inland water'),('railways','open water')]:
                row = dict(mode=mode,kind=kind,path=path)
                load.return_value = (box(1,1,1.1,1.1),box(1,1,1.1,1.1))
                geo.route_water(row,folder,False)
                self.assertNotIn('waterMetres',row)
                load.return_value = (box(1,1,1.2,1.1),box(1,1,1.1,1.1))
                geo.route_water(row,folder,False)
                self.assertEqual(row['waterMetres'],111)
                load.return_value = (box(1,1,1.2,1.1),box(1,1,1.05,1.1))
                geo.route_water(row,folder,False)
                self.assertEqual(row['waterMetres'],0)

    def test_places_on_drawn_land_can_still_be_in_surveyed_water(self):
        tiles = {'west':box(0,0,1,1),'east':box(1,0,2,1)}
        def tile(folder,name,code):
            # A bay crosses the seam. A small island lies in the lake.
            water = {'BA040':box(.9,.1,1.1,.9),
                     'BH080':box(.1,.1,.4,.4).difference(box(.2,.2,.3,.3)),
                     'BH140':box(.5,.1,.6,.9)}[code].intersection(tiles[name])
            return tiles[name].difference(water) if code=='BA040' else water

        places = [('Bay',1,.5,'town'),('Island',.25,.25,'town'),('Lake',.15,.3,'town'),
                  ('Fort',.55,.4,'monument'),('Unsurveyed',3,.5,'town'),('Hill',.95,.5,'mountain'),
                  ('Reported',.95,.4,'town'),('Dry',.7,.5,'town')]
        issues = [dict(mode='places',name='Reported',type='town',xy=(.95,.4))]
        with patch.object(geo.survey,'tile',tile):
            rows = list(geo.surveyed_places(places,issues,tiles,None))
            west = list(geo.surveyed_places(places,issues,{'west':tiles['west']},None))
        self.assertCountEqual([r['name'] for r in rows],['Bay','Lake','Fort','Hill'])
        self.assertCountEqual([r['name'] for r in west],['Lake','Fort','Hill'])
        self.assertAlmostEqual(next(r['metres'] for r in rows if r['name']=='Bay'),11119,delta=2)

    def test_cover_a_missing_radar_tile_with_satellite_water(self):
        # The western tile exists. Check only the unsurveyed eastern
        # town. A partial satellite window cannot establish its setting.
        places = [('West',.4,.5,'town'),('East',1.4,.5,'town')]
        tiles = {'e000n00e':box(0,0,1,1)}
        water = box(1.399,.49,1.41,.51)
        def check(bounds):
            with patch.object(geo.survey,'water_hits',return_value=[]), \
                 patch('worldcover.coverage',return_value=(bounds,water)) as cover:
                rows = list(geo.surveyed_places(places,[],tiles,None,missing={'e001n00'}))
                cover.assert_called_once()
                self.assertFalse(cover.call_args.kwargs['fetch'])
            return rows
        row, = check(box(1,0,2,1))
        self.assertEqual((row['name'],row['kind']),('East','satellite water'))
        self.assertAlmostEqual(row['metres'],111,delta=1)
        self.assertFalse(check(box(1.4,0,2,1)))

    def test_offer_a_linked_town_only_with_independent_land_and_water_evidence(self):
        # Natural Earth marks the town in a bay. Its GeoNames ID points
        # just inland. A second, nearer namesake has a different ID.
        old,new = (.2,.1),(.23,.1)
        issue = dict(name='Port',type='town',mode='places',survey='water',xy=old,occurrence=[90,40,100])
        records = ['12\tPort\tPort\t\t.1\t.22\tP', '23\tPort\tPort\t\t.1\t.23\tP']
        links = geo.town_links.match([(old,'23')],records)
        self.assertEqual(links[old][:2],('23',new))
        self.assertFalse(geo.town_links.match([(old,'23'),(old,'12')],records))
        frame = box(0,0,1,1)
        water = box(0,0,.21,1)
        layers = dict(land=rings(frame),lakes=rings())
        tiles = {'e000n00a':frame}

        def check(shore=water,history=bytes(25),**changes):
            row = {**issue,**changes}
            with patch.object(geo.survey,'tile',side_effect=lambda f,n,c: frame.difference(water) if c=='BA040' else Polygon()), \
                 patch('worldcover.coverage',return_value=(frame,shore)), \
                 patch('global_water.occurrence',return_value=history):
                geo.town_alternative(row,links,layers,tiles,None,False)
            return row.get('alternative')

        self.assertEqual(check(),('23',new))
        self.assertIsNone(check(name='East Port'))
        self.assertIsNone(check(type='monument'))
        self.assertIsNone(check(type='historic post town'))
        self.assertIsNone(check(shore=Polygon()))
        self.assertIsNone(check(shore=frame))
        self.assertIsNone(check(occurrence=[0,0,90]))
        self.assertIsNone(check(history=b''))
        self.assertIsNone(check(history=bytes([98]*25)))
        layers['lakes'] = rings(box(.22,0,.24,1))
        self.assertIsNone(check())

    def test_point_evidence_keeps_disagreement_and_distinguishes_missing_coverage(self):
        place = dict(mode='places', xy=(1,2), survey='land')
        with tempfile.TemporaryDirectory() as tmp, patch('worldcover.coverage') as cover:
            folder = Path(tmp)
            # A window ending just short of the marker tells us nothing.
            cover.return_value = box(0,0,.999,3), Polygon()
            geo.water_history(place,folder,False)
            self.assertNotIn('permanentWater',place)
            cover.return_value = box(0,0,2,3), Polygon()
            geo.water_history(place,folder,False)
            self.assertIs(place['permanentWater'],False)
            cover.return_value = box(0,0,2,3), box(.9,1.9,1.1,2.1)
            geo.water_history(place,folder,False)
            self.assertIs(place['permanentWater'],True)
            self.assertEqual(place['survey'],'land')

    def test_review_keeps_both_shorelines_when_surveys_disagree(self):
        site = dict(mode='places',name='Port',xy=(1,2),path=[(1,2)],metres=15,
                    kind='inside inland water',survey='land',permanentWater=True)
        tile = box(0,1,2,3)
        # The reservoir in the later survey covers the post town.
        with patch('survey.tile',side_effect=[tile,Polygon(),Polygon()]), \
             patch('worldcover.coverage',return_value=(tile,box(.99,1.99,1.01,2.01))):
            card = geo.panel([site],dict(volume='test',units='zoom'),{}, {},
                             {'test':tile},Path('.'),STRtree([]))
        self.assertTrue(card['survey']['SWBD land'])
        self.assertFalse(card['survey']['SWBD water'])
        self.assertTrue(card['survey']['WorldCover water'])

    def test_water_history_needs_valid_pixels_and_keeps_zero(self):
        place = dict(mode='places',xy=(1,2))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            geo.water_history(place,folder,False)
            self.assertNotIn('occurrence',place)
            cache = folder/'occurrence-2024'
            cache.mkdir(exist_ok=True)
            file = cache/'1.0000_2.0000.bin'
            for pixels in ([1]*20,[255]+[1]*24):
                file.write_bytes(bytes(pixels))
                geo.water_history(place,folder,False)
                self.assertNotIn('occurrence',place)
            # A dry centre pixel with frequently flooded neighbours.
            file.write_bytes(bytes([86]*12+[0]+[40]*12))
            geo.water_history(place,folder,False)
            self.assertEqual(place['occurrence'],[0,0,86])
            row = dict(place,kind='inside inland water',region='sheet',metres=10,path=[(1,2)])
            geo.write([dict(volume='test',title='Test',units='zoom',rows=[row])],folder)
            with (folder/'geography.csv').open() as f:
                header,values = csv.reader(f)
                self.assertIn('1984',header[-3])
                self.assertEqual(values[-3:],['0','0','86'])

    def test_offline_gallery_with_no_cached_surveys(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with patch.object(geo,'RESULTS',folder):
                self.assertFalse(geo.references(folder))
            case = dict(volume='sample',title='</script>',rows=[],units='zoom')
            geo.write([case],folder)
            self.assertIn(r'\u003c/script>',(folder/'geography.html').read_text())

    def test_offshore_place_needs_survey_even_without_a_home_region(self):
        rows = [dict(mode='places',kind='outside drawn land',region='sheet',xy=(.5,1.5))]
        self.assertEqual(geo.missing_tiles(rows,{}),{'e000n01'})

    def test_request_survey_coverage_even_without_a_drawing_error(self):
        # A town exactly on the equator and a tile edge needs all four
        # neighbours. One is cached. A route crosses into a fifth cell.
        places = [('Port',1,0,'town'),('Temple',-1.5,.3,'monument')]
        routes = [('railways',LineString([(1.9,.1),(2.3,.1)]))]
        tiles = {'e001n00e':box(1,0,2,1)}
        self.assertEqual(geo.missing_tiles([],tiles,places=places,routes=routes),
                         {'e000s01','e001s01','e000n00','w002n00','e002n00'})

    def test_discover_only_missing_tiles_along_home_crossings(self):
        # The crossing spans two tiles. The second uses a different
        # regional suffix. A foreign crossing and a river gap need none.
        rows = [dict(mode='roads',kind='open water',region='home',path=[(.5,.4),(1.5,.4)]),
                dict(mode='railways',kind='open water',region='surroundings',path=[(2.1,.3),(2.5,.4)]),
                dict(mode='rivers',kind='isolated',region='home',path=[(3.5,.4)])]
        tiles = {'e000n00e':box(0,0,1,1)}
        self.assertEqual(geo.missing_tiles(rows,tiles),{'e001n00'})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'e001n00a.zip').touch()
            tiles.update(geo.water_tiles(folder))
            self.assertFalse(geo.missing_tiles(rows,tiles))
        self.assertEqual(geo.survey.tile_bounds('w001s01s'),box(-1,-1,0,0))

    def test_download_only_cells_listed_in_the_mirror(self):
        # The missing cell may be entirely offshore. An unlisted
        # archive must never be inferred from its neighbour's name.
        with patch.object(geo.shore.subprocess,'check_output',return_value='w001s01s.zip w002s01s.zip'), \
             patch.object(geo.shore,'swbd_archive') as load:
            geo.shore.fetch_tiles(None,{'w001s01','w003s01'})
        load.assert_called_once_with(None,'w001s01s')
