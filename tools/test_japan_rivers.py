"""Trace the lower course using directed reaches from the national survey."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from shapely import LineString, STRtree, box

import coastal_sections as coast
import japan_rivers


class JapanRivers(unittest.TestCase):
    def test_read_shared_nodes_and_intermediate_points(self):
        xml = """<map xmlns:g="survey">
            <g:GM_Point id="a"><DirectPosition.coordinate>35 130</DirectPosition.coordinate></g:GM_Point>
            <g:GM_Point id="b"><DirectPosition.coordinate>34 131</DirectPosition.coordinate></g:GM_Point>
            <g:GM_Curve id="r"><g:GM_LineString id="part">
                <GM_PointRef.point idref="a"/><DirectPosition.coordinate>34.5 130.1</DirectPosition.coordinate>
                <GM_PointRef.point idref="b"/>
            </g:GM_LineString></g:GM_Curve>
            <g:GB02 id="river"><g:LOC idref="r"/><g:RIC>1234560001</g:RIC><g:DFD>true</g:DFD></g:GB02>
        </map>"""
        with TemporaryDirectory() as folder:
            path = Path(folder)/'W05.zip'
            with ZipFile(path,'w') as f:
                f.writestr('W05/KS-META-W05.xml','<meta/>')
                f.writestr('W05/W05.xml',xml)
            (line,code,directed), = japan_rivers.read(path)
        self.assertEqual(list(line.coords),[(130,35),(130.1,34.5),(131,34)])
        self.assertEqual(code,'1234560001')
        self.assertTrue(directed)

    def setUp(self):
        self.land = box(0,0,1,1)
        self.drawn = LineString([(.49,.09),(.5,.055),(.5,.005)])
        # The upper survey crosses the old course. Only the continuation
        # on the same river number carries that crossing to the sea.
        self.upper = LineString([(.505,.08),(.498,.05),(.498,.031)])
        self.lower = LineString([(.498,.031),(.498,-.002)])

    def trace(self, *, second='1234560001', directed=True, extra=(), roads=(), end=-1):
        records = [(self.upper,'1234560001',True),(self.lower,second,directed),*extra]
        ways = japan_rivers.channels(records)
        shores = [coast.grid(self.land.exterior)]
        rivers = [coast.grid(self.drawn)]
        count = japan_rivers.restore(shores, [], rivers, STRtree(roads), lambda p:ways)
        if count:
            self.assertIn(rivers[0][end],shores[0])
        else:
            self.assertEqual(rivers[0],coast.grid(self.drawn))
        return count

    def test_follow_one_numbered_course_to_its_shore_crossing(self):
        self.assertEqual(self.trace(),1)
        self.assertFalse(self.trace(second='1234560002'))
        self.assertFalse(self.trace(directed=False))
        self.lower = self.lower.reverse()
        self.assertFalse(self.trace())

    def test_reject_competing_outlets_and_changes_to_crossings(self):
        rival = LineString([(.505,.08),(.497,.05),(.497,-.002)])
        self.assertFalse(self.trace(extra=[(rival,'1234560002',True)]))
        self.assertFalse(self.trace(roads=[LineString([(.497,.02),(.499,.02)])]))

    def test_do_not_invent_a_final_leg_to_the_nearest_bank(self):
        self.lower = LineString([(.498,.031),(.498,.0002)])
        self.assertFalse(self.trace())

    def test_match_an_estuary_before_clipping_its_surveyed_course(self):
        # Both centrelines reach out into the bay. The old course
        # continues farther beyond the bank than the final inland bend.
        self.drawn = LineString([(.497,.02),(.5,.004),(.5,-.009)])
        self.upper = LineString([(.499,.02),(.499,.006),(.498,.003)])
        self.lower = LineString([(.498,.003),(.499,-.01)])
        self.assertEqual(self.trace(),1)
        self.assertFalse(self.trace(roads=[LineString([(.496,.002),(.499,.002)])]))
        self.drawn = self.drawn.reverse()
        self.assertEqual(self.trace(end=0),1)

    def test_reject_an_estuary_that_diverges_beyond_the_drawn_shore(self):
        self.drawn = LineString([(.497,.02),(.5,.004),(.5,-.009)])
        self.upper = LineString([(.499,.02),(.499,.006),(.498,.003)])
        self.lower = LineString([(.498,.003),(.498,0),(.485,-.009)])
        self.assertFalse(self.trace())

    def test_rejoin_the_inlet_instead_of_crossing_the_far_bank(self):
        # The old line crosses a harbour, then a narrow strip of land
        # before ending on the outer coast. The survey ends in the inlet.
        self.land = self.land.difference(box(.495,.001,1.1,.009))
        self.drawn = LineString([(.497,.02),(.5,.004),(.5,0)])
        self.upper = LineString([(.499,.02),(.499,.006),(.498,.003)])
        self.lower = LineString([(.498,.003),(.499,.0011)])
        self.assertEqual(self.trace(),1)
