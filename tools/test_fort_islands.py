"""The same name may identify two forts. Verify both ground and identity."""
import unittest
from unittest.mock import patch

from shapely import box

import fort_islands


class IslandForts(unittest.TestCase):
    def setUp(self):
        self.place = ['Bāy Fort',.5,.5,'fort']
        self.body = box(.499,.499,.501,.501)
        self.way = dict(type='way',tags=dict(historic='fort',name='Bay Fort',natural='coastline'),
                        geometry=[dict(lon=x,lat=y) for x,y in self.body.exterior.coords])
        self.area = dict(type='area',tags={'name:en':'Coast','ISO3166-2':'IN-XX'})
        self.frame = box(0,0,1,1)

    def island(self, wet, states=None):
        with patch('openstreetmap.fetch',side_effect=[[self.way],states or [self.area]]), \
             patch('worldcover.coverage',return_value=(self.frame,wet)):
            return fort_islands.outline(None,*self.place[:3])

    def test_named_fort_needs_a_closed_coast_dry_interior_and_one_state(self):
        sea = self.frame.difference(self.body)
        state,shape = self.island(sea)
        self.assertEqual(state,'Coast')
        self.assertTrue(shape.equals(self.body))
        self.assertIsNone(self.island(self.frame))
        self.assertIsNone(self.island(sea,[self.area,self.area]))
        self.way['tags']['name']='Other Fort'
        self.assertIsNone(self.island(sea))
        self.way['tags']['name']='Bay Fort'
        self.way['geometry'].pop()
        self.assertIsNone(self.island(sea))

    def test_keep_selection_unless_a_submerged_record_has_a_verified_alternative(self):
        wrong = ['Bāy Fort',.2,.2,'fort']
        other = ['Old Fort',.4,.4,'fort']
        candidates = [('FT',1,*wrong[:3]),('FT',2,*self.place[:3]),('FT',3,*other[:3])]
        with patch('fort_islands.WaterSurvey') as survey, patch('fort_islands.outline') as coast:
            water = survey.return_value
            water.submerged.return_value = False
            self.assertEqual(fort_islands.verify(None,[wrong,other],candidates),[wrong,other])
            coast.assert_not_called()
            water.submerged.return_value = True
            coast.return_value = None
            self.assertEqual(fort_islands.verify(None,[wrong,other],candidates),[wrong,other])
            coast.return_value = ('Coast',self.body)
            self.assertEqual(fort_islands.verify(None,[wrong,other],candidates),[self.place,other])
            self.assertEqual(fort_islands.verify(None,[wrong,self.place],candidates),[wrong,self.place])
            candidates.append(('FT',4,'Bāy Fort',.8,.8))
            self.assertEqual(fort_islands.verify(None,[wrong,other],candidates),[wrong,other])
