from django.db import transaction, IntegrityError, OperationalError
from django.utils import timezone
from django.db.models import Q
from .models import Booking, Vehicle, Payment
from .permissions import is_customer
from .rules import BLOCKING_STATUSES, TRANSITIONS, rental_days, rental_total

class BookingError(Exception): pass

def conflicts(vehicle_id, start, end):
    return Booking.objects.filter(vehicle_id=vehicle_id,status__in=BLOCKING_STATUSES,start_date__lte=end,end_date__gte=start)

def available_vehicles(queryset, start, end):
    blocked = Booking.objects.filter(status__in=BLOCKING_STATUSES,start_date__lte=end,end_date__gte=start).values('vehicle_id')
    return queryset.filter(is_active=True,ride_fleet__isnull=True).exclude(pk__in=blocked)

def create_booking(customer, vehicle_id, start, end):
    if not is_customer(customer): raise BookingError("Only customers can rent vehicles.")
    try:
        days = rental_days(start,end,timezone.localdate())
    except ValueError as exc: raise BookingError(str(exc)) from exc
    try:
        with transaction.atomic():
            vehicle = Vehicle.objects.filter(pk=vehicle_id,is_active=True,ride_fleet__isnull=True).first()
            if vehicle is None: raise BookingError('This vehicle is no longer available.')
            if conflicts(vehicle.pk,start,end).exists(): raise BookingError('This vehicle is already reserved for at least one selected day. Try other dates.')
            booking = Booking.objects.create(customer=customer,vehicle=vehicle,start_date=start,end_date=end,daily_rate=vehicle.daily_rate,total_amount=rental_total(vehicle.daily_rate,days))
            Payment.objects.create(booking=booking,amount=booking.total_amount)
            return booking
    except IntegrityError as exc: raise BookingError('Booking could not be saved; please check availability again.') from exc
    except OperationalError as exc: raise BookingError('The database is busy. Please retry.') from exc

def change_status(booking_id, target, customer=None):
    with transaction.atomic():
        qs = Booking.objects.all()
        if customer is not None: qs = qs.filter(customer=customer)
        booking = qs.filter(pk=booking_id).first()
        if not booking: raise BookingError('Booking not found.')
        if customer is not None and (target != Booking.Status.CANCELLED or booking.start_date <= timezone.localdate()):
            raise BookingError('Customers may cancel only before the pickup date.')
        if target not in TRANSITIONS.get(booking.status,set()): raise BookingError('This status change is not allowed.')
        if target == Booking.Status.CONFIRMED and booking.start_date < timezone.localdate(): raise BookingError('Cannot confirm an expired pickup date.')
        if target == Booking.Status.COMPLETED and booking.end_date >= timezone.localdate(): raise BookingError('Rental can be completed only after the inclusive return date.')
        booking.status = target
        booking.save(update_fields=['status','updated_at'])
        return booking

def change_payment(booking_id, target):
    with transaction.atomic():
        payment = Payment.objects.select_related('booking').get(booking_id=booking_id)
        if target == 'paid' and payment.status == 'unpaid' and payment.booking.status in ('confirmed','completed'):
            payment.status = target
        elif target == 'refunded' and payment.status == 'paid' and payment.booking.status == 'cancelled':
            payment.status = target
        else: raise BookingError('This payment change is not allowed.')
        payment.recorded_at = timezone.now()
        payment.save(update_fields=['status','recorded_at'])
