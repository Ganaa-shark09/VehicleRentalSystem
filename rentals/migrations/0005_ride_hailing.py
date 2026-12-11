from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from django.db.models import Q, F

ACTIVE = "'requested','accepted','arrived','in_progress'"

def install_guards(apps, editor):
    for operation in ('INSERT', 'UPDATE'):
        editor.execute(f'''CREATE TRIGGER ride_mode_booking_{operation.lower()} BEFORE {operation} ON rentals_booking
        WHEN NEW.status IN ('pending','confirmed') AND EXISTS (SELECT 1 FROM rentals_ridefleet WHERE vehicle_id=NEW.vehicle_id)
        BEGIN SELECT RAISE(ABORT,'Ride-only vehicle cannot be rented by the day'); END;''')
        editor.execute(f'''CREATE TRIGGER ride_mode_enrollment_{operation.lower()} BEFORE {operation} ON rentals_ridefleet
        WHEN EXISTS (SELECT 1 FROM rentals_booking WHERE vehicle_id=NEW.vehicle_id AND status IN ('pending','confirmed'))
        BEGIN SELECT RAISE(ABORT,'Vehicle has unresolved daily bookings'); END;''')
    editor.execute(f'''CREATE TRIGGER ride_mode_remove BEFORE DELETE ON rentals_ridefleet
        WHEN EXISTS (SELECT 1 FROM rentals_ride WHERE vehicle_id=OLD.vehicle_id AND status IN ({ACTIVE}))
        BEGIN SELECT RAISE(ABORT,'Active ride prevents removing enrollment'); END;''')
    editor.execute(f'''CREATE TRIGGER ride_active_vehicle_update BEFORE UPDATE OF is_active, owner_id, kind ON rentals_vehicle
        WHEN EXISTS (SELECT 1 FROM rentals_ride WHERE vehicle_id=OLD.id AND status IN ({ACTIVE}))
        AND (NEW.is_active IS NOT OLD.is_active OR NEW.owner_id IS NOT OLD.owner_id OR NEW.kind IS NOT OLD.kind)
        BEGIN SELECT RAISE(ABORT,'Active ride prevents changing vehicle assignment or approval'); END;''')
    editor.execute('''CREATE TRIGGER ride_request_vehicle BEFORE INSERT ON rentals_ride
        WHEN NEW.status='requested' AND NOT EXISTS (SELECT 1 FROM rentals_ridefleet f JOIN rentals_vehicle v ON f.vehicle_id=v.id
          WHERE v.id=NEW.vehicle_id AND v.owner_id=NEW.driver_id AND v.is_active=1 AND f.online=1)
        BEGIN SELECT RAISE(ABORT,'Ride vehicle is not available'); END;''')

def remove_guards(apps, editor):
    for name in ('ride_mode_booking_insert','ride_mode_booking_update','ride_mode_enrollment_insert','ride_mode_enrollment_update','ride_mode_remove','ride_active_vehicle_update','ride_request_vehicle'):
        editor.execute(f'DROP TRIGGER IF EXISTS {name}')

class Migration(migrations.Migration):
    dependencies = [('rentals','0004_vehicle_photo'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='RideFleet', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('online', models.BooleanField(default=False)),
            ('latitude', models.DecimalField(max_digits=9,decimal_places=6)),
            ('longitude', models.DecimalField(max_digits=9,decimal_places=6)),
            ('location_at', models.DateTimeField(auto_now=True)),
            ('vehicle', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name='ride_fleet',to='rentals.vehicle')),
        ], options={'constraints':[models.CheckConstraint(condition=Q(latitude__gte=-90,latitude__lte=90,longitude__gte=-180,longitude__lte=180),name='ride_fleet_valid_coordinates')]}),
        migrations.CreateModel(name='Ride', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('pickup',models.CharField(max_length=180)),('destination',models.CharField(max_length=180)),
            *[(name,models.DecimalField(max_digits=9,decimal_places=6)) for name in ('pickup_lat','pickup_lng','destination_lat','destination_lng')],
            ('distance_km',models.DecimalField(max_digits=7,decimal_places=2)),('duration_min',models.PositiveIntegerField()),
            ('route_source',models.CharField(max_length=12,choices=[('road','OSRM road estimate'),('approx','Straight-line estimate')])),
            ('geometry',models.JSONField(default=list,blank=True)),('fare',models.DecimalField(max_digits=10,decimal_places=2)),
            ('status',models.CharField(max_length=16,choices=[('requested','Requested'),('accepted','Accepted'),('arrived','Driver arrived'),('in_progress','In progress'),('completed','Completed'),('cancelled','Cancelled'),('rejected','Declined')],default='requested')),
            ('created_at',models.DateTimeField(auto_now_add=True)),('updated_at',models.DateTimeField(auto_now=True)),
            ('customer',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='ride_requests',to=settings.AUTH_USER_MODEL)),
            ('driver',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='driven_rides',to=settings.AUTH_USER_MODEL)),
            ('vehicle',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='rides',to='rentals.vehicle')),
        ], options={'ordering':['-created_at','-pk'],'constraints':[
            *[models.UniqueConstraint(fields=[field],condition=Q(status__in=['requested','accepted','arrived','in_progress']),name=f'one_active_ride_{field}') for field in ('customer','driver','vehicle')],
            models.CheckConstraint(condition=Q(distance_km__gt=0,fare__gt=0,duration_min__gt=0),name='ride_positive_quote'),
            models.CheckConstraint(condition=~Q(customer=F('driver')),name='ride_distinct_people'),
        ]}),
        migrations.RunPython(install_guards, remove_guards),
    ]
