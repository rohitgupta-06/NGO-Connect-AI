from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Notification


class NotificationViewsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='notice_user', password='password123')
        self.other_user = User.objects.create_user(username='other_user', password='password123')
        self.own_notification = Notification.objects.create(
            user=self.user,
            title='Donation update',
            message='Your donation was accepted.',
            link='/donations/12/',
        )
        self.other_notification = Notification.objects.create(
            user=self.other_user,
            title='Private update',
            message='This belongs to another account.',
        )
        self.client.login(username='notice_user', password='password123')

    def test_list_shows_only_current_users_notifications(self):
        response = self.client.get(reverse('notifications:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Donation update')
        self.assertNotContains(response, 'Private update')
        self.assertEqual(response.context['unread_count'], 1)

    def test_open_marks_owned_notification_read_and_redirects_internal(self):
        response = self.client.post(
            reverse('notifications:open', args=[self.own_notification.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/donations/12/')
        self.own_notification.refresh_from_db()
        self.assertTrue(self.own_notification.is_read)

    def test_open_cannot_access_another_users_notification(self):
        response = self.client.post(
            reverse('notifications:open', args=[self.other_notification.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)

    def test_open_rejects_external_redirect_destination(self):
        notification = Notification.objects.create(
            user=self.user,
            title='Unsafe link',
            message='External links are not followed.',
            link='https://example.com/',
        )

        response = self.client.post(
            reverse('notifications:open', args=[notification.pk])
        )

        self.assertRedirects(response, reverse('notifications:list'))

    def test_mark_all_read_only_updates_current_users_rows(self):
        response = self.client.post(reverse('notifications:mark_all_read'))

        self.assertRedirects(response, reverse('notifications:list'))
        self.own_notification.refresh_from_db()
        self.other_notification.refresh_from_db()
        self.assertTrue(self.own_notification.is_read)
        self.assertFalse(self.other_notification.is_read)

# Create your tests here.
