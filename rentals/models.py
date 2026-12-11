from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from django.utils import timezone
from decimal import Decimal

class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        OWNER = "owner", "Vehicle owner"
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True, max_length=300)
    licence_number = models.CharField(max_length=40, blank=True, help_text='Optional; not independently verified.')
    def __str__(self): return self.user.get_username()

class Vehicle(models.Model):
    class Kind(models.TextChoices):
        CAR = 'car', 'Car'
        BIKE = 'bike', 'Bike'
        SCOOTER = 'scooter', 'Scooter'
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="owned_vehicles")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    brand = models.CharField(max_length=60)
    model = models.CharField(max_length=60)
    registration = models.CharField(max_length=30, unique=True)
    fuel = models.CharField(max_length=30, default='Petrol')
    seats = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(20)])
    transmission = models.CharField(max_length=30, default='Manual')
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    description = models.TextField(max_length=2000)
    # Legacy file path retained for recovery of earlier uploads. New uploads use VehiclePhoto.
    image = models.ImageField(upload_to='vehicles/', blank=True)
    is_active = models.BooleanField(default=True, help_text='Turn off to remove from public listings.')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['name','pk']
        constraints = [models.CheckConstraint(condition=Q(daily_rate__gt=0), name='vehicle_positive_rate'), models.CheckConstraint(condition=Q(seats__gte=1), name='vehicle_positive_seats')]
    def __str__(self): return self.name

    @property
    def has_photo(self):
        return self.pk is not None and VehiclePhoto.objects.filter(vehicle_id=self.pk).exists()


class VehiclePhoto(models.Model):
    vehicle = models.OneToOneField(Vehicle, on_delete=models.CASCADE, related_name='stored_photo')
    data = models.BinaryField()
    content_type = models.CharField(max_length=32)
    updated_at = models.DateTimeField(auto_now=True)


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        REJECTED = 'rejected', 'Rejected'
        CANCELLED = 'cancelled', 'Cancelled'
        COMPLETED = 'completed', 'Completed'
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='bookings')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='bookings')
    start_date = models.DateField()
    end_date = models.DateField()
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-created_at','-pk']
        indexes = [models.Index(fields=['vehicle','status','start_date','end_date'],name='booking_availability_idx')]
        constraints = [models.CheckConstraint(condition=Q(end_date__gte=F('start_date')), name='booking_valid_dates'),models.CheckConstraint(condition=Q(total_amount__gt=0, daily_rate__gt=0), name='booking_positive_amount')]
    @property
    def days(self): return (self.end_date-self.start_date).days+1
    @property
    def reference(self): return f'VR-{self.pk:06d}'
    def __str__(self): return f'{self.reference}: {self.vehicle}'

class Payment(models.Model):
    class Status(models.TextChoices):
        UNPAID = 'unpaid', 'Unpaid'
        PAID = 'paid', 'Paid offline'
        REFUNDED = 'refunded', 'Refunded offline'
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name='payment')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=30, default='Pay at pickup')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UNPAID)
    recorded_at = models.DateTimeField(null=True, blank=True)
    def __str__(self): return f'{self.booking.reference} / {self.get_status_display()}'

class Complaint(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    booking = models.ForeignKey(Booking,on_delete=models.PROTECT,related_name='complaints')
    subject = models.CharField(max_length=120)
    message = models.TextField(max_length=1500)
    response = models.TextField(blank=True,max_length=1500)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-created_at']
    def __str__(self): return self.subject


class RideFleet(models.Model):
    """An enrolled vehicle is ride-only until the owner removes its enrollment."""
    vehicle = models.OneToOneField(Vehicle, on_delete=models.CASCADE, related_name='ride_fleet')
    online = models.BooleanField(default=False)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    location_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180), name='ride_fleet_valid_coordinates')]


class Ride(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', 'Requested'
        ACCEPTED = 'accepted', 'Accepted'
        ARRIVED = 'arrived', 'Driver arrived'
        IN_PROGRESS = 'in_progress', 'In progress'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'
        REJECTED = 'rejected', 'Declined'
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ride_requests')
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='driven_rides')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name='rides')
    pickup = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    pickup_lat = models.DecimalField(max_digits=9, decimal_places=6)
    pickup_lng = models.DecimalField(max_digits=9, decimal_places=6)
    destination_lat = models.DecimalField(max_digits=9, decimal_places=6)
    destination_lng = models.DecimalField(max_digits=9, decimal_places=6)
    distance_km = models.DecimalField(max_digits=7, decimal_places=2)
    duration_min = models.PositiveIntegerField()
    route_source = models.CharField(max_length=12, choices=[('road','OSRM road estimate'),('approx','Straight-line estimate')])
    geometry = models.JSONField(default=list, blank=True)
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-created_at', '-pk']
        constraints = [
            models.UniqueConstraint(fields=['customer'], condition=Q(status__in=['requested','accepted','arrived','in_progress']), name='one_active_ride_customer'),
            models.UniqueConstraint(fields=['driver'], condition=Q(status__in=['requested','accepted','arrived','in_progress']), name='one_active_ride_driver'),
            models.UniqueConstraint(fields=['vehicle'], condition=Q(status__in=['requested','accepted','arrived','in_progress']), name='one_active_ride_vehicle'),
            models.CheckConstraint(condition=Q(distance_km__gt=0, fare__gt=0, duration_min__gt=0), name='ride_positive_quote'),
            models.CheckConstraint(condition=~Q(customer=F('driver')), name='ride_distinct_people'),
        ]
    @property
    def reference(self): return f'RW-{self.pk:06d}'
