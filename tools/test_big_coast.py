"""Check complete survey retrieval independently of map content."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from shapely import Point, Polygon

import big_coast


class SurveyWindows(unittest.TestCase):
    def test_dense_window_includes_all_quadrants_and_shared_edges_once(self):
        # The central point occurs in all four subqueries. The server
        # returns at most two records and warns about any truncation.
        points = [Point(x,y) for x in (-.1,.1) for y in (-.1,.1)]+[Point(0,0)]
        def fetch(layer,geometry,**kwargs):
            area = Polygon(json.loads(geometry)['rings'][0])
            rows = [dict(attributes=dict(OBJECTID=i)) for i,p in enumerate(points) if area.covers(p)]
            return dict(features=rows[:2],exceededTransferLimit=len(rows)>2)

        with TemporaryDirectory() as tmp, patch('big_coast.request',side_effect=fetch) as requests:
            for _ in range(2):
                records = big_coast.windows(Path(tmp),[(0,0)],(7,),.12)
                self.assertEqual(set(records),{(7,i) for i in range(5)})
            self.assertEqual(requests.call_count,5)

    def test_distinguish_filtered_road_windows(self):
        def fetch(layer,where,outFields,**kwargs):
            self.assertEqual(outFields,'OBJECTID,FGSRJL')
            return dict(features=[dict(attributes=dict(OBJECTID=int(where[-1])))])

        with TemporaryDirectory() as tmp, patch('big_coast.request',side_effect=fetch) as requests:
            for kind in (1,2,1):
                rows = big_coast.windows(Path(tmp),[(0,0)],(833,),.08,
                                         fields=('FGSRJL',),where=f'FGSRJL={kind}')
                self.assertEqual(set(rows),{(833,kind)})
            self.assertEqual(requests.call_count,2)

    def test_stop_when_coincident_points_exceed_the_limit(self):
        with TemporaryDirectory() as tmp, patch('big_coast.request',return_value={
                'features':[],'exceededTransferLimit':True}):
            with self.assertRaisesRegex(ValueError,'Incomplete BIG survey'):
                big_coast.windows(Path(tmp),[(0,0)],(7,),.12)
