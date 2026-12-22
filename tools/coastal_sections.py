"""Replace generalised shores with surveyed stretches between real crossings."""
from bisect import bisect_left, bisect_right
from itertools import accumulate, groupby
from math import dist

from shapely import LineString, Point, Polygon, STRtree, get_parts, union_all
from shapely.ops import substring


# The atlas stores integer coordinates in hundred-thousandths of a
# degree. Intersect the two surveys before rounding their crossings.
def vertex(point):
    return tuple(round(v*100000) for v in point)


def grid(line):
    return list(map(vertex,line.coords))


def polygon(ring):
    return Polygon([(x/100000,y/100000) for x,y in ring])


def crossings(shore, survey):
    # Split in survey order. A path can be open at a river mouth or a
    # national border. Both ends of a candidate must meet this same coast.
    for j in sorted(survey.query(shore,predicate='intersects')):
        line = survey.geometries[j]
        # Avoid following a small offshore island back to the mainland.
        if line.length<min(.4*shore.length,.25):
            continue
        parts = list(get_parts(line.difference(shore)))
        if len(parts)<2:
            continue
        if line.is_closed and parts[0].coords[0]==parts[-1].coords[-1]:
            parts[0] = LineString([*parts.pop().coords[:-1],*parts[0].coords])
        for arc in parts:
            if arc.length<.00015 or arc.length>1.6:
                continue
            x,y = Point(arc.coords[0]),Point(arc.coords[-1])
            if max(shore.distance(x),shore.distance(y))>1e-8:
                continue
            a,b = shore.project(x),shore.project(y)
            if (b-a)%shore.length>shore.length/2:
                a,b,arc = b,a,arc.reverse()
            if b<a:
                b += shore.length
            yield a,b,arc


def stretches(shore, survey):
    # Reject detours into another arm of a bay.
    for a,b,arc in crossings(shore,survey):
        if .0001<b-a<3*arc.length and arc.length<4*(b-a):
            yield a,b,arc


def inlet_spans(island, surveys, banks):
    """Find places where the national coast shortcuts a charted river."""
    shore = island.exterior
    if not len(banks.query(shore,predicate='intersects')):
        return
    for a,b,line in crossings(shore,surveys):
        # The ordinary section matcher rejects these long detours.
        if not 3*line.length<=b-a<=1.6:
            continue
        if b<=shore.length:
            span = substring(shore,a,b)
        else:
            span = LineString([*substring(shore,a,shore.length).coords[:-1],
                               *substring(shore,0,b-shore.length).coords])
        if len(banks.query(span,predicate='intersects')):
            yield span


def estuary_banks(island, mouth, banks, river):
    """Follow both riverbanks, retaining the chart between their inland ties."""
    # A single channel must interrupt the sea boundary. A point
    # contact or two separate mouths cannot identify a pair of banks.
    width = mouth.intersection(river).length
    if not width or len(get_parts(mouth.difference(river)))!=2:
        return
    # The sea-only survey and the combined land mask share the outer
    # crossings. Reject a truncated or ambiguous trace across a tile seam.
    start,end = Point(mouth.coords[0]),Point(mouth.coords[-1])
    matches = [line for line in banks.geometries[banks.query(start,predicate='dwithin',distance=1e-7)]
               if line.distance(end)<=1e-7]
    if len(matches)!=1 or matches[0].is_closed:
        return
    line, = matches
    trace = substring(line,line.project(start),line.project(end))
    shore = island.exterior
    # A river can extend much farther inland than the coastal drawing.
    # Stop on each side where following the channel would take a long
    # detour between nearby crossings of the same bank. Ignore bends
    # shorter than the opening at sea.
    detours = []
    for part in get_parts(trace.difference(shore)):
        if part.length<=width or not island.contains(part.interpolate(.5,normalized=True)):
            continue
        x,y = Point(part.coords[0]),Point(part.coords[-1])
        gap = abs(shore.project(x)-shore.project(y))
        if part.length>4*min(gap,shore.length-gap):
            detours.append(part)
    if len(detours)!=2:
        return
    a = Point(detours[0].coords[0])
    b = Point(detours[1].coords[-1])
    offset = shore.project(start)
    u,v,w = ((shore.project(p)-offset)%shore.length for p in (a,b,end))
    if not 0<u<v<w<shore.length/2:
        return
    left = substring(trace,0,trace.project(a))
    right = substring(trace,trace.project(b),trace.length)
    if max(left.length,right.length)>1.6 or left.intersects(right):
        return
    return left.simplify(.00042),right.simplify(.00042)


