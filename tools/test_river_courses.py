"""Restore a missing outlet using observed water and real crossings."""
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import river_courses
import coastal_sections as coast


class RiverCourses(unittest.TestCase):
    def setUp(self):
        self.land = box(0,0,1,1)
        self.stem = LineString([(.5,.08),(.5,.01)])
        self.main = LineString([(.49,.13),(.5,.08)])
        self.branch = LineString([(.46,.09),(.5,.08)])
        # This survey crosses both upstream arms roughly a kilometre
        # apart. The old fork and the entire lower reach are on dry land.
        self.course = LineString([(.498,.14),(.498,0)])
        self.wet = self.course.buffer(.0003)

    def recover(self, *, extra=(), wet=None, roads=(), ways=None, branches=None):
        paths = [self.stem,*(branches if branches is not None else [self.main,self.branch]),*extra]
        rivers = [coast.grid(path) for path in paths]
        shore = coast.grid(self.land.exterior)
        sea = STRtree([LineString([(0,0),(1,0)])])
        captions = [['River',.5,.04,0]]
        with patch('worldcover.coverage',return_value=(self.land,self.wet if wet is None else wet)):
            count = river_courses.restore(None,rivers,[shore],[],STRtree(ways or [self.course]),
                                           sea,STRtree(roads),set(),captions)
        if not count:
            self.assertEqual([coast.grid(path) for path in paths],rivers)
            self.assertEqual(shore,coast.grid(self.land.exterior))
        return count,rivers,shore,captions

    def test_keep_the_fork_on_the_survey_in_either_direction(self):
        for path in [self.course,self.course.reverse()]:
            count,rivers,shore,captions = self.recover(ways=[path])
            self.assertEqual(count,1)
            stem,main,branch = rivers
            self.assertEqual(main[-1],branch[-1])
            self.assertEqual(main[-1],stem[0])
            self.assertEqual(stem[-1],(49800,0))
            self.assertIn(stem[-1],shore)
            self.assertEqual(captions[0][1],.498)

    def test_caption_clears_a_tight_bend_and_stays_upright(self):
        # A sharp bend interrupts a nearly straight westward reach.
        channel = LineString([(.2,0),(.105,0),(.1,.004),(.095,0),(0,0)])
        x,y,angle = river_courses.caption(channel,Point(.1,.004))
        self.assertGreater(abs(x-.1),.03)
        self.assertEqual((y,angle),(0,0))

    def test_nearest_end_can_be_a_headwater_on_another_shore(self):
        # The western arm turns back to within 200 m of the coast.
        # No surveyed mouth leads there.
        self.branch = LineString([(.42,.002),(.46,.09),(.5,.08)])
        self.assertEqual(self.recover()[0],1)

    def test_only_one_intersection_needed_below_a_fork(self):
        self.stem = LineString([(.5,.08),(.496,.04),(.496,.01)])
        count,rivers,_,_ = self.recover()
        self.assertEqual(count,1)
        self.assertEqual(rivers[0][-1],(49800,0))
        self.assertEqual(rivers[1],coast.grid(self.main))

    def test_preserve_other_channels_and_road_crossings(self):
        road = LineString([(.497,.02),(.499,.02)])
        self.assertFalse(self.recover(roads=[road])[0])
        self.assertFalse(self.recover(extra=[road])[0])
        self.assertFalse(self.recover(extra=[LineString([(.5,.02),(.54,.01)])])[0])
        other = LineString([(.55,.09),(.5,.08)])
        self.assertFalse(self.recover(branches=[self.main,other])[0])

    def test_require_observed_water_and_one_outlet(self):
        self.assertFalse(self.recover(wet=box(0,0,1,.04))[0])
        rival = LineString([(.497,.14),(.497,0)])
        self.assertFalse(self.recover(ways=[self.course,rival],wet=self.wet.union(rival.buffer(.0003)))[0])
