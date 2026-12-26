"""Recover terminal roads to islands from numbered, bridged highways."""
from collections import defaultdict

from shapely import (LineString, MultiLineString, Point, STRtree, get_parts,
                     line_merge, union_all)
from shapely.ops import substring

import openstreetmap
import survey
import transport


def crossings(folder, island):
    x,y,u,v = island.buffer(.5).bounds
    bounds = ','.join(f'{p:.2f}' for p in (y,x,v,u))
    ways = openstreetmap.fetch(folder,'highway',
                         f'way["highway"~"^(motorway|trunk|primary|secondary)$"]({bounds});')
    roads,bridges = defaultdict(list),defaultdict(list)
    for way in ways:
        tags = way['tags']
        ref = tags.get('ref')
        if not ref:
            continue
        line = LineString([(p['lon'],p['lat']) for p in way['geometry']])
        roads[ref].append(line)
        if tags.get('bridge','no')!='no':
            bridges[ref].append(line)
    for ref,parts in bridges.items():
        for road in get_parts(line_merge(MultiLineString(roads[ref]))):
            for bridge in get_parts(line_merge(MultiLineString(parts))):
                if bridge.length>.005 and road.covers(bridge) and island.intersects(bridge):
                    yield road,bridge


def retrace(old, island, sea, options, paths, index):
    # The old approach itself may be offshore beyond the bridge.
    wet = [old.project(Point(p.coords[i])) for p in get_parts(old.intersection(sea))
           if p.length and p.distance(island)<.05 for i in (0,-1)]
    matches = []
    for route,bridge in options:
        if not island.contains(Point(route.coords[0])):
            route = route.reverse()
        start = Point(route.coords[0])
        if not island.contains(start) or start.distance(Point(old.coords[0]))>.03:
            continue
        # Identify the same crossing independently in the radar mask.
        # Seek an inland tie beyond the far end of the bridge.
        if bridge.intersection(sea).length<.5*bridge.length:
            continue
        far = max(route.project(Point(bridge.coords[i])) for i in (0,-1))
        inland = max([far]+wet)+.03
        change = transport.terminus(old,route,sea,inland=inland,corridor=.04,tolerance=.005)
        if not change:
            continue
        at,new = change
        if new.intersection(sea).difference(bridge.buffer(.001)).length>.002:
            continue
        if any(k!=index for p in (substring(old,0,at),new)
               for k in paths.query(p,predicate='dwithin',distance=.001)):
            continue
        revised = LineString([*new.coords[:-1],*substring(old,at,old.length).coords])
        rounded = LineString([(round(x,4),round(y,4)) for x,y in revised.coords])
        if rounded.is_simple:
            matches.append(rounded)
    if len(matches)==1:
        return matches[0]


def restore(folder, lines, coast, home):
    paths = STRtree(lines)
    for i,line in enumerate(lines):
        if line.length<.1:
            continue
        for old in (line,line.reverse()):
            end = Point(old.coords[0])
            if (len(paths.query(end,predicate='dwithin',distance=.001))!=1
                    or end.distance(coast)>.04 or end.distance(home)>.04):
                continue
            name, = survey.radar_tiles(folder,[end],False)
            bounds = survey.tile_bounds(name)
            land = survey.tile(folder,name,'BA040')
            if land.covers(end):
                continue
            islands = [p for p in get_parts(land) if p.area>.0005 and p.distance(end)<.03
                       and bounds.contains_properly(p) and p.intersection(line).length>.05]
            if len(islands)!=1:
                continue
            island, = islands
            options = list(crossings(folder,island))
            tiles = survey.radar_tiles(folder,[route for route,_ in options],False)
            sea = union_all([survey.tile_bounds(n).difference(survey.tile(folder,n,'BA040'))
                             for n in sorted(set(tiles)|{name})])
            result = retrace(old,island,sea,options,paths,i)
            if result:
                lines[i] = result if old is line else result.reverse()
                break
