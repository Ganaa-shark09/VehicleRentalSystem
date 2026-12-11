import csv
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction, OperationalError, IntegrityError
from django.db.models import Q, Sum, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods, require_safe
from .models import Vehicle, VehiclePhoto, Booking, Payment, Profile, Complaint
from .forms import RegisterForm, ProfileForm, SearchForm, DatesForm, VehicleForm, ComplaintForm, ComplaintResponseForm, OwnerVehicleForm
from .permissions import customer_required, owner_required, is_owner
from .services import available_vehicles, create_booking, change_status, change_payment, conflicts, BookingError
from .rules import TRANSITIONS

staff_required = user_passes_test(lambda u: u.is_authenticated and u.is_active and u.is_staff)

def home(request):
    fleet = Vehicle.objects.filter(is_active=True,ride_fleet__isnull=True)
    return render(request,'rentals/home.html',{'featured':fleet[:6],'fleet_count':fleet.count(),'today':timezone.localdate()})

def fleet(request):
    form = SearchForm(request.GET or None)
    qs = Vehicle.objects.filter(is_active=True,ride_fleet__isnull=True)
    selected_dates = False
    if form.is_bound:
        if form.is_valid():
            d = form.cleaned_data
            if d['q']: qs=qs.filter(Q(name__icontains=d['q'])|Q(brand__icontains=d['q'])|Q(model__icontains=d['q']))
            if d['kind']: qs=qs.filter(kind=d['kind'])
            if d['max_price'] is not None: qs=qs.filter(daily_rate__lte=d['max_price'])
            if d['start_date'] and d['end_date']:
                qs=available_vehicles(qs,d['start_date'],d['end_date']); selected_dates=True
            if d['sort']: qs=qs.order_by('daily_rate' if d['sort']=='low' else '-daily_rate','pk')
        else: qs=qs.none()
    page=Paginator(qs,12).get_page(request.GET.get('page'))
    params=request.GET.copy(); params.pop('page',None)
    dates=''
    if selected_dates:
        dates='?start_date='+form.cleaned_data['start_date'].isoformat()+'&end_date='+form.cleaned_data['end_date'].isoformat()
    return render(request,'rentals/fleet.html',{'form':form,'page':page,'params':params.urlencode(),'selected_dates':selected_dates,'dates':dates})

@require_safe
def vehicle_photo(request, pk):
    # Pending/unpublished photos may only be viewed by their owner or staff.
    qs = VehiclePhoto.objects.all()
    user = request.user
    if not (user.is_authenticated and user.is_active and user.is_staff):
        allowed = Q(vehicle__is_active=True)
        if user.is_authenticated and user.is_active:
            allowed |= Q(vehicle__owner_id=user.pk)
        qs = qs.filter(allowed)
    photo = get_object_or_404(qs, vehicle_id=pk)
    response = HttpResponse(bytes(photo.data), content_type=photo.content_type)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response


def vehicle_detail(request,pk):
    vehicle=get_object_or_404(Vehicle,pk=pk,is_active=True,ride_fleet__isnull=True)
    form=DatesForm(request.GET or None,initial={'start_date':timezone.localdate()+timedelta(days=1),'end_date':timezone.localdate()+timedelta(days=1)})
    available=None
    if form.is_bound and form.is_valid():
        d=form.cleaned_data
        available=not conflicts(pk,d['start_date'],d['end_date']).exists()
    return render(request,'rentals/detail.html',{'vehicle':vehicle,'form':form,'available':available})

@login_required
def account_home(request):
    if request.user.is_staff: return redirect('dashboard')
    if is_owner(request.user): return redirect('owner_dashboard')
    return redirect('fleet')

@require_http_methods(['GET','POST'])
def register(request):
    if request.user.is_authenticated: return redirect('account_home')
    form=RegisterForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: user=form.save()
        except IntegrityError: form.add_error('email','An account already uses this email.')
        except OperationalError: form.add_error(None,'Database busy; please retry.')
        else:
            login(request,user)
            messages.success(request,'Welcome! Your account is ready.')
            return redirect('account_home')
    return render(request,'rentals/form.html',{'form':form,'heading':'Create your account','subtitle':'Rent a vehicle or list your own using your email.','button':'Create account','registration':True})

@staff_required
@require_http_methods(['GET','POST'])
def add_account(request):
    form=RegisterForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: form.save()
        except IntegrityError: form.add_error('email','An account already uses this email.')
        except OperationalError: form.add_error(None,'Database busy; please retry.')
        else:
            messages.success(request,'Account created. The user can sign in with their email.')
            return redirect('customers')
    return render(request,'rentals/form.html',{'form':form,'heading':'Add an account','subtitle':'Create a customer or vehicle owner account.','button':'Create account'})

@owner_required
def owner_dashboard(request):
    vehicles=Vehicle.objects.filter(owner=request.user)
    bookings=Booking.objects.filter(vehicle__owner=request.user).select_related('vehicle')
    return render(request,'rentals/owner_dashboard.html',{'vehicles':vehicles,'published_count':vehicles.filter(is_active=True).count(),'unpublished_count':vehicles.filter(is_active=False).count(),'bookings':Paginator(bookings,20).get_page(request.GET.get('page'))})

