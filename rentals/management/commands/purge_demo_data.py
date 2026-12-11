"""Remove only identifiable seeded inventory, without destroying transaction history."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rentals.models import Booking, Complaint, Ride, RideFleet, Vehicle, VehiclePhoto
from rentals.ride_rules import ACTIVE
from .seed_demo import DATA as RENTAL_DATA
from .seed_ride_demo import DATA as RIDE_DATA


class Command(BaseCommand):
    help = 'Preview or remove seeded demo fleet; preserve real records and transaction history.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Apply cleanup (default is read-only preview).')
        parser.add_argument('--disable-demo-users', action='store_true', help='Disable matching unused demo customer/driver logins; never disable admin.')

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options['apply']
        User = get_user_model()
        expected = {f'DEMO-{i:03d}': (name, kind, brand, model, None) for i, (name, kind, brand, model, *_rest) in enumerate(RENTAL_DATA, 1)}
        expected.update({f'RIDE-DEMO-{kind.upper()}': (name,kind,brand,model,'ride_demo_'+kind) for kind,name,brand,model,*_rest in RIDE_DATA})
        removed = archived = skipped = 0
        for vehicle in Vehicle.objects.filter(registration__in=expected).select_related('owner'):
            name,kind,brand,model,owner = expected[vehicle.registration]
            owner_matches = vehicle.owner_id is None if owner is None else (vehicle.owner is not None and vehicle.owner.username == owner and vehicle.owner.email.lower() == owner+'@example.invalid')
            if not owner_matches or (vehicle.name,vehicle.kind,vehicle.brand,vehicle.model)!=(name,kind,brand,model) or vehicle.image or VehiclePhoto.objects.filter(vehicle=vehicle).exists():
                self.stdout.write(self.style.WARNING(f'REVIEW: {vehicle.registration} has modified identity, ownership or a photo; unchanged.')); skipped += 1; continue
            if vehicle.bookings.filter(status__in=('pending','confirmed')).exists() or vehicle.rides.filter(status__in=ACTIVE).exists():
                self.stdout.write(self.style.WARNING(f'REVIEW: {vehicle.registration} has an unresolved booking or active ride; unchanged.')); skipped += 1; continue
            if vehicle.bookings.exists() or vehicle.rides.exists():
                self.stdout.write(f'ARCHIVE: {vehicle.registration} / {vehicle.name} (preserve history)')
                if apply:
                    RideFleet.objects.filter(vehicle=vehicle).delete()
                    Vehicle.objects.filter(pk=vehicle.pk).update(is_active=False)
                archived += 1
            else:
                self.stdout.write(f'DELETE: {vehicle.registration} / {vehicle.name}')
                if apply: vehicle.delete()
                removed += 1
        if options['disable_demo_users']:
            identities={'demo_customer':'customer@example.invalid', **{'ride_demo_'+kind:'ride_demo_'+kind+'@example.invalid' for kind,*_rest in RIDE_DATA}}
            for user in User.objects.filter(username__in=identities, is_staff=False, is_superuser=False):
                if user.email.lower()!=identities[user.username] or not user.is_active: continue
                # Keep accounts associated with any history, complaints or retained vehicles.
                if (user.owned_vehicles.exists() or user.bookings.exists() or user.ride_requests.exists() or user.driven_rides.exists() or Complaint.objects.filter(customer=user).exists()):
                    self.stdout.write(self.style.WARNING(f'KEEP ACCOUNT: {user.username} has associated records.')); continue
                self.stdout.write(f'DISABLE ACCOUNT: {user.username}')
                if apply: User.objects.filter(pk=user.pk).update(is_active=False)
        self.stdout.write(self.style.SUCCESS(f'{"Applied" if apply else "Preview"}: {removed} deletions, {archived} archives, {skipped} vehicles require review. Administrator accounts and all other records unchanged.'))
        if not apply: self.stdout.write('No changes made. Run with --apply to commit these actions.')
