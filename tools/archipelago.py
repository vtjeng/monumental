"""Build the Indonesian basemap from Natural Earth 1:10m shapefiles.
Usage: python tools/archipelago.py DIRECTORY (pyshp and shapely 2).
"""
import json
import sys
from pathlib import Path
import shapefile
from shapely.geometry import shape, box

extent=box(82,-24,156,21)
out=[[],[],[],[]]
def parts(g):
    if g.is_empty: return
    if hasattr(g,'geoms'):
        for member in g.geoms: yield from parts(member)
    else: yield g
for water,name in enumerate(['admin_0_countries','rivers_lake_centerlines','roads']):
    if name=='roads':
        extent=box(105,-9.3,116,-5.8)
    with shapefile.Reader(str(Path(sys.argv[1])/('ne_10m_'+name+'.shp'))) as src:
        for record in src.iterShapeRecords(bbox=extent.bounds):
            if water==1 and record.record['scalerank']>7: continue
            if water==2 and record.record['featurecla']!='Road': continue
            geom=shape(record.shape.__geo_interface__)
            if not geom.is_valid: geom=geom.buffer(0)
            region=water+1 if water else int(record.record['ADM0_A3']=='IDN')
            for part in parts(geom.intersection(extent)):
                if water and part.length<(.035 if water==2 else .32): continue
                if not water and part.area<.00055: continue
                detail=part.intersects(box(104,-10,117,-5))
                tolerance=.002 if water==2 else (.005 if detail else .025)
                line=part.simplify(tolerance,preserve_topology=False)
                if line.is_empty: continue
                for piece in parts(line):
                    path=piece if water else piece.exterior
                    out[region].append([round(c*1000) for p in path.coords for c in p[:2]])
Path('indonesia/coasts.js').write_text('// Natural Earth 1:10m. Longitude and latitude in thousandths of a degree.\nconst coasts='+json.dumps(out,separators=(',',':'))+';\n')
