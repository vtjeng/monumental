"""Check the state survey against an artificial coastal district."""
import unittest
from unittest.mock import patch

from shapely import LineString, Polygon, box

import state_edges


class StateSurvey(unittest.TestCase):
    def test_move_a_detached_district_with_its_coastal_and_inland_parts(self):
        # The atlas puts a detached district at the northern end of the
        # coast. The survey locates it farther south, in two pieces.
        host = box(0,0,500,1000)
        old = box(0,700,60,800)
        south = box(5,100,25,130)
        north = box(15,150,45,170)
        shore = Polygon([(0,0),(500,0),(500,1000),(0,1000),(5,130),(5,100)])
        def ring(p):
            return list(p.exterior.coords)
        def attempt(routes=(),pieces=(south,north)):
            group = {'india':[ring(host)],'coast':[ring(host)],
                     'states':{'A':[ring(host.difference(old))],'B':[ring(old),ring(box(1600,0,2000,400))]}}
            survey = {'A':[shore.difference(south.union(north))],
                      'B':[*pieces,box(1600,0,2000,400)]}
            state_edges.reconcile(None,group,survey,routes)
            return group
        group = attempt()
        states = group['states']
        self.assertEqual(group['coast'],group['india'])
        self.assertEqual(len(states['B']),3)
        for part in (south,north):
            self.assertTrue(any(Polygon(r).equals(part) for r in states['B']))
        self.assertTrue(Polygon(group['coast'][0]).boundary.covers(LineString([(5,100),(5,130)])))
        self.assertTrue(Polygon(states['A'][0]).covers(old))
        self.assertEqual(len(states['A']),2)
        # A route on the old shore prevents a change to any layer.
        route = LineString([(2,105),(2,120)])
        for alt in (attempt([route]),attempt(pieces=[old,south,north])):
            self.assertEqual(alt['states']['B'][0],ring(old))
            self.assertEqual(alt['india'],[ring(host)])

    def test_restore_an_undersized_district_across_the_ring_start(self):
        # The national coast starts halfway along the district. Its new
        # survey stretches both inland and out to a small promontory.
        coast = [(0,60),(0,0),(500,0),(500,300),(0,300),(0,60)]
        host = Polygon(coast)
        old = box(0,50,12,70)
        district = box(-5,30,30,90)
        other = box(1000,0,1200,300)
        def attempt(water,neighbours=()):
            group = {'india':[coast],'coast':[coast],
                     'states':{'A':[list(host.difference(old).exterior.coords)],
                               'B':[list(p.exterior.coords) for p in [old,other,*neighbours]]}}
            survey = {'A':[host.difference(district)],'B':[district,other]}
            with patch('worldcover.coverage',return_value=(box(-1,-1,1,1),water)):
                state_edges.reconcile(None,group,survey,[])
            return group
        group = attempt(Polygon())
        self.assertTrue(Polygon(group['states']['B'][0]).equals(district))
        self.assertTrue(Polygon(group['india'][0]).covers(district))
        self.assertEqual(group['india'],group['coast'])
        # Water contradicts the extension, or the apparent district is
        # actually a group of separate territories in the drawing.
        for skipped in [attempt(box(-1,-1,0,1)),attempt(Polygon(),[box(0,75,5,85)])]:
            self.assertEqual(skipped['india'],[coast])
            self.assertTrue(Polygon(skipped['states']['B'][0]).equals(old))
