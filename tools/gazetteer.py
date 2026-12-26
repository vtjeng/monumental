"""Build close-up names from https://download.geonames.org/export/dump/ID.zip.

Run from the repository root with python tools/gazetteer.py ID.zip.
The optional second argument overrides the output path. Cache water surveys
in survey/ beside the zip. Requires Shapely, pyshp and rasterio.
GeoNames archive SHA-256:
6b95f23b4dd62930595d9dfe46e874845878a66929ff6e331cf65db0989238c5
"""
from collections import defaultdict
from io import TextIOWrapper
import json, math, re, sys, unicodedata
from pathlib import Path
from zipfile import ZipFile
import big_coast
from settlements import check_positions, village_population, reviewed_place

LOCAL_GAP = 1.18
# These records in the Indonesia dump plot in Malaysia or Timor-Leste.
outside = {'1622503', '1633493', '1640146', '1945496', '1945498', '6942039'}
# Hold Liangggugung and Pasirputlh until their local spellings can be verified.
unverified = {'6725856', '8605474'}
# These specific settlement records plot offshore on both the original
# chart and SWBD. Keep namesakes such as Oebufu in Kupang eligible.
unverified.update({
    '1633678', '1946893', '1651363',  # Oebufu, Naefatu, Ansudu
    '1214680', '9011544', '1642043', '1642297',  # Leumah, Gilimatra, Kalangan, Kabailu
})

# Use the Smithsonian summit heights where GeoNames understates the
# height of these cones. Keep the original selection and label priorities.
SUMMITS = {
    '1651844': 2997,  # Agung, https://volcano.si.edu/volcano.cfm?vn=264020
    '8552904': 404,   # Colo, https://volcano.si.edu/volcano.cfm?vn=266010
}
source = Path('indonesia/monuments.js').read_text(encoding='utf8')
monuments = json.loads(source.split('const structures = ')[1].split('];')[0]+']')
cities = json.loads(source.split('const cities=')[1].split(';')[0])
# Degree spacing is appropriate here because the chart uses equal horizontal
# and vertical scales. The grid is just a shortcut for finding close points.
def key(x, y):
    return math.floor(4*x), math.floor(4*y)

def around(grid, x, y):
    i, j = key(x, y)
    for a in range(i-1,i+2):
        for b in range(j-1,j+2):
            yield from grid.get((a,b), ())

targets = defaultdict(list)
for m in monuments:
    targets[key(m['lon'],m['lat'])].append((m['lon'],m['lat'],(m['name']+' '+m['place']).lower()))

def proximity(name, x, y):
    d, match = 1000, False
    for u,v,label in around(targets,x,y):
        km = 111*math.hypot(x-u,y-v)
        d = min(d,km)
        if km < 5 and name.lower() in label:
            match = True
    return d, match

def sample(candidates, existing):
    grid = defaultdict(list)
    def add(row, gap):
        name,x,y = row[:3]
        stem = re.sub(r'^(kota|desa|kelurahan) | (city|kota)$', '', name.lower()).replace(' ','')
        for u,v,other in around(grid,x,y):
            if 111*math.hypot(x-u,y-v) < (max(18,gap) if other == stem else gap):
                return False
        grid[key(x,y)].append((x,y,stem))
        return True
    for row in existing:
        add(row,0)
    selected = []
    for order,gap,row,population in sorted(candidates):
        if gap == LOCAL_GAP:
            # Coastal sites have less land in view. Fill in nearer villages
            # if the final 8 km phone view would otherwise be sparse.
            for x,y,_ in around(targets,row[1],row[2]):
                if math.hypot(x-row[1],y-row[2])*111 < 4 and sum(
                        math.hypot(x-u,y-v)*111 < 4 for u,v,_ in around(grid,x,y)) < 6:
                    gap = 1.15
                    break
        if add(row,gap):
            selected.append((reviewed_place(order[-1],row),population))
    return selected

