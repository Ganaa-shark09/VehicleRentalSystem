from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe, require_http_methods
from django.views.decorators.cache import never_cache
from django.utils import timezone
from .models import Ride, RideFleet, Vehicle
from .permissions import customer_required, owner_required, is_customer, is_owner, role_required
from .ride_forms import RideQuoteForm, RideFleetForm
from .ride_rules import ACTIVE, LABELS, fare_for
from .ride_routing import get_route
from .ride_services import (RideError, available_fleet, sign_quote, request_ride, actions_for, update_ride, set_fleet, remove_fleet, LOCATION_TTL)

staff_required = role_required(lambda user: user.is_authenticated and user.is_active and user.is_staff)

@customer_required
@require_http_methods(['GET','POST'])
@never_cache
def ride_home(request):
    current=Ride.objects.filter(customer=request.user,status__in=ACTIVE).first()
    if current: return redirect('ride_detail',pk=current.pk)
    form=RideQuoteForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data
        a=(d['pickup_lat'],d['pickup_lng']); b=(d['destination_lat'],d['destination_lng'])
        route=get_route(a,b,d['online_route'])
        if route.get('too_far'):
            form.add_error(None,'The road route is longer than 250 km. Choose a closer destination.')
        else:
            fleet=available_fleet(a)
            options=[]
            for kind,label in Vehicle.Kind.choices:
                choices=[(distance,item) for distance,item in fleet if item.vehicle.kind==kind]
                options.append({'kind':kind,'label':label,'fare':fare_for(kind,route['km'],route['minutes']),'count':len(choices),'nearest':choices[0][0] if choices else None,'vehicle':choices[0][1].vehicle if choices else None})
            return render(request,'rentals/ride_quote.html',{'data':d,'route':route,'options':options,'token':sign_quote(request.user,d,route),'map_data':{'pickup':list(map(float,a)),'destination':list(map(float,b)),'geometry':route['geometry'],'source':route['source']}})
    return render(request,'rentals/ride_home.html',{'form':form})

@customer_required
@require_POST
def ride_request(request):
    try: ride=request_ride(request.user,request.POST.get('token',''),request.POST.get('kind',''))
    except RideError as exc:
        messages.error(request,str(exc)); return redirect('ride_home')
    messages.success(request,'Ride requested. Wait for your driver to accept.')
    return redirect('ride_detail',pk=ride.pk)

@customer_required
@require_safe
def ride_history(request):
    qs=Ride.objects.filter(customer=request.user).select_related('vehicle','driver')
    return render(request,'rentals/ride_history.html',{'page':Paginator(qs,12).get_page(request.GET.get('page'))})

def visible_ride(user,pk):
    qs=Ride.objects.select_related('customer','vehicle','driver')
    if not user.is_active: raise PermissionDenied
    if user.is_staff: pass
    elif is_customer(user): qs=qs.filter(customer=user)
    elif is_owner(user): qs=qs.filter(driver=user)
    else: raise PermissionDenied
    return get_object_or_404(qs,pk=pk)

def driver_location(ride):
    if ride.status not in ('accepted','arrived','in_progress'): return None
    item=RideFleet.objects.filter(vehicle=ride.vehicle).first()
    if not item: return None
    return {'point':[float(item.latitude),float(item.longitude)],'updated':timezone.localtime(item.location_at).strftime('%d %b, %I:%M %p'),'stale':item.location_at<timezone.now()-LOCATION_TTL}

@login_required
@require_safe
@never_cache
def ride_detail(request,pk):
    ride=visible_ride(request.user,pk)
    actions=[(action,LABELS[action]) for action in actions_for(request.user,ride)]
    map_data={'pickup':[float(ride.pickup_lat),float(ride.pickup_lng)],'destination':[float(ride.destination_lat),float(ride.destination_lng)],'geometry':ride.geometry,'source':ride.route_source,'driver':driver_location(ride)}
    return render(request,'rentals/ride_detail.html',{'ride':ride,'actions':actions,'active':ride.status in ACTIVE,'map_data':map_data,'is_driver':request.user.pk==ride.driver_id,'is_customer':request.user.pk==ride.customer_id})

