"""Match undrained river ends to BIG's Rupabumi Indonesia river surveys."""
from itertools import groupby
from math import hypot
from statistics import median

from shapely import (LineString, MultiLineString, Point, STRtree, build_area, clip_by_rect, distance, get_parts,
                     line_interpolate_point, line_locate_point, line_merge, node, union_all)
from shapely.ops import substring

import big_coast
import coastal_sections as coast
import river_gaps
import survey
import worldcover


def targets(islands, lines, groups):
    for group in groups:
        gap = next(river_gaps.coastal_gaps(islands,lines,[group]),None)
        if gap:
            yield gap
            continue
        for j in group:
            for end in (0,-1):
                p = Point(lines.geometries[j].coords[end])
                if len(lines.query(p,predicate='dwithin',distance=.0002))==1:
                    yield None,j,end,p


def windows(folder, locations, layers):
    return big_coast.windows(folder/'big-rivers',locations,layers,.025)


def banks(folder, gaps):
    """Fetch BIG river areas at both survey scales near long crossings."""
    # Centre the search on a coarse grid so the full and simplified
    # versions of the same road share a query.
    locations = [tuple(round(v,2) for v in gap.interpolate(.5,normalized=True).coords[0])
                 for gap in gaps]
    return STRtree(list(areas(windows(folder,locations,(598,707)))))


def areas(rows):
    for row in rows.values():
        rings = [r for r in (row.get('geometry') or {}).get('rings',[]) if len(r)>=4]
        if rings:
            yield from get_parts(build_area(node(MultiLineString(rings))))


def network(rows):
    # Join exact seams inside one recorded feature, never across a fork.
    seen = set()
    for row in rows.values():
        paths = [p for p in (row.get('geometry') or {}).get('paths',[]) if len(p)>1]
        for way in get_parts(line_merge(MultiLineString(paths))):
            # Two object IDs can describe the same surveyed channel.
            key = way.normalize()
            if key not in seen:
                seen.add(key)
                yield way


def river_tail(index, j, tip, sea):
    """Follow one surveyed continuation from a split reach or a T junction."""
    receivers = [k for k in index.query(tip,predicate='dwithin',distance=.00001) if k!=j]
    if len(receivers)!=1:
        return
    receiver = index.geometries[receivers[0]]
    at = receiver.project(tip)
    mouths = [end for end in (0,receiver.length)
              if len(sea.query(receiver.interpolate(end),predicate='dwithin',distance=.0002))]
    if len(mouths)!=1 or not .0002<abs(at-mouths[0])<.025:
        return
    return substring(receiver,at,mouths[0])


