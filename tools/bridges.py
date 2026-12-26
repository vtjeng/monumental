"""Compare the wet part of a drawn route with surveyed bridge decks."""
from itertools import islice

from shapely import LineString, MultiLineString, Point, STRtree, get_parts, line_merge

import openstreetmap


def decks(folder, rows, fetch=False):
    if fetch:
        folder.mkdir(parents=True,exist_ok=True)
    boxes = set()
    for row in rows:
        if 'crossing' in row:
            x,y,u,v = LineString(row['path']).bounds
            boxes.add(f'{y-.006:.2f},{x-.006:.2f},{v+.006:.2f},{u+.006:.2f}')
    # Keep each encoded query small enough for the Overpass endpoint.
    records = {}
    remaining = iter(sorted(boxes))
    while batch := list(islice(remaining,32)):
        ways = ''.join(f'way["bridge"]["bridge"!="no"]({b});' for b in batch)
        batch = openstreetmap.fetch(folder,'bridges','('+ways+');',offline=not fetch,delay=10)
        # Neighbouring windows can return the same way more than once.
        for way in batch:
            records[way['id']] = way
    parts = {'roads':[], 'railways':[]}
    for way in records.values():
        tags = way['tags']
        line = LineString([(p['lon'],p['lat']) for p in way['geometry']])
        if tags.get('railway')=='rail':
            parts['railways'].append(line)
        if tags.get('highway','').removesuffix('_link') in {
                'motorway','trunk','primary','secondary','tertiary','unclassified','residential'}:
            parts['roads'].append(line)
    return {mode:STRtree(get_parts(line_merge(MultiLineString(lines)))) for mode,lines in parts.items()}


def match(route, tree):
    # Allow about 50 m for generalisation and separated carriageways.
    # Require progress along one continuous deck. A perpendicular bridge
    # can cover a short crossing in plan without following the route.
    best = None
    for k in sorted(tree.query(route,predicate='dwithin',distance=.00045)):
        deck = tree.geometries[k]
        overlap = route.intersection(deck.buffer(.00045,cap_style='flat'))
        for part in get_parts(overlap):
            if part.is_empty or part.geom_type!='LineString':
                continue
            a,b = (deck.project(Point(part.coords[i])) for i in (0,-1))
            if abs(a-b)<.9*part.length or part.length<.5*route.length:
                continue
            percent = round(100*part.length/route.length)
            if not best or percent>best[0]:
                best = percent,deck
    return best