@owner_required
@require_http_methods(['GET','POST'])
def owner_vehicle(request,pk=None):
    vehicle=get_object_or_404(Vehicle,pk=pk,owner=request.user) if pk is not None else None
    if vehicle and vehicle.rides.filter(status__in=('requested','accepted','arrived','in_progress')).exists():
        messages.error(request,'Finish or cancel the active ride before editing this vehicle.'); return redirect('owner_dashboard')
    form=OwnerVehicleForm(request.POST if request.method=='POST' else None,request.FILES if request.method=='POST' else None,instance=vehicle)
    if request.method=='POST' and form.is_valid():
        try:
            with transaction.atomic():
                item=form.save(commit=False)
                item.owner=request.user
                item.is_active=False
                item.save()
                form.save_photo(item)
        except IntegrityError: form.add_error(None,'Registration number must be unique and the vehicle must not have an active ride.')
        except OperationalError: form.add_error(None,'Database busy; please retry.')
        else:
            messages.success(request,'Vehicle submitted for administrator review. It is not publicly listed until approved.')
            return redirect('owner_dashboard')
    return render(request,'rentals/form.html',{'form':form,'heading':'Edit your vehicle' if vehicle else 'List your vehicle','button':'Submit for review','subtitle':'An administrator must publish your listing after reviewing it. Existing bookings are retained.','photo_vehicle':vehicle})

@login_required
@require_http_methods(['GET','POST'])
def profile(request):
    profile,_=Profile.objects.get_or_create(user=request.user)
    form=ProfileForm(request.POST if request.method=='POST' else None,instance=profile)
    if request.method=='POST' and form.is_valid():
        form.save(); messages.success(request,'Profile updated.'); return redirect('profile')
    return render(request,'rentals/form.html',{'form':form,'heading':'Your profile','subtitle':'Manage your contact and optional licence details.','button':'Save changes'})

@customer_required
@require_http_methods(['GET','POST'])
def book(request,pk):
    vehicle=get_object_or_404(Vehicle,pk=pk,is_active=True,ride_fleet__isnull=True)
    form=DatesForm(request.POST if request.method=='POST' else None,initial=request.GET.dict() or {'start_date':timezone.localdate()+timedelta(days=1),'end_date':timezone.localdate()+timedelta(days=1)})
    if request.method=='POST' and form.is_valid():
        try:
            booking=create_booking(request.user,pk,form.cleaned_data['start_date'],form.cleaned_data['end_date'])
        except BookingError as exc: form.add_error(None,str(exc))
        else:
            messages.success(request,'Booking request submitted. Await administrator confirmation.')
            return redirect('booking_detail',pk=booking.pk)
    return render(request,'rentals/book.html',{'vehicle':vehicle,'form':form})

@customer_required
def my_bookings(request):
    qs=Booking.objects.filter(customer=request.user).select_related('vehicle','payment')
    return render(request,'rentals/bookings.html',{'page':Paginator(qs,10).get_page(request.GET.get('page'))})

@customer_required
def booking_detail(request,pk):
    b=get_object_or_404(Booking.objects.select_related('vehicle','payment'),pk=pk,customer=request.user)
    return render(request,'rentals/booking_detail.html',{'b':b,'can_cancel':b.status in ('pending','confirmed') and b.start_date>timezone.localdate(),'complaints':b.complaints.all()})

@customer_required
@require_POST
def cancel(request,pk):
    get_object_or_404(Booking,pk=pk,customer=request.user)
    try: change_status(pk,'cancelled',customer=request.user); messages.success(request,'Booking cancelled.')
    except BookingError as exc: messages.error(request,str(exc))
    except OperationalError: messages.error(request,'Database busy; please retry.')
    return redirect('booking_detail',pk=pk)

@customer_required
@require_http_methods(['GET','POST'])
def complaint(request,pk):
    b=get_object_or_404(Booking,pk=pk,customer=request.user)
    form=ComplaintForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        item=form.save(commit=False); item.customer=request.user; item.booking=b; item.save()
        messages.success(request,'Your message was sent to the rental team.')
        return redirect('booking_detail',pk=pk)
    return render(request,'rentals/form.html',{'form':form,'heading':'Contact rental support','subtitle':b.reference,'button':'Submit message'})

@staff_required
def dashboard(request):
    counts={row['status']:row['n'] for row in Booking.objects.values('status').annotate(n=Count('id'))}
    paid=Payment.objects.filter(status='paid').aggregate(total=Sum('amount'))['total'] or 0
    return render(request,'rentals/dashboard.html',{'vehicle_count':Vehicle.objects.filter(is_active=True).count(),'customers':User.objects.filter(is_staff=False).exclude(profile__role='owner').count(),'pending':counts.get('pending',0),'paid':paid,'booking_total':sum(counts.values()),'status_counts':[(label,counts.get(key,0)) for key,label in Booking.Status.choices],'recent':Booking.objects.select_related('customer','vehicle')[:8],'open_complaints':Complaint.objects.filter(resolved=False).count()})

