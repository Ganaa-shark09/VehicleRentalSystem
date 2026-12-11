from datetime import timedelta
from django.core import signing
from django.db import transaction, IntegrityError, OperationalError
from django.utils import timezone
from .models import Ride, RideFleet, Vehicle, Booking
from .permissions import is_customer, is_owner
from .ride_rules import ACTIVE, TARIFFS, MAX_PICKUP_KM, OWNER_TRANSITIONS, CUSTOMER_TRANSITIONS, ADMIN_TRANSITIONS, km_between, fare_for, valid_point

class RideError(Exception): pass
SALT='roadwise.ride.quote.v1'
LOCATION_TTL=timedelta(hours=2)

def available_fleet(pickup,kind=None):
    busy=Ride.objects.filter(status__in=ACTIVE)
    qs=RideFleet.objects.filter(online=True,location_at__gte=timezone.now()-LOCATION_TTL,vehicle__is_active=True,vehicle__owner__is_active=True,vehicle__owner__is_staff=False,vehicle__owner__profile__role='owner').exclude(vehicle__owner_id__in=busy.values('driver_id')).exclude(vehicle_id__in=busy.values('vehicle_id')).select_related('vehicle','vehicle__owner')
    if kind: qs=qs.filter(vehicle__kind=kind)
    nearby=[]
    for item in qs:
        distance=km_between(pickup,(item.latitude,item.longitude))
        if distance<=MAX_PICKUP_KM: nearby.append((distance,item))
    return sorted(nearby,key=lambda x:(x[0],x[1].pk))

def sign_quote(customer,data,route):
    return signing.dumps({'user':customer.pk,'pickup':data['pickup'],'destination':data['destination'],**{k:str(data[k]) for k in ('pickup_lat','pickup_lng','destination_lat','destination_lng')},'route':route},salt=SALT,compress=True)

def request_ride(customer,token,kind):
    if not is_customer(customer) or kind not in TARIFFS: raise RideError('Invalid ride request.')
    try:
        q=signing.loads(token,salt=SALT,max_age=600)
    except (signing.BadSignature,ValueError,TypeError): raise RideError('Your quote expired or is invalid. Request a new estimate.')
    if q['user']!=customer.pk: raise RideError('This quote belongs to another account.')
    route=q['route']
    try:
        with transaction.atomic():
            if Ride.objects.filter(customer=customer,status__in=ACTIVE).exists(): raise RideError('Finish or cancel your current ride first.')
            choices=available_fleet((q['pickup_lat'],q['pickup_lng']),kind)
            if not choices: raise RideError('No available drivers nearby for this category. Try another ride or later.')
            item=choices[0][1]
            return Ride.objects.create(customer=customer,driver=item.vehicle.owner,vehicle=item.vehicle,**{k:q[k] for k in ('pickup','destination','pickup_lat','pickup_lng','destination_lat','destination_lng')},distance_km=route['km'],duration_min=route['minutes'],route_source=route['source'],geometry=route['geometry'],fare=fare_for(kind,route['km'],route['minutes']))
    except (IntegrityError,OperationalError) as exc: raise RideError('Availability changed or database busy. Request a fresh quote.') from exc

def actions_for(user,ride):
    if not user.is_active: return ()
    if user.is_staff: return ADMIN_TRANSITIONS.get(ride.status,())
    if user.pk==ride.customer_id and is_customer(user): return CUSTOMER_TRANSITIONS.get(ride.status,())
    if user.pk==ride.driver_id and is_owner(user): return OWNER_TRANSITIONS.get(ride.status,())
    return ()

def update_ride(user,pk,target):
    try:
        with transaction.atomic():
            ride=Ride.objects.select_related('vehicle').get(pk=pk)
            if target not in actions_for(user,ride): raise RideError('This ride status change is not allowed.')
            if target=='accepted' and (not ride.vehicle.is_active or not RideFleet.objects.filter(vehicle=ride.vehicle).exists()): raise RideError('Vehicle is no longer approved. Decline this ride.')
            ride.status=target; ride.save(update_fields=['status','updated_at']); return ride
    except Ride.DoesNotExist as exc: raise RideError('Ride not found.') from exc
    except (IntegrityError,OperationalError) as exc: raise RideError('Database busy; please retry.') from exc

def set_fleet(owner,vehicle_id,latitude,longitude,online):
    if not is_owner(owner) or not valid_point(latitude,longitude): raise RideError('Invalid driver or location.')
    try:
        with transaction.atomic():
            vehicle=Vehicle.objects.filter(pk=vehicle_id,owner=owner).first()
            if not vehicle: raise RideError('Vehicle not found.')
            if not vehicle.is_active: raise RideError('An administrator must approve the vehicle first.')
            if Booking.objects.filter(vehicle=vehicle,status__in=('pending','confirmed')).exists(): raise RideError('Resolve all pending or confirmed daily rentals before switching this vehicle to ride mode.')
            return RideFleet.objects.update_or_create(vehicle=vehicle,defaults={'latitude':latitude,'longitude':longitude,'online':online})[0]
    except (IntegrityError,OperationalError) as exc: raise RideError('Vehicle availability changed or database busy. Please retry.') from exc

def remove_fleet(owner,vehicle_id):
    if not is_owner(owner): raise RideError('Owner access required.')
    try:
        with transaction.atomic():
            item=RideFleet.objects.filter(vehicle_id=vehicle_id,vehicle__owner=owner).first()
            if not item: raise RideError('Ride enrollment not found.')
            if Ride.objects.filter(vehicle_id=vehicle_id,status__in=ACTIVE).exists(): raise RideError('Finish the active ride first.')
            item.delete()
    except (IntegrityError,OperationalError) as exc: raise RideError('Cannot remove ride enrollment while busy.') from exc
