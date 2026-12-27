import unittest

from shapely import LineString

from river_seams import joins, connect


class RiverSeamsTest(unittest.TestCase):
    def setUp(self):
        # The two sheets disagree by about 20 m. Only the eastern
        # half has a route out. Drawing order need not follow the flow.
        self.west = [(-.03,.1),(-.0001,.1)]
        self.east = [(.03,.1),(.0001,.1)]
        self.records = [('',self.west),('',self.east)]
        self.water = {self.east[0]}
        self.flow = {1:(0,10,LineString([self.west[0],self.east[0]]))}

    def find(self):
        return joins(self.records,self.water,lambda tips:self.flow,.5)

    def test_reconnect_before_selecting_the_visible_reaches(self):
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})
        self.records.reverse()
        self.west.reverse()
        self.assertEqual(self.find(),{self.west[0]:self.east[-1]})

    def test_no_flow_evidence(self):
        self.flow.clear()
        self.assertFalse(self.find())

    def test_wrong_flow(self):
        self.flow[1] = (0,10,self.flow[1][2].reverse())
        self.assertFalse(self.find())

    def test_competing_channel(self):
        self.records.append(('',[(.0002,.1),(.02,.2)]))
        self.assertFalse(self.find())

    def test_two_independent_outlets(self):
        self.water.add(self.west[0])
        self.assertFalse(self.find())

    def test_no_outlet(self):
        self.water.clear()
        self.assertFalse(self.find())

    def test_parallel_headwaters(self):
        self.east[0] = (-.03,.101)
        self.assertFalse(self.find())

    def test_wider_gap_requires_a_matching_name_and_flow(self):
        self.east[-1] = (.005,.1)
        self.assertFalse(self.find())
        self.records = [('Brook',line) for _,line in self.records]
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})
        self.flow[1] = (0,10,self.flow[1][2].reverse())
        self.assertFalse(self.find())

    def test_join_without_doubling_back_over_the_cut(self):
        tip,bend,target = (.0003,.1005),(-.0002,.1005),(-.0003,.1)
        for order in (1,-1):
            line = [(-.03,.1),bend,tip][::order]
            connect(line,{tip:target})
            self.assertEqual(line[::order],[(-.03,.1),bend,target])
            # A genuine bend towards the gap stays on the drawing.
            line = [(-.03,.1),bend,tip][::order]
            beyond = (.001,.1)
            connect(line,{tip:beyond})
            self.assertEqual(line[::order],[(-.03,.1),bend,tip,beyond])

    def test_sheet_cut_can_be_closer_to_the_first_bend_than_the_end(self):
        # A slight hook at the cut brings the first bend closer to the
        # other sheet. Joining the bend would leave a dangling spur.
        self.west[-1] = (-.0006,.1)
        self.east[-1] = (.0008,.0996)
        self.east.insert(-1,(.0006,.1))
        self.records = [('Brook',line) for _,line in self.records]
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})
        self.records[1] = ('Other',self.east)
        self.assertFalse(self.find())
        self.records[1] = ('Brook',self.east)
        self.flow[1] = (0,10,self.flow[1][2].reverse())
        self.assertFalse(self.find())

    def test_existing_vertex_at_a_surveyed_fork(self):
        junction = (.005,.1)
        self.east[:] = [self.east[0],junction,(.005,.13)]
        self.flow = {1:(3,10,LineString([self.west[0],junction])),
                     2:(3,15,LineString([self.east[-1],junction])),
                     3:(0,25,LineString([junction,self.east[0]]))}
        self.assertEqual(self.find(),{self.west[-1]:junction})
        # Two nearby lines without a common downstream reach.
        self.flow[2] = (0,15,self.flow[2][2])
        self.assertFalse(self.find())

    def test_short_tributary_at_a_bend_away_from_a_sheet_edge(self):
        # The finer survey ends just short of a bend. The coarse survey
        # records the receiving channel but misses the tributary.
        tip = (.2,.1002)
        vertex = (.2,.1)
        self.records = [('',[(.2,.12),tip]),('',[(.15,.1),vertex,(.25,.1)])]
        self.water = {(.25,.1)}
        self.flow = {1:(0,10,LineString([(.15,.1),(.25,.1)]))}
        self.assertEqual(self.find(),{tip:vertex})
        self.flow[1] = (0,10,LineString([(.2,.08),(.2,.12)]))
        self.assertFalse(self.find())

    def test_outlet_through_an_interior_junction(self):
        junction = (.02,.1)
        self.east.insert(1,junction)
        self.records.append(('',[junction,(.02,.08)]))
        self.water = {(.02,.08)}
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})

    def test_nearby_side_channel_does_not_determine_the_flow(self):
        # The westward spur touches the tip but ceases to follow the
        # survey on either side of the seam.
        self.flow = {1:(0,4,LineString([(.01,.11),self.west[-1],(-.01,.11)])),
                     2:(0,35,LineString([(-.02,.101),(.02,.101)]))}
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})

    def test_equally_good_opposing_flows(self):
        self.flow[2] = (0,10,self.flow[1][2].reverse())
        self.assertFalse(self.find())

    def test_do_not_chain_two_gaps_to_reach_the_coast(self):
        # Three sheets, only the last one drains. The evidence for one
        # extension must not become evidence for the next.
        self.west[0] = (-.4999,.1)
        self.records.append(('',[(-.6,.1),(-.5001,.1)]))
        self.flow[1] = (0,10,LineString([(-.6,.1),(.03,.1)]))
        self.assertEqual(self.find(),{self.west[-1]:self.east[-1]})

    def test_two_possible_exits_for_one_component(self):
        self.west[0] = (-.4999,.1)
        self.records.append(('',[(-.6,.1),(-.5001,.1)]))
        self.water.add((-.6,.1))
        self.flow[2] = (0,10,LineString([(-.4,.1),(-.6,.1)]))
        self.assertFalse(self.find())

    def test_do_not_bridge_a_gap_to_a_distant_vertex(self):
        # A nearby segment alone cannot justify extending the branch
        # to a remote endpoint of that line.
        self.records = [('Brook',self.west),('Brook',[(.02,.1),(-.02,.101)])]
        self.water = {(.02,.1)}
        self.assertFalse(self.find())
