"""A gap alone does not establish a confluence."""
import unittest

from shapely import LineString, STRtree, box

import coastal_sections as coast
import directed_forks


class DirectedForks(unittest.TestCase):
    def setUp(self):
        self.fork = (.501, .501)
        # Each of the three surveyed arms crosses its counterpart on
        # the simplified sheet a little way back from the junction.
        self.side = LineString([(.498,.54), (.499,.521), self.fork])
        self.trunk = LineString([(.46,.498), self.fork, (.54,.498)])
        self.drawn = [LineString([(.5,.54), (.5,.502)]),
                      LineString([(.46,.5), (.54,.5)])]

    def restore(self, *, extra=(), roads=()):
        survey = STRtree([self.side, self.trunk, *extra])
        rivers = list(map(coast.grid, self.drawn))
        land = coast.grid(box(.46,.45,.54,.55).exterior)
        directed_forks.restore([land], [], rivers, STRtree(roads), lambda p: survey)
        return rivers

    def test_preserve_outer_ends_and_split_receiver_at_surveyed_vertex(self):
        for swapped in (False, True):
            if swapped:
                self.drawn = [r.reverse() for r in self.drawn]
            result = self.restore()
            self.assertEqual(len(result), 3)
            tips = [pt for path in result for pt in (path[0],path[-1])]
            self.assertCountEqual(tips, [coast.vertex(self.fork)]*3 +
                                  [(50000,54000), (46000,50000), (54000,50000)])

    def test_require_an_incoming_reach_and_a_shared_survey_vertex(self):
        self.side = self.side.reverse()
        self.assertEqual(self.restore(), list(map(coast.grid, self.drawn)))
        self.side = self.side.reverse()
        self.trunk = LineString([(.46,.498), (.49,.501), (.51,.501), (.54,.498)])
        self.assertEqual(self.restore(), list(map(coast.grid, self.drawn)))

    def test_keep_other_junctions_and_road_crossings(self):
        crossing = LineString([(.49,.5004), (.51,.5004)])
        self.assertEqual(self.restore(roads=[crossing]), list(map(coast.grid, self.drawn)))
        self.drawn.append(LineString([(.508,.48), (.508,.5)]))
        self.assertEqual(self.restore(), list(map(coast.grid, self.drawn)))

    def test_reject_two_equally_plausible_confluences(self):
        offset = (.502, .501)
        other = [LineString([(.497,.54), offset]), LineString([(.46,.499), offset, (.54,.499)])]
        self.assertEqual(self.restore(extra=other), list(map(coast.grid, self.drawn)))

    def test_outflow_cannot_lead_up_the_loose_branch(self):
        # Only one of the three arms points away from the junction.
        # Its crossing here is on the isolated side of the gap.
        self.side = LineString([(.46,.498), self.fork])
        self.trunk = LineString([(.54,.498), self.fork, (.499,.521)])
        self.assertEqual(self.restore(), list(map(coast.grid, self.drawn)))

    def test_require_a_tie_on_each_arm(self):
        self.trunk = LineString([(.46,.498), self.fork, (.54,.502)])
        self.assertEqual(self.restore(), list(map(coast.grid, self.drawn)))
