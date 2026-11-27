from django.test import TestCase
from django.urls import reverse

from .models import ContactMessage


class ContactPageTests(TestCase):
    def test_contact_page_renders_form(self):
        response = self.client.get(reverse('contact'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="name"')
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="message"')

    def test_valid_contact_submission_is_saved_and_redirects(self):
        response = self.client.post(
            reverse('contact'),
            {
                'name': 'Demo Visitor',
                'email': 'visitor@example.com',
                'message': 'I would like to learn more about the platform.',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain, [(reverse('contact'), 302)])
        self.assertContains(response, 'Your message was submitted successfully.')
        self.assertTrue(
            ContactMessage.objects.filter(
                name='Demo Visitor',
                email='visitor@example.com',
                message='I would like to learn more about the platform.',
            ).exists()
        )
        self.assertContains(response, 'Email is not sent.')

    def test_invalid_contact_submission_renders_validation_errors(self):
        response = self.client.post(
            reverse('contact'),
            {
                'name': 'Demo Visitor',
                'email': 'not-an-email',
                'message': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, 'Enter a valid email address.')
