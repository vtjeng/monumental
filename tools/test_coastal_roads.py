import unittest
from unittest.mock import patch

from shapely import LineString, STRtree, box

import coastal_roads
import transport


class BridgeCrossings(unittest.TestCase):
    def setUp(self):
        # The coarser road cuts diagonally across a broad part of the
        # inlet. A bridge farther south crosses its narrowest part.
        self.old = LineString([(-.08,0),(-.03,0),(-.02,.009),(.02,.009),(.03,0),(.08,0)])
        self.gap = LineString([(-.02,.009),(.02,.009)])
        self.highway = LineString([(-.04,-.002),(-.02,0),(-.005,0),(.005,0),(.04,0)])
        self.deck = LineString([(-.005,0),(.005,0)])
        self.bounds = box(-.15,-.15,.15,.15)
        self.water = box(-.005,-.04,.005,.04).union(box(-.02,.005,.02,.04))

    def trace(self, highway=None, deck=None, water=None, bounds=None):
        from shapely.ops import substring
        deck = deck or self.deck
        change = coastal_roads.approaches(self.old,self.gap,highway or self.highway,deck)
        if change:
            a,b,new = change
            if coastal_roads.confirmed(substring(self.old,a,b),new,deck,bounds or self.bounds,water or self.water):
                return change

    def test_retrace_both_approaches_and_protect_junctions(self):
        branch = LineString([(-.02,.009),(-.02,.06)])
        for road in (self.highway,self.highway.reverse()):
            change = self.trace(road)
            self.assertIsNotNone(change)
            result = transport.revise(self.old,[change],STRtree([self.old]),0)
            self.assertAlmostEqual(result.intersection(self.water).length,.01)
            self.assertEqual(result.coords[0],self.old.coords[0])
            self.assertEqual(result.coords[-1],self.old.coords[-1])
            self.assertIsNone(transport.revise(self.old,[change],STRtree([self.old,branch]),0))

    def test_reject_flyover_missing_coverage_and_wet_tie(self):
        self.assertIsNone(self.trace(deck=LineString([(.022,0),(.033,0)])))
        self.assertIsNone(self.trace(bounds=box(-.031,-.05,.05,.05)))
        self.assertIsNone(self.trace(water=self.water.union(box(-.033,-.01,-.030,.01))))

    def test_continue_a_renumbered_approach_through_a_fork(self):
        # The highway number now follows a bypass. Only the old number
        # connects the town approach and bridge across a change of class.
        def way(a,b,kind='trunk',number='A',bridge='no'):
            return {'tags':{'highway':kind,'ref:old':number,'bridge':bridge},
                    'geometry':[{'lon':x,'lat':y} for x,y in (a,b)]}
        west,_,a,b,east = self.highway.coords
        fork = (.009,0)
        ways = [way(west,a),way(a,b,bridge='yes'),way(b,fork),
                way(fork,(.011,.001)),way(fork,east,'primary')]
        def trace():
            return [edit for road,deck in coastal_roads.crossings(ways,.003)
                    if (edit:=self.trace(road,deck))]
        self.assertEqual(len(trace()),1)
        ways[-1] = way(fork,east,'primary','B')
        self.assertFalse(trace())

    def test_discover_a_numbered_branch_only_at_a_shared_vertex(self):
        def way(a,b,ref='A',bridge='no'):
            return dict(tags=dict(ref=ref,bridge=bridge),
                        geometry=[dict(lon=x,lat=y) for x,y in (a,b)])
        through = [way((-.08,0),(-.01,0)),way((-.01,0),(.01,0),bridge='yes'),
                   way((.01,0),(.02,0)),way((.02,0),(.09,0))]
        def candidates(point):
            return list(coastal_roads.surveyed_junctions(through+[way(point,(.02,.08),'B')]))
        deck,arms = candidates((.02,0))[0]
        self.assertTrue(arms[0].covers(deck))
        self.assertEqual({arm.coords[0] for arm in arms},{(.02,0)})
        self.assertFalse(candidates((.019,0)))
        self.assertFalse(candidates((.02,-.01)))

    def test_relocate_a_bridge_junction_only_with_all_three_approaches(self):
        # The old junction is on the bank. Moving only the bridge road
        # would detach it from the two roads on the far side.
        node = (.014,.01)
        a,b,c = (-.09,0),(.09,0),(.02,.09)
        old = [LineString([a,(-.035,0),node]),LineString([node,(.045,0),b]),
               LineString([c,(.02,.04),node])]
        centre = (.02,0)
        deck = LineString([(-.01,0),(.01,0)])
        arms = tuple(LineString([centre,end]) for end in (a,b,c))
        water = box(-.009,-.015,.009,.015)
        options = [(deck,arms)]

        def draw(candidates=options,lines=old,mask=water):
            result = list(lines)
            with patch('coastal_roads.surveyed_junctions',return_value=candidates), \
                 patch('worldcover.coverage',return_value=(self.bounds,mask)):
                coastal_roads.restore_junctions(None,result,[(0,old[0].intersection(water))],[])
            return result

        revised = draw()
        self.assertTrue(revised[0].covers(deck))
        for line,end in zip(revised,(a,b,c)):
            self.assertEqual({line.coords[0],line.coords[-1]},{centre,end})
        self.assertEqual(draw([(deck,(arms[0],arms[1],arms[1]))]),old)
        other = (deck,(*arms[:2],LineString([centre,(.024,.015),(.02,.04),c])))
        self.assertNotEqual(draw([other]),old)
        self.assertEqual(draw(options+[other]),old)
        spur = LineString([(.02,.026),(.04,.026)])
        self.assertEqual(draw(lines=old+[spur]),old+[spur])
        self.assertEqual(draw(mask=water.union(box(.018,.02,.023,.03))),old)
