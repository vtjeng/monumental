"""Run /usr/bin/python3 tools/linework.py /path/to/extracted/ne_10m from the
checkout. Requires pyshp, Shapely 2.1 and node. The first run caches the HydroRIVERS v1.0 Asia survey.
Preserve the atlas's selected features, ranks and clipping, recovering
intermediate vertices from Natural Earth 1:10m.
"""
import base64, collections, json, math, re, subprocess, sys
from bisect import bisect_left
from pathlib import Path
import shapefile
import survey
import state_edges
import frontiers
import outline_detail
import roads
import railways
import water_edges
import named_lakes
import inlets
import river_gaps
import confluences
import tributaries
from shapely import LineString, Point, Polygon, STRtree, transform, union_all
from shapely.geometry import shape as geometry

root = Path(sys.argv[1])
india = Path('india')
source = '\n'.join((india/name).read_text() for name in ('geography.js','network.js','districts.js'))
source += '\n'+Path(__file__).with_name('india-waterways.js').read_text()
data = json.loads(subprocess.check_output(['node'], input=(source +
    """
    const read=file=>require('node:fs').readFileSync('india/'+file,'utf8');
    const places=require('./tools/india-places.cjs')(read,localTowns);
    console.log(JSON.stringify({...geo,railPaths,lakePath,waterways,places,localTowns,roadLines}))
    """).encode()))

def vertex(x,y):
    return round(x*1000),round(y*1000)

def rings(g):
    cuts = list(g.parts)+[len(g.points)]
    for start,end in zip(cuts,cuts[1:]):
        yield [vertex(x,y) for x,y in g.points[start:end]]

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
river_ends = sorted({p for line in lines(survey.plate_paths(data['rivers'])) for p in (line[0],line[-1])})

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

def areas(name):
    with shapefile.Reader(str(root/('ne_10m_'+name+'.shp'))) as src:
        return [transform(geometry(s.__geo_interface__),lambda p:p*1000)
                for s in src.iterShapes(bbox=(60,2,104,42))]

