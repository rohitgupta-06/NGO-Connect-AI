from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import DonorProfile, UserProfile
from ngos.models import NGOProfile


class RegistrationViewTests(TestCase):
    def test_donor_registration_creates_account_and_logs_user_in(self):
        response = self.client.post(
            reverse('accounts:register_donor'),
            {
                'username': 'new_donor',
                'email': 'donor@example.com',
                'first_name': 'New',
                'last_name': 'Donor',
                'password': 'donor-password-123',
                'confirm_password': 'donor-password-123',
                'donor_type': 'individual',
                'organization_name': '',
                'phone': '9876543210',
                'address': '10 Example Street',
                'city': 'Mumbai',
                'state': 'Maharashtra',
                'pincode': '400001',
            },
            follow=True,
        )

        user = User.objects.get(username='new_donor')
        self.assertEqual(response.redirect_chain[-1][0], reverse('dashboard:donor_overview'))
        self.assertEqual(user.profile.role, UserProfile.ROLE_DONOR)
        self.assertTrue(DonorProfile.objects.filter(user=user).exists())
        self.assertEqual(str(self.client.session['_auth_user_id']), str(user.pk))

    def test_ngo_registration_creates_account_and_logs_user_in(self):
        response = self.client.post(
            reverse('accounts:register_ngo'),
            {
                'username': 'new_ngo_manager',
                'email': 'manager@example.org',
                'password': 'ngo-password-123',
                'confirm_password': 'ngo-password-123',
                'organization_name': 'Example Community NGO',
                'registration_number': 'EXAMPLE-NGO-001',
                'contact_person': 'Example Manager',
                'phone': '9876543210',
                'address': '20 Community Road',
                'city': 'Mumbai',
                'state': 'Maharashtra',
                'pincode': '400002',
                'capacity_kg_per_day': '250',
                'operating_hours': '9 AM - 5 PM',
            },
            follow=True,
        )

        user = User.objects.get(username='new_ngo_manager')
        self.assertEqual(response.redirect_chain[-1][0], reverse('dashboard:ngo_overview'))
        self.assertEqual(user.profile.role, UserProfile.ROLE_NGO_MANAGER)
        self.assertTrue(NGOProfile.objects.filter(user=user).exists())
        self.assertEqual(str(self.client.session['_auth_user_id']), str(user.pk))
