from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile


class NGODashboardTests(TestCase):
    def test_manager_without_ngo_profile_is_redirected_instead_of_erroring(self):
        user = get_user_model().objects.create_user(
            username='manager_without_ngo',
            password='test-password-123',
        )
        UserProfile.objects.create(user=user, role=UserProfile.ROLE_NGO_MANAGER)
        self.client.force_login(user)

        response = self.client.get(reverse('dashboard:ngo_overview'))

        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)
        self.assertTrue(
            any(
                'This account is not linked to an NGO profile.'
                in str(message)
                for message in response.wsgi_request._messages
            )
        )

    def test_superuser_without_ngo_profile_is_redirected_to_admin(self):
        user = get_user_model().objects.create_superuser(
            username='admin_without_ngo',
            email='admin@example.com',
            password='test-password-123',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('dashboard:ngo_overview'))

        self.assertRedirects(response, '/admin/', fetch_redirect_response=False)