def vertices(shore):
    coords = list(shore.coords)
    return coords,list(accumulate((dist(a,b) for a,b in zip(coords,coords[1:])),initial=0))


def replacements(shore, survey, land, water, roads, tips, drawing=None):
    coords,distances = vertices(shore)
    for a,b,arc in stretches(shore,survey):
        start = bisect_right(distances,a+1e-10)
        end = bisect_left(distances,b-1e-10)
        if b>shore.length:
            end = bisect_left(distances,b-shore.length-1e-10)
            inner = coords[start:-1]+coords[:end]
        else:
            inner = coords[start:end]

        # Clockwise island exteriors put the land to the right. The area
        # between the two lines is either all new land or all new water.
        if len(arc.coords)+len(inner)<3:
            continue
        area = Polygon([*arc.coords,*reversed(inner)])
        if not area.is_valid or area.area<1e-8:
            continue
        cut = area.exterior.is_ccw
        dry = land.query(area,predicate='contains')
        wet = water.query(area,predicate='contains')
        links = roads.geometries[roads.query(area,predicate='intersects')]
        if cut:
            if len(dry) or len(links) or not len(wet):
                continue
        elif not (len(dry) or any(r.intersection(area).length>.0005 for r in links)):
            continue
        # Preserve a single terminal contact within the same tolerance
        # used to join river mouths after the shore has been selected.
        contacts = tips.geometries[tips.query(area,predicate='contains')]
        if any(arc.distance(p)>.0002 for p in contacts):
            continue

        # Start at the atlas tolerance, then use the detailed survey
        # if simplifying a narrow bend would lose a town or road.
        for error in (.00042,.00015,0):
            simple = arc.simplify(error)
            if len(simple.coords)+len(inner)<3:
                continue
            patch = Polygon([*simple.coords,*reversed(inner)])
            if not patch.is_valid or patch.exterior.is_ccw!=cut:
                continue
            if any(simple.distance(p)>.0002 for p in contacts):
                continue
            points = water.geometries[wet] if cut else land.geometries[dry]
            # Test the line that will be drawn. A marine marker can
            # sit within a few metres of a generalised harbour edge.
            if not cut and len(water.query(patch,predicate='covers')):
                continue
            if not all(patch.contains(pt) for pt in points):
                continue
            if any(r.intersection(area).difference(patch).length>.0005 for r in links):
                # A bend can shift along the same road. Accept this only
                # if the drawing gains coverage here and no individual
                # source road loses more than the survey tolerance.
                if drawing is None or any(r.intersection(area).length-r.intersection(patch).length>.0005
                                          for r in links):
                    continue
                gains = [r.intersection(patch).length-r.intersection(area).length
                         for r in drawing.geometries[drawing.query(area,predicate='intersects')]]
                if not gains or min(gains)<0 or max(gains)<=.0005:
                    continue
            yield a,b,simple,patch
            break


def join(shore, patches):
    # Walk the original coast once. Contiguous stretches share an endpoint,
    # including where the coast passes its first vertex.
    coords,distances = vertices(shore)
    result = []
    ordered = sorted(patches,key=lambda p:p[:2])
    cursor = max(0,ordered[-1][1]-shore.length)
    for a,b,arc in ordered:
        if a<cursor-1e-10:
            # Two surveys claim the same span. Retry them separately.
            return
        result.extend(coords[bisect_right(distances,cursor):bisect_left(distances,a)])
        result.extend(arc.coords)
        cursor = b
    if cursor<=shore.length:
        result.extend(coords[bisect_right(distances,cursor):])
    result.append(result[0])
    return result


def improves_roads(base, old, area, roads, drawing):
    # Check each surveyed road and its generalised drawing. A gain
    # smaller than the combined tolerances still matters if it
    # brings the whole road back onto land within survey precision.
    region = old.union(area)
    better = False
    for tree in (roads,drawing):
        for r in tree.geometries[tree.query(region,predicate='intersects')]:
            change = r.intersection(area).length-r.intersection(old).length
            if change<-.0005:
                return False
            if change>.001 or (change>.0005 and r.difference(base).difference(area).length<=.0005):
                better = True
    return better


