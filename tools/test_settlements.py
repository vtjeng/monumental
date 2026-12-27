"""Test evidence for skipping optional gazetteer samples."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import Point, Polygon, box

import big_coast
import settlements
import water_survey
from settlements import Role, SurveyPlace


class VillagePositions(unittest.TestCase):
    def test_country_conflict_needs_isolation_and_neighbouring_land(self):
        # A country extract can include near-border towns, distant islands
        # and entire districts beyond another survey's frontier.
        home = box(0,0,1,4)
        other = box(1,0,3,4)
        records = [(1.03,1),(2,1),(2,2),(2.1,2),(2,6),(2,3),(2,3)]
        # Two coincident records are no evidence of a wider district.
        district = [True,True,True,True,False,True,True]
        self.assertEqual(list(settlements.isolated_abroad(records,district,home,[other])),[1,5,6])
        self.assertEqual(list(settlements.isolated_abroad(records,district,home,[])),[])
        self.assertEqual(list(settlements.isolated_abroad(records,[False]*len(records),home,[other])),[])


    def test_only_settlement_records_can_supply_national_positions(self):
        # The name of a district can also label a river and its seat.
        # Cache an unclassified query first, as in older survey downloads.
        def fetch(layer,**params):
            kinds = ['Sungai','Kecamatan','Ibukota Kecamatan','Pulau','Tanjung',
                     'Kampung/Dusun','Permukiman Lainnya','Kantor Kepala Desa',None]
            rows = []
            for i,kind in enumerate(kinds):
                attrs = dict(OBJECTID=i,NAMOBJ='Bay')
                if 'REMARK' in params['outFields']:
                    attrs['REMARK'] = kind
                rows.append(dict(attributes=attrs,geometry=dict(x=i,y=0)))
            return dict(features=rows)

        with TemporaryDirectory() as folder, patch('big_coast.request',side_effect=fetch) as query:
            points = [(.2,.2)]
            big_coast.windows(Path(folder)/'big-places',points,(6,9),.08)
            for _ in range(2):
                names = set(big_coast.settlements(Path(folder),points))
                self.assertEqual(names,{('Bay',i,0,i==2) for i in (2,5,6)})
            self.assertEqual(query.call_count,4)

    def setUp(self):
        record = patch('water_survey.occurrence',return_value=[])
        self.history = record.start()
        self.addCleanup(record.stop)

    def test_compare_full_place_names_as_well_as_local_stems(self):
        # A prefix can also be part of the same name written as one word.
        def matches(a,b):
            return bool(settlements.indonesian_names(a) & settlements.indonesian_names(b))
        self.assertTrue(matches('Kota Baru','Kotabaru'))
        self.assertTrue(matches('Desa Baru','Baru'))
        self.assertFalse(matches('Kota Baru','Kota Baru Timur'))
        self.assertFalse(matches('Bād','Bad'))

    def test_discover_unnamed_lakes_across_tile_edges(self):
        # No lake gazetteer entry. The position falls exactly on the seam.
        lake = box(.95,.1,1.05,.5)
        def tile(folder,name,code):
            bounds = water_survey.survey.tile_bounds(name)
            return {'BH080':lake.intersection(bounds),'BH140':Polygon(),'BA040':bounds}[code]
        def tiles(folder,cells,cached_only):
            return [cell+'e' for cell in sorted(cells)]
        with patch('survey.tiles',tiles), \
             patch('survey.tile',tile), patch('openstreetmap.fetch',return_value=[]), \
             patch('worldcover.coverage',return_value=(box(0,0,2,1),lake)):
            sample = [(['Inland',1,.2],Role.OPTIONAL,'')]
            self.assertEqual(settlements.check_positions(Path('.'),sample),[])
            self.history.assert_not_called()

    def test_check_across_a_boundary_before_accepting_dry_ground(self):
        # Only the old position prompted a radar lookup. A possible
        # replacement is in the next cell, which WorldCover shows as dry.
        def tile(folder,name,code):
            if code=='BA040':
                return water_survey.survey.tile_bounds(name)
            return box(1,.1,1.02,.3) if name=='e001n00e' and code=='BH140' else Polygon()
        with patch('survey.tiles',side_effect=[['e000n00e'],['e001n00e'],[]]), \
             patch('survey.tile',tile), patch('worldcover.coverage',return_value=(box(0,0,3,1),Polygon())):
            water = water_survey.WaterSurvey(Path('.'),[Point(.99,.2)])
            self.assertFalse(water.dry(1.01,.2))
            self.assertFalse(water.dry(2.01,.2))  # No radar coverage.

    def test_search_near_an_old_bank_without_discarding_the_village(self):
        # The old survey puts the dot 22 metres inside the river. Both
        # newer surveys show water well beyond the former bank.
        edge = box(.1,.1,.2002,.3)
        channel = box(.1,.1,.21,.3)
        old = ['Northbank',.2,.2]
        village = dict(tags={'place':'village','name':'Northbank'},lon=.22,lat=.2)
        def check(nodes,wet=channel,radar=edge):
            with patch('water_survey.radar_water',return_value=([],[radar],{'e000n00'})), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),wet)), \
                 patch('openstreetmap.fetch',return_value=nodes):
                return settlements.check_positions(Path('.'),[(old,Role.OPTIONAL,'')])
        self.history.return_value = [99]*25
        self.assertEqual(check([village]),[['Northbank',.22,.2]])
        self.assertEqual(check([]),[old])
        self.assertEqual(check([village],wet=edge),[old])
        self.assertEqual(check([village],radar=box(.1,.1,.2,.3)),[old])
        self.history.return_value = [30]*25
        self.assertEqual(check([village]),[old])

    def test_river_replacement_requires_persistent_water_and_a_dry_destination(self):
        bounds = box(0,0,1,1)
        # An older river course can now be dry. Conversely, a point in
        # a second channel is unsafe even when WorldCover sees sand.
        river = box(.19,.1,.21,.9)
        channels = river.union(box(.22,.1,.23,.9))
        def tile(folder,name,code):
            return {'BH080':Polygon(),'BH140':channels,'BA040':bounds}[code]
        with patch('survey.tiles',return_value=['e000n00e']), \
             patch('survey.tile',tile), patch('worldcover.coverage',return_value=(bounds,river)):
            water = water_survey.WaterSurvey(Path('.'),[Point(.2,.2)])
            self.history.return_value = [99]*25
            self.assertTrue(water.submerged(.2,.2))
            self.assertFalse(water.dry(.225,.2))
            self.assertFalse(water.submerged(.225,.2))
            self.history.return_value = [99]*24+[25]
            self.assertFalse(water.submerged(.2,.2))

    def test_seasonal_reservoir_needs_consistent_long_term_water(self):
        lake = box(.2,.1,.5,.5)
        with patch('water_survey.radar_water',return_value=([lake],[],{'e000n00'})), \
             patch('worldcover.coverage',return_value=(box(0,0,1,1),box(.4,.1,.5,.5))):
            submerged = water_survey.WaterSurvey(Path('.'),[Point(.3,.2)]).submerged
            # An isolated dry year cannot establish dry ground. Every
            # neighbouring pixel must usually be wet, with valid data.
            self.history.return_value = [70]*25
            self.assertTrue(submerged(.3,.2))
            for uncertain in (0,50,255):
                self.history.return_value = [70]*24+[uncertain]
                self.assertFalse(submerged(.3,.2))
            self.history.return_value = [70]*20
            self.assertFalse(submerged(.3,.2))

    def test_match_recorded_aliases_but_keep_uncertain_unmatched_samples(self):
        # Both snapshots show open water. The long-term average is
        # high but one pixel falls below the cutoff for dropping a dot.
        coast = box(.1,.1,.21,.3)
        self.history.return_value = [95]*24+[80]
        old = ['Southbank',.2,.2]
        local = dict(tags={'name':'South Harbour','place':'village',
                           'alt_name':'South Port;South Banke'},lon=.23,lat=.2)
        def check(nodes,aliases='South Banke'):
            with patch('water_survey.radar_water',return_value=([],[coast],{'e000n00'})), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),coast)), \
                 patch('openstreetmap.fetch',return_value=nodes):
                return settlements.check_positions(Path('.'),[(old,Role.OPTIONAL,aliases)])
        self.assertEqual(check([local]),[['South Harbour',.23,.2]])
        self.assertEqual(check([local],'South Banks'),[old])
        self.assertEqual(check([local,dict(local,lon=.24)]),[old])
        self.assertEqual(check([]),[old])
        self.history.return_value = [99]*24+[255]
        self.assertEqual(check([local]),[old])

    def test_preserve_diacritics_when_the_local_alias_omits_them(self):
        self.assertEqual(settlements.local_spelling('Bādgaon','Bad Gaon'),'Bādgaon')
        self.assertEqual(settlements.local_spelling('Badgaon','Bād Gaon'),'Bād Gaon')
        self.assertEqual(settlements.local_spelling('Bādgaon','Bād Gaon'),'Bād Gaon')

    def test_administrative_seat_needs_agreement_between_both_sources(self):
        river = box(.18,.18,.21,.22)
        old = ['Southbank',.2,.2]
        village = dict(tags={'name':'South Bank','place':'village'},lon=.23,lat=.2)
        seat = SurveyPlace('Southbank',.2301,.2,seat=True)
        def check(local,official):
            with patch('water_survey.radar_water',return_value=([],[river],{'e000n00'})), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),river)), \
                 patch('openstreetmap.fetch',return_value=local):
                return settlements.check_positions(Path('.'),[(old,Role.SEAT,'')],
                                                   lambda folder,locations:official)
        self.history.return_value = [99]*25
        self.assertEqual(check([village],[seat]),[['South Bank',.23,.2]])
        # Keep the local spelling even if a distinct surveyed seat
        # supplies the coordinates. Duplicate records count only once.
        centre = SurveyPlace('Southbank',.233,.2,seat=True)
        self.assertEqual(check([village],[centre,centre]),[['South Bank',.233,.2]])
        self.assertEqual(check([village],[centre,seat]),[['South Bank',.23,.2]])
        self.assertEqual(check([village],[centre._replace(seat=False)]),[['South Bank',.23,.2]])
        # Another shore floods the seat while leaving the village dry.
        river = river.union(box(.232,.19,.235,.21))
        self.assertEqual(check([village],[centre]),[['South Bank',.23,.2]])
        self.assertEqual(check([], [seat]),[old])
        self.assertEqual(check([village],[]),[old])
        self.assertEqual(check([village],[seat,SurveyPlace('Southbank',.26,.2)]),[old])

    def test_distant_seat_needs_an_unambiguous_source_and_two_dry_records(self):
        # The two surveys agree just outside the ordinary search radius.
        # The other settlement is too close to survive map sampling.
        old = ['East Bank',.2,.2]
        seat = SurveyPlace('Eastbank',.255,.2,seat=True)
        village = ('East Bank',.256,.2,'',None)
        def draw(source,local=(village,),official=(seat,),submerged=True,wet=None):
            with patch('settlements.WaterSurvey') as water, patch('settlements.nearby',return_value=local):
                water.return_value.submerged.side_effect = lambda x,y,for_search=False: for_search or submerged
                water.return_value.dry.side_effect = lambda x,y: x!=wet
                return settlements.check_positions(Path('.'),[(old,Role.SEAT,'')],
                                                   lambda folder,locations:official,source=source)
        self.assertEqual(draw([old]),[['East Bank',.255,.2]])
        self.assertEqual(draw([old,['Eastbank',.25,.2]]),[old])
        # A namesake beyond the original search can be near the new seat.
        self.assertEqual(draw([old,['Eastbank',.285,.2]]),[old])
        self.assertEqual(draw([]),[old])
        self.assertEqual(draw([old],local=[]),[old])
        self.assertEqual(draw([old],official=[seat._replace(seat=False)]),[old])
        self.assertEqual(draw([old],official=[seat,seat._replace(lon=.24)]),[old])
        self.assertEqual(draw([old],local=[('East Bank',.24,.2,'',None)]),[old])
        self.assertEqual(draw([old],submerged=False),[old])
        self.assertEqual(draw([old],wet=.255),[old])
        self.assertEqual(draw([old],wet=.256),[old])

    def test_distinguish_seats_reviewed_positions_and_optional_samples(self):
        def record(code='PPL',population='0'):
            row = ['']*15
            row[0],row[7],row[14] = '1',code,population
            return row
        self.assertEqual(settlements.position_role(record()),Role.OPTIONAL)
        self.assertEqual(settlements.position_role(record('PPLA4')),Role.SEAT)
        self.assertEqual(settlements.position_role(record(population='100')),Role.POPULATED)
        with patch('settlements.anchors',{1:None}):
            self.assertEqual(settlements.position_role(record()),Role.FIXED)

    def test_require_open_water_in_both_surveys(self):
        lake = box(.1,.1,.5,.5)
        land = box(0,0,1,1)
        with patch('water_survey.radar_water',return_value=([lake],[],{'e000n00'})), \
             patch('worldcover.coverage') as satellite:
            submerged = water_survey.WaterSurvey(Path('.'),[Point(.2,.3)]).submerged
            self.assertFalse(submerged(.9,.9))
            self.assertFalse(submerged(.1001,.3))  # One pixel from the older shore.
            satellite.assert_not_called()
            satellite.return_value = (land,box(.2,.1,.6,.5))
            self.assertFalse(submerged(.15,.3))
            self.assertFalse(submerged(.2001,.3))
            self.assertTrue(submerged(.25,.3))
            # Coverage ending inside the sample gives insufficient evidence.
            satellite.return_value = (box(.1,.1,.25,.4),lake)
            self.assertFalse(submerged(.25,.3))

    def test_preserve_islands_and_ignore_window_seams(self):
        lake = box(.1,.1,.5,.5)
        water = lake.difference(box(.35,.2,.4,.3)).difference(box(.3,.1,.3+1e-12,.5))
        with patch('water_survey.radar_water',return_value=([lake],[],{'e000n00'})), \
             patch('worldcover.coverage',return_value=(lake,water)):
            submerged = water_survey.WaterSurvey(Path('.'),[Point(.2,.3)]).submerged
            self.assertFalse(submerged(.37,.25))
            self.assertTrue(submerged(.30,.25))

    def test_match_only_one_active_settlement_on_dry_land(self):
        lake = box(.19,.18,.21,.22)
        source = ['East Bank',.2,.2]
        def node(x, name='East Bank', kind='village'):
            return dict(tags={'name':name,'place':kind},lon=x,lat=.2)
        def check(nodes,role=Role.OPTIONAL,wet=lake):
            with patch('water_survey.radar_water',return_value=([lake],[],{'e000n00'})), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),wet)), \
                 patch('openstreetmap.fetch',return_value=nodes):
                return settlements.check_positions(Path('.'),[(source,role,'')])
        self.assertEqual(check([node(.23)]),[['East Bank',.23,.2]])
        self.assertEqual(check([node(.23)],Role.FIXED),[source])  # Reviewed.
        self.assertEqual(check([],Role.POPULATED),[source])  # Keep a recorded town for review.
        self.assertFalse(check([node(.23),node(.24)]))
        self.assertFalse(check([node(.23,'West Bank')]))
        self.assertEqual(check([node(.23,kind='suburb')]),[['East Bank',.23,.2]])
        self.assertFalse(check([node(.23,kind='locality')]))
        self.assertFalse(check([node(.205)]))
        self.assertFalse(check([node(.23)],wet=box(.1,.1,.3,.3)))
        self.assertFalse(check([node(.4)]))

    def test_confirm_offshore_positions_and_keep_small_islands(self):
        bounds = box(0,0,1,1)
        island = box(.1999,.1999,.2001,.2001)
        # Radar sees open sea. At 10 metres a small island is visible.
        def tile(folder,name,code):
            return Polygon()
        with patch('survey.tiles',return_value=['e000n00e']), \
             patch('survey.tile',tile), \
             patch('worldcover.coverage',return_value=(bounds,bounds.difference(island))):
            self.history.return_value = [99]*25
            survey = water_survey.WaterSurvey(Path('.'),[Point(.2,.2)])
            self.assertTrue(survey.submerged(.3,.3))
            self.assertFalse(survey.submerged(.2,.2))
            self.assertFalse(survey.dry(.2,.2))
            # Tidal flats or missing observations cannot establish open sea.
            for uncertain in (55,255):
                self.history.return_value = [99]*24+[uncertain]
                self.assertFalse(survey.submerged(.3,.3))

    def test_prefer_a_surveyed_centre_to_an_average_or_an_isolated_namesake(self):
        # Just beyond the single-marker tolerance, three distinct points
        # agree on one village. A repeated record adds no new evidence.
        source = ['Crossing',.2,.2]
        def find(*xs):
            return settlements.replacement(source,[],[SurveyPlace('Crossing',x,.2) for x in xs])
        self.assertEqual(find(.242,.241,.244),(.242,.2))
        self.assertIsNone(find(.242,.242,.244))
        self.assertIsNone(find(.242,.241,.244,.23))
        self.assertIsNone(find(.27,.271,.272))

    def test_resolve_duplicate_markers_only_with_identity_and_independent_position(self):
        # Two local nodes identify the same village. Only one coincides
        # with the surveyed seat. A name alone is insufficient.
        town = ['Northbay',.2,.2]
        target = ('North Bay',.21,.2,('Q1','district.1'))
        other = ('North Bay',.26,.2,('Q1','district.1'))
        official = [SurveyPlace('Northbay',.2102,.2)]
        def pick(second,regional=official):
            return settlements.replacement(town,[target,second],regional,require_both=True)
        self.assertEqual(pick(other),(.21,.2))
        self.assertIsNone(pick(other,[]))
        self.assertIsNone(pick((*other[:3],('Q2','district.1'))))
        self.assertIsNone(pick((*other[:3],None)))
        self.assertIsNone(pick((*other[:3],('Q1','district.2'))))
        self.assertIsNone(pick(('North Bay',.211,.2,('Q1','district.1'))))
        self.assertIsNone(pick(other,[*official,SurveyPlace('North Bay',.26,.2)]))

    def test_check_national_survey_against_nearby_namesakes(self):
        source = ['North Bay',.2,.2]
        point = dict(tags={'name':'North Bay','place':'village'},lon=.22,lat=.2)
        water = box(.19,.19,.21,.21)
        def check(regional, nodes=()):
            with patch('water_survey.radar_water',return_value=([],[water],{'e000n00'})), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),water)), \
                 patch('openstreetmap.fetch',return_value=nodes):
                return settlements.check_positions(Path('.'),[(source,Role.OPTIONAL,'')],
                                                   lambda folder,locations:regional)
        self.history.return_value = [99]*25
        # A second scale repeats the same position with different spacing.
        match = SurveyPlace('Northbay',.221,.2)
        self.assertEqual(check([match,match]),[['North Bay',.221,.2]])
        self.assertEqual(check([match],[point]),[['North Bay',.22,.2]])
        self.assertFalse(check([match,SurveyPlace('North Bay',.26,.2)]))
        self.assertFalse(check([SurveyPlace('North Bay',.17,.2)],[point]))
        self.assertFalse(check([SurveyPlace('Northbay',.201,.2)]))
