"""Run /usr/bin/python3 tools/linework.py /path/to/extracted/ne_10m from the
checkout. Requires pyshp, Shapely 2.1 and node. Preserve the atlas's selected features, ranks
and clipping, recovering intermediate vertices from Natural Earth 1:10m.
"""
import base64, collections, json, math, re, subprocess, sys
from bisect import bisect_left
from pathlib import Path
import shapefile
import survey
import roads
import water_edges
import river_gaps
from shapely import LineString, STRtree

root = Path(sys.argv[1])
india = Path('india')
source = '\n'.join((india/name).read_text() for name in ('geography.js','network.js','waterways.js'))
data = json.loads(subprocess.check_output(['node'], input=(source +
    '\nconsole.log(JSON.stringify({...geo,railPaths,lakePath,waterways}))').encode()))

def vertex(x,y):
    return round(x*1000),round(y*1000)

def rings(g):
    cuts = list(g.parts)+[len(g.points)]
    for start,end in zip(cuts,cuts[1:]):
        yield [vertex(x,y) for x,y in g.points[start:end]]

def read(d):
    if isinstance(d, dict):
        return {k: read(v) for k,v in d.items()}
    if isinstance(d, list):
        return [read(v) for v in d]
    return [[tuple(map(int,p.split(','))) for p in part.rstrip('Z').split()]
            for part in d.split('M')[1:]]

def lines(d):
    if isinstance(d, dict):
        for v in d.values():
            yield from lines(v)
    elif isinstance(d[0][0], tuple):
        yield from d
    else:
        for v in d:
            yield from lines(v)

# Test the original coast against river ends, before any smoothing.
# A short chord across a narrow inlet can strand a river far inland.
river_ends = sorted({p for line in lines(read(data['rivers'])) for p in (line[0],line[-1])})

def inlet(path):
    # Millidegrees. Allow for rounding in the two surveys. A mouth
    # can lie between coastline vertices, as on the Brahmaputra.
    left = bisect_left(river_ends,(min(x for x,y in path)-2,))
    right = bisect_left(river_ends,(max(x for x,y in path)+3,))
    if left==right:
        return False
    low,high = min(y for x,y in path)-2,max(y for x,y in path)+2
    for x,y in river_ends[left:right]:
        if not low<=y<=high:
            continue
        def distance(a,b):
            u,v = x-a[0],y-a[1]
            dx,dy = b[0]-a[0],b[1]-a[1]
            t = min(1,max(0,(u*dx+v*dy)/(dx*dx+dy*dy or 1)))
            return math.hypot(u-t*dx,v-t*dy)
        if distance(path[0],path[-1])>5 and any(distance(a,b)<=2 for a,b in zip(path,path[1:])):
            return True
    return False

def expand(d, files, tolerance):
    # Only replace a chord if both ends occur on the same original feature
    # and the entire arc fits the generalisation corridor around it.
    coastlines = []
    index = collections.defaultdict(list)
    wanted = {p for line in lines(d) for p in line if 60000<p[0]<104000 and 2000<p[1]<42000}
    for name in files:
        with shapefile.Reader(str(root/('ne_10m_'+name+'.shp'))) as src:
            for shape in src.iterShapes(bbox=(60,2,104,42)):
                for pts in rings(shape):
                    if name=='coastline' and len(pts)>1:
                        coastlines.append(LineString(pts))
                    for j,p in enumerate(pts):
                        if p in wanted:
                            index[p].append((pts,j,name))
    coast_edges = {frozenset((a,b)) for line in d.get('coast',[]) for a,b in zip(line,line[1:])}
    def arc(a,b):
        x,y = a
        dx,dy = b[0]-x,b[1]-y
        length = math.hypot(dx,dy)
        best = None
        shore = coast_edges and frozenset((a,b)) in coast_edges
        for pts,i,name in index.get(a,()):
            for other,j,_ in index.get(b,()):
                if pts is not other:
                    continue
                lo,hi = sorted((i,j))
                wrap = pts[0]==pts[-1] and hi-lo>len(pts)//2
                if (len(pts)-1-hi+lo if wrap else hi-lo)>500:
                    continue
                path = pts[hi:]+pts[1:lo+1] if wrap else pts[lo:hi+1]
                if shore and name=='coastline' and inlet(path):
                    return path[1:-1] if path[0]==a else path[-2:0:-1]
                if best is not None:
                    continue
                if any(abs(dx*(v-y)-dy*(u-x))>length*tolerance for u,v in path):
                    continue
                if sum(math.dist(m,n) for m,n in zip(path,path[1:]))>3.5*length:
                    continue
                best = path[1:-1] if path[0]==a else path[-2:0:-1]
                if not shore:
                    return best
        return best or []
    for line in lines(d):
        updated = [line[0]]
        for a,b in zip(line,line[1:]):
            if a==b:
                continue
            updated.extend(arc(a,b))
            updated.append(b)
        line[:] = [p for j,p in enumerate(updated) if not j or p!=updated[j-1]]
    return coastlines

