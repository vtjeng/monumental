"""Read MLIT W05 river reaches and match directed channels to the Japan sheet."""
from collections import defaultdict
from functools import lru_cache
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import shapefile
from shapely import LineString, MultiLineString, Point, STRtree, get_parts, line_merge
from shapely.geometry import shape
from shapely.ops import substring

import river_courses
from town_links import archive_path


def read(archive):
    """Read shared nodes, intermediate points and flow flags in JPGIS order."""
    nodes, curves, records = {}, {}, {}

    def xy(text):
        lat, lon = text.split()
        return float(lon), float(lat)

    # Process one feature at a time. The Hokkaido XML alone is over 1 GB.
    with ZipFile(archive) as z:
        path, = [f for f in z.namelist() if f.endswith('.xml') and 'META' not in f]
        with z.open(path) as stream:
            for _, item in ET.iterparse(stream):
                key = item.get('id')
                if not key:
                    continue
                tag = item.tag.rsplit('}', 1)[-1]
                if tag == 'GM_Point':
                    nodes[key] = xy(item.findtext('.//DirectPosition.coordinate'))
                elif tag == 'GM_Curve':
                    points = [nodes[p.get('idref')] if p.tag == 'GM_PointRef.point' else xy(p.text)
                              for p in item.iter() if p.tag in ('GM_PointRef.point', 'DirectPosition.coordinate')]
                    curves[key] = LineString(points)
                elif tag == 'GB02':
                    code = item.findtext('{*}RIC')
                    directed = item.findtext('{*}DFD') in ('true', '1')
                    records[item.find('{*}LOC').get('idref')] = code, directed
                else:
                    continue
                item.clear()
    for key, (code, directed) in records.items():
        yield curves[key], code, directed


def channels(records):
    # Unnumbered reaches can share a basin code ending in 0000. Never
    # assemble them into a single course or reverse a surveyed reach.
    grouped = defaultdict(list)
    for line, code, directed in records:
        if directed and code and not code.endswith('0000'):
            grouped[code].append(line)
    return STRtree([part for group in grouped.values()
                    for part in get_parts(line_merge(MultiLineString(group), directed=True))])


def surveys(folder):
    # National Land Numerical Information, W05. Each prefecture has
    # one published edition, grouped here by the final prefecture code.
    editions = [(1,9), (7,7), (14,8), (18,7), (24,8), (30,9), (35,8), (39,6), (47,7)]
    with shapefile.Reader(folder/'gm-jpn-all_u_2_2'/'polbnda_jpn.shp') as src:
        areas = [(shape(r.shape), int(r.record.adm_code[:2])) for r in src.iterShapeRecords()
                 if r.record.adm_code[:2].isdigit()]
    index = STRtree([area for area, _ in areas])

    @lru_cache(maxsize=None)
    def network(code):
        year = next(y for last, y in editions if code <= last)
        series = f'W05-{year:02d}'
        url = f'https://nlftp.mlit.go.jp/ksj/jpgis/data/W05/{series}/{series}_{code:02d}.zip'
        return channels(read(archive_path(folder, url)))

    return lambda tip: network(areas[index.nearest(tip)][1])


def follows_course(old, new):
    # The directed survey must follow the same lower reach to the coast.
    # Reject nearby parallel systems that cross once and then diverge.
    if not isinstance(old, LineString):
        return False
    samples = [old.interpolate(i/5, normalized=True) for i in range(6)]
    offsets = [new.project(p) for p in samples]
    return (all(a < b for a, b in zip(offsets, offsets[1:]))
            and all(new.distance(p) < .008 for p in samples))


def restore(shores, lakes, rivers, roads, lookup):
    def candidates(tip, shore):
        if shore.distance(tip) > .01:
            return
        network = lookup(tip)
        for i in network.query(tip, predicate='dwithin', distance=.008):
            line = network.geometries[i]
            if tip.distance(Point(line.coords[-1])) <= .05:
                yield substring(line, max(0, line.project(tip)-.25), line.length)

    # The national centreline can continue into a bay. Clip at its
    # unique crossing of the drawn shore, never extend it over land.
    return river_courses.retrace(rivers, shores, lakes, roads, set(), candidates,
                                 overshoot=.02, verify=follows_course, include_estuaries=True)