def expand(d, files, tolerance):
    # Only replace a chord if both ends occur on the same original feature
    # and the arc stays close to it or has independent support.
    coastlines = []
    index = collections.defaultdict(list)
    wanted = {p for line in lines(d) for p in line if 60000<p[0]<104000 and 2000<p[1]<42000}
    for name in files:
        with shapefile.Reader(str(root/('ne_10m_'+name+'.shp'))) as src:
            for shape in src.iterShapes(bbox=(60,2,104,42)):
                for start,pts in zip(shape.parts,rings(shape)):
                    raw = shape.points[start:start+len(pts)]
                    if name=='coastline' and len(pts)>1:
                        coastlines.append(LineString(pts))
                    for j,p in enumerate(pts):
                        if p in wanted:
                            index[p].append((pts,j,name,raw))
    coast_edges = {tuple(sorted((a,b))) for line in d.get('coast',[]) for a,b in zip(line,line[1:]) if a!=b}
    wide = {}
    straight = set()
    def arc(a,b):
        x,y = a
        dx,dy = b[0]-x,b[1]-y
        length = math.hypot(dx,dy)
        best = None
        shore = (a,b) in coast_edges
        for pts,i,name,raw in index.get(a,()):
            for other,j,_,_ in index.get(b,()):
                if pts is not other:
                    continue
                lo,hi = sorted((i,j))
                wrap = pts[0]==pts[-1] and hi-lo>len(pts)//2
                if (len(pts)-1-hi+lo if wrap else hi-lo)>500:
                    continue
                path = pts[hi:]+pts[1:lo+1] if wrap else pts[lo:hi+1]
                # At close scale a single 80 millidegree chord can span
                # dozens of pixels. Check even the source for lost detail.
                if shore and name=='coastline' and len(path)==2 and length>=80:
                    straight.add((a,b))
                mouth = shore and name=='coastline' and inlet(path)
                if not mouth:
                    if best is not None:
                        continue
                    if sum(math.dist(m,n) for m,n in zip(path,path[1:]))>3.5*length:
                        continue
                    if any(abs(dx*(v-y)-dy*(u-x))>length*tolerance for u,v in path):
                        if shore and name=='coastline':
                            wide[a,b] = path[1:-1] if path[0]==a else path[-2:0:-1]
                        continue
                original = raw[hi:]+raw[1:lo+1] if wrap else raw[lo:hi+1]
                middle = original[1:-1] if path[0]==a else original[-2:0:-1]
                best = [(1000*x,1000*y) for x,y in middle]
                if mouth or not shore:
                    return best
        return best or []
    if 'coast' in d:
        # Compare only unresolved chords. Use the same choice wherever
        # the national border or a state shares the coast in reverse.
        selected = {edge:arc(*edge) for edge in coast_edges}
        candidates = {edge:path for edge,path in wide.items() if not selected[edge]}
        straight = {edge for edge in straight if not selected[edge] and edge not in candidates}
        barriers = [LineString([(x/1000,y/1000) for x,y in q]) for q in lines(result) if len(q)>1]
        barriers.extend(Point(x,y) for _,x,y,*_ in data['places'])
        barriers.extend(LineString(list(zip(p[::2],p[1::2]))) for _,p in data['roadLines'])
        selected.update(outline_detail.surveyed_bends(root,d['coast'],candidates,barriers,
                                                       '--cached-alternatives' in sys.argv,straight=straight))
        outline_detail.refine(lines(d),lambda a,b: selected[a,b] if (a,b) in selected else arc(a,b),fine=straight)
        return coastlines
    for line in lines(d):
        updated = [line[0]]
        for a,b in zip(line,line[1:]):
            if a==b:
                continue
            updated.extend((round(x),round(y)) for x,y in arc(a,b))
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
def levels(line, dedup, outline):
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

    blocks = []
    def block(i,j):
        flags[i] &= 1
        flags[j] &= 1
        if i == j:
            return
        reduce(i,j)
        blocks.append((i,j))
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
    if outline:
        outline_detail.restore_bends(projected,flags,len(scales))
    return projected,flags,blocks

def encode(d, plans):
    if isinstance(d,dict):
        return {k:encode(v,plans) for k,v in d.items()}
    if not isinstance(d[0][0],tuple):
        return [encode(v,plans) for v in d]
    buf = bytearray()
    def put(n):
        while n>=128:
            buf.append((n&127)|128)
            n >>= 7
        buf.append(n)
    for line in d:
        put(len(line))
        last = [0,0]
        _,flags,blocks = next(plans)
        for i,j in blocks:
            for tier in range(len(counts)):
                counts[tier] += sum((flag>>1)<=tier for flag in flags[i:j+1])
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
    courses = list(lines(layers))
    by_point = {p:set() for line in courses for p in line}
    with shapefile.Reader(str(root/'ne_10m_rivers_lake_centerlines.shp')) as src:
        for feature in src.iterShapeRecords(fields=['rivernum']):
            for branch in rings(feature.shape):
                for p in branch:
                    if p in by_point:
                        by_point[p].add(feature.record['rivernum'])
    numbers = []
    for line in courses:
        hits = collections.Counter(r for p in line for r in by_point[p])
        numbers.append(hits.most_common(1)[0][0] if hits else None)
    group = numbers[-len(fine):]
    if None in group:
        raise ValueError(f'Unmatched river at {fine[group.index(None)][0]}')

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
    captions = []
    first_fine = len(courses)-len(fine)
    for name,branches in waterways:
        points = {vertex(x,y) for branch in branches for x,y in branch}
        reaches = [i for i,line in enumerate(courses) if len(points.intersection(line))>=2]
        if not reaches:
            raise ValueError('No drawn channel for '+name)
        hits = [starts[i-first_fine] for i in reaches if i>=first_fine]
        if hits:
            names[name] = max(hits)
        # Prefer the Gangetic plain over the many channels of the delta.
        if name=='Ganges':
            reaches = [max(reaches,key=lambda i:len(points.intersection(courses[i])))]
        captions.append((name,reaches))
    return starts,names,numbers,captions

