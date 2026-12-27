"""Named lakes need a complete shoreline and independent water evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import LineString, Point, Polygon, box

import named_lakes


class NamedLakes(unittest.TestCase):
    def test_refine_isolated_lake_with_its_island(self):
        old = box(0,0,1,1)
        updated = box(.5,0,1.5,1).difference(box(.8,.2,.9,.3))
        bounds = box(-1,-1,2,2)

        def refine(*, wet=updated, coverage=bounds, protected=(), more=()):
            with patch('worldcover.coverage',return_value=(coverage,wet)):
                return dict(named_lakes.refine(None,[old],[updated,*more],protected))

        self.assertTrue(refine()[0].equals(updated))
        self.assertTrue(refine(protected=[Point(.2,.5)])[0].equals(updated))
        self.assertFalse(refine(wet=old))
        self.assertFalse(refine(coverage=old))
        self.assertFalse(refine(more=[box(.05,.05,.15,.2)]))
        # Keep a river reaching the old bank, a road on the new bank
        # and a settlement on what would become lake bed.
        for item in (LineString([(-1,.5),(0,.5)]),
                     LineString([(1.5,0),(1.5,1)]),Point(1.4,.5)):
            self.assertFalse(refine(protected=[item]))

    def test_refinement_preserves_a_neighbouring_ring(self):
        old = box(0,0,1,1)
        updated = box(0,0,1.5,1)
        for ring in (box(1.2,0,1.4,.5), box(.1,.1,.2,.3)):
            with patch('worldcover.coverage',return_value=(updated,updated)):
                self.assertFalse(list(named_lakes.refine(None,[old,ring],[updated],[])))

    def test_radar_grid_steps_can_soften_without_losing_an_island(self):
        # A diagonal crossing eight radar cells becomes a staircase.
        cell = 1/3600
        steps = [(i*cell,j*cell) for i in range(8) for j in (i,i+1)]
        basin = Polygon([*steps,(8*cell,8*cell),(8*cell,0)]).difference(
            box(4*cell,cell,6*cell,3*cell))
        revised = named_lakes.radar_outline(basin)
        self.assertLess(revised.exterior.length,basin.exterior.length)
        self.assertLessEqual(revised.boundary.hausdorff_distance(basin.boundary),cell)
        self.assertFalse(revised.covers(Point(5*cell,2*cell)))

    def test_refine_an_unlisted_lake_only_with_two_independent_surveys(self):
        old = box(.10,.1,.14,.14)
        shore = box(.12,.095,.155,.135)
        road = LineString([(.11,.08),(.11,.16)])
        frame = box(0,0,1,1)

        def restore(*, water=shore, bodies=(), streams=(), paths=(road,), others=()):
            with patch('named_lakes.sources',return_value=[shore,*others]), \
                 patch('worldcover.coverage',return_value=(frame,water)):
                return dict(named_lakes.unlisted(None,[old],bodies,streams,paths))

        revised = restore()[0]
        self.assertTrue(revised.disjoint(road))
        self.assertLess(revised.boundary.hausdorff_distance(shore.boundary),1/3600)
        self.assertFalse(restore(water=old))
        self.assertFalse(restore(bodies=[old]))
        self.assertFalse(restore(streams=[road]))
        self.assertFalse(restore(paths=[LineString([(.13,.08),(.13,.16)])]))
        self.assertFalse(restore(others=[box(.1,.11,.105,.115)]))
        # A dry bank in the radar survey can be flooded in the later
        # image. Never remove a crossing when the road is still wet.
        self.assertFalse(restore(water=shore.union(road.buffer(.0005))))

    def test_lake_anchor_can_overlap_only_part_of_a_survey_across_a_seam(self):
        anchor = box(.92,.45,.985,.55)
        whole = box(.96,.4,1.03,.6)
        def tile(folder,name,code):
            return whole.intersection(named_lakes.survey.tile_bounds(name))
        with TemporaryDirectory() as tmp, patch('survey.tile',tile):
            folder = Path(tmp)
            (folder/'e000n00e.zip').touch()
            self.assertFalse(list(named_lakes.sources(folder,[anchor],True,overlap=True)))
            (folder/'e001n00e.zip').touch()
            lake, = named_lakes.sources(folder,[anchor],True,overlap=True)
            self.assertTrue(lake.equals(whole))

    def test_join_tile_seams_but_never_draw_the_edge_of_coverage(self):
        # Only the first lake closes inside the two surveyed cells.
        whole = box(.96,.4,1.05,.6)
        clipped = box(1.96,.4,2.01,.6)
        anchors = [Point(.99,.5),Point(1.01,.5),Point(1.98,.5)]
        data = whole.union(clipped)
        def tile(folder,name,code):
            return data.intersection(named_lakes.survey.tile_bounds(name))
        with TemporaryDirectory() as tmp, patch('survey.tile',tile):
            folder = Path(tmp)
            (folder/'e000n00e.zip').touch()
            self.assertFalse(list(named_lakes.sources(folder,anchors,True)))
            (folder/'e001n00a.zip').touch()
            lake, = named_lakes.sources(folder,anchors,True)
            self.assertTrue(lake.equals(whole))

    def test_follow_only_the_named_lake_until_it_closes(self):
        # Both lakes cross a seam but only the named reservoir needs
        # adjoining surveys. Its second and third tiles have no label.
        reservoir = box(.8,.4,2.1,.6)
        data = reservoir.union(box(.1,.9,.3,1.1))
        def tile(folder,name,code):
            return data.intersection(named_lakes.survey.tile_bounds(name))
        def download(folder,cells):
            for cell in cells:
                (folder/(cell+'a.zip')).touch()
        with TemporaryDirectory() as tmp, patch('survey.tile',tile), \
             patch('shore.fetch_tiles',side_effect=download) as fetch:
            folder = Path(tmp)
            anchors = [Point(.9,.5)]
            (folder/'e000n00e.zip').touch()
            self.assertFalse(list(named_lakes.sources(folder,anchors,True)))
            fetch.assert_not_called()
            lake, = named_lakes.sources(folder,anchors,False)
            self.assertTrue(lake.equals(reservoir))
            self.assertEqual([c.args[1] for c in fetch.call_args_list],[{'e001n00'},{'e002n00'}])
            # A label on the seam loads the first two tiles together.
            # Simplification needs the same starting vertex either way.
            together, = named_lakes.sources(folder,[Point(1,.5)],True)
            self.assertTrue(lake.equals_exact(together,0))

    def test_stop_at_an_unavailable_edge_without_repeating_other_lakes(self):
        whole = box(.8,.4,1.1,.6)
        clipped = box(1.5,.1,2.4,.2)
        def tile(folder,name,code):
            return whole.union(clipped).intersection(named_lakes.survey.tile_bounds(name))
        with TemporaryDirectory() as tmp, patch('survey.tile',tile), \
             patch('shore.fetch_tiles') as fetch:
            folder = Path(tmp)
            for name in ['e000n00e','e001n00e']:
                (folder/(name+'.zip')).touch()
            lake, = named_lakes.sources(folder,[Point(.9,.5),Point(1.7,.15)],False)
            self.assertTrue(lake.equals(whole))
            fetch.assert_called_once_with(folder,{'e002n00'})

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

    def test_trace_a_complete_newer_shore_around_dry_settlements(self):
        land = box(0,0,1,1)
        island = box(.24,.24,.26,.26)
        radar = box(.2,.2,.3,.3).difference(island)
        water = radar.intersection(box(.21,.2,.3,.3))
        village = Point(.205,.22)
        def draw(wet,bounds=land,sites=(village,)):
            with patch('named_lakes.sources',return_value=[radar]), \
                 patch('worldcover.coverage',return_value=(bounds,wet)):
                return list(named_lakes.discover(None,[Point(.22,.22)],[land],sites,True))
        lake, = draw(water)
        self.assertTrue(lake.equals(water))
        # Keep the vector shore when it does not conflict with a site.
        original, = draw(water,sites=())
        self.assertTrue(original.equals(radar))
        self.assertFalse(draw(water.union(island)))
        self.assertFalse(draw(water,box(.2,.2,.3,.3)))  # Basin hits the survey edge.
        self.assertFalse(draw(water,sites=(village,Point(.22,.23))))
        self.assertFalse(draw(water,sites=(village,LineString([(.15,.225),(.25,.225)]))))
