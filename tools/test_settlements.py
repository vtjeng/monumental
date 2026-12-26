"""Test evidence for skipping optional gazetteer samples."""
from pathlib import Path
import unittest
from unittest.mock import patch

from shapely import Point, box

import settlements


class VillagePositions(unittest.TestCase):
    def setUp(self):
        record = patch('settlements.occurrence',return_value=[])
        self.history = record.start()
        self.addCleanup(record.stop)

    def test_discover_unnamed_lakes_across_tile_edges(self):
        # No lake gazetteer entry. The position falls exactly on the seam.
        lake = box(.95,.1,1.05,.5)
        def tile(folder,name,code):
            return lake.intersection(settlements.survey.tile_bounds(name))
        with patch('named_lakes.tiles',return_value=['e000n00e','e001n00e']), \
             patch('survey.tile',tile), patch('openstreetmap.fetch',return_value=[]), \
             patch('worldcover.coverage',return_value=(box(0,0,2,1),lake)):
            sample = [(['Inland',1,.2],0),(['Dry',.2,.3],0)]
            self.assertEqual(settlements.check_positions(Path('.'),sample),[['Dry',.2,.3]])
            self.history.assert_not_called()

    def test_seasonal_reservoir_needs_consistent_long_term_water(self):
        lake = box(.2,.1,.5,.5)
        with patch('settlements.lake_tiles',return_value=[lake]), \
             patch('worldcover.coverage',return_value=(box(0,0,1,1),box(.4,.1,.5,.5))):
            submerged = settlements.LakeSurvey(Path('.'),[Point(.3,.2)]).submerged
            # An isolated dry year cannot establish dry ground. Every
            # neighbouring pixel must usually be wet, with valid data.
            self.history.return_value = [70]*25
            self.assertTrue(submerged(.3,.2))
            for uncertain in (0,50,255):
                self.history.return_value = [70]*24+[uncertain]
                self.assertFalse(submerged(.3,.2))
            self.history.return_value = [70]*20
            self.assertFalse(submerged(.3,.2))

    def test_only_unreviewed_villages_can_be_relocated(self):
        def record(code='PPL',population='0'):
            row = ['']*15
            row[0],row[7],row[14] = '1',code,population
            return row
        self.assertEqual(settlements.village_population(record()),0)
        self.assertIsNone(settlements.village_population(record('PPLA4')))
        self.assertEqual(settlements.village_population(record(population='100')),100)
        with patch('settlements.anchors',{1:None}):
            self.assertIsNone(settlements.village_population(record()))

    def test_require_open_water_in_both_surveys(self):
        lake = box(.1,.1,.5,.5)
        land = box(0,0,1,1)
        with patch('settlements.lake_tiles',return_value=[lake]), \
             patch('worldcover.coverage') as satellite:
            submerged = settlements.LakeSurvey(Path('.'),[Point(.2,.3)]).submerged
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
        with patch('settlements.lake_tiles',return_value=[lake]), \
             patch('worldcover.coverage',return_value=(lake,water)):
            submerged = settlements.LakeSurvey(Path('.'),[Point(.2,.3)]).submerged
            self.assertFalse(submerged(.37,.25))
            self.assertTrue(submerged(.30,.25))

    def test_match_only_one_active_settlement_on_dry_land(self):
        lake = box(.19,.18,.21,.22)
        source = ['East Bank',.2,.2]
        def node(x, name='East Bank', kind='village'):
            return dict(tags={'name':name,'place':kind},lon=x,lat=.2)
        def check(nodes,population=0,wet=lake):
            with patch('settlements.lake_tiles',return_value=[lake]), \
                 patch('worldcover.coverage',return_value=(box(0,0,1,1),wet)), \
                 patch('openstreetmap.fetch',return_value=nodes):
                return settlements.check_positions(Path('.'),[(source,population)])
        self.assertEqual(check([node(.23)]),[['East Bank',.23,.2]])
        self.assertEqual(check([node(.23)],None),[source])  # Reviewed.
        self.assertEqual(check([],300),[source])  # Keep a recorded town for review.
        self.assertFalse(check([node(.23),node(.24)]))
        self.assertFalse(check([node(.23,'West Bank')]))
        self.assertFalse(check([node(.23,kind='locality')]))
        self.assertFalse(check([node(.205)]))
        self.assertFalse(check([node(.23)],wet=box(.1,.1,.3,.3)))
        self.assertFalse(check([node(.4)]))
