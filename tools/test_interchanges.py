from math import dist
import unittest

from shapely import LineString, Polygon

import interchanges
import roads


def way(*nodes):
    return {'tags':{'oneway':'yes'},'nodes':[k for k,x,y in nodes],
            'geometry':[{'lon':x,'lat':y} for k,x,y in nodes]}


class Interchanges(unittest.TestCase):
    def setUp(self):
        # A curved ramp crosses a nearer motorway before merging with
        # the farther one. The national approach stops between OSM nodes.
        self.roads = [LineString([(-.01,0),(0,0)]),
                      LineString([(-.01,.003),(.02,.003)]),
                      LineString([(-.01,.006),(.02,.006)])]
        self.entry = way((1,-.01,0),(2,.002,0))
        self.ramp = way((2,.002,0),(3,.004,.003),(4,.008,.006))
        self.trunk = way((5,-.01,.006),(4,.008,.006),(6,.02,.006))

    def links(self,*ways):
        return list(interchanges.ramps(self.roads,interchanges.approaches(self.roads),ways))

    def test_follow_ramp_to_surveyed_merge_in_either_direction(self):
        ways = self.entry,self.ramp,self.trunk
        for _ in range(2):
            link, = self.links(*ways)
            expected = LineString([(0,0),(.002,0),(.004,.003),(.008,.006)])
            self.assertTrue(link.equals_exact(expected,1e-12))
            for edge in ways:
                edge['nodes'].reverse()
                edge['geometry'].reverse()

    def test_split_the_receiving_stroke_only_at_the_merge(self):
        ramp, = self.links(self.entry,self.ramp,self.trunk)
        strokes = list(roads.trace(self.roads,[True]*3,[ramp],Polygon()))
        self.assertEqual(len(strokes),5)  # Three roads, one split, one ramp.
        self.assertEqual(sum(dist(end,ramp.coords[-1])<1e-12 for _,_,line in strokes
                             for end in (line.coords[0],line.coords[-1])),3)

    def test_coincident_geometry_without_a_shared_node(self):
        self.trunk['nodes'][1] = 7
        self.assertEqual(self.links(self.entry,self.ramp,self.trunk),[])

    def test_require_both_arms_and_the_approach(self):
        self.assertEqual(self.links(self.entry,self.ramp,way((4,.008,.006),(6,.02,.006))),[])
        self.assertEqual(self.links(way((1,-.01,.001),(2,.002,0)),self.ramp,self.trunk),[])

    def test_no_turn_against_traffic(self):
        # Reverse only the ramp so it runs against the entry.
        self.ramp['nodes'].reverse()
        self.ramp['geometry'].reverse()
        self.assertEqual(self.links(self.entry,self.ramp,self.trunk),[])
