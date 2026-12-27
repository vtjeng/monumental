"""Build close-scale detail with pyshp, rasterio and Shapely from the GeoNames IN.zip and Natural
Earth ne_10m_roads.zip archives. Run from the site root with both zip paths.
"""
import collections, json, re, subprocess, sys, unicodedata, zipfile
from pathlib import Path
from settlements import Role, check_positions, country_outliers, position_role, reviewed_place

# Local spellings keyed by GeoNames ID so namesakes remain untouched.
spellings = {
    '1254522': 'Thikkodi',  # https://thikkodipanchayat.lsgkerala.gov.in/en/page/geography
    '1259402': 'Pooh',  # https://eudyan.hp.gov.in/Department/Portal/All_PCDO_Details.aspx
    '10785671': 'Ampavilli',  # https://dilrmp.gov.in/dilrmpold/PhyscialComponent/CLR/village-level/4852
    '12530178': 'Belṭāḍī',  # Source adds a second dot to i before the macron.
}
# The rounded GeoNames anchors fall in Chilika lagoon. Use the town
# council's position for Bālugān and the Ganjam gazetteer for Rambha.
positions = {
    '1277515': (85.21,19.74),  # https://nacbalugaon.in/?page_id=134
    '1258714': (85+5/60,19+31/60),  # https://ganjam.odisha.gov.in/sites/default/files/2023-08/CHAPTER_19_5.pdf#page=32
}
excluded = {
    # The listed positions for Hirla, Sarjekot, Māhan and Padel are in the Arabian
    # Sea, 5–11 km from the SWBD shore. Wait for better coordinates.
    8441277, 8441278, 8441279, 8441451,
    1255216, 1272062,  # Taka-rōait and Ellatūru plot in open water in the Bay of Bengal.
    6695222, 6695223, *range(6695237, 6695244),  # ITC, BIAL, airport parking and directions.
    6620397, 6695457,  # Sarjapur Road Signal and Total Sarjapur Rd in Bengaluru.
}

out=Path('india')
def known():
    code=(out/'monuments.js').read_text()+'\n'+(out/'towns.js').read_text()
    return json.loads(subprocess.check_output(['node'],input=(code+'\nconsole.log(JSON.stringify([...cities,...extraTowns]))').encode()))
def towns(path,folder):
    # Prefer populated places with recorded populations. Fill gaps from
    # named settlements without population figures in stable ID order.
    names=collections.defaultdict(list)
    norm=lambda s:re.sub('[^a-z]','',s.lower())
    existing=known()
    for name,x,y,*_ in existing: names[norm(name)].append((x,y))
    ranked=[]
    outside = country_outliers(Path(path),'IN')
    with zipfile.ZipFile(path).open('IN.txt') as f:
        for row in f:
            cols=row.decode().split('\t')
            if cols[7] not in ('PPL','PPLA2','PPLA3','PPLA4'):continue
            if cols[0] in outside or int(cols[0]) in excluded:continue
            # Use the ASCII key only for selection and matching, never for lettering.
            key=cols[2]
            if not re.fullmatch("[A-Za-z][A-Za-z '-]{2,18}",key):continue
            name=unicodedata.normalize('NFC',spellings.get(cols[0],cols[1]))
            x,y=positions.get(cols[0],(float(cols[5]),float(cols[4])))
            if not (67<x<98 and 6<y<37):continue
            role=Role.FIXED if cols[0] in positions else position_role(cols)
            ranked.append((-int(cols[14]),int(cols[0]),norm(key),name,x,y,role,cols[3]))
    grid=collections.defaultdict(list)
    for n,x,y,*_ in existing:grid[int(x*10),int(y*10)].append((x,y))
    selected=[]
    ranked.sort()
    # Preserve the lower zoom hierarchy when admitting closer neighbours.
    for spacing in (.09,.052):
        for _,geoname_id,key,name,x,y,role,aliases in ranked:
            i,j=int(x*10),int(y*10)
            if any((x-u)**2+(y-v)**2<spacing**2 for a in (i-1,i,i+1)
                   for b in (j-1,j,j+1) for u,v in grid.get((a,b),())):continue
            if any((x-u)**2+(y-v)**2<.45**2 for u,v in names[key]):continue
            grid[i,j].append((x,y));names[key].append((x,y))
            town = [name[:1].upper()+name[1:],round(x,4),round(y,4)]
            selected.append((reviewed_place(geoname_id,town),role,aliases))
    return check_positions(folder,selected)
def roads(path):
    import shapefile
    from shapely import LineString, MultiLineString, Polygon
    import coastal_roads
    import island_roads
    import survey
    from roads import connected_ranks
    lines,ranks = [],[]
    with shapefile.Reader(str(path)) as src:
        for feature in src.iterShapeRecords(bbox=(66,5,99,37)):
            kind = feature.record['type']
            if kind=='Track' or len(feature.shape.parts)!=1:
                continue
            line = LineString(feature.shape.points).simplify(.0006,preserve_topology=False)
            lines.append(LineString([(round(x,4),round(y,4)) for x,y in line.coords]))
            ranks.append(0 if kind=='Major Highway' else 1 if kind=='Road' else 2)
    # Locate candidate crossings on the original plate. Use independent
    # water surveys to distinguish bridges from displaced approaches.
    geo = json.loads((out/'geography.js').read_text().split('=',1)[1].strip().rstrip(';'))
    def edges(key):
        return MultiLineString([[(x/1000,y/1000) for x,y in path]
                                for path in survey.plate_paths(geo[key])])
    coast,home = edges('coast'),edges('india')
    island_roads.restore(Path(path).parent,lines,coast,home)
    coastal_roads.restore(Path(path).parent,lines,coast,home)
    network = (out/'network.js').read_text()
    lakes = json.loads(subprocess.check_output(['node'],input=(network+'\nconsole.log(JSON.stringify(lakePath))').encode()))
    basins = [Polygon([(x/1000,y/1000) for x,y in ring]).buffer(0)
              for ring in survey.plate_paths(lakes) if len(ring)>=3]
    coastal_roads.reservoir_roads(Path(path).parent,lines,basins)
    for rank,line in zip(connected_ranks(lines,ranks),lines):
        yield [rank,[v for point in line.coords for v in point]]

if __name__ == '__main__':
    target=out/'districts.tmp'
    with target.open('w') as dest:
        dest.write('// Selected and rounded from GeoNames IN (CC BY 4.0, geonames.org) and Natural Earth 1:10m roads and country outlines, with USGS/NGA SWBD and © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).\n')
        dest.write('// Village positions checked against USGS/NGA SWBD and ESA WorldCover 10 m 2021 v200 (https://doi.org/10.5281/zenodo.7254221, CC BY 4.0). © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.\n')
        dest.write('// Source: EC JRC/Google Global Surface Water v1.5 (1984–2024, https://global-surface-water.appspot.com/download). Pekel et al., Nature 540, 418–422 (2016), https://doi.org/10.1038/nature20584.\n')
        for name,items in [('localTowns',towns(sys.argv[1],Path(sys.argv[2]).parent)),('roadLines',list(roads(sys.argv[2])))]:
            print(name,len(items))
            dest.write('const '+name+'=[\n'+',\n'.join(json.dumps(i,ensure_ascii=False,separators=(',',':')) for i in items)+'];\n')
    target.replace(out/'districts.js')
