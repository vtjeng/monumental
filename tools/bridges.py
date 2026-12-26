"""Compare the wet part of a drawn route with surveyed bridge decks."""
from itertools import islice
import json

from shapely import LineString, MultiLineString, Point, STRtree, get_parts, line_merge

import openstreetmap


def decks(folder, rows, fetch=False):
    # Keep a dated index of covered windows. A changed crossing must
    # neither invalidate unrelated traces nor trigger a full refetch.
    index = folder/f'bridge-index-{openstreetmap.SNAPSHOT}.json'
    data = json.loads(index.read_bytes()) if index.exists() else {'boxes':[], 'ways':{}}
    if fetch:
        folder.mkdir(parents=True,exist_ok=True)
        update(folder,rows,index,data)
    return networks(data['ways'])


def networks(records):
    parts = {'roads':[], 'railways':[]}
    for key in sorted(records):
        way = records[key]
        tags = way['tags']
        line = LineString([(p['lon'],p['lat']) for p in way['geometry']])
        if tags.get('railway')=='rail':
            parts['railways'].append(line)
        if tags.get('highway','').removesuffix('_link') in {
                'motorway','trunk','primary','secondary','tertiary','unclassified','residential'}:
            parts['roads'].append(line)
    return {mode:STRtree(get_parts(line_merge(MultiLineString(lines)))) for mode,lines in parts.items()}


def windows(routes):
    boxes = set()
    for route in routes:
        x,y,u,v = route.bounds
        boxes.add(f'{y-.006:.2f},{x-.006:.2f},{v+.006:.2f},{u+.006:.2f}')
    return boxes


def batches(folder,boxes):
    # Keep each encoded query small enough for the Overpass endpoint.
    remaining = iter(sorted(boxes))
    while batch := list(islice(remaining,32)):
        ways = ''.join(f'way["bridge"]["bridge"!="no"]({b});' for b in batch)
        yield batch,openstreetmap.fetch(folder,'bridges','('+ways+');',delay=10)


def survey(folder, routes):
    # Geometry builds depend only on these windows, even when the
    # review gallery has cached more of the country.
    return networks({w['id']:w for _,ways in batches(folder,windows(routes)) for w in ways})


def update(folder, rows, index, data):
    boxes = windows(LineString(row['path']) for row in rows if 'crossing' in row)
    for batch,ways in batches(folder,boxes.difference(data['boxes'])):
        for way in ways:
            data['ways'][str(way['id'])] = way
        data['boxes'].extend(batch)
        temp = index.with_suffix('.tmp')
        temp.write_text(json.dumps(data,separators=(',',':')))
        temp.replace(index)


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
