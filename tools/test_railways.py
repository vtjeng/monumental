"""Coastal railway matching on artificial tracks."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import railways


class Tracks(unittest.TestCase):
    def setUp(self):
        # The coarse line cuts across a bay. The parallel surveyed
        # tracks cross the old line on dry land at either end.
        self.original = LineString([(0,0),(.2,0)])
        self.bay = box(.07,-.02,.13,.005)

    def pair(self, offset=0):
        return LineString([(.02,-.006+offset),(.06,.008+offset),
                           (.14,.008+offset),(.18,-.006+offset)])

    def restore(self, *tracks, branch=None, water=None):
        current = [self.original]
        if branch is not None:
            current.append(branch)
        return railways.restore(current,STRtree(tracks),self.bay if water is None else water)[0]

    def test_recover_inland_tracks_without_a_drawn_water_crossing(self):
        # A reservoir missing from the drawing cuts across the track.
        # Radar finds it, while the second survey checks the whole bend.
        home = box(-.1,-.1,.3,.1)
        def recover(tracks,observed=self.bay,lines=None):
            network = STRtree(tracks),STRtree([]),STRtree([])
            def tile(folder,name,code):
                return {'BA040':home,'BH080':self.bay,'BH140':home.difference(home)}[code]
            with patch('survey.radar_tiles',return_value=['tile']), \
                 patch('survey.tile_bounds',return_value=home),patch('survey.tile',tile), \
                 patch('railways.main_tracks',return_value=network), \
                 patch('worldcover.coverage',return_value=(home,observed)):
                return railways.surveyed_tracks(None,lines or [self.original],home,True)[0]

        track = self.pair()
        self.assertTrue(recover([track.reverse()]).disjoint(self.bay))
        self.assertEqual(recover([track],observed=home.difference(home)),self.original)
        self.assertEqual(recover([track,self.pair(.004)]),self.original)
        branch = LineString([(.1,0),(.1,-.03)])
        self.assertEqual(recover([track],lines=[self.original,branch]),self.original)

    def test_parallel_tracks_support_one_continuous_course(self):
        left,right = self.pair(),self.pair(.00008)
        for tracks in ((left,right),(right.reverse(),left.reverse())):
            result = self.restore(*tracks)
            self.assertTrue(result.disjoint(self.bay))
            self.assertEqual(result.coords[0],self.original.coords[0])
            self.assertEqual(result.coords[-1],self.original.coords[-1])
            self.assertTrue(result.is_simple)

    def test_no_replacement_with_a_fork_or_a_displaced_junction(self):
        source = self.pair()
        self.assertEqual(self.restore(source,self.pair(.004)),self.original)
        for branch in (LineString([(.1,0),(.1,-.03)]),LineString([(.1,.008),(.1,.03)])):
            self.assertEqual(self.restore(source,branch=branch),self.original)

    def test_both_approaches_and_independent_evidence_are_required(self):
        source = self.pair()
        for w in (LineString(source.coords[:-1]),self.pair(.026)):
            self.assertEqual(self.restore(w),self.original)
        self.assertEqual(self.restore(source,water=box(.07,-.02,.13,.02)),self.original)

    def test_keep_a_surveyed_bridge(self):
        inlet = box(.095,0,.10,.02)
        result = self.restore(self.pair(),water=self.bay.union(inlet))
        self.assertTrue(result.disjoint(self.bay))
        self.assertAlmostEqual(result.intersection(inlet).length,.005)

    def test_parallel_estuary_bridge_needs_stations_on_both_banks(self):
        # A displaced track can cross just as much water as the bridge.
        # Its two approaches never intersect the surveyed railway.
        original = LineString([(-.05,0),(.25,0)])
        channel = box(.09,-.05,.11,.05)
        gap = original.intersection(channel)
        track = LineString([(-.02,.01),(.22,.01)])
        deck = track.intersection(channel)
        stops = [Point(.05,.01),Point(.15,.01)]

        def match(path=track, stations=stops, bridges=(deck,), water=channel):
            return railways.bridge_approaches(original,gap,path,water,STRtree(stations),STRtree(bridges))

        for path in (track,track.reverse()):
            a,b,new,_ = match(path)
            self.assertTrue(new.covers(deck))
            self.assertEqual(new.coords[0],original.interpolate(a).coords[0])
            self.assertEqual(new.coords[-1],original.interpolate(b).coords[0])
        self.assertIsNone(match(stations=stops[:1]))
        self.assertIsNone(match(stations=[stops[0],Point(.06,.01)]))
        self.assertIsNone(match(bridges=[gap]))
        self.assertIsNone(match(water=channel.union(box(.005,-.01,.015,.02))))
        self.assertIsNone(match(path=LineString([(.06,.01),(.22,.01)])))

    def test_discover_both_channels_and_verify_the_dry_approaches(self):
        # The river splits around an island. The second span alone is
        # too short to trigger a search, but still needs a real bridge.
        line = LineString([(-.05,0),(.25,0)])
        track = LineString([(-.05,.01),(.25,.01)])
        channels = box(.09,-.05,.102,.05).union(box(.11,-.05,.115,.05))
        shore = LineString([(.09,-.05),(.09,.05)])
        decks = list(track.intersection(channels).geoms)
        stops = STRtree([Point(.05,.01),Point(.15,.01)])
        frame = box(-1,-1,1,1)

        def draw(spans=decks, mask=channels, bounds=frame):
            network = STRtree([track]),stops,STRtree(spans)
            with patch('railways.main_tracks',return_value=network), \
                 patch('worldcover.coverage',return_value=(bounds,mask)):
                return railways.estuary_tracks(None,[line],shore,frame.difference(frame),channels)[0]

        self.assertTrue(draw().covers(track.intersection(channels)))
        self.assertEqual(draw(decks[:1]),line)
        self.assertEqual(draw(bounds=box(.01,-1,1,1)),line)
        self.assertEqual(draw(mask=channels.union(box(.12,.005,.14,.015))),line)
        self.assertEqual(draw(mask=frame.difference(frame)),line)

    def test_a_station_can_confirm_a_displaced_coastal_terminus(self):
        # Both drawings run nearly parallel inland without intersecting.
        # Only the old track runs out into the sea.
        water = box(-.01,-.02,.012,.02)
        track = LineString([(.014,.004),(.08,.002),(.18,.002)])
        station = Point(.015,.004)
        def restore(*tracks,stations=(station,),branch=None,reverse=False):
            line = self.original.reverse() if reverse else self.original
            lines = [line] if branch is None else [line,branch]
            revised = railways.restore(lines,STRtree(tracks),water,STRtree(stations))[0]
            return revised.reverse() if reverse else revised
        for reverse in (True,False):
            result = restore(track.reverse(),reverse=reverse)
            self.assertEqual(result.coords[0],track.coords[0])
            self.assertEqual(result.coords[-1],self.original.coords[-1])
            self.assertTrue(result.disjoint(water))
        self.assertEqual(restore(track,stations=()),self.original)
        self.assertEqual(restore(track,branch=LineString([(0,0),(0,.02)])),self.original)
        fork = LineString([(.014,.004),(.07,.015),(.18,.002)])
        self.assertEqual(restore(track,fork),self.original)
        short = LineString([(.014,.004),(.04,.001)])
        self.assertEqual(restore(short),self.original)
