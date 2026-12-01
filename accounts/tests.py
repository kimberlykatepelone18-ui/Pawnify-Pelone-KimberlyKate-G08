from django.test import TestCase
from django.urls import reverse

from .models import User


class AppraiserDashboardTests(TestCase):
    def test_dashboard_renders_appraisal_buttons(self):
        user = User.objects.create_user(
            username='appraiser',
            email='appraiser@example.com',
            password='test-password',
            role=User.Role.APPRAISER,
        )
        self.client.force_login(user)

        response = self.client.get(reverse('appraiser_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/items/new/"')
        self.assertContains(response, 'href="/items/"')
        self.assertContains(response, 'class="btn-sage"')