def choose_sections(primary, alternatives, base, land, roads, drawing):
    """Compare competing surveys over the same span, including across the seam."""
    length = base.length
    chosen = list(primary)
    for candidate in alternatives:
        a,b,_,area = candidate
        if area.exterior.is_ccw:
            continue
        overlaps = [c for c in chosen if any(min(b,c[1]+d)-max(a,c[0]+d)>1e-7
                                            for d in (-length,0,length))]
        if not overlaps:
            # The second survey can supply a whole missing headland
            # even when BIG has no usable pair of crossings.
            chosen.append(candidate)
            continue
        if any(c[3].exterior.is_ccw for c in overlaps):
            continue
        # Compare a long headland with all the shorter ones it would
        # replace. Never trade one settlement for a better road fit.
        old = union_all([c[3] for c in overlaps])
        lost = old.difference(area)
        if len(land.query(lost,predicate='contains')):
            continue
        if improves_roads(base,old,area,roads,drawing):
            chosen = [c for c in chosen if c not in overlaps]
            chosen.append(candidate)
    return chosen


def contact_sections(coasts, surveys, contacts, radar, land, water, roads, tips):
    """Find the supporting shore for river mouths and surveyed port edges."""
    targets = STRtree(contacts)
    # Include neighbouring tiles along the BIG trace. A single tile
    # containing the mouth may stop before the next real crossing.
    shores = [(i,p.exterior) for i,p in enumerate(coasts)
              if len(targets.query(p.exterior,predicate='dwithin',distance=.1))]
    nearby = (line for _,shore in shores for _,_,line in stretches(shore,surveys)
              if len(targets.query(line,predicate='dwithin',distance=.003)))
    source = radar([*contacts,*nearby])
    for i,shore in shores:
        # Compare the actual chart stroke at grid precision. Several
        # tributaries can independently identify the same stretch.
        ends = set()
        for _,_,arc in stretches(shore,source):
            line = arc.simplify(.00042)
            hits = targets.query(line,predicate='dwithin',distance=.000015)
            if any(shore.distance(targets.geometries[j])>.000015 for j in hits):
                ends.update((line.coords[0],line.coords[-1]))
                yield i,line

        # A port can straddle a bay where the two surveys cross many
        # times. Include an adjoining headland only with independent
        # evidence from a mapped place or road. A river may also meet
        # the existing shore just beyond the end of such a headland.
        for _,_,line,area in replacements(shore,source,land,water,roads,tips):
            pair = (line.coords[0],line.coords[-1])
            if area.exterior.is_ccw or ends.issuperset(pair):
                continue
            if any(p in ends or len(targets.query(Point(p),predicate='dwithin',distance=.0002))
                   for p in pair):
                yield i,line


def comparison_sites(coasts, primary, surveys, land, roads):
    """Seek another survey where places or roads still lack support."""
    mapped = STRtree([*coasts,*(area for sections in primary.values()
                              for _,_,_,area in sections if not area.exterior.is_ccw)])
    # The gazetteer includes other countries. Stay within the same
    # search radius as the island lookup on the national survey.
    for point in land.geometries:
        if len(mapped.query(point,predicate='covered_by')):
            continue
        hits = surveys.query(point,predicate='dwithin',distance=.01)
        if len(hits):
            yield point
            # If the nearest island straddles a tile seam, search both
            # halves. A clipped contour must never become a new island.
            line = surveys.geometries[surveys.nearest(point)]
            x,y,u,v = line.bounds
            if max(u-x,v-y)<1:
                yield line
    # A populated island can also have a broken national trace even
    # when the generalised outline already contains all its towns.
    for island in coasts:
        if not len(land.query(island,predicate='contains')):
            continue
        for line in surveys.geometries[surveys.query(island,predicate='intersects')]:
            x,y,u,v = line.bounds
            if not line.is_closed and max(u-x,v-y)<1 and line.length>island.length/2:
                yield line
    for road in roads.geometries:
        if len(mapped.query(road,predicate='covered_by')):
            continue
        gap = road
        for j in mapped.query(road,predicate='intersects'):
            gap = gap.difference(mapped.geometries[j])
        for part in get_parts(gap):
            if part.length>.0005 and len(surveys.query(part,predicate='dwithin',distance=.01)):
                yield part