result = {}
coastal_keys = set()
for keys,files,tol,limit in [
    (['railPaths'],['railroads'],28,5),
    (['rivers'],['rivers_lake_centerlines'],28,4),
    (['lakePath'],['lakes'],16,1.6),
    (['coast','india','states','countries'],['admin_1_states_provinces','admin_0_countries','coastline','land'],14,1.4)
]:
    group = {k:survey.plate_paths(data[k]) for k in keys}
    def count():
        return sum(len(l) for l in lines(group))
    if 'rivers' in group:
        # The two Yamuna reaches already meet. Drop a zero-area retrace
        # between them, leaving the mapped loops of real channels intact.
        streams = group['rivers'][2]
        streams.remove([(77223,28694),(77223,28689),(77223,28695),(77223,28694)])
        starts,names,numbers,captions = river_timing(group['rivers'],data['waterways'])
    if 'railPaths' in group:
        tracks = [(tier,line) for tier,layer in enumerate(group['railPaths']) for line in layer]
        ranks = roads.connected_ranks([LineString(line) for _,line in tracks],[k for k,_ in tracks])
        group['railPaths'] = [[line for rank,(_,line) in zip(ranks,tracks) if rank==k]
                              for k in range(len(group['railPaths']))]
    old = count()
    coastlines = expand(group,files,tol)
    detailed = count()
    smooth(group,limit)
    if 'coast' in group:
        outline_detail.remove_seams(group['coast'],group['countries'],areas('land'),areas('admin_0_countries'))
    if 'lakePath' in group or 'coast' in group:
        survey.plate(root, group)
    if 'lakePath' in group:
        # Apply indexed survey replacements before dropping empty rings.
        group['lakePath'] = list(water_edges.lake_outlines(group['lakePath']))
    if 'railPaths' in group:
        tracks = [line for line in lines(group) if len(line)>1]
    if 'coast' in group:
        displaced = railways.restore_tracks(root,group,tracks,'--cached-alternatives' in sys.argv)
        routes = [LineString([(x/1000,y/1000) for x,y in line]) for line in tracks]
        for _,p in data['roadLines']:
            routes.append(LineString(list(zip(p[::2],p[1::2]))))
        # State and national fills must agree before estuaries can be
        # retraced across all three outlines. The plate uses millidegrees.
        paths = [LineString([(1000*x,1000*y) for x,y in r.coords]) for r in routes]
        paths.extend(LineString(q) for q in streams_drawn if len(q)>1)
        borders = state_edges.boundaries(root)
        state_edges.reconcile(root,group,borders,paths)
        sites = [Point(x,y) for _,x,y,kind,*_ in data['places']
                 if kind not in ('lake','marsh','reef','anchorage','bay')]
        water_edges.plate_shores(root,group,routes,streams_drawn,'--cached-alternatives' in sys.argv,
                                 displaced,borders,sites)
        inlets.restore(root,group,routes,streams_drawn,result['lakePath'],sites,'--cached-alternatives' in sys.argv)
        labels = [Point(x,y) for _,x,y,kind,*_ in data['places'] if kind=='lake']
        def degrees(ring):
            return [(x/1000,y/1000) for x,y in ring]
        # Join short river approaches first. A dry headland must
        # preserve the complete course, including this last segment.
        junctions.update(river_gaps.plate_mouths(streams_drawn,group['coast'],lines(group),STRtree(coastlines)))
        cached = '--cached-alternatives' in sys.argv
        waterways = [LineString(degrees(r)) for r in streams_drawn if len(r)>1]
        water_edges.plate_lakes(root,result['lakePath'],routes,[*waterways,*sites,*labels],cached)
        lakes = [Polygon(degrees(r)) for r in result['lakePath']]
        barriers = [*routes,*lakes]
        junctions.update(river_gaps.retrace_mouths(root,streams_drawn,group['coast'],group['india'],
                                                   lines(group),STRtree(barriers)))
        marine = [Point(x,y) for _,x,y,kind,*_ in data['places'] if kind in ('reef','anchorage','bay')]
        shore_barriers = [*lakes,*marine,*(LineString(degrees(r)) for r in streams_drawn if len(r)>1)]
        forts = [(name,x,y) for name,x,y,kind,*_ in data['places'] if kind=='fort']
        deferred = inlets.dry_headlands(root,group,sites,shore_barriers,cached,borders,forts=forts,routes=routes)
        junctions.update(state_edges.shared_coast(root,group,borders,deferred,[*routes,*shore_barriers],cached))
        inlets.river_inlets(root,group,sites,streams_drawn,[*barriers,*marine],cached)
        barriers.extend(LineString(degrees(r)) for r in streams_drawn if len(r)>1)
        frontiers.refine(root,group,borders,[Point(1000*x,1000*y) for _,x,y in data['localTowns']],smooth)
        land = [Polygon(degrees(r)) for r in group['india'] if len(r)>3]
        protected = [*barriers,*sites]
        for lake in named_lakes.discover(root,labels,land,protected,'--cached-alternatives' in sys.argv):
            for ring in (lake.exterior,*lake.interiors):
                result['lakePath'].append([(round(x*10000)/10,round(y*10000)/10) for x,y in ring.coords])
        junctions.update(line[end] for line in streams_drawn for end in (0,-1))
        coastal_keys.update(keys)
    if 'rivers' in group:
        streams_drawn = list(lines(group))
        reveal = [0]*(len(streams_drawn)-len(starts))+starts
        confluences.seams(streams_drawn,numbers,reveal)
        joins = confluences.join(streams_drawn,reveal,root)
        print('Junctions verified with HydroRIVERS:',len(joins))
        # This also pins older tributaries ending on an interior vertex.
        junctions = {line[end] for line in streams_drawn for end in (0,-1)}
    print(keys,old,detailed,count(),flush=True)
    result.update(group)