@login_required
@require_safe
@never_cache
def ride_status(request,pk):
    ride=visible_ride(request.user,pk)
    return JsonResponse({'status':ride.status,'label':ride.get_status_display(),'driver':driver_location(ride)})

@login_required
@require_POST
def ride_action(request,pk):
    visible_ride(request.user,pk)
    try: update_ride(request.user,pk,request.POST.get('action','')); messages.success(request,'Ride status updated.')
    except RideError as exc: messages.error(request,str(exc))
    return redirect('ride_detail',pk=pk)

@owner_required
@require_safe
def driver_dashboard(request):
    vehicles=Vehicle.objects.filter(owner=request.user).select_related('ride_fleet')
    rows=[]
    for v in vehicles:
        item=getattr(v,'ride_fleet',None)
        rows.append({'vehicle':v,'fleet':item,'fresh':bool(item and item.location_at>=timezone.now()-LOCATION_TTL)})
    qs=Ride.objects.filter(driver=request.user).select_related('vehicle','customer')
    active=qs.filter(status__in=ACTIVE).first()
    return render(request,'rentals/driver_dashboard.html',{'rows':rows,'active':active,'online_count':sum(1 for row in rows if row['vehicle'].is_active and row['fleet'] and row['fleet'].online and row['fresh']),'completed_count':qs.filter(status='completed').count(),'page':Paginator(qs,12).get_page(request.GET.get('page'))})

@owner_required
@require_http_methods(['GET','POST'])
def driver_location_form(request,pk):
    vehicle=get_object_or_404(Vehicle,pk=pk,owner=request.user)
    item=getattr(vehicle,'ride_fleet',None)
    if not vehicle.is_active:
        messages.error(request,'Your vehicle must be approved by the administrator.'); return redirect('driver_dashboard')
    initial={'latitude':item.latitude,'longitude':item.longitude,'online':item.online} if item else {'online':True}
    form=RideFleetForm(request.POST if request.method=='POST' else None,initial=initial)
    if request.method=='POST' and form.is_valid():
        try: set_fleet(request.user,pk,**form.cleaned_data)
        except RideError as exc: form.add_error(None,str(exc))
        else: messages.success(request,'Driver availability and location updated.'); return redirect('driver_dashboard')
    return render(request,'rentals/driver_location.html',{'vehicle':vehicle,'form':form,'enrolled':bool(item)})

@owner_required
@require_POST
def driver_unenroll(request,pk):
    get_object_or_404(Vehicle,pk=pk,owner=request.user)
    try: remove_fleet(request.user,pk); messages.success(request,'Vehicle returned to daily rental mode.')
    except RideError as exc: messages.error(request,str(exc))
    return redirect('driver_dashboard')

@staff_required
@require_safe
def ride_manage(request):
    status=request.GET.get('status','')
    qs=Ride.objects.select_related('customer','driver','vehicle')
    active=qs.filter(status__in=ACTIVE).count()
    if status in Ride.Status.values: qs=qs.filter(status=status)
    return render(request,'rentals/ride_manage.html',{'page':Paginator(qs,20).get_page(request.GET.get('page')),'statuses':Ride.Status.choices,'selected':status,'active':active,'online':RideFleet.objects.filter(online=True,vehicle__is_active=True,vehicle__owner__is_active=True,vehicle__owner__is_staff=False,vehicle__owner__profile__role='owner',location_at__gte=timezone.now()-LOCATION_TTL).count()})

@owner_required
@require_safe
@never_cache
def driver_poll(request):
    active=Ride.objects.filter(driver=request.user,status__in=ACTIVE).first()
    return JsonResponse({'active':f'{active.pk}:{active.status}' if active else ''})
