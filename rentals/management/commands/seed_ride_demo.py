"""Opt-in synthetic accounts and inventory; no existing password is changed."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rentals.models import Profile, Vehicle
from rentals.ride_services import set_fleet, RideError

DATA = (
    ('car','Pune Demo Cab','Demo Motors','City Cab',5,1400,18.520400,73.856700),
    ('bike','Pune Demo Bike','Demo Motors','City Bike',2,650,18.523100,73.862500),
    ('scooter','Pune Demo Scooter','Demo Motors','City Scooter',2,450,18.516700,73.860200),
)

class Command(BaseCommand):
    help='Create three fictional Pune owner-drivers and ride-only vehicles for a local demonstration.'
    @transaction.atomic
    def handle(self,*args,**options):
        if not settings.DEBUG: raise CommandError('Demo accounts are disabled when DEBUG is off.')
        User=get_user_model()
        for kind,name,brand,model,seats,rate,lat,lng in DATA:
            username='ride_demo_'+kind
            email=username+'@example.invalid'
            user=User.objects.filter(username=username).first()
            if user is None:
                if User.objects.filter(email__iexact=email).exists(): raise CommandError('Demo email already used by another account.')
                user=User.objects.create_user(username=username,email=email,password='RoadwiseRide!26',first_name='Demo',last_name=kind.title()+' Driver')
                Profile.objects.create(user=user,role=Profile.Role.OWNER)
            if user.is_staff or user.email.lower()!=email or not Profile.objects.filter(user=user,role=Profile.Role.OWNER).exists():
                raise CommandError(f'Existing account {username} is not a matching demo owner.')
            vehicle,created=Vehicle.objects.get_or_create(registration='RIDE-DEMO-'+kind.upper(),defaults={'owner':user,'name':name,'kind':kind,'brand':brand,'model':model,'fuel':'Petrol','seats':seats,'daily_rate':rate,'description':'Fictional local ride-hailing inventory, for demonstration only.','is_active':True})
            if vehicle.owner_id!=user.pk or vehicle.kind!=kind: raise CommandError('Demo vehicle conflicts with existing inventory.')
            if vehicle.rides.filter(status__in=('requested','accepted','arrived','in_progress')).exists():
                self.stdout.write(f'{username}: active trip preserved; location not reset.')
                continue
            if not vehicle.is_active:
                self.stdout.write(f'{username}: unpublished; administrator approval required.'); continue
            try: set_fleet(user,vehicle.pk,lat,lng,True)
            except RideError as exc: raise CommandError(str(exc)) from exc
            self.stdout.write(self.style.SUCCESS(f'{username} / {email}: online in Pune (2 hours)'))
        self.stdout.write('New demo accounts use RoadwiseRide!26. Existing passwords are unchanged. Never use these accounts in production.')
