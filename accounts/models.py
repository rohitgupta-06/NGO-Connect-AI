from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    """
    Core profile attached to standard Django User.
    Defines the role in the NGO Connect AI platform.
    """
    ROLE_DONOR = 'donor'
    ROLE_NGO_MANAGER = 'ngo_manager'
    ROLE_EMPLOYEE = 'employee'

    ROLE_CHOICES = [
        (ROLE_DONOR, 'Food Donor'),
        (ROLE_NGO_MANAGER, 'NGO Manager'),
        (ROLE_EMPLOYEE, 'NGO Employee'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_DONOR)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

    @property
    def is_donor(self):
        return self.role == self.ROLE_DONOR

    @property
    def is_ngo_manager(self):
        return self.role == self.ROLE_NGO_MANAGER

    @property
    def is_employee(self):
        return self.role == self.ROLE_EMPLOYEE


class DonorProfile(models.Model):
    """
    Specific profile details for Food Donors (Individuals, Restaurants, Caterers, etc.)
    """
    DONOR_TYPE_INDIVIDUAL = 'individual'
    DONOR_TYPE_RESTAURANT = 'restaurant'
    DONOR_TYPE_CATERER = 'caterer'
    DONOR_TYPE_CORPORATE = 'corporate'
    DONOR_TYPE_OTHER = 'other'

    DONOR_TYPE_CHOICES = [
        (DONOR_TYPE_INDIVIDUAL, 'Individual / Household'),
        (DONOR_TYPE_RESTAURANT, 'Restaurant / Cafe'),
        (DONOR_TYPE_CATERER, 'Caterer / Banquet'),
        (DONOR_TYPE_CORPORATE, 'Corporate / Office Cafeteria'),
        (DONOR_TYPE_OTHER, 'Other Organization'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='donor_profile')
    donor_type = models.CharField(max_length=20, choices=DONOR_TYPE_CHOICES, default=DONOR_TYPE_INDIVIDUAL)
    organization_name = models.CharField(max_length=150, blank=True, help_text="Restaurant or business name if applicable")
    phone = models.CharField(max_length=15)
    address = models.TextField(help_text="Primary pickup address")
    city = models.CharField(max_length=100, default='Mumbai')
    state = models.CharField(max_length=100, default='Maharashtra')
    pincode = models.CharField(max_length=10)
    latitude = models.FloatField(default=19.0760, help_text="Latitude for map and proximity matching")
    longitude = models.FloatField(default=72.8777, help_text="Longitude for map and proximity matching")
    avatar = models.ImageField(upload_to='profiles/donors/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        display_name = self.organization_name if self.organization_name else self.user.get_full_name() or self.user.username
        return f"Donor: {display_name} ({self.city})"
