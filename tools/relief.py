"""python tools/relief.py IN.zip
Generalised hachures from GeoNames India DEM samples (CC BY 4.0).
Interpolate in the atlas projection. No invented continuation over large gaps.
"""
import math,sys,zipfile,base64
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt

with zipfile.ZipFile(sys.argv[1]) as z, z.open('IN.txt') as source:
    samples = np.loadtxt(source,delimiter='\t',comments=None,usecols=(4,5,16))
lat,lon,elev=samples.T
n=(math.cos(math.radians(12))-math.cos(math.radians(32)))/math.radians(20)
r=12+math.degrees(math.cos(math.radians(12))/n)-lat
a=np.radians(lon-82.15)*n
x=r*np.sin(a)
y=lat+r*(1-np.cos(a))
rate=32
shape=(32*rate,32*rate)
i,j=np.floor((y-6)*rate).astype(int),np.floor((x+16)*rate).astype(int)
use=(i>=0)&(i<shape[0])&(j>=0)&(j<shape[1])&(elev>=-10)&(elev<9000)
index=i[use]*shape[1]+j[use]
def grid(values=None):
    return np.bincount(index,values,minlength=np.prod(shape)).reshape(shape)
count=grid()
dist,near=distance_transform_edt(count==0,return_indices=True)
# Each occupied cell gets one vote, irrespective of settlement density.
z=grid(elev[use])/np.maximum(count,1)
z=gaussian_filter(z[tuple(near)],1.32)
dy,dx=np.gradient(z)
slope=np.hypot(dx,dy)
# Suppress plains, sparse edges and small jumps in nearly level ground.
mask=np.clip((6-dist)/4,0,1)*np.clip((z-80)/190,0,1)
strength=np.clip((slope-10)/57,0,1)**.68 * mask
# Skip a cell in each direction. Render a small comb of tapered strokes
# around each retained point. Coordinates are implicit in the run lengths.
strength=strength[::2,::2]
angle=np.arctan2(-dy,-dx)[::2,::2]
out=bytearray()
prev=-1
for pos in np.flatnonzero(strength>.085):
    skip=pos-prev-1
    while skip>=255:
        out.append(255)
        skip-=255
    out.extend([skip, round(angle.flat[pos]*128/math.pi)%256,round(strength.flat[pos]*255)])
    prev=pos
data=base64.b64encode(out).decode()
Path('india/slopes.js').write_text("// GeoNames IN, CC BY 4.0. Rebuild with tools/relief.py.\nconst slopes='"+data+"';\n")
print('Slope samples:',np.sum(strength>.085),'packed bytes:',len(data))
