"""Cache complete dated extracts for geographic comparisons."""
from hashlib import sha256
import json
import subprocess
from time import sleep

from shapely import LineString, MultiLineString, get_parts, line_merge


SNAPSHOT = '2026-12-01'


def fetch(folder, layer, clauses, *, delay=0):
    query = f'[out:json][timeout:60][date:"{SNAPSHOT}T00:00:00Z"];'+clauses+'out geom;'
    path = folder/(layer+'-'+sha256(query.encode()).hexdigest()[:12]+'.json')
    if path.exists():
        raw = path.read_bytes()
    else:
        if delay:
            sleep(delay)
        raw = subprocess.check_output([
            'curl','-fsSLG','--max-time','100','-A','Monumental-Atlas/1.0 (cartography verification)',
            '--data-urlencode','data='+query,'https://overpass-api.de/api/interpreter'])
    data = json.loads(raw)
    if data.get('remark') or 'elements' not in data:
        raise ValueError('Incomplete '+layer+' survey: '+str(data.get('remark')))
    if not path.exists():
        path.write_bytes(raw)
    return data['elements']


def land_borders(folder, windows):
    clauses = [f'way["boundary"="administrative"]["admin_level"="2"]({south},{west},{north},{east});'
               for west,south,east,north in windows]
    if not clauses:
        return []
    query = clauses[0] if len(clauses)==1 else '('+''.join(clauses)+');'
    ways = fetch(folder,'national-borders',query)
    # Keep gaps between ways. Overlapping buffers around two loose
    # ends are not independent evidence of the missing boundary.
    lines = [[(p['lon'],p['lat']) for p in w['geometry']] for w in ways
             if not any(w['tags'].get(key)=='yes' for key in ('maritime','disputed'))]
    return get_parts(line_merge(MultiLineString(lines)))


def river_surveys(folder, x, y, *, radius=.1):
    bounds = ','.join(f'{v:.2f}' for v in (y-radius,x-radius,y+radius,x+radius))
    data = fetch(folder,'river',f'way["waterway"="river"]({bounds});')
    for r in data:
        width = r.get('tags',{}).get('width','')
        # Only unqualified numeric widths in metres.
        yield LineString([(p['lon'],p['lat']) for p in r['geometry']]),int(width) if width.isdecimal() else 0


def rivers(folder, x, y, *, radius=.1):
    return [way for way,_ in river_surveys(folder,x,y,radius=radius)]
