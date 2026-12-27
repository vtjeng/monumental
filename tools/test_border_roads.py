"""Check where the national and adjoining road surveys meet."""
from pathlib import Path
import unittest
from unittest.mock import patch

from shapely import LineString, Point, STRtree, box

import border_roads


def way(*points):
    return dict(nodes=[n for n,x,y in points],geometry=[dict(lon=x,lat=y) for n,x,y in points],
                tags={'highway':'primary'})


class BorderRoads(unittest.TestCase):
    home = box(-1,-1,0,1)
    other = STRtree([box(0,-1,1,1)])

    def draw(self, lines, survey, national=()):
        with patch('openstreetmap.fetch',return_value=survey):
            return list(border_roads.neighbours(Path('.'),lines,self.home,self.other,national))

    def test_keep_only_the_surveyed_continuation_to_a_foreign_fork(self):
        # The coarse line doubles back over a national road. A parallel
        # outline has the same terminals and should not add a second road.
        trunk = LineString([(-.1,0),(0,0)])
        arms = [(3,LineString([(.2,0),(.1,0)])),(5,LineString([(.1,0),(.2,.1)]))]
        coarse = [(3,LineString([(-.1,0),(.1,0)])),(5,LineString([(.1,0),(.02,.02),(-.1,0)]))]
        ways = [way((1,-.01,0),(2,0,0),(3,.03,.01),(4,.101,0)),
                way((5,.2,0),(4,.101,0),(6,.2,.1))]
        result = self.draw(arms+coarse,ways,[trunk])
        self.assertEqual(len(result),3)
        self.assertEqual(result[-1][0],3)
        self.assertEqual(list(result[-1][1].coords),[(0.,0.),(.03,.01),(.101,0.)])
        for _,arm in result[:2]:
            self.assertTrue(arm.touches(result[-1][1]))
        # A flyover at the same coordinates is not a shared junction.
        disconnected = [way((1,-.01,0),(2,0,0),(3,.03,.01)),
                        way((7,.03,.01),(4,.101,0)),ways[1]]
        self.assertEqual(self.draw(arms+coarse,disconnected,[trunk]),arms)
        ways[0]['tags']['access'] = 'private'
        self.assertEqual(self.draw(arms+coarse,ways,[trunk]),arms)

    def test_do_not_pull_a_junction_past_its_next_bend(self):
        arm = (3,LineString([(.1,0),(.11,0),(.2,0)]))
        guide = (3,LineString([(-.1,0),(.1,0)]))
        trunk = LineString([(-.1,0),(0,0)])
        # The first surveyed junction lies past the far side of the
        # short approach. Moving its endpoint would turn it back on itself.
        path = way((1,-.01,0),(2,0,0),(3,.12,0),(4,.2,0))
        self.assertEqual(self.draw([arm,guide],[path],[trunk]),[arm])

    def test_follow_a_neighbouring_road_across_a_misplaced_border_bend(self):
        # Both ends belong to the neighbouring network. The coarse
        # junction in between falls on the wrong side of the border.
        lines = [(5,LineString([(.02,-.2),(.02,-.1)])),
                 (5,LineString([(.02,-.1),(-.01,0)])),
                 (5,LineString([(-.01,0),(.02,.1)])),
                 (5,LineString([(.02,.1),(.02,.2)]))]
        path = way((1,.02,-.2),(2,.02,-.1),(3,.01,0),(4,.02,.1),(5,.02,.2))
        result = self.draw(lines,[path])
        self.assertEqual(len(result),3)
        self.assertTrue(result[-1][1].equals(LineString([(.02,-.1),(.01,0),(.02,.1)])))
        self.assertTrue(result[-1][1].disjoint(self.home))

    def test_keep_the_old_road_until_the_whole_loop_is_accounted_for(self):
        # A short section of a coarse loop lies wholly outside the
        # domestic mask. Removing it before verification would leave a gap.
        lower = (5,LineString([(.02,-.2),(.02,-.04)]))
        upper = (5,LineString([(.02,.04),(.02,.2)]))
        side = (5,LineString([(.02,-.04),(.02,.04)]))
        crossing = (5,LineString([(.02,-.04),(-.01,0),(.02,.04)]))
        inputs = [lower,side,upper,crossing]
        self.assertEqual(self.draw(inputs,[]),[lower,side,upper])
        path = way((1,.02,-.2),(2,.02,-.04),(3,.01,0),(4,.02,.04),(5,.02,.2))
        result = self.draw(inputs,[path])
        self.assertEqual(result[:2],[lower,upper])
        self.assertEqual(len(result),3)
        self.assertTrue(result[2][1].covers(Point(.01,0)))
