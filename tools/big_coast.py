"""BIG Rupabumi Indonesia, layer 21. Cache the national coastline by object ID."""
from functools import lru_cache
import json
import subprocess
from urllib.parse import urlencode

from shapely import LineString, MultiLineString, get_parts, line_merge


SERVICE = 'https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer'


def request(layer=21,**options):
    url = f'{SERVICE}/{layer}/query?'+urlencode(dict(**options,f='json'))
    raw = subprocess.check_output(['curl','--compressed','-fsS','--retry','2','--max-time','120',url])
    data = json.loads(raw)
    if 'error' in data:
        raise ValueError(data['error'])
    return data


def paths(folder):
    folder.mkdir(exist_ok=True)
    index = folder/'ids.json'
    if not index.exists():
        index.write_text(json.dumps(request(where='1=1',returnIdsOnly='true')))
    ids = sorted(json.loads(index.read_bytes())['objectIds'])
    if not ids or len(set(ids))!=len(ids):
        raise ValueError('Review BIG coastline index')
    for start in range(0,len(ids),1000):
        batch = ids[start:start+1000]
        file = folder/f'{start}.json'
        if file.exists():
            data = json.loads(file.read_bytes())
        else:
            data = request(where=f'OBJECTID BETWEEN {batch[0]} AND {batch[-1]}',
                           outFields='OBJECTID',outSR=4326,maxAllowableOffset=.00015,geometryPrecision=6)

        def usable(row):
            parts = (row.get('geometry') or {}).get('paths')
            # BIG 15737 repeats the same point even at native precision.
            # Retain the source row for the ID check. It draws no line.
            if row['attributes']['OBJECTID']==15737 and parts:
                return True
            return parts and all(len(set(map(tuple,q)))>1 for q in parts)

        # Generalisation can collapse a tiny island or one section of a
        # multipart shore. Request that entire record at native precision.
        rows = {row['attributes']['OBJECTID']:row for row in data['features'] if usable(row)}
        missing = [key for key in batch if key not in rows]
        for j in range(0,len(missing),25):
            exact = request(objectIds=','.join(map(str,missing[j:j+25])),outFields='OBJECTID',outSR=4326)
            for row in exact['features']:
                rows[row['attributes']['OBJECTID']] = row
        if sorted(rows)!=batch:
            raise ValueError(f'Incomplete BIG coastline batch {start}')
        if not file.exists() or missing:
            file.write_text(json.dumps({'features':[rows[i] for i in batch]},separators=(',',':')))
        for key in batch:
            for path in rows[key]['geometry']['paths']:
                if len(set(map(tuple,path)))>1:
                    yield path


@lru_cache(maxsize=1)
def coastlines(folder):
    # Join only coincident endpoints. An open line can end at an
    # international border or a river mouth. Never close it with a chord.
    closed,fragments = [],[]
    for coords in paths(folder/'big'):
        # Native-precision retries must meet their neighbours on the
        # same six-decimal grid as the original batches.
        for j in (0,-1):
            coords[j] = [round(v,6) for v in coords[j]]
        if coords[0]==coords[-1]:
            if len(coords)>=4:
                closed.append(LineString(coords))
        else:
            fragments.append(coords)
    return closed+list(get_parts(line_merge(MultiLineString(fragments))))