def upstream_matches(line, index, sea, offshore):
    """Check the approach farther inland when the last bends have moved."""
    # Sample about every 110 m, up to 11 km. Require close agreement
    # over the inland 4 km and the same direction along the whole course.
    count = min(100,int(line.length*1000))
    minimum = 55
    if count<minimum:
        return
    stops = range(count,minimum-1,-1) if offshore else (count,)
    samples = line_interpolate_point(line,[line.length-k/1000 for k in range(count)])
    for j in index.query(samples[count//2],predicate='dwithin',distance=.005):
        reach = index.geometries[j]
        for end in (0,-1):
            mouth = Point(reach.coords[end])
            if mouth.distance(samples[0])>.05 or not len(sea.query(mouth,predicate='dwithin',distance=.0002)):
                continue
            course = reach if not end else reach.reverse()
            errors = distance(course,samples)
            # Where independent water observations will verify the
            # replacement, look for the shared approach between bends.
            # Use the longest matching stretch of each course.
            for stop in stops:
                inland = errors[stop-40:stop]
                if errors[:stop].mean()<=.003 and inland.mean()<=.0015 and max(inland)<=.0035:
                    break
            else:
                continue
            offsets = line_locate_point(course,samples[:stop])
            if offsets[-1]-offsets[0]<.0006*stop:
                continue
            tie = min(range(stop-40,stop),key=lambda k:errors[k])
            trim = tie/1000
            if .5*trim<offsets[tie]<3*(trim+mouth.distance(samples[0])):
                yield trim,substring(course,offsets[tie],0),True


def approach(course, samples, span, survey=None):
    # Compare both position and progress upstream to reject nearby
    # parallel channels and the opposite bank of a folded river.
    tip = samples[0]
    offsets = line_locate_point(course,samples)
    errors = distance(course,samples)
    if (span>=.006 and offsets[-1]-offsets[0]>.6*span
            and errors.mean()<=.002 and max(errors)<.004):
        tie = min(range(2,21),key=lambda k:errors[k])
        if errors[tie]<=.0015:
            return errors.mean(),span*tie/20,substring(course,offsets[tie],0)
    elif (survey is not None and errors[0]<=.001 and .001<offsets[0]<.012
          and course.length-offsets[0]>.001
          and len(survey.query(tip,predicate='dwithin',distance=.002))==1):
        # A tributary can end at the side of a short tidal channel.
        # Require a unique receiver and an interior point of contact.
        return .002+errors[0],0,substring(course,offsets[0],0)


def split_course(line, samples, span, survey, sea):
    """Trace a surveyed mouth inland through forks to the mapped approach."""
    if span<.006:
        return
    tip = samples[0]
    paths = []
    # A mouth alone proves nothing. Search from it so that side streams
    # which enter the same channel cannot look like competing outlets.
    for j in survey.query(tip,predicate='dwithin',distance=.03):
        reach = survey.geometries[j]
        for course in (reach,reach.reverse()):
            mouth = Point(course.coords[0])
            if tip.distance(mouth)<.03 and len(sea.query(mouth,predicate='dwithin',distance=.0002)):
                paths.append((course,{j}))

    matches = {}
    # Abandon dense braids if we cannot check every path economically.
    # Never choose the first path encountered.
    examined = 0
    while paths:
        examined += 1
        if examined>256:
            return
        course,used = paths.pop()
        end = Point(course.coords[-1])
        # A bank outline can follow the river before returning to sea.
        if len(sea.query(end,predicate='dwithin',distance=.0002)):
            continue
        if len(used)>1:
            fit = approach(course,samples,span)
            if fit:
                _,trim,way = fit
                mouth = Point(course.coords[0])
                if trim*.5<way.length<=3*(trim+tip.distance(mouth)):
                    matches[way] = min(trim,matches.get(way,trim))
                continue

        # Follow only shared survey endpoints. Stop at the edge of the
        # sampled approach or after a long detour through a channel.
        if end.distance(tip)>.03 or course.length>.08:
            continue
        for k in survey.query(end,predicate='intersects'):
            if k in used:
                continue
            part = survey.geometries[k]
            for a in (part,part.reverse()):
                if course.coords[-1]!=a.coords[0]:
                    continue
                extended = LineString([*course.coords,*a.coords[1:]])
                if extended.is_simple:
                    paths.append((extended,used|{k}))
    if len(matches)==1:
        way,trim = next(iter(matches.items()))
        return trim,way,True
    if not matches:
        return
    # If tributaries disagree above the fork, stop there. Keep only
    # the surveyed vertices that every possible approach shares.
    common = []
    for points in zip(*(list(way.coords)[::-1] for way in matches)):
        if len(set(points))!=1:
            break
        common.append(points[0])
    if len(common)<2:
        return
    way = LineString(common[::-1])
    at = Point(way.coords[0])
    trim = line.length-line.project(at)
    if (span/2<=trim<=span and at.distance(line)<=.0015
            and trim*.5<way.length<=3*(trim+tip.distance(Point(way.coords[-1])))):
        return trim,way,True


def match(line, survey, sea, banks, *, offshore=False):
    """Return a single supported downstream course, oriented towards the mouth."""
    tip = Point(line.coords[-1])
    # Sample up to 2 km of the approach. A nearby mouth on its own is
    # weak evidence, especially among parallel canals and distributaries.
    span = min(line.length,.02)
    samples = [line.interpolate(line.length-span*k/20) for k in range(21)]
    hits = survey.query(tip,predicate='dwithin',distance=.004)
    candidates = []
    joined = []
    for j in hits:
        reach = survey.geometries[j]
        for end in (0,-1):
            mouth = Point(reach.coords[end])
            if mouth.distance(tip)>.05:
                continue
            coastal = len(sea.query(mouth,predicate='dwithin',distance=.0002))
            downstream = None
            if not coastal and not len(banks.query(mouth,predicate='dwithin',distance=.0002)):
                downstream = river_tail(survey,j,mouth,sea)
                if downstream is None:
                    continue
            course = reach if not end else reach.reverse()
            fit = approach(course,samples,span,survey)
            if not fit:
                continue
            score,trim,way = fit
            if downstream is not None:
                if not trim or not isinstance(way,LineString):
                    continue
                way = LineString([*way.coords,*downstream.coords[1:]])
                mouth = Point(way.coords[-1])
                coastal = True
            if way.length>3*(trim+tip.distance(mouth)) or way.length<=trim*.5:
                continue
            pool = candidates if downstream is None else joined
            pool.append((score,trim,way,bool(coastal)))
    if not candidates:
        # A continuous survey of the same approach takes precedence
        # over a detour down a side channel and back into the main river.
        upstream = list(upstream_matches(line,survey,sea,offshore))
        if upstream:
            return upstream[0] if len(upstream)==1 else None
        if not joined and not offshore:
            return split_course(line,samples,span,survey,sea)
        candidates = joined
    candidates.sort(key=lambda v:v[0])
    if candidates and (len(candidates)==1 or candidates[1][0]>candidates[0][0]+.0005):
        return candidates[0][1:]


def same_approach(line, at, reach, next_part, network):
    # Compare the next kilometre and the preceding half-kilometre.
    # At a confluence the latter can be a different survey record.
    if at<.005:
        return False
    # Meanders can defeat an equal-distance comparison. In that case
    # require a continuous survey along the last few kilometres, with
    # substantial downstream progress and a join that does not turn back.
    if line.length>=.025:
        samples = line_interpolate_point(line,[-k/1000 for k in range(1,26)])
        offsets = line_locate_point(reach,samples)
        errors = distance(samples,reach)
        if (errors.mean()<.002 and max(errors)<.004
                and offsets[0]-offsets[-1]>.015
                and line.interpolate(at-.001).distance(next_part.interpolate(.001))>.0015):
            return True
    errors = [line.interpolate(at+k/1000).distance(next_part.interpolate(k/1000))
              for k in range(1,11)]
    if max(errors)>.004 or sum(errors)/len(errors)>.0015:
        return False
    upstream = [line.interpolate(at-k/1000) for k in range(1,6)]
    for j in network.query(line.interpolate(at),predicate='dwithin',distance=.0005):
        feeder = network.geometries[j]
        if feeder.distance(reach)<.00001 and all(feeder.distance(p)<.002 for p in upstream):
            return True
    return False


def displaced_tributary(line, tail, mouth, body, network, source):
    # Parallel channels alone are ambiguous. Require the same bends over
    # roughly 2.8 km, and a separate surveyed river at the new confluence.
    if line.length<.04 or Point(line.coords[-1]).distance(mouth)>.006:
        return
    old = substring(line,line.length-.025,line.length)
    chord = LineString([old.coords[0],old.coords[-1]])
    if old.hausdorff_distance(chord)<.001:
        return
    samples = line_interpolate_point(line,[-k/1000 for k in range(1,26)])
    nearest = line_interpolate_point(tail,line_locate_point(tail,samples))
    dx = median(b.x-a.x for a,b in zip(samples,nearest))
    dy = median(b.y-a.y for a,b in zip(samples,nearest))
    if hypot(dx,dy)>.004:
        return
    shifted = [Point(p.x+dx,p.y+dy) for p in samples]
    errors = distance(shifted,tail)
    offsets = line_locate_point(tail,shifted)
    if (errors.mean()>.0005 or max(errors)>.001 or offsets[0]-offsets[-1]<.02
            or any(b>a for a,b in zip(offsets,offsets[1:]))):
        return
    for j in network.query(mouth,predicate='dwithin',distance=.0001):
        if j==source:
            continue
        channel = network.geometries[j].intersection(body)
        if any(g.length>.01 and g.distance(mouth)<.0001 for g in get_parts(channel)):
            return splice(line,.025,substring(tail,offsets[-1],tail.length))


def inland_course(line, network, body):
    """Follow one confirmed approach through to a revised lake or riverbank."""
    tip = Point(line.coords[-1])
    matches = []
    for j in network.query(tip,predicate='dwithin',distance=.02):
        reach = network.geometries[j]
        for way in (reach,reach.reverse()):
            mouth = Point(way.coords[-1])
            if tip.distance(mouth)>.02 or not body.covers(mouth):
                continue
            # A distant mouth needs corroboration well upstream. The
            # same reach must follow ten kilometres of the old river.
            if tip.distance(mouth)>.01:
                if line.length<.12:
                    continue
                samples = line_interpolate_point(line,[-k/1000 for k in range(20,121)])
                errors = distance(samples,way)
                if (errors.mean()>.003 or max(errors)>.006
                        or way.project(samples[0])-way.project(samples[-1])<.06):
                    continue
            tail = outlet(way,body.exterior)
            if not isinstance(tail,LineString):
                continue
            # Keep the existing course up to a real survey intersection.
            ties = [p for p in get_parts(tail.intersection(line))
                    if isinstance(p,Point) and not p.is_empty]
            if not ties:
                change = displaced_tributary(line,tail,mouth,body,network,j)
                if change:
                    matches.append(change)
            for tie in sorted(ties,key=line.project,reverse=True):
                a,b = line.project(tie),tail.project(tie)
                trim = line.length-a
                if not .01<=trim<=.05 or not .01<=tail.length-b<=3*(trim+tip.distance(mouth)):
                    continue
                approach = substring(tail,b,tail.length)
                if not same_approach(line,a,way,approach,network):
                    continue
                change = splice(line,trim,approach)
                if change:
                    matches.append(change)
                    break
    if len(matches)==1:
        return matches[0]


def join_seams(line, sea):
    """Bridge only unambiguous endpoint rounding errors within one chart unit."""
    if line.is_closed:
        return line
    for _ in range(2):
        tip = Point(line.coords[-1])
        links = []
        nearby = sea.query(tip,predicate='dwithin',distance=.00001)
        # The source itself and a single continuation must be present.
        if len(nearby)!=2:
            line = line.reverse()
            continue
        for k in nearby:
            other = sea.geometries[k]
            if other.is_closed or other.distance(tip)==0:
                continue
            for end in (0,-1):
                if Point(other.coords[end]).distance(tip)<=.00001:
                    links.append(other if end==0 else other.reverse())
        if len(links)==1:
            line = LineString([*line.coords,*links[0].coords[1:]])
        line = line.reverse()
    return line


def inlet_spans(centre, length):
    # Start at the two measured crossings. A neighbouring mouth or
    # road on one bank need not displace the crossing on the other.
    yield 0,length
    spans = [(max(0,centre-r),min(length,centre+r)) for r in (.16,.08,.04,.02)]
    # Prefer a local adjustment to displacing a longer stretch of coast.
    for start,stop in spans:
        if start or stop<length:
            yield start,stop
    for start,stop in spans:
        if start and stop<length:
            yield start,length
            yield 0,stop


def wider_inlets(shore, edge, mouth):
    """Search along a long offset coast, stopping at the first crossings."""
    x,y = mouth.coords[0]
    bounds = x-.6,y-.6,x+.6,y+.6
    local = clip_by_rect(shore,*bounds)
    for part in get_parts(clip_by_rect(edge,*bounds).difference(local)):
        if part.is_empty or part.distance(mouth)>.0002:
            continue
        centre = part.project(mouth)
        for start,stop in inlet_spans(centre,part.length):
            arc = substring(part,start,stop)
            if not isinstance(arc,LineString):
                continue
            a,b = [shore.project(Point(arc.coords[k])) for k in (0,-1)]
            if (b-a)%shore.length>shore.length/2:
                a,b,arc = b,a,arc.reverse()
            length = (b-a)%shore.length
            if not length/2<arc.length<3*length or length>.9:
                continue
            points = [Point(arc.coords[k]) for k in (0,-1)]
            offsets = [p.distance(local) for p in points]
            if max(offsets)<1e-8:
                yield arc.simplify(.0001),length
                continue
            # Only a tapered join needs to interpolate along the old
            # coast. Between two real crossings an inlet can double back
            # beyond the opening and still reach the surveyed mouth.
            mid = (shore.project(mouth)-a)%shore.length
            if not 0<mid<length:
                continue
            at = arc.project(mouth)
            if min(at,arc.length-at)<.001:
                continue
            if any(d>.4*span for d,span in zip(offsets,(at,arc.length-at))):
                continue
            # Keep the mouth and nearby bends on the survey. Where the
            # outlines run parallel, ease the outer ends back to the chart.
            coords,distances = coast.vertices(arc.segmentize(.001))
            blend = []
            for xy,t in zip(coords,distances):
                side = int(t>at)
                ratio = (t-at)/(arc.length-at) if side else 1-t/at
                if offsets[side]<1e-8 or ratio<=.4:
                    blend.append(xy)
                else:
                    z = (ratio-.4)/.6
                    weight = z*z*(3-2*z)
                    u = mid+ratio*(length-mid) if side else mid*(1-ratio)
                    old = shore.interpolate((a+u)%shore.length)
                    blend.append(tuple(v+weight*(w-v) for v,w in zip(xy,old.coords[0])))
            yield LineString(blend).simplify(.0001),length


def local_inlet(shore, sea, mouth):
    """Fit a surveyed inlet between two nearby sections of the same coast."""
    gap = shore.distance(mouth)
    for j in sea.query(mouth,predicate='dwithin',distance=.0002):
        edge = sea.geometries[j]
        centre = edge.project(mouth)
        # Prefer actual crossings. Where two generalisations run parallel,
        # taper the join over several times their separation on each side.
        radius = max(.006,3*gap)
        x,y = mouth.coords[0]
        bounds = x-.05,y-.05,x+.05,y+.05
        local = clip_by_rect(shore,*bounds)
        for part in get_parts(clip_by_rect(edge,*bounds).difference(local)):
            if part.is_empty or part.distance(mouth)>.0002 or part.length>.1:
                continue
            start,finish = Point(part.coords[0]),Point(part.coords[-1])
            if max(local.distance(start),local.distance(finish))>1e-8:
                continue
            a,b = shore.project(start),shore.project(finish)
            if (b-a)%shore.length>shore.length/2:
                a,b,part = b,a,part.reverse()
            length = (b-a)%shore.length
            if length/2<part.length<3*length:
                yield part.simplify(.0001),length
        if radius>.045 or min(centre,edge.length-centre)<radius:
            continue
        arc = substring(edge,centre-radius,centre+radius)
        ties = sorted(arc.project(p) for p in get_parts(arc.intersection(local)) if isinstance(p,Point))
        left = max((t for t in ties if t<radius),default=0)
        right = min((t for t in ties if t>=radius),default=arc.length)
        arc = substring(arc,left,right).simplify(.0001)
        if not isinstance(arc,LineString):
            continue
        # Carry the national outline only as far as it agrees with the
        # chart. A long discrepancy needs a separate shoreline review.
        a,b = [shore.project(Point(arc.coords[k])) for k in (0,-1)]
        if (b-a)%shore.length>shore.length/2:
            a,b,arc = b,a,arc.reverse()
        length = (b-a)%shore.length
        if not length/2<arc.length<3*length:
            continue
        coords = list(arc.coords)
        for k,t,sign in [(0,a,-1),(-1,b,1)]:
            offset = Point(coords[k]).distance(shore.interpolate(t))
            if offset>.002:
                break
            if offset>.00001:
                t = (t+sign*3*offset)%shore.length
                if k==0:
                    a = t
                    coords.insert(0,shore.interpolate(t).coords[0])
                else:
                    b = t
                    coords.append(shore.interpolate(t).coords[0])
        else:
            yield LineString(coords),(b-a)%shore.length


def inlet(shore, sea, mouth):
    yield from local_inlet(shore,sea,mouth)
    for j in sea.query(mouth,predicate='dwithin',distance=.0002):
        edge = join_seams(sea.geometries[j],sea)
        yield from wider_inlets(shore,edge,mouth)


def outlet(way, shore, coastal=True):
    # Stop at first contact with the drawing. Do not run through a
    # headland or cut across an inlet to reach a different shore.
    hits = [p for p in get_parts(way.intersection(shore)) if not p.is_empty]
    if hits:
        if any(not isinstance(p,Point) for p in hits):
            return
        at = min(way.project(p) for p in hits)
        if coastal and at<way.length-.003:
            return
        return substring(way,0,at)
    end = Point(way.coords[-1])
    contact = shore.interpolate(shore.project(end))
    if contact.distance(end)<=.0004:
        return LineString([*way.coords,contact])


def splice(line, trim, way):
    # Blend the remaining survey displacement into the last few hundred
    # metres upstream, keeping the surveyed bends below the join intact.
    start = Point(way.coords[0])
    at = line.length-trim
    offset = start.distance(line.interpolate(at))
    if at<=offset*3:
        return
    head = substring(line,0,at-offset*3)
    # Interpolating the same tie on two surveys can leave a microscopic
    # reversal where their coordinates differ only by floating-point noise.
    tail = way.simplify(.00012)
    if start.distance(Point(head.coords[-1]))>1e-10:
        tail = LineString([head.coords[-1],*tail.coords])
    result = LineString([*head.coords[:-1],*tail.coords])
    if not result.is_simple:
        # At a meander the two surveys can cross repeatedly just
        # upstream of the tie. Take their first common point, but
        # never trim a distant loop to make an outlet fit.
        hits = [p for p in get_parts(head.intersection(way))
                if isinstance(p,Point) and not p.is_empty]
        if not hits:
            return
        tie = min(hits,key=head.project)
        a,b = head.project(tie),way.project(tie)
        if not a or b>=way.length or max(head.length-a,b)>.002:
            return
        head = substring(head,0,a)
        tail = substring(way,b,way.length).simplify(.00012)
        result = LineString([*head.coords[:-1],*tail.coords])
    if result.is_simple:
        return result,tail


def complete_inlet(shore, sea, tip, arc):
    """Follow the survey across the neck to the opposite bank of a folded inlet."""
    x,y = tip.coords[0]
    local = clip_by_rect(shore,x-.6,y-.6,x+.6,y+.6)
    for j in sea.query(tip,predicate='dwithin',distance=.0002):
        edge = sea.geometries[j]
        first,last = (Point(arc.coords[k]) for k in (0,-1))
        if max(edge.distance(first),edge.distance(last))>1e-8:
            continue
        a,b = edge.project(first),edge.project(last)
        if a>b:
            edge = edge.reverse()
            a,b = edge.length-a,edge.length-b
        hits = sorted(edge.project(p) for p in get_parts(edge.intersection(local))
                      if isinstance(p,Point) and not p.is_empty)
        before = [t for t in hits if t<a-1e-8]
        after = [t for t in hits if t>b+1e-8]
        # Cross the narrow neck, then take the first return to the old coast.
        spans = []
        if len(before)>=2:
            spans.append((before[-2],b))
        if len(after)>=2:
            spans.append((a,after[1]))
        for start,stop in spans:
            u,v = (shore.project(edge.interpolate(t)) for t in (start,stop))
            span = (v-u)%shore.length
            if (0<(shore.project(tip)-u)%shore.length<span<.9 and span/2<stop-start<3*span):
                return substring(edge,start,stop).simplify(.0001),span


def headlands(shore, sea, tip):
    # Preserve the actual mouth between the two surveyed banks.
    for arc,span in inlet(shore,sea,tip):
        a = shore.project(Point(arc.coords[0]))
        if (shore.project(tip)-a)%shore.length>span:
            complete = complete_inlet(shore,sea,tip,arc)
            if not complete:
                continue
            arc,span = complete
        if arc.distance(tip)>.0002:
            continue
        at = arc.project(tip)
        if min(at,arc.length-at)<.0002:
            continue
        left = substring(arc,0,at)
        right = substring(arc,at,arc.length)
        yield LineString([*left.coords[:-1],tip,*right.coords[1:]]),span


def offshore_ends(islands, foreign, rivers):
    """Find unshared ends beyond a single island, away from land borders."""
    for j,line in enumerate(rivers.geometries):
        if len(islands.query(line,predicate='within')):
            continue
        hits = islands.query(line,predicate='intersects')
        if len(hits)!=1:
            continue
        i, = hits
        for end in (0,-1):
            tip = Point(line.coords[end])
            if not .0002<islands.geometries[i].distance(tip)<.05:
                continue
            if len(foreign.query(tip,predicate='intersects')) or len(rivers.query(
                    tip,predicate='dwithin',distance=.0002))!=1:
                continue
            yield i,j,end,tip


def restore_bays(folder, rings, neighbours, arcs, roads, obstacles, places, fixed):
    """Follow the national shore on either side of newly surveyed dry land."""
    if not arcs:
        return
    starts = {coast.vertex(arc.coords[0]) for arc in arcs}
    ends = {coast.vertex(arc.coords[-1]) for arc in arcs}
    sea = STRtree(big_coast.coastlines(folder))
    chart = list(map(coast.polygon,rings))
    for i,ring in enumerate(rings):
        # The two surveys need not meet at precisely the same point.
        # Only follow crossings on the old segment leading into each join.
        links = [(a,b) for a,b in zip(ring,ring[1:]) if a in ends or b in starts]
        if not links:
            continue
        joins = MultiLineString([[(x/100000,y/100000) for x,y in link] for link in links])
        others = STRtree([*neighbours,*chart[:i],*chart[i+1:]])
        rings[i],_ = adjacent_bays(folder,chart[i],joins,sea,ring,fixed,others,roads,obstacles,places)
        chart[i] = coast.polygon(rings[i])


def adjacent_bays(folder, original, joins, sea, ring, fixed, neighbours, roads, obstacles, places):
    """Keep a surveyed bay only where independent evidence confirms water."""
    changes = []
    for a,b,edge in coast.stretches(original.exterior,sea):
        if not joins.dwithin(edge.boundary,1e-8):
            continue
        if not original.contains(edge.interpolate(.5,normalized=True)):
            continue
        current = coast.polygon(ring)
        fit = coast.fit(current.exterior,[(0,edge.simplify(.0001),b-a)],fixed.intersection(ring),neighbours,roads)
        if not fit:
            continue
        candidate = coast.polygon(fit[0])
        if not river_gaps.preserves_land(current,candidate,roads,obstacles,places):
            continue
        lost = current.difference(candidate)
        if not lost.area or candidate.difference(current).area>.01*lost.area:
            continue
        bounds,water = worldcover.coverage(folder,lost)
        if lost.difference(bounds).area<=1e-10 and lost.intersection(water).area>=.9*lost.area:
            ring = fit[0]
            changes.append(edge)
    return ring,changes


def restore_headlands(folder, rings, neighbours, rivers, barriers, roads, fixed, cached):
    """Recover land at a river mouth only where two surveys support it."""
    islands = STRtree(list(map(coast.polygon,rings)))
    targets = list(offshore_ends(islands,STRtree(neighbours),rivers))
    if not targets:
        return
    radar = survey.radar_shores(folder,[p.buffer(.1) for _,_,_,p in targets],cached)
    for i,j,_,tip in targets:
        current = coast.polygon(rings[i])
        if current.covers(tip):
            continue
        for arc,length in headlands(current.exterior,radar,tip):
            others = STRtree([*neighbours,*(coast.polygon(r) for k,r in enumerate(rings) if k!=i)])
            fit = coast.fit(current.exterior,[(i,arc,length)],fixed.intersection(rings[i]),others,roads)
            if not fit:
                continue
            ring,_ = fit
            candidate = coast.polygon(ring)
            line = rivers.geometries[j]
            if not candidate.covers(line) or not candidate.exterior.intersection(line).equals(tip):
                continue
            extra = candidate.difference(current)
            lost = current.difference(candidate)
            # A rounding sliver is less than one grid step. A real cut at
            # the neck of an inlet needs independent evidence of water.
            cut = not lost.buffer(-.00001).is_empty
            if cut and (lost.area>.01*extra.area or len(roads.query(lost,predicate='intersects'))):
                continue
            change = extra.union(lost) if cut else extra
            if (not extra.area or len(barriers.query(change,predicate='intersects'))
                    or any(k!=j for k in rivers.query(change,predicate='intersects'))):
                continue
            bounds,water = worldcover.coverage(folder,change)
            if not worldcover.supports_land(extra,candidate,bounds,water):
                continue
            if cut and (lost.difference(bounds).area>1e-10 or lost.intersection(water).area<.9*lost.area):
                continue
            fixed.add(coast.vertex(tip.coords[0]))
            rings[i],_ = adjacent_bays(folder,current,arc.boundary,radar,ring,fixed,others,roads,rivers,barriers)
            break


def supported_extension(folder, extra, marine, cached_only):
    """Confirm new ground independently of BIG's river and coast surveys."""
    if not extra.area or len(marine.query(extra,predicate='intersects')):
        return False
    names = survey.radar_tiles(folder,[extra],cached_only)
    ground = union_all([survey.tile(folder,name,'BA040') for name in names])
    # Leave room for differences in tidal channels and shoreline dates.
    return ground.intersection(extra).area>=.75*extra.area


def single_outlet(way, sea):
    # BIG also records outlines that run up one bank and back down the other.
    return sum(len(sea.query(Point(way.coords[k]),predicate='dwithin',distance=.0002))>0
               for k in (0,-1))==1


def better_course(folder, old, new, roads, banks):
    """A new mouth must improve the trace without moving a crossing to another route."""
    if len(banks.query(new,predicate='intersects')) or len(banks.query(old,predicate='intersects')):
        return False
    if set(roads.query(old,predicate='intersects'))!=set(roads.query(new,predicate='intersects')):
        return False
    region = old.union(new)
    bounds,wet = worldcover.coverage(folder,region)
    return (region.difference(bounds).length<=1e-10
            and new.intersection(wet).length/new.length>old.intersection(wet).length/old.length
            and river_gaps.follows_water(folder,new,wet))


def unfinished_arms(islands, banks, lines):
    """Find seaward approaches even when another arm has a visible outlet."""
    isolated = {j for group in survey.isolated(islands,banks,lines) for j in group}
    connected = (j for j in range(len(lines.geometries)) if j not in isolated)
    for gap,i,j,end,p in river_gaps.coastal_ends(islands,lines,connected):
        if gap<=.0002 or len(banks.query(p,predicate='dwithin',distance=.0002)):
            continue
        # Use the same approach length as match(). A source above a
        # coastal escarpment may run inland, away from the nearer sea.
        line = lines.geometries[j]
        span = min(line.length,.02)
        before = line.interpolate(-span if end else span)
        if islands.geometries[i].exterior.distance(before)>gap:
            yield i,j,end,p


def recover(folder, groups, scales, fixed, anchors, roads, cached_only, *, retrace=False):
    places,marine = anchors
    rivers = [line for k in (2,4) for line,z in zip(groups[k],scales[k]) if z]
    lines = river_gaps.drawing(rivers)
    islands = STRtree(list(map(coast.polygon,groups[1])))
    banks = STRtree(list(map(coast.polygon,groups[6])))
    neighbours = list(map(coast.polygon,groups[0]))
    if retrace:
        tips = list(offshore_ends(islands,STRtree(neighbours),lines))
        tips.extend(unfinished_arms(islands,banks,lines))
    else:
        isolated = list(survey.isolated(islands,banks,lines))
        tips = list(targets(islands,lines,isolated))
    if not tips:
        return 0,STRtree([]),STRtree([])
    locations = [p.coords[0] for _,_,_,p in tips]
    sea = STRtree(big_coast.coastlines(folder))
    rows = windows(folder,locations,(566,673))
    if not retrace:
        # A branch away from the nearest shore can have the stronger
        # survey match. Cache its window separately from the main set.
        other = {p.coords[0] for group in isolated
                 for *_,p in river_gaps.coastal_ends(islands,lines,group)}-set(locations)
        if other:
            rows.update(windows(folder,other,(566,673)))
    ways = network(rows)
    if retrace:
        ways = (w for w in ways if single_outlet(w,sea))
    network_lines = STRtree(list(ways))
    added = []
    shore_changes = []
    solved = set()
    for i,j,end,_ in tips:
        if j in solved:
            continue
        line = lines.geometries[j]
        if end==0:
            line = line.reverse()
        choice = match(line,network_lines,sea,banks,offshore=retrace)
        if not choice:
            continue
        trim,way,coastal = choice
        if retrace and not (trim and coastal):
            continue
        mouth = Point(way.coords[-1])
        if coastal:
            if i is None:
                continue
            ring = groups[1][i]
        else:
            ring = groups[6][banks.nearest(mouth)]
        current = coast.polygon(ring)
        tail = outlet(way,current.exterior,coastal)
        updated = ring
        extending = not current.covers(mouth)
        if tail is None and coastal and (not extending or trim):
            others = STRtree([*neighbours,*(p for k,p in enumerate(islands.geometries) if k!=i)])
            for arc,length in inlet(current.exterior,sea,mouth):
                fit = coast.fit(current.exterior,[(i,arc,length)],fixed.intersection(ring),others,roads)
                if not fit:
                    continue
                candidate = coast.polygon(fit[0])
                if not river_gaps.preserves_land(current,candidate,roads,banks,places):
                    continue
                if any(k!=j for k in lines.query(current.symmetric_difference(candidate),predicate='intersects')):
                    continue
                proposed = outlet(way,candidate.exterior)
                if not isinstance(proposed,LineString):
                    continue
                if extending and not supported_extension(folder,candidate.difference(current),marine,cached_only):
                    continue
                tail = proposed
                updated = fit[0]
                break
        if not isinstance(tail,LineString):
            continue
        change = splice(line,trim,tail)
        if not change:
            continue
        result,part = change
        # Preserve tributary contacts even when a long match replaces
        # several bends and the junction is between stored vertices.
        at = line.project(Point(part.coords[0]))
        if at<line.length:
            removed = substring(line,at,line.length)
            if any(k!=j for k in lines.query(removed,predicate='dwithin',distance=.0002)):
                continue
            if retrace and (result.difference(coast.polygon(updated)).length>1e-10
                             or not better_course(folder,removed,part,roads,banks)):
                continue
        elif retrace:
            continue
        if (any(k!=j for k in lines.query(part,predicate='intersects'))
                or any(part.intersects(previous) for previous in added)):
            continue
        # Ties distinct in the survey can round to one atlas vertex.
        # A zero-length segment breaks the renderer's curve normals.
        replacement = [p for p,_ in groupby(coast.grid(result))]
        if end==0:
            replacement.reverse()
        if len(replacement)<2 or not LineString(replacement).is_simple:
            continue
        if not fixed.intersection(rivers[j][1:-1]).issubset(replacement):
            continue
        contact = Point(tail.coords[-1])
        replacement[end] = survey.pin(updated,Point(contact.x*1e5,contact.y*1e5),fixed)
        rivers[j][:] = replacement
        if updated is not ring:
            shore_changes.append(arc)
            if retrace:
                # Test the bays against the new river. The discarded
                # approach may run through one of them.
                obstacles = STRtree([*banks.geometries,*river_gaps.drawing(rivers).geometries])
                updated,bays = adjacent_bays(folder,current,arc.boundary,sea,updated,fixed,others,roads,obstacles,places)
                shore_changes.extend(bays)
            groups[1][i] = updated
        added.append(part)
        if retrace:
            solved.add(j)
        else:
            solved.update(next(group for group in isolated if j in group))
    return len(added),STRtree(shore_changes),network_lines
