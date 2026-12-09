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