def bend(a,b,c,limit):
    # Cut a short quadratic into each side of a bend. Bound displacement
    # at the midpoint in thousandths of a degree. Never move a junction.
    u,v = complex(*a)-complex(*b), complex(*c)-complex(*b)
    if not abs(u) or not abs(v):
        return [b]
    turn = abs(u/abs(u)+v/abs(v))
    if turn<.02 or turn>1.88:
        return [b]
    cut = min(.46*abs(u),.46*abs(v),4*limit/turn)
    deviation = cut*turn/4
    if deviation<.32:
        return [b]
    count = math.ceil(math.sqrt(deviation/.22))
    def point(t):
        offset = cut*((1-t)**2*u/abs(u)+t*t*v/abs(v))
        return (b[0]+offset.real,b[1]+offset.imag)
    return [point(i/count) for i in range(count+1)]

def smooth(d,limit):
    edges = collections.defaultdict(set)
    for line in lines(d):
        for a,b in zip(line,line[1:]):
            edges[a].add(b)
            edges[b].add(a)
    for line in lines(d):
        if len(line)<3:
            continue
        closed = line[0]==line[-1]
        out = []
        for j,p in enumerate(line[:-1] if closed else line):
            if len(edges[p])!=2 or (not closed and j in (0,len(line)-1)):
                out.append(p)
            else:
                out.extend(bend(line[j-1 if j else -2],p,line[j+1],limit))
        if closed:
            out.append(out[0])
        line[:] = out

def join_rivers(layers):
    # HydroRIVERS v1.0 Asia confirms each pair flows into one NEXT_DOWN
    # reach. Identify the two Natural Earth lines by their original ends.
    # Use the HydroRIVERS confluence at the Bhima. In Punjab the two datasets
    # put the channels kilometres apart, so retain the local river courses.
    by_start = {line[0]:line for line in lines(layers)}
    by_end = {line[-1]:line for line in lines(layers)}

    def join(end, receiver, junction=None):
        branch,main = by_end[end],by_start[receiver]
        def project(i):
            x,y = main[i-1]
            dx,dy = main[i][0]-x,main[i][1]-y
            t = ((end[0]-x)*dx+(end[1]-y)*dy)/(dx*dx+dy*dy or 1)
            t = min(1,max(0,t))
            return x+t*dx,y+t*dy
        i = min(range(1,len(main)),key=lambda i:math.dist(end,project(i)))
        p = junction or project(i)
        # Units are millidegrees. Limit movement of both the old endpoint
        # and the point where the receiving channel passes closest to it.
        if math.dist(end,p)>8 or math.dist(project(i),p)>3:
            raise ValueError(f'Check the river junction at {end}')
        branch[-1] = p
        main.insert(i,p)
        return p
    return {
        # Bhima and Krishna, 41283195 + 41283497 → 41283498
        join((77285,16415),(73796,17992),(77285.4,16410.4)),
        # Sutlej and Chenab, 40713529 + 40713528 → 40716478
        join((71022,29367),(72139,31183)),
        # Panjnad and Indus, 40725764 + 40724776 → 40725554
        join((70639,29037),(72707,34086))
    }

