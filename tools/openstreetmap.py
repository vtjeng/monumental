"""Cache complete dated extracts for geographic comparisons."""
from hashlib import sha256
import json
import subprocess
from time import sleep


def fetch(folder, layer, clauses, *, offline=False, delay=0):
    query = '[out:json][timeout:60][date:"2026-12-01T00:00:00Z"];'+clauses+'out geom;'
    path = folder/(layer+'-'+sha256(query.encode()).hexdigest()[:12]+'.json')
    if path.exists():
        raw = path.read_bytes()
    elif offline:
        return []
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
