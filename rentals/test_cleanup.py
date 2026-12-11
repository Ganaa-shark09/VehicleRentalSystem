from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from .models import Booking, RideFleet, Vehicle, VehiclePhoto


class DemoCleanupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', accounts=False, stdout=StringIO())
        cls.user = get_user_model().objects.create_user('actual-customer', email='actual@example.com')
        cls.real = Vehicle.objects.create(name='Toyota Innova Crysta', registration='MH12AB1234', kind='car', brand='Toyota', model='Innova Crysta', daily_rate=3600, description='Actual listing')

    def run_cleanup(self, **options):
        output = StringIO()
        call_command('purge_demo_data', stdout=output, **options)
        return output.getvalue()

    def test_preview_then_delete_and_keep_real_vehicle(self):
        self.assertIn('10 deletions', self.run_cleanup())
        self.assertEqual(Vehicle.objects.count(), 11)
        self.run_cleanup(apply=True)
        self.assertEqual(list(Vehicle.objects.values_list('pk', flat=True)), [self.real.pk])
        self.assertIn('0 deletions', self.run_cleanup(apply=True))

    def test_archive_history_and_protect_unresolved_booking(self):
        old = Vehicle.objects.get(registration='DEMO-004')
        active = Vehicle.objects.get(registration='DEMO-009')
        today = timezone.localdate()
        for vehicle, state in [(old, 'completed'), (active, 'confirmed')]:
            Booking.objects.create(customer=self.user, vehicle=vehicle, start_date=today, end_date=today, daily_rate=1, total_amount=1, status=state)
        output = self.run_cleanup(apply=True)
        old.refresh_from_db(); active.refresh_from_db()
        self.assertFalse(old.is_active); self.assertTrue(active.is_active)
        self.assertEqual(Booking.objects.count(), 2)
        self.assertIn('1 archives', output); self.assertIn('1 vehicles require review', output)

    def test_photo_and_modified_identity_protected(self):
        photo = Vehicle.objects.get(registration='DEMO-001')
        VehiclePhoto.objects.create(vehicle=photo, data=b'preserve', content_type='image/png')
        modified = Vehicle.objects.get(registration='DEMO-002')
        Vehicle.objects.filter(pk=modified.pk).update(name='My vehicle')
        self.run_cleanup(apply=True)
        self.assertTrue(Vehicle.objects.filter(pk=photo.pk).exists())
        self.assertTrue(Vehicle.objects.filter(pk=modified.pk).exists())
        self.assertTrue(VehiclePhoto.objects.filter(vehicle=photo).exists())

    def test_ride_seed_cleanup_and_optional_account_disable(self):
        from django.test import override_settings
        User = get_user_model()
        with override_settings(DEBUG=True):
            call_command('seed_ride_demo', stdout=StringIO())
        admin = User.objects.create_superuser('demo_admin', email='admin@example.invalid', password='LocalOnly!234')
        customer = User.objects.create_user('demo_customer', email='customer@example.invalid')
        self.assertEqual(RideFleet.objects.count(), 3)
        self.run_cleanup(apply=True, disable_demo_users=True)
        self.assertEqual(RideFleet.objects.count(), 0)
        self.assertFalse(Vehicle.objects.filter(registration__startswith='RIDE-DEMO-').exists())
        self.assertFalse(User.objects.filter(username__startswith='ride_demo_', is_active=True).exists())
        admin.refresh_from_db(); customer.refresh_from_db()
        self.assertTrue(admin.is_active); self.assertFalse(customer.is_active)