# Each vertex uses four bits: pen lift, then its first visible scale.
# Select nested simplifications on the same conic projection as the viewer.
# Each straight replacement must lie within 0.21 CSS pixels at that scale.
scales = [15, 30, 55, 100, 190, 340]
counts = [0]*(len(scales)+1)
rad = math.pi/180
cone = (math.cos(12*rad)-math.cos(32*rad))/(20*rad)
apex = 12+math.cos(12*rad)/(cone*rad)

def project(p):
    x,y = (round(v*10)/10000 for v in p)
    a = (x-82.15)*cone*rad
    r = apex-y
    return (r*math.sin(a), apex-r*math.cos(a))

seen = set()
junctions = set()
def levels(line, dedup):
    flags = [2*len(scales)]*len(line)
    flags[0] = 1
    projected = [project(p) for p in line]
    def reduce(i,j,tier=0):
        if i+1>=j:
            return
        a,b = projected[i],projected[j]
        x,y = b[0]-a[0],b[1]-a[1]
        denom = x*x+y*y or 1
        worst = 0
        split = None
        for k in range(i+1,j):
            # Both arms must still meet on the coarsest drawing.
            if line[k] in junctions:
                worst,split = math.inf,k
                break
            u,v = projected[k][0]-a[0],projected[k][1]-a[1]
            t = max(0,min(1,(u*x+v*y)/denom))
            error = (u-t*x)**2+(v-t*y)**2
            if error>worst:
                worst,split = error,k
        while tier<len(scales) and worst*scales[tier]**2 <= .21**2:
            tier += 1
        if tier<len(scales) and split is not None:
            flags[split] = tier*2
            reduce(i,split,tier)
            reduce(split,j,tier)

    def block(i,j):
        flags[i] &= 1
        flags[j] &= 1
        if i == j:
            return
        reduce(i,j)
        for tier in range(len(counts)):
            counts[tier] += sum((flag>>1)<=tier for flag in flags[i:j+1])
    start = 0
    for j in range(1,len(line)):
        if dedup:
            a,b = line[j-1],line[j]
            key = (a,b) if a<b else (b,a)
            if key in seen:
                block(start,j-1)
                flags[j] = 1
                start = j
                continue
            seen.add(key)
        if j-start==48:
            block(start,j)
            start = j
    block(start,len(line)-1)
    return flags

def encode(d, dedup):
    if isinstance(d,dict):
        return {k:encode(v,dedup) for k,v in d.items()}
    if not isinstance(d[0][0],tuple):
        return [encode(v,dedup) for v in d]
    buf = bytearray()
    def put(n):
        while n>=128:
            buf.append((n&127)|128)
            n >>= 7
        buf.append(n)
    for line in d:
        put(len(line))
        last = [0,0]
        flags = levels(line,dedup)
        if len(flags)%2:
            flags.append(0)
        buf.extend(a | b<<4 for a,b in zip(flags[::2],flags[1::2]))
        for point in line:
            for i,v in enumerate(point):
                value = round(v*10)
                delta = value-last[i]
                zigzag = (delta<<1)^(delta>>31)
                put(zigzag)
                last[i] = value
    return base64.b64encode(buf).decode()

