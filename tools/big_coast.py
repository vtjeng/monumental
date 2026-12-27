"""BIG Rupabumi Indonesia, layer 21. Cache the national coastline by object ID."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from functools import lru_cache
import json
import subprocess
from urllib.parse import urlencode

from shapely import LineString, MultiLineString, box, get_parts, line_merge, union_all


SERVICE = 'https://geoservices.big.go.id/rbi/rest/services/BASEMAP/Rupabumi_Indonesia/MapServer'


class ServerError(ValueError):
    """A failed query on the BIG server."""


def request(layer=21,**options):
    url = f'{SERVICE}/{layer}/query?'+urlencode(dict(**options,f='json'))
    raw = subprocess.check_output(['curl','--compressed','-fsS','--retry','2','--max-time','120',url])
    data = json.loads(raw)
    if 'error' in data:
        if data['error'].get('code')==500:
            raise ServerError(data['error'])
        raise ValueError(data['error'])
    return data


def windows(cache, locations, layers, radius, *, fields=('NAMOBJ',), where=''):
    """Read BIG features around a set of points at each requested scale."""
    cache.mkdir(exist_ok=True)
    # The original named surveys keyed the cache by additional fields only.
    signature = (','.join(fields[1:]) if fields[:1]==('NAMOBJ',) and not where
                 else json.dumps([fields,where]))

    def fetch(layer, points, span=radius):
        squares = [box(x-span,y-span,x+span,y+span) for x,y in points]
        rings = [list(p.exterior.coords) for p in get_parts(union_all(squares))]
        geometry = json.dumps({'rings':[[[round(x,6),round(y,6)] for x,y in ring]
                              for ring in rings]},separators=(',',':'))
        key = sha256((geometry+signature).encode()).hexdigest()[:16]
        path = cache/f'{layer}-{key}.json'
        if path.exists():
            data = json.loads(path.read_bytes())
        else:
            try:
                data = request(layer,geometry=geometry,geometryType='esriGeometryPolygon',
                               inSR=4326,spatialRel='esriSpatialRelIntersects',outSR=4326,
                               outFields=','.join(('OBJECTID',*fields)),maxAllowableOffset=.00004,
                               geometryPrecision=6,where=where or '1=1')
            except ServerError:
                # Some disjoint searches fail as a group. Cache the
                # combined result only after every part has succeeded.
                half = len(points)//2
                if not half:
                    raise
                data = {'features':fetch(layer,points[:half],span)+fetch(layer,points[half:],span)}
            path.write_text(json.dumps(data,separators=(',',':')))
        if data.get('exceededTransferLimit'):
            half = len(points)//2
            if half:
                return fetch(layer,points[:half],span)+fetch(layer,points[half:],span)
            # Even one search window can exceed the server limit. Split
            # the area until complete or at the survey's coordinate grid.
            # The layer and object ID below deduplicate shared edges.
            if span<=.000001:
                raise ValueError('Incomplete BIG survey '+key)
            x,y = points[0]
            d = span/2
            return [row for u in (x-d,x+d) for v in (y-d,y+d)
                    for row in fetch(layer,[(u,v)],d)]
        return data['features']

    points = sorted(set(locations))
    with ThreadPoolExecutor(3) as pool:
        tasks = [(k,pool.submit(fetch,k,points[i:i+7])) for i in range(0,len(points),7)
                 for k in layers]
        return {(k,row['attributes']['OBJECTID']):row for k,task in tasks for row in task.result()}


def settlements(folder, locations):
    from settlements import SURVEY_RADIUS, SurveyPlace

    # Both toponym layers also name physical features and districts.
    # Only a populated place or its seat can locate a settlement.
    records = windows(folder/'big-places',locations,(6,9),SURVEY_RADIUS,fields=('NAMOBJ','REMARK'))
    for row in records.values():
        attrs = row['attributes']
        kind = attrs.get('REMARK') or ''
        seat = kind.startswith('Ibukota ')
        if attrs.get('NAMOBJ') and (seat or kind in ('Kampung/Dusun','Permukiman Lainnya')):
            point = row['geometry']
            yield SurveyPlace(attrs['NAMOBJ'],round(point['x'],4),round(point['y'],4),seat)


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
