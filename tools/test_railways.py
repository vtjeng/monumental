"""Coastal railway matching on artificial tracks."""
import unittest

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
