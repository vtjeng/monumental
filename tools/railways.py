"""Check railway alignments against SWBD and OpenStreetMap."""
from collections import defaultdict

from shapely import (LineString, MultiLineString, Point, Polygon, STRtree, get_parts,
                     line_merge, union_all)
from shapely.ops import substring

import bridges
import openstreetmap
import survey
import transport
import worldcover


def main_tracks(folder, gaps, approaches):
    # Include the approaches to each crossing. Fetch nearby corridors
    # together and pin the OSM snapshot so new construction cannot move
    # a tie between builds. Exclude sidings and service tracks.
    zones = union_all([p.envelope.buffer(.12).envelope for p in gaps]+approaches)
    clauses = []
    for region in get_parts(zones):
        x,y,u,v = region.bounds
        bounds = ','.join(f'{p:.2f}' for p in (y,x,v,u))
        clauses.append(f'node["railway"="station"]({bounds});')
        clauses.append(f'way["railway"="rail"][!"service"]({bounds});')
    data = openstreetmap.fetch(folder,'rail','('+''.join(sorted(clauses))+');')
    if not data:
        raise ValueError('No railway coverage for the requested corridors')
    # Merge only unbranched sections. Never change tracks at a fork.
    lines = MultiLineString([[(p['lon'],p['lat']) for p in way['geometry']]
                             for way in data if way['type']=='way'])
    stations = STRtree([Point(n['lon'],n['lat']) for n in data if n['type']=='node'])
    decks = bridges.networks({w['id']:w for w in data if w['type']=='way'
                              and w['tags'].get('bridge','no')!='no'})
    return STRtree(get_parts(line_merge(lines))),stations,decks['railways']


def crossing_gaps(line, sea):
    return [p for p in get_parts(line_merge(line.intersection(sea))) if p.length>.009]


def correction(line, track, sea):
    # Follow the same corridor between actual crossings of the two
    # drawings. Never extrapolate from a single contact at a station.
    ties = sorted((line.project(p),track.project(p)) for p in get_parts(line.intersection(track))
                  if isinstance(p,Point) and not p.is_empty)
    if len(ties)<2:
        return
    (a,u),(b,v) = ties[0],ties[-1]
    if b-a<.025 or not .8<abs(u-v)/(b-a)<1.2:
        return
    if any((y-x)*(v-u)<=0 for (_,x),(_,y) in zip(ties,ties[1:])):
        return
    old = substring(line,a,b)
    new = substring(track,u,v).simplify(.00008)
    if not new.is_simple or old.hausdorff_distance(new)>.02:
        return
    # A bridge can still be the right answer. Require a substantial
    # reduction across the whole reach, including the other approaches.
    wet = old.intersection(sea).length
    if wet>.009 and new.intersection(sea).length<wet/2:
        return a,b,new


def terminal_edits(line, network, sea, stations):
    for reverse in (False,True):
        old = line.reverse() if reverse else line
        end = Point(old.coords[0])
        if end.distance(sea)>.15:
            continue
        for j in network.query(end,predicate='dwithin',distance=.02):
            candidate = network.geometries[j]
            for track in (candidate,candidate.reverse()):
                stop = Point(track.coords[0])
                if stop.distance(end)>.02 or sea.covers(stop):
                    continue
                if len(network.query(stop,predicate='dwithin',distance=.001))!=1:
                    continue
                if not any(track.distance(stations.geometries[k])<.001
                           for k in stations.query(stop,predicate='dwithin',distance=.005)):
                    continue
                change = transport.terminus(old,track,sea)
                if change:
                    a,new = change
                    yield (line.length-a,line.length,new.reverse()) if reverse else (0,a,new)


def restore(lines, network, sea, stations=None):
    result = list(lines)
    paths = STRtree(lines)
    for i in paths.query(sea,predicate='intersects'):
        old = lines[i]
        if old.is_closed or not crossing_gaps(old,sea):
            continue
        edits = list(terminal_edits(old,network,sea,stations)) if stations else []
        for j in network.query(old,predicate='intersects'):
            change = correction(old,network.geometries[j],sea)
            if change:
                edits.append(change)

        revised = transport.revise(old,edits,paths,i)
        if revised:
            result[i] = revised
    return result


def bridge_approaches(line, gap, track, water, stations, decks):
    # In a displaced parallel corridor the two drawings may never meet.
    # Compare about 10 km on either side, within the survey window.
    mid = line.project(gap.centroid)
    a,b = mid-.1,mid+.1
    if a<=0 or b>=line.length:
        return
    p,q = line.interpolate(a),line.interpolate(b)
    u,v = track.project(p),track.project(q)
    left,right = p.distance(track),q.distance(track)
    if max(left,right)>.015 or not .85<abs(v-u)/(b-a)<1.15:
        return
    # Blend the offset on dry land only. Leave the stations and all
    # intervening bridges on one continuous, unbranched track.
    direction = 1 if u<v else -1
    body = substring(track,u+direction*3*left,v-direction*3*right)
    spans = [d for d in decks.geometries[decks.query(body,predicate='covers')]
             if d.intersection(water).length>.5*d.length]
    if not spans:
        return
    ends = [body.project(Point(d.coords[k])) for d in spans for k in (0,-1)]
    stops = [body.project(stations.geometries[j])
             for j in stations.query(body,predicate='dwithin',distance=.001)]
    if not stops or min(stops)>=min(ends) or max(stops)<=max(ends):
        return
    new = LineString([p,*body.simplify(.00008).coords,q])
    if not new.is_simple or new.hausdorff_distance(substring(line,a,b))>.025:
        return
    corridor = union_all(spans).buffer(.0005)
    # Require a real crossing. Reject a flyover, an already aligned
    # bridge and any new stretch of track in water beyond the decks.
    wet = new.intersection(water)
    if wet.is_empty or wet.difference(corridor).length>.0005 or gap.difference(corridor).length<.009:
        return
    return a,b,new,corridor