@staff_required
def manage_vehicles(request):
    return render(request,'rentals/manage_vehicles.html',{'vehicles':Vehicle.objects.select_related('owner','ride_fleet')})

@staff_required
@require_http_methods(['GET','POST'])
def edit_vehicle(request,pk=None):
    vehicle=get_object_or_404(Vehicle,pk=pk) if pk is not None else None
    if vehicle and vehicle.rides.filter(status__in=('requested','accepted','arrived','in_progress')).exists():
        messages.error(request,'Finish or cancel the active ride before editing this vehicle.'); return redirect('manage_vehicles')
    form=VehicleForm(request.POST if request.method=='POST' else None,request.FILES if request.method=='POST' else None,instance=vehicle)
    if request.method=='POST' and form.is_valid():
        try: form.save()
        except IntegrityError: form.add_error(None,'Registration number must be unique and the vehicle must not have an active ride.')
        else: messages.success(request,'Vehicle saved.'); return redirect('manage_vehicles')
    return render(request,'rentals/form.html',{'form':form,'heading':'Edit vehicle' if vehicle else 'Add vehicle','button':'Save vehicle','subtitle':'Manage listing information and daily rental rate.','photo_vehicle':vehicle})

@staff_required
@require_POST
def remove_vehicle(request,pk):
    with transaction.atomic():
        v=get_object_or_404(Vehicle,pk=pk)
        if v.rides.filter(status__in=('requested','accepted','arrived','in_progress')).exists():
            messages.error(request,'Finish or cancel the active ride before removing this vehicle.'); return redirect('manage_vehicles')
        if v.bookings.exists() or v.rides.exists():
            v.is_active=False; v.save(update_fields=['is_active']); messages.success(request,'Vehicle archived; booking history retained.')
        else:
            v.delete(); messages.success(request,'Vehicle deleted.')
    return redirect('manage_vehicles')

@staff_required
def manage_bookings(request):
    status=request.GET.get('status','')
    qs=Booking.objects.select_related('vehicle','customer','payment')
    if status in Booking.Status.values: qs=qs.filter(status=status)
    q=request.GET.get('q','').strip()[:100]
    if q: qs=qs.filter(Q(customer__username__icontains=q)|Q(customer__email__icontains=q)|Q(vehicle__name__icontains=q))
    return render(request,'rentals/manage_bookings.html',{'bookings':qs,'statuses':Booking.Status.choices,'selected':status,'q':q})

@staff_required
def staff_booking(request,pk):
    b=get_object_or_404(Booking.objects.select_related('vehicle','customer','payment'),pk=pk)
    choices=[(key,label) for key,label in Booking.Status.choices if key in TRANSITIONS[b.status]]
    return render(request,'rentals/staff_booking.html',{'b':b,'choices':choices})

@staff_required
@require_POST
def update_booking(request,pk):
    get_object_or_404(Booking,pk=pk)
    try: change_status(pk,request.POST.get('status','')); messages.success(request,'Booking status updated.')
    except BookingError as exc: messages.error(request,str(exc))
    except (IntegrityError,OperationalError): messages.error(request,'Unable to update booking; please retry.')
    return redirect('staff_booking',pk=pk)

@staff_required
@require_POST
def update_payment(request,pk):
    get_object_or_404(Payment,booking_id=pk)
    try: change_payment(pk,request.POST.get('status','')); messages.success(request,'Offline payment record updated.')
    except BookingError as exc: messages.error(request,str(exc))
    except OperationalError: messages.error(request,'Database busy; please retry.')
    return redirect('staff_booking',pk=pk)

@staff_required
def customers(request):
    qs=User.objects.filter(is_staff=False).select_related('profile').annotate(booking_count=Count('bookings')).order_by('-date_joined')
    return render(request,'rentals/customers.html',{'customers':qs})

@staff_required
def complaints(request):
    return render(request,'rentals/complaints.html',{'complaints':Complaint.objects.select_related('customer','booking')})

@staff_required
@require_http_methods(['GET','POST'])
def respond(request,pk):
    item=get_object_or_404(Complaint,pk=pk)
    form=ComplaintResponseForm(request.POST if request.method=='POST' else None,instance=item)
    if request.method=='POST' and form.is_valid():
        form.save(); messages.success(request,'Response saved.'); return redirect('complaints')
    return render(request,'rentals/form.html',{'form':form,'heading':item.subject,'subtitle':item.message,'button':'Save response'})

def csv_safe(value):
    text=str(value)
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) or text.startswith(('\t','\r','\n')) else text

@staff_required
def report(request):
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']='attachment; filename="rental-bookings.csv"'
    writer=csv.writer(response); writer.writerow(['Reference','Customer','Vehicle','Pickup','Return','Days','Daily rate INR','Total INR','Booking status','Payment status'])
    for b in Booking.objects.select_related('vehicle','customer','payment').iterator():
        writer.writerow([csv_safe(v) for v in [b.reference,b.customer.email or b.customer.username,b.vehicle.name,b.start_date,b.end_date,b.days,b.daily_rate,b.total_amount,b.get_status_display(),b.payment.get_status_display()]])
    return response