def river_timing(layers, waterways):
    # Match before smoothing. Natural Earth's river numbers follow a
    # course through lake centre lines and changes of name.
    fine = layers[-1]
    by_point = {p:set() for line in fine for p in line}
    with shapefile.Reader(str(root/'ne_10m_rivers_lake_centerlines.shp')) as src:
        for feature in src.iterShapeRecords(fields=['rivernum']):
            for branch in rings(feature.shape):
                for p in branch:
                    if p in by_point:
                        by_point[p].add(feature.record['rivernum'])
    group = []
    for line in fine:
        hits = collections.Counter(r for p in line for r in by_point[p])
        if not hits:
            raise ValueError(f'Unmatched river at {line[0]}')
        group.append(hits.most_common(1)[0][0])

    # Carry the same fade through shared ends even when the river
    # number changes, as on the Zayü and Luhit.
    ends = {}
    for i,line in enumerate(fine):
        for p in (line[0],line[-1]):
            if p in ends:
                a,b = group[i],group[ends[p]]
                group = [b if r==a else r for r in group]
            ends[p] = i

    # A fine continuation of a larger river (e.g. the Kollidam in the
    # Kaveri delta) must be there from the opening view. Spread the rest
    # around the former 1.65x threshold, longer courses appearing first.
    trunk_ends = {p for layer in layers[:-1] for line in layer for p in (line[0],line[-1])}
    length = collections.Counter()
    always = set()
    for river,line in zip(group,fine):
        length[river] += sum(math.dist(a,b) for a,b in zip(line,line[1:]))/1000
        if trunk_ends.intersection(line):
            always.add(river)
    starts = [0 if r in always else round(1+3.6/(1+length[r]),2) for r in group]

    # Require multiple samples so a single confluence cannot delay
    # a major river's caption until a small tributary appears.
    names = {}
    for name,branches in waterways:
        points = {vertex(x,y) for branch in branches for x,y in branch}
        hits = [starts[i] for i,line in enumerate(fine) if len(points.intersection(line))>=2]
        if hits:
            names[name] = max(hits)
    return starts,names

result = {}
coastal_keys = set()
for keys,files,tol,limit in [
    (['railPaths'],['railroads'],28,5),
    (['rivers'],['rivers_lake_centerlines'],28,4),
    (['lakePath'],['lakes'],16,1.6),
    (['coast','india','states','countries'],['admin_1_states_provinces','admin_0_countries','coastline','land'],14,1.4)
]:
    group = {k:read(data[k]) for k in keys}
    def count():
        return sum(len(l) for l in lines(group))
    if 'rivers' in group:
        # The two Yamuna reaches already meet. Drop a zero-area retrace
        # between them, leaving the mapped loops of real channels intact.
        streams = group['rivers'][2]
        streams.remove([(77223,28694),(77223,28689),(77223,28695),(77223,28694)])
        starts,names = river_timing(group['rivers'],data['waterways'])
    if 'railPaths' in group:
        tracks = [(tier,line) for tier,layer in enumerate(group['railPaths']) for line in layer]
        ranks = roads.connected_ranks([LineString(line) for _,line in tracks],[k for k,_ in tracks])
        group['railPaths'] = [[line for rank,(_,line) in zip(ranks,tracks) if rank==k]
                              for k in range(len(group['railPaths']))]
    old = count()
    coastlines = expand(group,files,tol)
    detailed = count()
    smooth(group,limit)
    if 'lakePath' in group or 'coast' in group:
        survey.plate(root, group)
    if 'railPaths' in group:
        routes = [LineString([(x/1000,y/1000) for x,y in line]) for line in lines(group) if len(line)>1]
    if 'coast' in group:
        road_data = (india/'districts.js').read_text().split('const roadLines=')[1]
        for _,p in json.JSONDecoder().raw_decode(road_data)[0]:
            routes.append(LineString(list(zip(p[::2],p[1::2]))))
        water_edges.plate_shores(root,group,routes,streams_drawn,'--cached-alternatives' in sys.argv)
        # The final waterline is known only after the coastal road checks.
        coastal_keys.update(keys)
        junctions.update(river_gaps.plate_mouths(streams_drawn,group['coast'],lines(group),STRtree(coastlines)))
    if 'rivers' in group:
        streams_drawn = list(lines(group))
        junctions = join_rivers(group['rivers'])
    print(keys,old,detailed,count(),flush=True)
    result.update(group)

result = {key:encode(value,key in coastal_keys) for key,value in result.items()}
result.update(scales=scales, counts=counts)
result.update(fineRiverStarts=starts,riverNameStarts=names)
print(counts)
(india/'geometry.js').write_text('// Natural Earth 1:10m, HydroRIVERS v1.0, USGS/NGA SWBD 2.1 and USGS Global Islands. Generated by tools/linework.py.\nconst geometry='+json.dumps(result,separators=(',',':'))+';\n')
