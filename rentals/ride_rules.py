"""Network-independent distance, fare and lifecycle rules."""
from decimal import Decimal, ROUND_HALF_UP
from math import radians, sin, cos, asin, sqrt, ceil, isfinite

ACTIVE = ('requested','accepted','arrived','in_progress')
TARIFFS = {'car': (50, 14, 1.5), 'bike': (25, 8, .75), 'scooter': (25, 7, .65)}
MAX_PICKUP_KM = 25
MAX_TRIP_KM = 250
OWNER_TRANSITIONS = {'requested': ('accepted','rejected'), 'accepted': ('arrived','cancelled'), 'arrived': ('in_progress','cancelled'), 'in_progress': ('completed',)}
CUSTOMER_TRANSITIONS = {s: ('cancelled',) for s in ('requested','accepted','arrived')}
ADMIN_TRANSITIONS = {s: ('cancelled',) for s in ACTIVE}
LABELS = {'accepted':'Accept ride','rejected':'Decline ride','arrived':'Mark arrived','in_progress':'Start trip','completed':'Complete trip','cancelled':'Cancel ride'}

def valid_point(lat, lng):
    return isfinite(float(lat)) and isfinite(float(lng)) and -90 <= float(lat) <= 90 and -180 <= float(lng) <= 180

def km_between(a, b):
    lat1, lon1 = map(radians, map(float, a)); lat2, lon2 = map(radians, map(float,b))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 6371 * 2 * asin(sqrt(max(0,min(1,h))))

def validate_trip(a,b):
    if not valid_point(*a) or not valid_point(*b): raise ValueError('Select valid map locations.')
    km = km_between(a,b)
    if km < .1: raise ValueError('Pickup and destination must be at least 100 metres apart.')
    if km > MAX_TRIP_KM: raise ValueError('This local demo supports trips up to 250 km.')
    return km

def fare_for(kind,km,minutes):
    base, per_km, per_min = map(lambda x:Decimal(str(x)), TARIFFS[kind])
    return (base + per_km*Decimal(str(km)) + per_min*Decimal(str(minutes))).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)

def approximate_route(a,b):
    distance = round(validate_trip(a,b),2)
    return {'km':distance,'minutes':max(1,ceil(distance/25*60)), 'source':'approx', 'geometry':[list(map(float,a)),list(map(float,b))]}