def estuary_tracks(folder, lines, shore, sea, channels):
    paths = STRtree(lines)
    gaps = [(i,g) for i in paths.query(channels,predicate='intersects')
            for g in crossing_gaps(lines[i],channels) if g.distance(shore)<.035]
    if not gaps:
        return lines
    network,stations,decks = main_tracks(folder,[g for _,g in gaps],[])
    water = sea.union(channels)
    edits = defaultdict(list)
    for i,gap in gaps:
        for j in sorted(network.query(gap,predicate='dwithin',distance=.025)):
            change = bridge_approaches(lines[i],gap,network.geometries[j],water,stations,decks)
            if not change:
                continue
            a,b,new,corridor = change
            # Verify both approaches against a second water survey.
            # A shorter crossing alone can still be on the wrong bank.
            old = substring(lines[i],a,b)
            area = old.union(new)
            bounds,mask = worldcover.coverage(folder,area)
            if (bounds.buffer(1e-8).covers(area)
                    and old.intersection(mask).difference(corridor).length>.003
                    and new.intersection(mask).difference(corridor).length<.0005):
                edits[i].append((a,b,new))
    return apply_edits(lines,paths,edits)


def apply_edits(lines, paths, edits):
    result = lines.copy()
    for i,options in edits.items():
        revised = transport.revise(lines[i],options,paths,i)
        if revised:
            result[i] = revised
    return result


def surveyed_tracks(folder, lines, mainland, cached):
    # The drawing may omit the water altogether. Use the same radar
    # scan as the review gallery before looking for a different track.
    paths = STRtree(lines)
    domestic = sorted(paths.query(mainland,predicate='intersects'))
    cells = [lines[i].intersection(mainland) for i in domestic]
    names = survey.radar_tiles(folder,cells,cached)
    tiles = {n:survey.tile_bounds(n) for n in names}
    local = STRtree(paths.geometries[domestic])
    gaps = [(domestic[i],gap,water) for i,gap,_,water in transport.surveyed_spans(local,tiles,folder)
            if mainland.covers(gap)]
    if not gaps:
        return lines
    network,_,decks = main_tracks(folder,[g for _,g,_ in gaps],[])
    edits = defaultdict(list)
    for i,gap,water in gaps:
        for j in sorted(network.query(gap,predicate='dwithin',distance=.025)):
            track = network.geometries[j]
            if not track.is_simple or track.is_closed:
                continue
            spans = decks.geometries[decks.query(track,predicate='intersects')]
            change = transport.detour(folder,lines[i],gap,track,spans,water)
            if change:
                edits[i].append(change)
    return apply_edits(lines,paths,edits)


def restore_tracks(folder, group, tracks, cached):
    # The drawn coast can hide the same error as the line. Use it only
    # to select radar tiles, then measure every crossing on those tiles.
    def degrees(r):
        return [(x/1000,y/1000) for x,y in r]

    rails = [LineString(degrees(r)) for r in tracks]
    paths = STRtree(rails)
    coast = union_all([LineString(degrees(r)) for r in group['coast'] if len(r)>1])
    mainland = max((Polygon(degrees(r)) for r in group['india']),key=lambda p:p.area)
    shore = mainland.buffer(0).boundary.intersection(coast)
    nearby = [p for p in get_parts(shore) if p.length and
              len(paths.query(p,predicate='dwithin',distance=.03))]
    names = survey.radar_tiles(folder,nearby,cached)
    sea = union_all([survey.tile_bounds(n).difference(survey.tile(folder,n,'BA040')) for n in names])
    gaps,approaches = [],[]
    for j in paths.query(sea,predicate='intersects'):
        for p in crossing_gaps(rails[j],sea):
            if shore.distance(p)>=.035:
                continue
            gaps.append(p)
            for line in (rails[j],rails[j].reverse()):
                end = Point(line.coords[0])
                if p.distance(end)<.15 and len(paths.query(end,predicate='dwithin',distance=.01))==1:
                    approaches.append(substring(line,0,.45).envelope.buffer(.03).envelope)
    revised = rails
    if gaps:
        tracks_nearby,stations,_ = main_tracks(folder,gaps,approaches)
        revised = restore(rails,tracks_nearby,sea,stations)
    # SWBD codes tidal rivers separately from the sea, including stretches
    # that the atlas draws as inlets.
    channels = union_all([survey.tile(folder,n,'BH140') for n in names])
    revised = estuary_tracks(folder,revised,shore,sea,channels)
    revised = surveyed_tracks(folder,revised,mainland.buffer(0),cached)
    displaced = []
    for path,old,new in zip(tracks,rails,revised):
        if new is not old:
            path[:] = [(x*1000,y*1000) for x,y in new.coords]
            displaced.extend(p for p in crossing_gaps(old,sea) if p.disjoint(new))
    return displaced
