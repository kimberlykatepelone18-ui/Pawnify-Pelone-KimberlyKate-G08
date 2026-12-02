from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .forms import ProfileUpdateForm
from .models import User

PASSWORD = 'TestPass123!'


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


class AccountTests(TestCase):
    def reg_data(self, **overrides):
        data = {'first_name': 'Test', 'last_name': 'User', 'username': 'newuser',
                'email': 'new@example.com', 'contact_number': '09171234567',
                'password1': PASSWORD, 'password2': PASSWORD}
        data.update(overrides)
        return data

    def test_register_valid_creates_customer_with_hashed_password(self):
        response = self.client.post(reverse('register'), self.reg_data())
        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(username='newuser')
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_duplicate_email_rejected(self):
        User.objects.create_user('existing', 'dup@example.com', PASSWORD)
        response = self.client.post(reverse('register'), self.reg_data(email='DUP@example.com'))
        self.assertContains(response, 'already registered')
        self.assertEqual(User.objects.filter(email__iexact='dup@example.com').count(), 1)

    def test_register_password_mismatch_rejected(self):
        response = self.client.post(reverse('register'), self.reg_data(password2='Different123!'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_login_invalid_credentials_shows_error(self):
        response = self.client.post(reverse('login'), {'username': 'nobody', 'password': 'wrong'})
        self.assertContains(response, 'Invalid username or password.')

    def test_customer_cannot_open_admin_dashboard(self):
        User.objects.create_user('cust', 'cust@example.com', PASSWORD, role=User.Role.CUSTOMER)
        self.client.login(username='cust', password=PASSWORD)
        response = self.client.get(reverse('admin_dashboard'))
        self.assertRedirects(response, reverse('customer_dashboard'))

    def test_profile_requires_login(self):
        url = reverse('profile')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_profile_edit_rejects_another_users_email(self):
        User.objects.create_user('first', 'first@example.com', PASSWORD)
        User.objects.create_user('second', 'second@example.com', PASSWORD)
        self.client.login(username='second', password=PASSWORD)
        response = self.client.post(reverse('edit_profile'), {
            'first_name': 'S', 'last_name': 'T', 'email': 'first@example.com',
            'contact_number': '', 'address': ''})
        self.assertContains(response, 'already used by another account')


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
