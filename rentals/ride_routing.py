"""OSRM demo routing; no address data is sent. Only explicitly requested routes.
For the single-process local demo, throttle globally and cache repeated requests.
Configure a self-hosted OSRM instance for multi-process or commercial deployments.
"""
import json, time, threading, logging
from urllib.request import Request, urlopen
from math import ceil, isfinite
from django.conf import settings
from django.core.cache import cache
from .ride_rules import approximate_route, MAX_TRIP_KM, valid_point

log = logging.getLogger(__name__)
_lock = threading.Lock()
_last = 0.0

def get_route(a,b,use_online=False):
    fallback = approximate_route(a,b)
    endpoint = getattr(settings,'ROADWISE_OSRM_URL','').rstrip('/')
    if not use_online or not endpoint: return fallback
    # Snap query to 6 decimals. No user identity or address is sent.
    path = ';'.join(f'{float(lng):.6f},{float(lat):.6f}' for lat,lng in (a,b))
    key = 'roadwise-route:'+path
    saved = cache.get(key)
    if saved: return saved
    global _last
    with _lock:
        saved = cache.get(key)
        if saved: return saved
        if time.monotonic()-_last < 1: return fallback
        _last = time.monotonic()
        try:
            req = Request(f'{endpoint}/route/v1/driving/{path}?overview=simplified&geometries=geojson&steps=false',headers={'User-Agent':'RoadwiseAcademicDemo/1.0','Accept':'application/json'})
            with urlopen(req,timeout=4) as response:
                raw = response.read(1_000_001)
            if len(raw)>1_000_000: raise ValueError('Oversize route')
            route = json.loads(raw)['routes'][0]
            km,seconds = float(route['distance'])/1000,float(route['duration'])
            if not (isfinite(km) and isfinite(seconds) and km >= .1 and seconds > 0): raise ValueError('Invalid route')
            if km > MAX_TRIP_KM: return {'too_far':True}
            geometry = [[float(lat),float(lng)] for lng,lat in route['geometry']['coordinates']]
            if len(geometry)<2 or not all(valid_point(*p) for p in geometry): raise ValueError('Invalid route geometry')
            if len(geometry)>200: geometry=geometry[::ceil(len(geometry)/199)]+[geometry[-1]]
            data = {'km':round(km,2),'minutes':max(1,ceil(seconds/60)), 'source':'road', 'geometry':geometry}
            cache.set(key,data,600)
            return data
        except (OSError,ValueError,KeyError,IndexError,TypeError):
            log.warning('OSRM route unavailable; using labelled straight-line estimate.')
            return fallback
