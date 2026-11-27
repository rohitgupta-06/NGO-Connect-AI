from django.db import models
from django.contrib.auth.models import User


class NGOProfile(models.Model):
    """
    Profile for registered Non-Governmental Organizations (NGOs).
    Managed by the NGO Manager account.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='ngo_profile')
    organization_name = models.CharField(max_length=200, help_text="Official registered name of the NGO")
    registration_number = models.CharField(max_length=100, unique=True, help_text="Darpan / Trust / Society Reg. No.")
    contact_person = models.CharField(max_length=150, help_text="Manager / Coordinator name")
    phone = models.CharField(max_length=15)
    email = models.EmailField()
    address = models.TextField(help_text="NGO central office or food drop-off point")
    city = models.CharField(max_length=100, default='Mumbai')
    state = models.CharField(max_length=100, default='Maharashtra')
    pincode = models.CharField(max_length=10)
    latitude = models.FloatField(default=19.0760, help_text="Latitude for route and proximity matching")
    longitude = models.FloatField(default=72.8777, help_text="Longitude for route and proximity matching")
    capacity_kg_per_day = models.PositiveIntegerField(default=500, help_text="Daily food distribution capacity in KG")
    operating_hours = models.CharField(max_length=100, default="09:00 AM - 09:00 PM")
    is_verified = models.BooleanField(default=True, help_text="Admin verified NGO badge")
    logo = models.ImageField(upload_to='profiles/ngos/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "NGO Profile"
        verbose_name_plural = "NGO Profiles"

    def __str__(self):
        return f"{self.organization_name} ({self.city})"

    @property
    def active_employee_count(self):
        return self.employees.filter(is_active=True).count()

    @property
    def available_employee_count(self):
        return self.employees.filter(is_active=True, is_available=True).count()


class NGORequirement(models.Model):
    """
    Specific requirements and preferences posted by an NGO regarding
    what types of food donations they can accept, store, and distribute.
    """
    FOOD_CATEGORY_CHOICES = [
        ('all', 'All Categories Accepted'),
        ('cooked', 'Cooked Meals'),
        ('raw', 'Raw Groceries & Grains'),
        ('bakery', 'Bakery & Snacks'),
        ('packaged', 'Packaged & Canned Goods'),
        ('fruits_veg', 'Fresh Fruits & Vegetables'),
        ('dairy', 'Dairy Products'),
        ('beverages', 'Beverages & Juices'),
        ('other', 'Other Consumables'),
    ]

    URGENCY_LEVEL_CHOICES = [
        ('low', 'Low / Normal Demand'),
        ('medium', 'Moderate Demand'),
        ('high', 'High Demand'),
        ('critical', 'Urgent / Immediate Need'),
    ]

    ngo = models.ForeignKey(NGOProfile, on_delete=models.CASCADE, related_name='requirements')
    food_category = models.CharField(max_length=30, choices=FOOD_CATEGORY_CHOICES, default='all')
    min_quantity = models.FloatField(default=5.0, help_text="Minimum batch quantity in KG or Servings")
    max_quantity = models.FloatField(default=500.0, help_text="Maximum batch quantity in KG or Servings")
    urgency_level = models.CharField(max_length=20, choices=URGENCY_LEVEL_CHOICES, default='medium')
    notes = models.TextField(blank=True, help_text="E.g., Only vegetarian food, strictly no non-veg, dry items only")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.ngo.organization_name} - {self.get_food_category_display()} ({self.get_urgency_level_display()})"
