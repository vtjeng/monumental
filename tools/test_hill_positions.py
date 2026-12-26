"""Check how terrain evidence changes a sample of mountain symbols."""
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import hill_positions


class HillPositions(unittest.TestCase):
    def setUp(self):
        self.site = ['Mount Bay',1,2,123]
        self.water = Mock()
        self.water.submerged.return_value = True
        self.water.dry.return_value = True

    def check(self, *records):
        with patch('hill_positions.WaterSurvey',return_value=self.water), \
             patch('big_coast.windows',return_value=dict(records)) as survey:
            result = hill_positions.revisions(Path('.'),[self.site])
        if not self.water.submerged.return_value:
            survey.assert_not_called()
        return result

    def record(self, i, x, name='Mount Bay', kind='Gunung'):
        return (9,i),dict(attributes=dict(NAMOBJ=name,REMARK=kind),geometry=dict(x=x,y=2))

    def test_named_summit_takes_precedence_over_nearer_river_or_hill(self):
        self.assertEqual(self.check(self.record(1,1.002,kind='Sungai'),
                                    self.record(2,1.005,'Lower Hill'),
                                    self.record(3,1.02561)),
                         {123:['Mount Bay',1.0256,2,'BIG:9:3']})

    def test_keep_a_dry_original_and_reject_wet_or_ambiguous_proposals(self):
        self.water.submerged.return_value = False
        self.assertEqual(self.check(),{})
        self.water.submerged.return_value = True
        self.assertEqual(self.check(self.record(1,1.01),self.record(2,1.02)),{123:None})
        self.water.dry.return_value = False
        self.assertEqual(self.check(self.record(1,1.01)),{123:None})

    def test_sample_a_different_local_hill_only_under_its_own_name_and_id(self):
        nearby = self.record(1,1.005,'Lower Hill','Bukit')
        self.assertEqual(self.check(nearby,self.record(2,1.001,'Bay','Pulau')),
                         {123:['Lower Hill',1.005,2,'BIG:9:1']})
        self.assertEqual(self.check(nearby,self.record(3,1.006,'Upper Hill')),{123:None})
        self.assertEqual(self.check(self.record(4,1.02,'Hill across the valley')),{123:None})
