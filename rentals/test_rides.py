from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch, MagicMock
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Ride, RideFleet, Booking, Vehicle, Profile
from .ride_rules import approximate_route, fare_for
from .ride_services import RideError, set_fleet, remove_fleet, sign_quote, request_ride, update_ride, available_fleet
from .services import create_booking, BookingError

class RideTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer=User.objects.create_user('ride-customer',email='ride-customer@example.invalid',password='TestPass!123')
        cls.other=User.objects.create_user('ride-other',email='ride-other@example.invalid',password='TestPass!123')
        cls.driver=User.objects.create_user('ride-driver',email='ride-driver@example.invalid',password='TestPass!123')
        cls.other_driver=User.objects.create_user('ride-driver2',email='ride-driver2@example.invalid',password='TestPass!123')
        cls.admin=User.objects.create_superuser('ride-admin',email='ride-admin@example.invalid',password='TestPass!123')
        for user in (cls.driver,cls.other_driver): Profile.objects.create(user=user,role='owner')
        cls.vehicle=Vehicle.objects.create(owner=cls.driver,name='Test cab',kind='car',brand='Demo',model='A',registration='RIDE-1',daily_rate=1000,description='Test',seats=5)
        cls.vehicle2=Vehicle.objects.create(owner=cls.other_driver,name='Another cab',kind='car',brand='Demo',model='A',registration='RIDE-2',daily_rate=1200,description='Test',seats=5)
    def setUp(self):
        self.a=(Decimal('18.520400'),Decimal('73.856700')); self.b=(Decimal('18.528900'),Decimal('73.874400'))
        self.data={'pickup':'Pickup test','destination':'Drop test','pickup_lat':self.a[0],'pickup_lng':self.a[1],'destination_lat':self.b[0],'destination_lng':self.b[1]}
    def enroll(self): return set_fleet(self.driver,self.vehicle.pk,*self.a,True)
    def token(self,user=None): return sign_quote(user or self.customer,self.data,approximate_route(self.a,self.b))
    def book(self): self.enroll(); return request_ride(self.customer,self.token(),'car')
    def test_quote_and_fare_render(self):
        self.enroll(); self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('ride_home')).status_code,200)
        response=self.client.post(reverse('ride_home'),self.data)
        self.assertContains(response,'Request Car'); self.assertContains(response,'straight-line'); self.assertContains(response,'ride-map-data')
        token=response.context['token']; res=self.client.post(reverse('ride_request'),{'token':token,'kind':'car','fare':'1'})
        ride=Ride.objects.get(); self.assertRedirects(res,reverse('ride_detail',args=[ride.pk])); self.assertEqual(ride.fare,fare_for('car',ride.distance_km,ride.duration_min))
    def test_lifecycle(self):
        ride=self.book()
        with self.assertRaises(RideError): update_ride(self.driver,ride.pk,'completed')
        with self.assertRaises(RideError): update_ride(self.customer,ride.pk,'accepted')
        for state in ('accepted','arrived','in_progress','completed'): update_ride(self.driver,ride.pk,state)
        ride.refresh_from_db(); self.assertEqual(ride.status,'completed')
        self.assertEqual(len(available_fleet(self.a,'car')),1)
    def test_nearest_driver_and_busy_exclusion(self):
        self.enroll(); set_fleet(self.other_driver,self.vehicle2.pk,18.540000,73.870000,True)
        ride=request_ride(self.customer,self.token(),'car'); self.assertEqual(ride.vehicle_id,self.vehicle.pk)
        another=request_ride(self.other,self.token(self.other),'car'); self.assertEqual(another.vehicle_id,self.vehicle2.pk)
        with self.assertRaises(RideError): request_ride(self.customer,self.token(),'car')
        self.assertFalse(available_fleet(self.a,'car'))
    def test_cancellation_and_decline(self):
        ride=self.book(); update_ride(self.driver,ride.pk,'rejected'); ride=request_ride(self.customer,self.token(),'car'); update_ride(self.customer,ride.pk,'cancelled')
        self.assertEqual(len(available_fleet(self.a,'car')),1)
    def test_private_status_and_role_access(self):
        ride=self.book(); self.client.force_login(self.other)
        for name in ('ride_detail','ride_status'): self.assertEqual(self.client.get(reverse(name,args=[ride.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('ride_action',args=[ride.pk]),{'action':'cancelled'}).status_code,404)
        self.assertEqual(self.client.get(reverse('driver_dashboard')).status_code,403)
        self.assertEqual(self.client.get(reverse('ride_manage')).status_code,403)
        self.client.force_login(self.other_driver); self.assertEqual(self.client.get(reverse('driver_location',args=[self.vehicle.pk])).status_code,404); self.assertEqual(self.client.get(reverse('ride_home')).status_code,403)
    def test_poll_and_driver_location_privacy(self):
        ride=self.book(); self.client.force_login(self.customer); url=reverse('ride_status',args=[ride.pk])
        self.assertIsNone(self.client.get(url).json()['driver']); update_ride(self.driver,ride.pk,'accepted')
        self.assertEqual(self.client.get(url).json()['driver']['point'],list(map(float,self.a)))
        self.client.force_login(self.driver); self.assertEqual(self.client.get(reverse('driver_poll')).json()['active'],f'{ride.pk}:accepted')
        self.assertContains(self.client.get(reverse('driver_dashboard')),ride.reference)
        self.assertContains(self.client.get(reverse('driver_location',args=[self.vehicle.pk])),'Save availability')
        self.client.force_login(self.admin); self.assertContains(self.client.get(reverse('ride_manage')),ride.reference)
    def test_tampering_and_account_binding(self):
        self.enroll()
        with self.assertRaises(RideError): request_ride(self.customer,self.token()+'x','car')
        with self.assertRaises(RideError): request_ride(self.other,self.token(),'car')
        with self.assertRaises(RideError): request_ride(self.customer,self.token(),'truck')
        self.assertEqual(Ride.objects.count(),0)
    def test_existing_rental_blocks_enrollment(self):
        day=timezone.localdate()+timedelta(days=1); create_booking(self.customer,self.vehicle.pk,day,day)
        with self.assertRaises(RideError): self.enroll()
        with self.assertRaises(IntegrityError),transaction.atomic(): RideFleet.objects.create(vehicle=self.vehicle,online=True,latitude=self.a[0],longitude=self.a[1])
    def test_ride_mode_blocks_rental(self):
        self.enroll(); day=timezone.localdate()+timedelta(days=1)
        with self.assertRaises(BookingError): create_booking(self.customer,self.vehicle.pk,day,day)
        with self.assertRaises(IntegrityError),transaction.atomic(): Booking.objects.create(customer=self.customer,vehicle=self.vehicle,start_date=day,end_date=day,daily_rate=1,total_amount=1)
        self.assertEqual(self.client.get(reverse('vehicle_detail',args=[self.vehicle.pk])).status_code,404)
        self.assertNotContains(self.client.get(reverse('fleet')),self.vehicle.name)
        remove_fleet(self.driver,self.vehicle.pk); self.assertIsNotNone(create_booking(self.customer,self.vehicle.pk,day,day).pk)
    def test_active_ride_blocks_unenroll_and_archive(self):
        ride=self.book()
        with self.assertRaises(RideError): remove_fleet(self.driver,self.vehicle.pk)
        with self.assertRaises(IntegrityError),transaction.atomic(): RideFleet.objects.filter(vehicle=self.vehicle).delete()
        with self.assertRaises(IntegrityError),transaction.atomic(): Vehicle.objects.filter(pk=self.vehicle.pk).update(is_active=False)
        self.client.force_login(self.admin); self.client.post(reverse('remove_vehicle',args=[self.vehicle.pk])); self.vehicle.refresh_from_db(); self.assertTrue(self.vehicle.is_active)
        update_ride(self.customer,ride.pk,'cancelled'); self.client.post(reverse('remove_vehicle',args=[self.vehicle.pk])); self.vehicle.refresh_from_db(); self.assertFalse(self.vehicle.is_active); self.assertTrue(Ride.objects.filter(pk=ride.pk).exists())
    def test_freshness_approval_and_radius(self):
        item=self.enroll(); RideFleet.objects.filter(pk=item.pk).update(location_at=timezone.now()-timedelta(hours=3)); self.assertFalse(available_fleet(self.a))
        set_fleet(self.driver,self.vehicle.pk,19.9975,73.7898,True); self.assertFalse(available_fleet(self.a))
        self.enroll(); Vehicle.objects.filter(pk=self.vehicle.pk).update(is_active=False); self.assertFalse(available_fleet(self.a))
    def test_csrf_post_and_same_location(self):
        c=Client(enforce_csrf_checks=True); c.force_login(self.customer); self.assertEqual(c.post(reverse('ride_request'),{}).status_code,403)
        self.client.force_login(self.customer); self.assertEqual(self.client.get(reverse('ride_request')).status_code,405)
        d={**self.data,'destination_lat':self.a[0],'destination_lng':self.a[1]}; self.assertContains(self.client.post(reverse('ride_home'),d),'at least 100 metres')
    def test_database_unique_active_driver(self):
        ride=self.book()
        data={field:getattr(ride,field) for field in ('driver','vehicle','pickup','destination','pickup_lat','pickup_lng','destination_lat','destination_lng','distance_km','duration_min','route_source','geometry','fare')}
        with self.assertRaises(IntegrityError),transaction.atomic(): Ride.objects.create(customer=self.other,**data)
    @override_settings(ROADWISE_OSRM_URL='https://example.invalid')
    def test_online_route_mock_and_fallback(self):
        import json
        from .ride_routing import get_route
        cache.clear()
        fake=MagicMock(); fake.__enter__.return_value.read.return_value=json.dumps({'routes':[{'distance':2500,'duration':600,'geometry':{'coordinates':[[73.8567,18.5204],[73.8744,18.5289]]}}]}).encode()
        with patch('rentals.ride_routing._last',-1000),patch('rentals.ride_routing.urlopen',return_value=fake):
            result=get_route(self.a,self.b,True); self.assertEqual(result['source'],'road'); self.assertEqual(result['km'],2.5); self.assertEqual(result['minutes'],10)
        cache.clear()
        with patch('rentals.ride_routing._last',-1000),patch('rentals.ride_routing.urlopen',side_effect=OSError('offline')): self.assertEqual(get_route(self.a,self.b,True)['source'],'approx')
