"""Select close-up landmarks from the GeoNames IN.zip used for the relief."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

import fort_islands

# Use point symbols only. The gazetteer gives no outline for a wood or lake.
kinds = {'FT': 'fort', 'FLLS': 'falls', 'LK': 'lake', 'RSV': 'lake',
         'FRST': 'wood', 'RESF': 'wood', 'MRSH': 'marsh', 'MT': 'mountain'}

# Kotte Kunnu is the bluff shared by the fort and Mount Dilli Lighthouse.
# Use the published light position to locate the bluff to about 100 m.
# The gazetteer's whole-minute position falls in the Arabian Sea.
# https://dgll.nic.in/DGLL-light-house-location/about-kochi/mount-dilli-lighthouse
# https://egazette.gov.in/WriteReadData/2021/231192.pdf#page=15 (F0669.5)
positions = {'1265909': (75.202,12.007)}


def candidates(archive):
    with zipfile.ZipFile(archive).open('IN.txt') as source:
        for line in source:
            fields = line.decode().split('\t')
            code = fields[7]
            if code not in kinds:
                continue
            # The source reads Mallayyya Konda. Several nearby hills have similar names.
            if fields[0] == '11317657':
                continue
            # Budget space by the distinctive part, but print the full designation.
            key = re.sub(r' (Reserved|Protected|State) Forest$', ' Forest', fields[2])
            if not re.fullmatch(r"[A-Z][A-Za-z' -]{2,22}", key):
                continue
            x, y = positions.get(fields[0], (round(float(fields[5]), 4), round(float(fields[4]), 4)))
            if 67 < x < 98 and 6 < y < 37:
                name = unicodedata.normalize('NFC', fields[1])
                yield code, int(fields[0]), name, x, y


def select(rows):
    grid = defaultdict(list)
    # Give forts and falls first choice. Spread similar symbols more widely,
    # keeping nearby examples of unlike features where the scale permits.
    order = {code: i for i, code in enumerate(kinds)}
    rows = sorted(rows, key=lambda row: (order[row[0]], row[1]))
    for code, _, name, x, y in rows:
        i, j, kind = int(x), int(y), kinds[code]
        same, other_gap = (.65, .35) if kind == 'mountain' else (.4, .21)
        if any((x-u)**2 + (y-v)**2 < (same if kind == other else other_gap)**2
               for a in range(i-1, i+2) for b in range(j-1, j+2)
               for u, v, other in grid[a,b]):
            continue
        grid[i,j].append((x, y, kind))
        yield [name, x, y, kind]


if __name__ == '__main__':
    archive = Path(sys.argv[1])
    rows = list(candidates(archive))
    places = fort_islands.verify(archive.parent/'survey',list(select(rows)),rows)
    print(Counter(place[3] for place in places))
    Path('india/landmarks.js').write_text(
        '// Selected from GeoNames IN (CC BY 4.0, https://www.geonames.org/). Run tools/landmarks.py IN.zip.\n'
        'const landmarks=[\n' + ',\n'.join(json.dumps(row, ensure_ascii=False, separators=(',', ':')) for row in places) + '];\n')