def discover(coasts, surveys, land, water, roads, tips, drawing, radar):
    """Search the unedited chart. No review rows or selected tiles are inputs."""
    primary = {i:list(replacements(p.exterior,surveys,land,water,roads,tips))
               for i,p in enumerate(coasts) if p.length>=.2}

    # Check both the surveyed roads and shortcuts introduced by thinning.
    crossings = [line for sections in primary.values() for _,_,line,_ in sections
                 if any(len(t.query(line,predicate='intersects')) for t in (roads,drawing))]
    sites = comparison_sites(coasts,primary,surveys,land,roads)
    secondary = radar([*crossings,*sites])
    candidates = []
    for i,sections in primary.items():
        alternatives = replacements(coasts[i].exterior,secondary,land,water,roads,tips,drawing)
        chosen = choose_sections(sections,alternatives,coasts[i],land,roads,drawing)
        candidates.extend((i,line,b-a) for a,b,line,_ in chosen)
    return candidates,secondary


def fit(shore, options, blocked, neighbours):
    # A reviewed arc elsewhere on this island need not disqualify it.
    # Check that the two crossings and the span between them survived.
    patches = []
    for _,line,length in options:
        x,y = Point(line.coords[0]),Point(line.coords[-1])
        # Splicing a neighbouring section rounds its two ends to the
        # chart grid. Allow a grid step at either end of this span.
        if max(shore.distance(x),shore.distance(y))>.00001:
            continue
        a,b = shore.project(x),shore.project(y)
        if b<a:
            b += shore.length
        if abs(b-a-length)>.00002:
            continue
        if len(neighbours.query(line,predicate='intersects')):
            continue
        patches.append((a,b,line))
    if not patches:
        return

    def form(parts):
        coords = join(shore,parts)
        if not coords:
            return
        pts = []
        for pt in map(vertex,coords):
            if not pts or pts[-1]!=pt:
                pts.append(pt)
        if len(pts)<4 or not blocked.issubset(pts):
            return
        outline = polygon(pts)
        if not outline.is_valid:
            return
        # A headland can enclose another island without crossing its shore.
        for j in neighbours.query(outline,predicate='intersects'):
            other = neighbours.geometries[j]
            if not outline.intersection(other).difference(original).is_empty:
                return
        return pts

    original = Polygon(shore)
    ring = form(patches)
    if ring:
        return ring,patches
    # Keep independent changes if a seam rounded onto another shore.
    usable = []
    for patch in patches:
        if form([*usable,patch]):
            usable.append(patch)
    if usable:
        return form(usable),usable


def facing_shore(original, island, surveys, blocked, neighbours, evidence, ties):
    """Open a strait where a generalised shore overlaps a surveyed island."""
    shore = original.exterior
    for a,b,line in stretches(shore,surveys):
        # Both ends must bracket the entire conflict. Never carve the
        # outline of the new island out of the opposite bank.
        if not line.envelope.intersects(island.envelope):
            continue
        option = (0,line.simplify(.00042),b-a)
        result = fit(shore,[option],blocked,neighbours)
        if not result:
            continue
        ring,_ = result
        revised = polygon(ring)
        if revised.intersects(island):
            continue
        # A cut ending just beyond a planned headland could sever its
        # tie to the old shore, leaving the approach road offshore.
        if any(revised.exterior.distance(p)>.00001 for p in ties):
            continue
        # An approach road on the newly drawn island still has land
        # beneath it. Only the intervening channel loses land.
        channel = original.difference(revised).difference(island)
        if not any(len(t.query(channel,predicate='intersects')) for t in evidence):
            return ring


def refine(rings, others, candidates, fixed):
    chart = list(map(polygon,rings))
    changed = []
    for i,options in groupby(candidates,key=lambda v:v[0]):
        neighbours = STRtree([*others,*chart[:i],*chart[i+1:]])
        result = fit(chart[i].exterior,options,fixed.intersection(rings[i]),neighbours)
        if result:
            rings[i],parts = result
            chart[i] = polygon(rings[i])
            changed.extend(line for _,_,line in parts)
    return changed
