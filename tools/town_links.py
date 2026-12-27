"""Cross-reference Natural Earth populated places with GeoNames cities."""
from collections import defaultdict
from io import TextIOWrapper
import subprocess
from zipfile import ZipFile

import shapefile


def match(anchors, records):
    # Recover the original record from the position as stored in the atlas.
    # Never choose between coincident points or search by proximity alone.
    identifiers = defaultdict(set)
    for xy,code in anchors:
        identifiers[xy].add(code)
    wanted = defaultdict(list)
    for xy,ids in identifiers.items():
        if len(ids)==1:
            wanted[next(iter(ids))].append(xy)
    links = {}
    for line in records:
        fields = line.rstrip().split('\t',7)
        code = fields[0]
        if code in wanted and fields[6]=='P':
            position = round(float(fields[5]),4),round(float(fields[4]),4)
            names = {s.casefold() for s in [*fields[1:3],*fields[3].split(',')] if s}
            for xy in wanted[code]:
                links[xy] = code,position,names
    return links


def load(folder, fetch):
    sources = ['https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_populated_places.zip',
               'https://download.geonames.org/export/dump/cities500.zip']
    paths = [folder/url.split('/')[-1] for url in sources]
    for path,url in zip(paths,sources):
        if path.exists():
            continue
        if not fetch:
            return {}
        folder.mkdir(parents=True,exist_ok=True)
        temp = path.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','2',url,'-o',str(temp)],check=True)
        temp.replace(path)

    places,cities = paths
    with shapefile.Reader(str(places)) as atlas, ZipFile(cities) as archive:
        anchors = ((tuple(round(v,4) for v in item.shape.points[0][:2]),str(item.record.GEONAMESID))
                   for item in atlas.iterShapeRecords())
        with archive.open('cities500.txt') as file:
            return match(anchors,TextIOWrapper(file,encoding='utf8'))
