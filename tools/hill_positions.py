"""Check the Indonesian hill sample against water and BIG's topographic names."""
import json
from math import dist
from pathlib import Path
import sys

from shapely import Point

import big_coast
from water_survey import WaterSurvey


def revisions(folder, hills):
    water = WaterSurvey(folder,[Point(x,y) for _,x,y,_ in hills])
    wet = [row for row in hills if water.submerged(*row[1:3])]
    if not wet:
        return {}

    # Layers 7 and 9 are the 1:25,000 and 1:50,000 toponym surveys.
    # A river, headland or island can bear the same name as a hill.
    records = big_coast.windows(folder/'big-places',[(x,y) for _,x,y,_ in wet],
                                (7,9),.12,fields=('NAMOBJ','REMARK'))
    peaks = []
    for (layer,key),row in records.items():
        attrs,p = row['attributes'],row['geometry']
        if attrs['REMARK'] not in ('Gunung','Bukit','Gunung / Puncak'):
            continue
        label = (attrs['NAMOBJ'] or '').strip()
        if label and label.casefold()!='tidak ada nama':
            peaks.append([label,round(p['x'],4),round(p['y'],4),f'BIG:{layer}:{key}'])

    changes = {}
    for name,x,y,key in wet:
        nearby = [p for p in peaks if dist((x,y),p[1:3])<.12]
        named = [p for p in nearby if p[0].casefold()==name.casefold()]
        # Check for namesakes out to three times the matching radius. If no
        # name matches, a single surveyed hill within about 1 km can
        # stand in the sample under its own identity.
        choices = named or [p for p in nearby if dist((x,y),p[1:3])<.009]
        changes[key] = None
        if len(choices)==1:
            hill, = choices
            if dist((x,y),hill[1:3])<.04 and water.dry(*hill[1:3]):
                changes[key] = hill
    return changes


if __name__=='__main__':
    json.dump(revisions(Path(sys.argv[1]),json.load(sys.stdin)),sys.stdout,ensure_ascii=False)
