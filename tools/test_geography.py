"""Exercise the shared geography review on small, invented drawings."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shapely import LineString, box

import geography as geo


def rings(*polygons):
    return geo.shapes([list(p.exterior.coords) for p in polygons])


class Geography(unittest.TestCase):
    def test_clip_a_diagonal_at_the_actual_shore(self):
        # Subtracting the rounded land portion from the original line
        # can spuriously report the entire oblique segment as offshore.
        route = LineString([(0,0),(5,3)])
        land = rings(box(-1,-1,2,4))
        (kind,path), = geo.crossings(route,land,rings())
        self.assertEqual(kind,'open water')
        self.assertAlmostEqual(path[0][0],2)
        self.assertAlmostEqual(path[0][1],1.2)

    def test_inland_island_and_shared_boundary(self):
        land = rings(box(0,0,5,10),box(5,0,10,10))
        lakes = rings(box(1,1,9,9),box(4,4,6,6))
        parts = list(geo.crossings(LineString([(0,5),(10,5)]),land,lakes))
        self.assertEqual(sorted((k,round(LineString(p).length)) for k,p in parts),
                         [('inland water',3),('inland water',3)])

    def test_grouping_stops_at_the_review_radius(self):
        # Adjacent marks are 2.2 km apart at the equator. The third
        # should start a new area even though it is close to the second.
        rows = [dict(region='home',kind='near',mode='roads',metres=50,xy=(x,0))
                for x in (0,.02,.04)]
        rows.append(dict(rows[0],region='surroundings'))
        self.assertEqual([len(g) for g in geo.groups(rows)],[2,1,1])
        self.assertAlmostEqual(geo.distance((0,60),(1,60)),geo.distance((0,0),(1,0))/2)

    def test_compare_only_complete_survey_coverage(self):
        tiles = {'west':box(0,0,1,1),'east':box(1,0,2,1)}
        issue = dict(mode='railways',kind='open water',path=[(.5,.4),(1.5,.4)])
        def tile(folder,name,code):
            return tiles[name] if code=='BA040' else geo.Polygon()
        with patch.object(geo.survey,'tile',tile):
            geo.compare(issue,{'west':tiles['west']},None)
            self.assertNotIn('survey',issue)
            geo.compare(issue,tiles,None)
            self.assertEqual(issue['survey'],'100% on land')

    def test_offline_gallery_with_no_cached_surveys(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with patch.object(geo,'RESULTS',folder):
                self.assertFalse(geo.references(folder))
            case = dict(volume='sample',title='</script>',rows=[],units='zoom')
            geo.write([case],folder)
            self.assertIn(r'\u003c/script>',(folder/'geography.html').read_text())
