import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

from accounts.models import UserProfile
from ngos.models import NGOProfile
from ngos.models import NGORequirement
from donations.models import Donation
from employees.models import EmployeeProfile
from deliveries.models import DeliveryAssignment
from ai_services.models import AIAnalysis
from ai_services.services import (
    generate_donation_description,
    analyze_food_priority,
    generate_ai_executive_report,
)
from ai_services.utils import (
    calculate_haversine_distance,
    evaluate_employee_assignment,
    evaluate_ngo_match,
)


class AIServicesTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Create NGO manager user
        self.ngo_user = User.objects.create_user(
            username='manager_ai',
            email='manager@feedngo.org',
            password='password123'
        )
        self.ngo_profile = UserProfile.objects.create(
            user=self.ngo_user,
            role='ngo_manager'
        )
        self.ngo = NGOProfile.objects.create(
            user=self.ngo_user,
            organization_name='Feed Forward Foundation',
            registration_number='REG-10101',
            contact_person='Anand Rao',
            phone='9876543210',
            email='contact@feedforward.org',
            address='Dadar West, Mumbai',
            city='Mumbai',
            pincode='400028',
            latitude=19.0178,
            longitude=72.8478,
            capacity_kg_per_day=500,
            is_verified=True
        )

        # Create Donor user
        self.donor_user = User.objects.create_user(
            username='donor_ai',
            email='donor@gmail.com',
            password='password123'
        )
        self.donor_profile = UserProfile.objects.create(
            user=self.donor_user,
            role='donor'
        )

    def test_generate_donation_description(self):
        desc = generate_donation_description(
            food_name="Veg Pulao and Dal",
            category="cooked",
            quantity=50.0,
            quantity_unit="servings",
            storage="Keep heated in thermal containers",
            dietary_notes="100% Pure Vegetarian, prepared today"
        )
        self.assertIn("Veg Pulao and Dal", desc)
        self.assertIn("50.0 servings", desc)
        self.assertIn("thermal containers", desc)
        self.assertIn("100% Pure Vegetarian", desc)
        self.assertIn("Estimated Impact", desc)
        self.assertNotIn("hygienic food-grade", desc.lower())

    def test_analyze_food_priority(self):
        now = timezone.now()
        prep_time = now - timedelta(hours=2)
        expiry_time = now + timedelta(hours=4)

        result = analyze_food_priority(
            food_name="Cooked Biryani",
            category="cooked",
            preparation_datetime=prep_time,
            expiry_datetime=expiry_time,
            storage_instructions="Store below 10°C"
        )

        self.assertIn('urgency_score', result)
        self.assertIn('urgency_tier', result)
        self.assertIn('hours_remaining', result)
        self.assertEqual(result['urgency_tier'], result['urgency_level'])
        self.assertIn('safety_disclaimer', result)
        self.assertIn('Human physical and sensory inspection is MANDATORY', result['safety_disclaimer'])
        self.assertIn('logistics_recommendations', result)

    def test_api_generate_description_ajax(self):
        self.client.login(username='donor_ai', password='password123')
        url = reverse('ai_services:api_generate_description')

        payload = {
            'food_name': 'Paneer Butter Masala',
            'category': 'cooked',
            'quantity': 25,
            'quantity_unit': 'servings',
            'storage_instructions': 'Refrigerate',
            'dietary_notes': 'Contains dairy'
        }

        response = self.client.post(
            url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertIn('Paneer Butter Masala', data.get('description'))

    def test_description_api_rejects_invalid_quantity(self):
        self.client.login(username='donor_ai', password='password123')
        response = self.client.post(
            reverse('ai_services:api_generate_description'),
            data=json.dumps({
                'food_name': 'Rice',
                'category': 'raw',
                'quantity': 'not-a-number',
                'quantity_unit': 'kg',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)

    def test_non_donor_cannot_generate_description(self):
        self.client.login(username='manager_ai', password='password123')
        response = self.client.post(
            reverse('ai_services:api_generate_description'),
            data=json.dumps({
                'food_name': 'Rice',
                'category': 'raw',
                'quantity': 5,
                'quantity_unit': 'kg',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 302)

    def test_api_priority_check_ajax(self):
        self.client.login(username='donor_ai', password='password123')
        url = reverse('ai_services:api_priority_check')

        now = timezone.now()
        payload = {
            'food_name': 'Fresh Milk & Paneer',
            'category': 'dairy',
            'preparation_datetime': (now - timedelta(hours=1)).isoformat(),
            'expiry_datetime': (now + timedelta(hours=5)).isoformat(),
            'storage_instructions': 'Cold chain required'
        }

        response = self.client.post(
            url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get('success'))
        self.assertIn('analysis', data)
        self.assertIn('urgency_score', data['analysis'])
        self.assertIn('safety_disclaimer', data['analysis'])

    def test_haversine_handles_zero_and_missing_coordinates(self):
        self.assertEqual(calculate_haversine_distance(0, 0, 0, 0), 0)
        self.assertIsNone(calculate_haversine_distance(None, 0, 0, 0))

    def test_employee_recommendation_requires_current_availability(self):
        donation = Donation(
            food_name='Meal boxes',
            quantity=10,
            servings_estimate=20,
            urgency='critical',
            pickup_latitude=self.ngo.latitude,
            pickup_longitude=self.ngo.longitude,
        )
        employee_user = User.objects.create_user(
            username='employee_ai',
            password='password123',
        )
        employee = EmployeeProfile.objects.create(
            user=employee_user,
            ngo=self.ngo,
            employee_id='EMP-AI-1',
            phone='9876543211',
            is_available=False,
            current_latitude=self.ngo.latitude,
            current_longitude=self.ngo.longitude,
        )

        recommendation = evaluate_employee_assignment(donation, employee)

        self.assertGreater(recommendation['suitability_score'], 0)
        self.assertFalse(recommendation['is_recommended'])
        self.assertIn('off-duty', recommendation['reasoning'])

    def test_ngo_match_uses_requirements_and_explains_score(self):
        donation = Donation.objects.create(
            donor=self.donor_user,
            food_name='Rice and dal',
            category='cooked',
            quantity=20,
            quantity_unit='kg',
            servings_estimate=30,
            preparation_datetime=timezone.now() - timedelta(hours=1),
            expiry_datetime=timezone.now() + timedelta(hours=6),
            pickup_address='Central Mumbai',
            pickup_pincode='400028',
            pickup_contact_name='Donor',
            pickup_contact_phone='9876543210',
            pickup_latitude=19.0178,
            pickup_longitude=72.8478,
            urgency='high',
        )
        NGORequirement.objects.create(
            ngo=self.ngo,
            food_category='cooked',
            min_quantity=5,
            max_quantity=25,
            urgency_level='medium',
        )

        match = evaluate_ngo_match(donation, self.ngo)

        self.assertGreaterEqual(match['match_score'], 60)
        self.assertTrue(match['is_recommended'])
        self.assertIn('requirement', match['reasoning'])
        self.assertIn('batch range', match['reasoning'])

    def test_donation_creation_persists_ai_analysis_and_ngo_suggestions(self):
        self.client.login(username='donor_ai', password='password123')
        now = timezone.localtime()
        response = self.client.post(
            reverse('donations:create'),
            data={
                'food_name': 'Vegetable Pulao',
                'category': 'cooked',
                'quantity': '20',
                'quantity_unit': 'kg',
                'servings_estimate': '30',
                'preparation_datetime': (now - timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M'),
                'expiry_datetime': (now + timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M'),
                'storage_instructions': 'Keep chilled',
                'description': 'Vegetarian meal',
                'pickup_address': 'Central Mumbai',
                'pickup_city': 'Mumbai',
                'pickup_state': 'Maharashtra',
                'pickup_pincode': '400028',
                'pickup_contact_name': 'Donor',
                'pickup_contact_phone': '9876543210',
                'pickup_latitude': '19.0178',
                'pickup_longitude': '72.8478',
            },
        )

        self.assertEqual(response.status_code, 302)
        donation = Donation.objects.get(food_name='Vegetable Pulao')
        analysis = AIAnalysis.objects.get(donation=donation)
        self.assertEqual(donation.urgency, analysis.predicted_urgency)
        self.assertIn('donor-estimated servings', analysis.generated_description)
        self.assertEqual(analysis.recommended_ngos_json[0]['ngo_id'], self.ngo.pk)
        detail_response = self.client.get(reverse('donations:detail', args=[donation.pk]))
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, 'Suggested NGOs')
        self.assertContains(detail_response, self.ngo.organization_name)

    def test_ai_insights_view(self):
        self.client.login(username='manager_ai', password='password123')
        url = reverse('ai_services:insights')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI Operational Intelligence &amp; Analytics")
        self.assertContains(response, "Seven-day baseline estimate")
        self.assertContains(response, "Important Notice")

    def test_generate_ai_executive_report(self):
        report = generate_ai_executive_report()
        self.assertIn('actuals', report)
        self.assertIn('predictions', report)
        self.assertIn('top_employees', report)
        self.assertIn('category_distribution', report)
        self.assertIn('model_confidence_pct', report['predictions'])
        self.assertFalse(report['predictions']['has_projection_basis'])
        self.assertEqual(report['actuals']['fulfillment_rate'], 0)
        self.assertIn('monthly_donation_trends', report['actuals'])
        self.assertIn('monthly_activity_trends', report['actuals'])
        self.assertEqual(
            report['actuals']['ngo_activity'][0]['organization_name'],
            self.ngo.organization_name,
        )

    def test_report_contains_scoped_historical_delivery_metrics(self):
        donation = Donation.objects.create(
            donor=self.donor_user,
            accepted_by_ngo=self.ngo,
            food_name='Delivered meal boxes',
            category='cooked',
            quantity=12,
            quantity_unit='kg',
            servings_estimate=24,
            preparation_datetime=timezone.now() - timedelta(hours=4),
            expiry_datetime=timezone.now() + timedelta(hours=4),
            pickup_address='Central Mumbai',
            pickup_pincode='400028',
            pickup_contact_name='Donor',
            pickup_contact_phone='9876543210',
            status=Donation.STATUS_DELIVERED,
        )
        employee_user = User.objects.create_user(
            username='employee_report',
            password='password123',
        )
        employee = EmployeeProfile.objects.create(
            user=employee_user,
            ngo=self.ngo,
            employee_id='EMP-REPORT-1',
            phone='9876543212',
        )
        DeliveryAssignment.objects.create(
            donation=donation,
            employee=employee,
            assigned_by=self.ngo_user,
            status=DeliveryAssignment.STATUS_DELIVERED,
            delivered_at=timezone.now(),
            is_active=False,
        )

        report = generate_ai_executive_report(ngo_profile=self.ngo)

        self.assertEqual(report['actuals']['total_donations'], 1)
        self.assertEqual(report['actuals']['completed_deliveries'], 1)
        self.assertEqual(report['actuals']['food_distributed']['donor_estimated_servings'], 24)
        self.assertEqual(report['actuals']['food_distributed']['quantity_kg'], 12)
        self.assertEqual(report['actuals']['top_employees'][0]['completed_deliveries'], 1)
        self.assertEqual(report['actuals']['monthly_activity_trends'][0]['deliveries'], 1)
        self.assertTrue(report['predictions']['has_projection_basis'])