# Discover inland additions against the finished outline. Append them
# so existing river captions keep their indices into the drawing.
home = union_all([Polygon(r).buffer(0) for r in result['india'] if len(r)>3])
branches = tributaries.discover(root,home,streams_drawn,reveal,lambda line:smooth([line],2))
for branch,start in branches:
    result['rivers'][-1].append(branch)
    starts.append(start)
    junctions.add(branch[0])
print('Additional HydroRIVERS tributaries:',len(branches))
# Check islands against both coastal and inland banks before packing.
# Plan the coast first so it keeps precedence over shared border strokes.
def strokes(key):
    coast = key in coastal_keys
    for line in lines(result[key]):
        yield levels(line,coast,coast or key=='lakePath')


planned = {}
for layers in [('coast','lakePath'),('rivers',)]:
    for key in layers:
        planned[key] = list(strokes(key))
    paths = [(p,f) for key in layers for p,f,_ in planned[key]]
    outline_detail.prevent_false_crossings(paths,len(scales))
for key,value in result.items():
    result[key] = encode(value,iter(planned.pop(key,strokes(key))))
result.update(scales=scales, counts=counts)
result.update(fineRiverStarts=starts,riverNameStarts=names,riverCaptions=captions)
print(counts)
(india/'geometry.js').write_text('// River courses and former lakes checked against EC JRC/Google Global Surface Water v1.5 (1984–2024, https://doi.org/10.1038/nature20584).\n'
                                 '// Natural Earth 1:10m, © OpenStreetMap contributors (https://www.openstreetmap.org/copyright), Survey of India (https://nwdp.nwic.gov.in/dataset/state-boundary), HydroRIVERS v1.0, USGS/NGA SWBD 2.1 and USGS Global Islands. Banks adapted and river outlets checked against ESA WorldCover 10 m 2021 v200 (https://doi.org/10.5281/zenodo.7254221, CC BY 4.0). © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. Generated by tools/linework.py.\nconst geometry='+json.dumps(result,separators=(',',':'))+';\n')
