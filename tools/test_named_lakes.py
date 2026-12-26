"""Named lakes need a complete shoreline and independent water evidence."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, box

import named_lakes


class NamedLakes(unittest.TestCase):
    def test_join_tile_seams_but_never_draw_the_edge_of_coverage(self):
        # Only the first lake closes inside the two surveyed cells.
        whole = box(.96,.4,1.05,.6)
        clipped = box(1.96,.4,2.01,.6)
        anchors = [Point(.99,.5),Point(1.01,.5),Point(1.98,.5)]
        data = whole.union(clipped)
        def tile(folder,name,code):
            return data.intersection(named_lakes.survey.tile_bounds(name))
        with patch('survey.tile',tile):
            lake, = named_lakes.basins(None,['e000n00e','e001n00e'],anchors)
            self.assertTrue(lake.equals(whole))
            self.assertFalse(list(named_lakes.basins(None,['e000n00e'],anchors)))

    def test_protect_islands_and_reject_ambiguous_basins(self):
        land = box(0,0,1,1)
        water = box(.2,.2,.3,.3)
        island = box(.24,.24,.26,.26)
        body = water.difference(island)
        anchor = Point(.22,.22)
        def draw(wet,places=(),point=anchor):
            with patch('named_lakes.sources',return_value=[body]), \
                 patch('worldcover.coverage',return_value=(land,wet)):
                return list(named_lakes.discover(None,[point],[land],places,True))
        lake, = draw(body,[Point(.25,.25)])
        self.assertTrue(lake.equals(body))
        self.assertFalse(draw(body,[LineString([(.1,.21),(.4,.21)])]))
        self.assertFalse(draw(body,[Point(.23,.23)]))
        self.assertFalse(draw(body,[body]))
        self.assertFalse(draw(box(.2,.2,.25,.3)))
        self.assertFalse(draw(land))
        # A thin causeway splits almost all the same water into two basins.
        self.assertFalse(draw(body.difference(box(.249,.19,.251,.31))))
        self.assertFalse(draw(body.difference(anchor.buffer(.005))))
