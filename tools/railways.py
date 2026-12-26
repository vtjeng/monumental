"""Check coastal railway alignments against SWBD and OpenStreetMap."""
from hashlib import sha256
import json
import subprocess

from shapely import (LineString, MultiLineString, Point, Polygon, STRtree, get_parts,
                     line_merge, union_all)
from shapely.ops import nearest_points, substring

import coastal_sections as sections
import survey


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
    query = ('[out:json][timeout:60][date:"2026-12-01T00:00:00Z"];('
             + ''.join(sorted(clauses))+');out geom;')
    path = folder/('rail-'+sha256(query.encode()).hexdigest()[:12]+'.json')
    if path.exists():
        raw = path.read_bytes()
    else:
        raw = subprocess.check_output([
            'curl','-fsSLG','--max-time','100','-A','Monumental-Atlas/1.0 (cartography verification)',
            '--data-urlencode','data='+query,'https://overpass-api.de/api/interpreter'])
    data = json.loads(raw)
    if data.get('remark') or not data.get('elements'):
        raise ValueError('Incomplete railway survey: '+str(data.get('remark')))
    # Merge only unbranched sections. Never change tracks at a fork.
    lines = MultiLineString([[(p['lon'],p['lat']) for p in way['geometry']]
                             for way in data['elements'] if way['type']=='way'])
    stations = STRtree([Point(n['lon'],n['lat']) for n in data['elements'] if n['type']=='node'])
    if not path.exists():
        path.write_bytes(raw)
    return STRtree(get_parts(line_merge(lines))),stations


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


def terminus(line, track, sea):
    """Match an isolated station along an unbranched approach from inland."""
    if min(track.length,line.length)<.10:
        return
    # Seek an inland tie beyond the crossing. Where two parallel
    # drawings never meet, blend a small offset over the last dry km.
    tail = substring(track,.08,min(track.length,.45))
    p,q = nearest_points(tail,substring(line,.05,line.length-.01))
    a,b = line.project(q),track.project(p)
    offset = p.distance(q)
    if offset>.003 or not .75<a/b<1.25:
        return
    original = substring(line,0,a)
    approach = substring(track,0,b)
    if original.hausdorff_distance(approach)>.02:
        return
    # A loop or an out-and-back spur can occupy the same corridor.
    positions = [line.project(approach.interpolate(i/20,normalized=True)) for i in range(21)]
    if any(x>y for x,y in zip(positions,positions[1:])):
        return
    revised = approach.simplify(.00008)
    if offset>1e-10:
        a += offset*4
        if a>=line.length or substring(line,a-offset*4,a).intersects(sea):
            return
        revised = LineString([*revised.coords,line.interpolate(a)])
    wet = original.intersection(sea).length
    if wet>.009 and revised.intersection(sea).length<wet/2 and revised.is_simple:
        return a,revised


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
                change = terminus(old,track,sea)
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

        # Parallel tracks can support the same drawing. If the surveyed
        # alternatives diverge on an overlapping reach, leave it for review.
        patches = []
        for a,b,new in sorted(edits,key=lambda e:e[:2]):
            if any(x<b and y>a and new.hausdorff_distance(other)>.001
                   for x,y,other in edits):
                continue
            if patches and a<patches[-1][1]:
                continue
            before = substring(old,a,b)
            if any(k!=i for p in (before,new)
                   for k in paths.query(p,predicate='dwithin',distance=.001)):
                continue
            patches.append((a,b,new))
        if patches:
            revised = LineString(sections.join(old,patches))
            if revised.is_simple:
                result[i] = revised
    return result


def coastal_tracks(folder, group, tracks, cached):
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
    if not gaps:
        return []
    tracks_nearby,stations = main_tracks(folder,gaps,approaches)
    revised = restore(rails,tracks_nearby,sea,stations)
    displaced = []
    for path,old,new in zip(tracks,rails,revised):
        if new is not old:
            path[:] = [(x*1000,y*1000) for x,y in new.coords]
            displaced.extend(p for p in crossing_gaps(old,sea) if p.disjoint(new))
    return displaced
