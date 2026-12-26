"""Reference geometry and shared checks for coastal transport routes."""
from hashlib import sha256
import json
import subprocess

from shapely import LineString
from shapely.ops import nearest_points, substring


def osm(folder, layer, clauses):
    query = '[out:json][timeout:60][date:"2026-12-01T00:00:00Z"];'+clauses+'out geom;'
    path = folder/(layer+'-'+sha256(query.encode()).hexdigest()[:12]+'.json')
    if path.exists():
        raw = path.read_bytes()
    else:
        raw = subprocess.check_output([
            'curl','-fsSLG','--max-time','100','-A','Monumental-Atlas/1.0 (cartography verification)',
            '--data-urlencode','data='+query,'https://overpass-api.de/api/interpreter'])
    data = json.loads(raw)
    if data.get('remark') or not data.get('elements'):
        raise ValueError('Incomplete '+layer+' survey: '+str(data.get('remark')))
    if not path.exists():
        path.write_bytes(raw)
    return data['elements']


def terminus(line, track, sea, *, inland=.08, corridor=.02, tolerance=.003):
    """Match a free endpoint along an unbranched approach from inland."""
    if min(track.length,line.length)<inland+.02:
        return
    # Seek an inland tie beyond the crossing. Where two parallel
    # drawings never meet, blend a small offset over the last dry km.
    tail = substring(track,inland,min(track.length,inland+.37))
    p,q = nearest_points(tail,substring(line,.05,line.length-.01))
    a,b = line.project(q),track.project(p)
    offset = p.distance(q)
    if offset>tolerance or not .75<a/b<1.25:
        return
    original = substring(line,0,a)
    approach = substring(track,0,b)
    if original.hausdorff_distance(approach)>corridor:
        return
    # A loop or an out-and-back spur can occupy the same corridor.
    positions = [line.project(approach.interpolate(i/20,normalized=True)) for i in range(21)]
    if any(x>y for x,y in zip(positions,positions[1:])):
        return
    revised = approach.simplify(.00008)
    if offset>1e-10:
        a += offset*4
        if a>=line.length or substring(line,a-offset*4,a).intersects(sea):
            return
        revised = LineString([*revised.coords,line.interpolate(a)])
    wet = original.intersection(sea).length
    if wet>.009 and revised.intersection(sea).length<wet/2 and revised.is_simple:
        return a,revised
