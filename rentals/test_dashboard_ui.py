from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class DashboardUITests(TestCase):
    def test_public_shell_and_empty_fleet(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'dashboard-ui.css')
        self.assertContains(response, 'rw-sidebar')
        self.assertContains(response, 'No vehicles listed yet')
        self.assertNotContains(response, 'Toyota Innova Crysta')

    def test_admin_dashboard_uses_real_empty_counts(self):
        user = User.objects.create_user(username='ui_admin', password='TestPassword!26', is_staff=True)
        self.client.force_login(user)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['booking_total'], 0)
        self.assertContains(response, 'Booking breakdown')
        self.assertContains(response, 'max="1"')
        self.assertContains(response, 'No bookings yet.')
        self.assertContains(response, reverse('manage_vehicles'))
