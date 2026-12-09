from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from .models import Booking, Vehicle, Payment
from .services import create_booking, change_status, change_payment, BookingError

class RentalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user=User.objects.create_user(username='renter',password='TestRent!2026')
        cls.other=User.objects.create_user(username='other',password='TestRent!2026')
        cls.admin=User.objects.create_superuser(username='manager',password='TestRent!2026')
        cls.v=Vehicle.objects.create(name='Test car',kind='car',brand='Test',model='A',registration='TEST-1',daily_rate=Decimal('1200.50'),description='Test vehicle',seats=5)
    def setUp(self):
        self.start=timezone.localdate()+timedelta(days=2)
        self.end=self.start+timedelta(days=2)
    def reserve(self): return create_booking(self.user,self.v.pk,self.start,self.end)
    def test_create_and_snapshot(self):
        b=self.reserve(); self.assertEqual(b.days,3); self.assertEqual(b.total_amount,Decimal('3601.50')); self.assertEqual(b.payment.status,'unpaid')
        Vehicle.objects.filter(pk=self.v.pk).update(daily_rate=2000); b.refresh_from_db(); self.assertEqual(b.daily_rate,Decimal('1200.50'))
    def test_overlap_includes_boundary(self):
        self.reserve()
        with self.assertRaises(BookingError): create_booking(self.other,self.v.pk,self.end,self.end)
        next_day=self.end+timedelta(days=1); self.assertEqual(create_booking(self.other,self.v.pk,next_day,next_day).days,1)
    def test_cancellation_releases_dates(self):
        b=self.reserve(); change_status(b.pk,'cancelled',customer=self.user); self.assertIsNotNone(self.reserve().pk)
    def test_reject_releases_dates(self):
        b=self.reserve(); change_status(b.pk,'rejected'); self.assertIsNotNone(self.reserve().pk)
    def test_invalid_dates(self):
        with self.assertRaises(BookingError): create_booking(self.user,self.v.pk,self.end,self.start)
        with self.assertRaises(BookingError): create_booking(self.user,self.v.pk,timezone.localdate()-timedelta(days=1),self.end)
        with self.assertRaises(BookingError): create_booking(self.user,self.v.pk,self.start,self.start+timedelta(days=90))
    def test_database_trigger(self):
        self.reserve()
        with self.assertRaises(IntegrityError),transaction.atomic(): Booking.objects.create(customer=self.other,vehicle=self.v,start_date=self.start,end_date=self.end,daily_rate=1,total_amount=3)
    def test_database_update_trigger(self):
        b=self.reserve(); change_status(b.pk,'cancelled'); self.reserve()
        with self.assertRaises(IntegrityError),transaction.atomic(): Booking.objects.filter(pk=b.pk).update(status='confirmed')
    def test_private_booking_and_staff_only(self):
        b=self.reserve(); self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('booking_detail',args=[b.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('cancel',args=[b.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code,302)
    def test_offline_payment_and_refund(self):
        b=self.reserve()
        with self.assertRaises(BookingError): change_payment(b.pk,'paid')
        change_status(b.pk,'confirmed'); change_payment(b.pk,'paid'); change_status(b.pk,'cancelled'); change_payment(b.pk,'refunded'); b.payment.refresh_from_db(); self.assertEqual(b.payment.status,'refunded')
    def test_illegal_transition(self):
        b=self.reserve()
        with self.assertRaises(BookingError): change_status(b.pk,'completed')
    def test_search_availability(self):
        self.reserve(); response=self.client.get(reverse('fleet'),{'start_date':self.start.isoformat(),'end_date':self.end.isoformat()}); self.assertEqual(response.status_code,200); self.assertEqual(response.context['page'].paginator.count,0)
    def test_archive_preserves_history(self):
        b=self.reserve(); self.client.force_login(self.admin); self.client.post(reverse('remove_vehicle',args=[self.v.pk])); self.v.refresh_from_db(); self.assertFalse(self.v.is_active); self.assertTrue(Booking.objects.filter(pk=b.pk).exists())
    def test_csrf_required(self):
        c=Client(enforce_csrf_checks=True); c.force_login(self.user); response=c.post(reverse('book',args=[self.v.pk]),{'start_date':self.start,'end_date':self.end}); self.assertEqual(response.status_code,403)
    def test_read_only_get(self):
        b=self.reserve(); self.client.force_login(self.user); self.assertEqual(self.client.get(reverse('cancel',args=[b.pk])).status_code,405)
    def test_registration(self):
        response=self.client.post(reverse('register'),{'username':'new_renter','first_name':'New','last_name':'User','email':'new@example.com','phone':'9876543210','password1':'FreshPassword!0926','password2':'FreshPassword!0926'}); self.assertEqual(response.status_code,302); self.assertEqual(User.objects.get(email='new@example.com').profile.phone,'9876543210')
    def test_customer_pages(self):
        b=self.reserve(); self.client.force_login(self.user)
        for name,args in [('home',[]),('fleet',[]),('vehicle_detail',[self.v.pk]),('book',[self.v.pk]),('my_bookings',[]),('booking_detail',[b.pk]),('profile',[]),('complaint',[b.pk])]:
            with self.subTest(name=name): self.assertEqual(self.client.get(reverse(name,args=args)).status_code,200)
    def test_staff_pages(self):
        b=self.reserve(); self.client.force_login(self.admin)
        for name,args in [('dashboard',[]),('manage_vehicles',[]),('add_vehicle',[]),('edit_vehicle',[self.v.pk]),('manage_bookings',[]),('staff_booking',[b.pk]),('customers',[]),('complaints',[]),('report',[])]:
            with self.subTest(name=name): self.assertEqual(self.client.get(reverse(name,args=args)).status_code,200)

class AccountRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .models import Profile
        cls.customer=User.objects.create_user(username='old_customer',email='customer@example.com',password='TestRent!2026')
        cls.owner=User.objects.create_user(username='old_owner',email='owner@example.com',password='TestRent!2026')
        cls.other_owner=User.objects.create_user(username='other_owner',email='other@example.com',password='TestRent!2026')
        cls.admin=User.objects.create_superuser(username='demo_admin',email='admin@example.com',password='TestRent!2026')
        for u in (cls.owner,cls.other_owner): Profile.objects.create(user=u,role='owner')
        cls.v=Vehicle.objects.create(owner=cls.owner,name='Owner car',kind='car',brand='Test',model='A',registration='OWN-1',daily_rate=1000,description='Test vehicle')
        cls.other_v=Vehicle.objects.create(owner=cls.other_owner,name='Other owner car',kind='car',brand='Test',model='B',registration='OWN-2',daily_rate=1000,description='Test vehicle')
    def registration(self,role='owner',email='new@example.com',**extra):
        return {'role':role,'email':email,'password1':'FreshPassword!0926','password2':'FreshPassword!0926',**extra}
    def vehicle_data(self,registration='OWN-3',**extra):
        return {'name':'New car','kind':'car','brand':'Test','model':'C','registration':registration,'fuel':'Petrol','seats':4,'transmission':'Manual','daily_rate':'1000','description':'Test vehicle',**extra}
    def test_owner_registration_and_email_login(self):
        response=self.client.post(reverse('register'),self.registration(email='New@example.com',is_staff='1',is_superuser='1'))
        self.assertEqual(response.status_code,302)
        u=User.objects.get(email='new@example.com'); self.assertEqual(u.profile.role,'owner'); self.assertFalse(u.is_staff); self.assertFalse(u.is_superuser)
        self.client.logout(); self.assertTrue(self.client.login(username='NEW@example.com',password='FreshPassword!0926'))
        self.assertRedirects(self.client.get(reverse('account_home')),reverse('owner_dashboard'))
    def test_customer_registration_and_email_login(self):
        self.assertEqual(self.client.post(reverse('register'),self.registration(role='customer')).status_code,302)
        self.client.logout(); self.assertTrue(self.client.login(username='new@example.com',password='FreshPassword!0926'))
        self.assertRedirects(self.client.get(reverse('account_home')),reverse('fleet'))
    def test_duplicate_email(self):
        response=self.client.post(reverse('register'),self.registration(email='CUSTOMER@example.com'))
        self.assertEqual(response.status_code,200); self.assertIn('email',response.context['form'].errors)
        with self.assertRaises(IntegrityError),transaction.atomic(): User.objects.create_user(username='duplicate',email='CUSTOMER@example.com')
    def test_cannot_register_as_admin(self):
        response=self.client.post(reverse('register'),self.registration(role='admin'))
        self.assertEqual(response.status_code,200); self.assertFalse(User.objects.filter(email='new@example.com').exists())
    def test_login_page_accepts_email(self):
        response=self.client.post(reverse('login'),{'username':'OWNER@example.com','password':'TestRent!2026'})
        self.assertRedirects(response,reverse('account_home'),target_status_code=302)
        self.assertEqual(int(self.client.session['_auth_user_id']),self.owner.pk)
    def test_legacy_username_login(self):
        self.assertTrue(self.client.login(username='demo_admin',password='TestRent!2026'))
        self.assertRedirects(self.client.get(reverse('account_home')),reverse('dashboard'))
    def test_admin_can_create_owner_without_switching_session(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(reverse('add_account'),self.registration()),reverse('customers'))
        self.assertEqual(User.objects.get(email='new@example.com').profile.role,'owner')
        self.assertEqual(int(self.client.session['_auth_user_id']),self.admin.pk)
    def test_customer_cannot_access_owner_or_account_creation(self):
        self.client.force_login(self.customer)
        for url in ('owner_dashboard','owner_add_vehicle'):
            self.assertEqual(self.client.get(reverse(url)).status_code,403)
        self.assertEqual(self.client.post(reverse('add_account'),self.registration()).status_code,302)
        self.assertFalse(User.objects.filter(email='new@example.com').exists())
    def test_owner_submission_cannot_publish_or_set_other_owner(self):
        self.client.force_login(self.owner)
        response=self.client.post(reverse('owner_add_vehicle'),self.vehicle_data(is_active='on',owner=self.other_owner.pk))
        self.assertRedirects(response,reverse('owner_dashboard'))
        v=Vehicle.objects.get(registration='OWN-3'); self.assertEqual(v.owner,self.owner); self.assertFalse(v.is_active)
        self.client.logout(); self.assertEqual(self.client.get(reverse('vehicle_detail',args=[v.pk])).status_code,404)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(reverse('edit_vehicle',args=[v.pk]),self.vehicle_data(is_active='on')),reverse('manage_vehicles'))
        v.refresh_from_db(); self.assertTrue(v.is_active); self.assertEqual(v.owner,self.owner)
    def test_owner_isolation_and_customer_access(self):
        self.client.force_login(self.owner)
        response=self.client.get(reverse('owner_dashboard')); self.assertEqual(list(response.context['vehicles']),[self.v])
        url=reverse('owner_edit_vehicle',args=[self.other_v.pk]); self.assertEqual(self.client.get(url).status_code,404); self.assertEqual(self.client.post(url,self.vehicle_data()).status_code,404)
        self.assertEqual(self.client.get(reverse('book',args=[self.v.pk])).status_code,403)
        self.assertEqual(self.client.get(reverse('my_bookings')).status_code,403)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code,302)
    def test_owner_edit_unpublishes_and_preserves_booking(self):
        start=timezone.localdate()+timedelta(days=2)
        b=create_booking(self.customer,self.v.pk,start,start)
        other=create_booking(self.customer,self.other_v.pk,start,start)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(reverse('owner_edit_vehicle',args=[self.v.pk]),self.vehicle_data(registration=self.v.registration,is_active='on')),reverse('owner_dashboard'))
        self.v.refresh_from_db(); self.assertFalse(self.v.is_active)
        response=self.client.get(reverse('owner_dashboard')); self.assertEqual(list(response.context['bookings']),[b]); self.assertTrue(Booking.objects.filter(pk=other.pk).exists())

    def photo_upload(self, color='#167d72', filename='owner-car.png'):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        photo = BytesIO()
        Image.new('RGB', (32, 24), color).save(photo, format='PNG')
        data = photo.getvalue()
        return SimpleUploadedFile(filename, data, content_type='image/png'), data

    def test_owner_uploaded_photo_appears_in_dashboard_and_public_card(self):
        from .models import VehiclePhoto
        self.client.force_login(self.owner)
        form_page = self.client.get(reverse('owner_add_vehicle'))
        self.assertContains(form_page, 'enctype="multipart/form-data"')
        self.assertContains(form_page, 'name="photo"')
        upload, data = self.photo_upload()
        response = self.client.post(reverse('owner_add_vehicle'), self.vehicle_data(photo=upload))
        self.assertRedirects(response, reverse('owner_dashboard'))
        v = Vehicle.objects.get(registration='OWN-3')
        saved = VehiclePhoto.objects.get(vehicle=v)
        self.assertEqual(bytes(saved.data), data)
        self.assertEqual(saved.content_type, 'image/png')
        self.assertFalse(v.image)  # No dependency on an uploaded file path.
        url = reverse('vehicle_photo', args=[v.pk])
        src = f'src="{url}"'
        self.assertContains(self.client.get(reverse('owner_dashboard')), src)
        self.assertEqual(self.client.get(url).content, data)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.assertNotContains(self.client.get(reverse('fleet')), src)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('manage_vehicles')), src)
        self.assertEqual(self.client.get(url).content, data)
        response = self.client.post(reverse('edit_vehicle', args=[v.pk]), self.vehicle_data(is_active='on'))
        self.assertRedirects(response, reverse('manage_vehicles'))
        v.refresh_from_db()
        self.assertTrue(v.is_active)
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=v).data), data)
        self.client.logout()
        self.assertContains(self.client.get(reverse('fleet')), src)
        self.assertContains(self.client.get(reverse('vehicle_detail', args=[v.pk])), src)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(response.content, data)

    def test_owner_can_replace_photo_and_edit_without_losing_it(self):
        from .models import VehiclePhoto
        self.client.force_login(self.owner)
        url = reverse('owner_edit_vehicle', args=[self.v.pk])
        upload, first = self.photo_upload()
        self.assertRedirects(self.client.post(url,self.vehicle_data(registration=self.v.registration, photo=upload)),reverse('owner_dashboard'))
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=self.v).data), first)
        self.assertRedirects(self.client.post(url,self.vehicle_data(registration=self.v.registration)),reverse('owner_dashboard'))
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=self.v).data), first)
        upload, second = self.photo_upload(color='red')
        self.assertRedirects(self.client.post(url,self.vehicle_data(registration=self.v.registration, photo=upload)),reverse('owner_dashboard'))
        self.assertNotEqual(first, second)
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=self.v).data), second)
        self.assertEqual(VehiclePhoto.objects.filter(vehicle=self.v).count(), 1)

    def test_invalid_photo_is_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_login(self.owner)
        response = self.client.post(reverse('owner_add_vehicle'),self.vehicle_data(photo=SimpleUploadedFile('fake.png',b'not an image',content_type='image/png')))
        self.assertEqual(response.status_code,200)
        self.assertIn('photo', response.context['form'].errors)
        self.assertFalse(Vehicle.objects.filter(registration='OWN-3').exists())

    def test_staff_upload_and_native_admin_preserve_photo(self):
        from .models import VehiclePhoto
        self.client.force_login(self.admin)
        upload, data = self.photo_upload()
        self.assertRedirects(self.client.post(reverse('add_vehicle'),self.vehicle_data(photo=upload,is_active='on')),reverse('manage_vehicles'))
        v = Vehicle.objects.get(registration='OWN-3')
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=v).data),data)
        url = reverse('admin:rentals_vehicle_change', args=[v.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        upload, replacement = self.photo_upload(color='blue')
        response = self.client.post(url,self.vehicle_data(photo=upload,is_active='on',_save='Save'))
        self.assertEqual(response.status_code,302)
        self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=v).data),replacement)

    def test_legacy_photo_import(self):
        from importlib import import_module
        from tempfile import TemporaryDirectory
        from django.apps import apps
        from django.core.files.base import ContentFile
        from types import SimpleNamespace
        from django.test import override_settings
        from .models import VehiclePhoto
        _, data = self.photo_upload()
        with TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            self.v.image.save('legacy.png', ContentFile(data))
            Vehicle.objects.filter(pk=self.other_v.pk).update(image='vehicles/missing.png')
            importer = import_module('rentals.migrations.0004_vehicle_photo').import_existing_photos
            importer(apps, SimpleNamespace(connection=SimpleNamespace(alias='default')))
            self.assertEqual(bytes(VehiclePhoto.objects.get(vehicle=self.v).data), data)
            self.assertFalse(VehiclePhoto.objects.filter(vehicle=self.other_v).exists())
            self.assertTrue(self.v.image.storage.exists(self.v.image.name))
