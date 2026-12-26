"""Verify island forts that can be smaller than the radar survey's land mask."""
from collections import defaultdict
import unicodedata

from shapely import Point, Polygon

import openstreetmap
from water_survey import WaterSurvey
import worldcover


def name_key(name):
    # Compare Janjīra and Janjira without changing the gazetteer's lettering.
    return ''.join(c for c in unicodedata.normalize('NFD',name.casefold())
                   if not unicodedata.combining(c))


def outline(folder,name,x,y):
    site = Point(x,y)
    ways = openstreetmap.fetch(folder,'fort-islands',f'way["natural"="coastline"](around:600,{y},{x});')
    matches = []
    for way in ways:
        tags = way.get('tags',{})
        if tags.get('historic')!='fort' or tags.get('natural')!='coastline':
            continue
        if not any(name_key(tags.get(k,''))==name_key(name) for k in ('name','name:en')):
            continue
        ring = [(p['lon'],p['lat']) for p in way['geometry']]
        if len(ring)<4 or ring[0]!=ring[-1]:
            continue
        body = Polygon(ring)
        if body.is_valid and body.contains(site):
            matches.append(body)
    if len(matches)!=1:
        return
    body, = matches
    bounds,water = worldcover.coverage(folder,body)
    # Allow coastal pixels to straddle the walls. The site itself
    # and at least three quarters of the enclosure must be dry.
    if (not bounds.covers(body) or water.intersects(site)
            or body.intersection(water).area>.25*body.area):
        return

    # The state survey can omit the entire island. Do not infer which
    # state owns it from the nearest stretch of mainland.
    query = f'is_in({y},{x});area._["admin_level"="4"]["boundary"="administrative"];'
    areas = openstreetmap.fetch(folder,'islet-state',query)
    if len(areas)!=1:
        return
    tags = areas[0]['tags']
    if tags.get('ISO3166-2','').startswith('IN-'):
        return tags.get('name:en',tags.get('name')),body


def verify(folder,places,candidates):
    # Check after sampling so a duplicate cannot displace a different fort.
    forts = defaultdict(set)
    for code,_,name,x,y in candidates:
        if code=='FT':
            forts[name].add((x,y))
    duplicates = [(i,n,x,y) for i,(n,x,y,k) in enumerate(places)
                  if k=='fort' and len(forts[n])>1]
    if not duplicates:
        return places
    water = WaterSurvey(folder,[Point(x,y) for _,_,x,y in duplicates])
    result = places.copy()
    for i,name,x,y in duplicates:
        if not water.submerged(x,y):
            continue
        alternatives = [p for p in sorted(forts[name]-{(x,y)})
                        if outline(folder,name,*p)]
        if len(alternatives)==1:
            replacement = [name,*alternatives[0],'fort']
            if replacement not in result:
                result[i] = replacement
    return result
