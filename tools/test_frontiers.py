"""Surveyed bends in a national border, in plate millidegrees."""
import unittest
from unittest.mock import patch

from shapely import Point, Polygon, box

import frontiers


class BorderSurvey(unittest.TestCase):
    def setUp(self):
        self.home = [(0,0),(100,0),(100,50),(100,100),(0,100),(0,0)]
        self.other = [(100,50),(100,0),(200,0),(200,100),(100,100),(100,50)]
        # Both sides of the old straight border gain land. The survey
        # follows a bend into each country and rejoins at the corners.
        self.edge = [(100,0),(120,25),(80,75),(100,100)]
        self.survey = Polygon([(0,0),*self.edge,(0,100)])
        self.town = Point(110,25)

    def compare(self, lines, *, sites=(), tags=None, state=True):
        group = dict(india=[self.home[:]],countries=[self.other[:]],
                     states={'A':[self.home[::-1]]} if state else {})
        ways = [dict(tags=tags or {},geometry=[dict(lon=x/1000,lat=y/1000) for x,y in line])
                for line in lines]
        with patch('openstreetmap.fetch',return_value=ways):
            frontiers.refine(None,group,{'A':[self.survey]},[self.town,*sites],lambda paths,limit:None)
        national,other = Polygon(group['india'][0]),Polygon(group['countries'][0])
        self.assertTrue(national.touches(other))
        self.assertTrue(national.union(other).equals(box(0,0,200,100)))
        if state:
            self.assertTrue(national.equals(Polygon(group['states']['A'][0])))
        return national

    def test_share_the_complete_reversed_course_across_three_rings(self):
        result = self.compare([self.edge[1:][::-1],self.edge[:2]])
        self.assertTrue(result.equals(self.survey))

    def test_reject_disputed_maritime_or_incomplete_accounts(self):
        for tag in ('disputed','maritime'):
            self.assertTrue(self.compare([self.edge],tags={tag:'yes'}).equals(Polygon(self.home)))
        for lines in [[],[self.edge[:2],self.edge[2:]],[[(100,0),(100,100)]]]:
            self.assertTrue(self.compare(lines).equals(Polygon(self.home)))

    def test_no_change_if_a_town_is_lost_or_the_state_does_not_share_the_line(self):
        self.assertTrue(self.compare([self.edge],sites=[Point(90,75)]).equals(Polygon(self.home)))
        self.assertTrue(self.compare([self.edge],state=False).equals(Polygon(self.home)))
