from django.test import TestCase
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .forms import ProfileUpdateForm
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


class ProfilePhotoValidationTests(SimpleTestCase):
    def test_rejects_profile_photo_over_2mb(self):
        upload = UploadedFile(
            ContentFile(b''),
            name='large.jpg',
            content_type='image/jpeg',
            size=2 * 1024 * 1024 + 1,
        )
        form = ProfileUpdateForm()
        form.cleaned_data = {'profile_photo': upload}

        with self.assertRaisesMessage(
            ValidationError, 'Profile photo must be 2 MB or smaller.'):
            form.clean_profile_photo()
