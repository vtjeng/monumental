"""Check the state survey against an artificial coastal district."""
import unittest
from unittest.mock import patch

from shapely import LineString, Polygon, box

import state_edges


class StateSurvey(unittest.TestCase):
    def test_restore_both_sides_of_a_district_without_moving_its_river_mouth(self):
        # The two dry sections straddle the same state's northern
        # and southern borders. The point between them is a river mouth.
        shore = [(0,0),(500,0),(500,300),(0,300),(0,150),(0,0)]
        host = Polygon(shore)
        district = box(0,70,100,230)
        arcs = [LineString([(0,y-.03),(-.01,y),(0,y+.03)]) for y in (.07,.23)]
        # The administrative survey runs past one shore and stops
        # just short of the other. Its shared inland edge is distinct.
        border = Polygon([(-11,70),(98,70),(98,230),(-9,230)])

        def attempt(region=border,others=(),sections=arcs):
            states = {'A':[list(host.difference(district).exterior.coords)],
                      'B':[list(district.exterior.coords)]}
            group = {'coast':[shore],'india':[shore],'states':states}
            reference = {'B':[region,*others]}
            # The survey only shares the inland boundary of the district.
            reference['A'] = [Polygon([(-11,0),(500,0),(500,300),(-9,300),
                                       (-9,230),(98,230),(98,70),(-11,70)])]
            with patch('water_edges.dry_sections',return_value=[]):
                pins = state_edges.shared_coast(None,group,reference,sections,[],True)
            self.assertEqual(group['coast'],group['india'])
            self.assertIn((0,150),group['coast'][0])
            return group,pins

        group,pins = attempt()
        self.assertEqual(len(pins),2)
        a,b = (Polygon(group['states'][key][0]) for key in ('A','B'))
        self.assertTrue(a.touches(b))
        self.assertTrue(a.union(b).equals(Polygon(group['coast'][0])))
        self.assertTrue(a.boundary.intersection(b.boundary).covers(LineString([(98,70),(98,230)])))
        for pin in pins:
            for ring in (group['coast'][0],a.exterior.coords,b.exterior.coords):
                self.assertIn(pin,ring)
        for refused,_ in [attempt(others=[district]),attempt(region=box(1,70,95,230)),attempt(sections=arcs[:1])]:
            self.assertEqual(refused['coast'],[shore])
            self.assertTrue(Polygon(refused['states']['B'][0]).equals(district))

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