towns, peaks = [], []
seats = {'PPLC':0,'PPLA':1,'PPLA2':2,'PPLA3':3,'PPLA4':4,'PPL':5}
with ZipFile(sys.argv[1]) as archive, archive.open('ID.txt') as raw:
    for line in TextIOWrapper(raw,encoding='utf8'):
        r = line.split('\t')
        code = r[7]
        if code not in seats and code not in ('PK','MT','VLC'):
            continue
        if r[0] in outside or r[0] in unverified:
            continue
        name = unicodedata.normalize('NFC', ' '.join(r[1].split()))
        if not name or len(name)>24 or re.search(r'[0-9<>]',name):
            continue
        x,y = round(float(r[5]),4),round(float(r[4]),4)
        dist,match = proximity(name,x,y)
        if code in seats:
            # Retain internal capitals and particles, including in compound names.
            name = 'Villa Permata Hijau' if r[0] == '6695809' else name[0].upper()+name[1:]
            pop = int(r[14])
            # First preserve administrative centres and populated towns.
            # Fill gaps with villages, using closer spacing around the sites.
            local = LOCAL_GAP if dist<8 else 3.3 if dist<15 else 6 if dist<27 else 12
            rank = min(seats[code], 2 if pop>=50000 else 3 if pop>=500 else 5)
            gap = 1 if match else min((1,1,1,2,5,12)[rank],local)
            aliases = r[3].count(',')
            order = (rank,-pop,not match,-aliases,int(r[0]))
            towns.append((order,gap,[name,x,y],None if match else village_population(r)))
        else:
            height = int(r[15] or r[16])
            if height < (350 if dist<20 else 1200) and code!='VLC':
                continue
            name = re.sub(r'^(Gunung|Mount) ', '', name)
            gap = 7 if dist<25 or height>2200 else 22
            # Promote named volcanic features and well-attested summits
            # above nearby secondary peaks on the same massif. Bromo
            # and Merbabu are classified as mountains in this extract.
            volcano = code=='VLC' or r[0] in ('1648047','1635383')
            order = (not volcano,r[3].count(',')<2,-height,int(r[0]))
            peaks.append((order,gap,[name,x,y,SUMMITS.get(r[0],height)],None))

def national_places(folder, locations):
    # Query both BIG scales, including namesakes outside the acceptance radius.
    records = big_coast.windows(folder/'big-places',locations,(6,9),.08)
    for row in records.values():
        point = row['geometry']
        yield row['attributes']['NAMOBJ'],round(point['x'],4),round(point['y'],4)


villages = check_positions(Path(sys.argv[1]).parent/'survey',sample(towns,cities),national_places)
path = Path(sys.argv[2] if len(sys.argv)>2 else 'indonesia/detail.js')
with path.open('w',encoding='utf8') as f:
    f.write('// Selected and simplified from GeoNames, Indonesia (CC BY 4.0).\n')
    f.write('// https://www.geonames.org/ · https://creativecommons.org/licenses/by/4.0/\n')
    f.write('// Peak heights in metres from GeoNames elevation or terrain data, with Agung and Colo from the Smithsonian Global Volcanism Program.\n')
    f.write('// Village positions checked against © OpenStreetMap contributors (https://www.openstreetmap.org/copyright), USGS/NGA SWBD and ESA WorldCover 10 m 2021 v200 (https://doi.org/10.5281/zenodo.7254221, CC BY 4.0). © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.\n')
    f.write('// Source: EC JRC/Google Global Surface Water v1.5 (1984–2024, https://global-surface-water.appspot.com/download). Pekel et al., Nature 540, 418–422 (2016), https://doi.org/10.1038/nature20584.\n')
    f.write('// Reviewed positions from BIG Rupabumi Indonesia and Kemendikdasmen. See tools/settlements.py for source records.\n')
    f.write('// Aeng Batu-batu from https://openadmindata.org/id/districts/galesong-utara-7305060/\n')
    for var, rows in [('detailTowns',villages),('detailPeaks',[peak for peak,_ in sample(peaks,[])])]:
        f.write('const '+var+'='+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+';\n')
        print(var,len(rows))
