"""Arterial ends in the national survey and streets supplied by a city."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import LineString, Point

import arterials
import roads


def way(*nodes):
    return dict(nodes=[n for n,x,y in nodes],tags=dict(highway='primary'),
                geometry=[dict(lon=x,lat=y) for n,x,y in nodes])


class SurveyLinks(unittest.TestCase):
    def test_identify_repeated_traces_without_losing_approaches(self):
        def road(i,route,path,status='NS',name='Road'):
            return dict(attributes=dict(OBJECTID=i,ROUTEID=route,ROAD_FUNCTION='A',
                        ROAD_STATUS=status,LINK_NAME=name),geometry=dict(paths=[path]))
        # Reverse the survey direction and allow a small offset between
        # centre lines. Even a 2% extension can be a distinct approach.
        national = [
            road(1,'A',[(.1,.0001),(0,.0001)]),
            road(2,'A',[(0,0),(.1,0)],'N'),
            road(3,'A',[(0,0),(.1,0),(.1,.002)]),
            road(4,'B',[(0,.0002),(.1,.0002)]),
            road(5,'C',[(0,1),(.1,1)],name='Tol Express'),
            road(6,'C',[(0,1),(.05,1.1),(.1,1)],name='Tol Express'),
        ]
        motorway = dict(attributes=dict(OBJECTID=7,JALUR='A',STATUS='Operasi'),
                        geometry=dict(paths=[[(-.1,1),(.2,1)]]))
        layers = {'ids':dict(objectIds=list(range(1,7))),
                  'national0':dict(features=national),'toll':dict(features=[motorway])}
        with TemporaryDirectory() as tmp, patch('roads.query',side_effect=lambda f,l,name,**kw:layers[name]):
            result = [r['attributes']['OBJECTID'] for _,r in roads.links(Path(tmp))]
        self.assertEqual(result,[2,3,4,6,7])


class CityStreets(unittest.TestCase):
    def setUp(self):
        # Two arterials end at the city limits. A third, through road
        # crosses the southern approach without ending there.
        self.lines = [LineString([(-.05,0),(-.02,0)]),
                      LineString([(.02,0),(.05,0)]),
                      LineString([(-.04,-.02),(.04,-.02)])]
        self.arms = [[(-.05,0),(0,0)],[(0,0),(.05,0)],[(0,0),(0,-.04)]]
        self.streets = [way((10,-.04,0),(1,-.02,0),(2,-.01,.001),(3,0,0)),
                        way((3,0,0),(4,.02,0),(11,.04,0)),
                        way((3,0,0),(5,0,-.02))]

    def draw(self):
        rows = {i:dict(geometry=dict(paths=[arm])) for i,arm in enumerate(self.arms)}
        with patch('big_coast.windows',return_value=rows), \
             patch('openstreetmap.fetch',return_value=self.streets):
            return list(arterials.connections(Path('.'),self.lines,[True]*3,[]))

    def test_use_the_actual_bend_and_a_shared_street_node(self):
        self.streets.append(way((6,-.02,-.02),(5,0,-.02),(7,.02,-.02)))
        links = self.draw()
        self.assertEqual(len(links),3)
        self.assertTrue(any(line.covers(Point(-.01,.001)) for line in links))
        self.assertTrue(all(line.boundary.intersects(Point(0,0)) for line in links))

    def test_same_coordinates_do_not_establish_a_junction(self):
        self.streets.append(way((6,-.02,-.02),(8,0,-.02),(7,.02,-.02)))
        self.assertEqual(len(self.draw()),2)
        self.streets[1]['nodes'][0] = 9
        self.assertFalse(self.draw())

    def test_reject_a_cross_street_or_disconnected_approach(self):
        self.lines[0] = LineString([(-.02,.05),(-.02,0)])
        self.assertFalse(self.draw())
        self.lines[0] = LineString([(-.05,0),(-.02,0)])
        self.streets[0] = way((1,-.02,0),(2,-.01,.01),(3,0,0))
        self.assertFalse(self.draw())

    def test_faster_shortcut_cannot_replace_the_surveyed_street(self):
        # The city street takes a right-angle bend. The diagonal is
        # shorter but leaves the corridor by more than half a kilometre.
        self.lines[0] = LineString([(-.05,.01),(-.02,.01)])
        self.arms[0] = [(-.05,.01),(0,.01),(0,0)]
        self.streets[0] = way((10,-.04,.01),(1,-.02,.01),(2,0,.01),(3,0,0))
        self.streets.append(way((1,-.02,.01),(3,0,0)))
        self.assertTrue(any(l.covers(Point(0,.01)) for l in self.draw()))

    def test_a_side_street_does_not_prove_access_to_the_bypass(self):
        # A three-way junction beside a bypass reaches only one side.
        self.streets.extend([way((5,0,-.02),(6,-.01,-.02)),
                             way((5,0,-.02),(7,0,-.03))])
        self.assertEqual(len(self.draw()),2)

    def test_do_not_extend_a_private_street(self):
        self.streets[1]['tags']['access'] = 'private'
        self.assertFalse(self.draw())

    def test_reversing_the_sources_preserves_the_same_links(self):
        before = self.draw()
        self.lines = [line.reverse() for line in reversed(self.lines)]
        self.arms = [arm[::-1] for arm in reversed(self.arms)]
        for street in self.streets:
            street['nodes'].reverse()
            street['geometry'].reverse()
        self.assertEqual(set(self.draw()),set(before))

    def test_closed_road_has_no_free_approach(self):
        # The starting vertex of a ring is arbitrary.
        self.lines[0] = LineString([(-.02,0),(-.05,0),(-.05,.04),(-.02,0)])
        self.assertFalse(self.draw())

    def test_nearby_dead_end_cannot_complete_the_arterial(self):
        # The east street ends ten metres short of a different street.
        self.streets[1] = way((3,0,0),(4,.0199,0))
        self.streets.append(way((12,.02,0),(11,.04,0)))
        self.assertFalse(self.draw())
