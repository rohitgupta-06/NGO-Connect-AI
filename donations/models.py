from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from ngos.models import NGOProfile


class Donation(models.Model):
    """
    Main food donation record created by Donors.
    Tracks food details, safety deadlines, location, status, and assigned NGO.
    """
    # 10 Standard Donation Statuses as required
    STATUS_PENDING = 'pending'
    STATUS_ACCEPTED = 'accepted'
    STATUS_ASSIGNED = 'employee_assigned'
    STATUS_PICKUP_IN_PROGRESS = 'pickup_in_progress'
    STATUS_PICKED_UP = 'picked_up'
    STATUS_OUT_FOR_DELIVERY = 'out_for_delivery'
    STATUS_DELIVERED = 'delivered'
    STATUS_COMPLETED = 'completed'
    STATUS_REJECTED = 'rejected'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending Review'),
        (STATUS_ACCEPTED, 'Accepted by NGO'),
        (STATUS_ASSIGNED, 'Employee Assigned'),
        (STATUS_PICKUP_IN_PROGRESS, 'Pickup In Progress'),
        (STATUS_PICKED_UP, 'Picked Up'),
        (STATUS_OUT_FOR_DELIVERY, 'Out for Delivery'),
        (STATUS_DELIVERED, 'Delivered to NGO'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    FOOD_CATEGORY_CHOICES = [
        ('cooked', 'Cooked Meals (Rice, Curry, Roti, etc.)'),
        ('raw', 'Raw Groceries (Flour, Pulses, Rice)'),
        ('bakery', 'Bakery & Snacks (Bread, Buns, Biscuits)'),
        ('packaged', 'Packaged / Canned Food'),
        ('fruits_veg', 'Fresh Fruits & Vegetables'),
        ('dairy', 'Dairy Products (Milk, Paneer, Curd)'),
        ('beverages', 'Beverages & Juices'),
        ('other', 'Other Food Items'),
    ]

    UNIT_CHOICES = [
        ('kg', 'Kilograms (kg)'),
        ('servings', 'Number of Servings / Plates'),
        ('packets', 'Packets / Boxes'),
        ('liters', 'Liters (L)'),
    ]

    URGENCY_CHOICES = [
        ('low', 'Low (Safe for 24+ hours)'),
        ('medium', 'Medium (Safe for 12-24 hours)'),
        ('high', 'High (Urgent: Safe for 4-12 hours)'),
        ('critical', 'Critical (Urgent: Consume within 4 hours)'),
    ]

    donor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='donations')
    accepted_by_ngo = models.ForeignKey(
        NGOProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='accepted_donations'
    )

    food_name = models.CharField(max_length=200, help_text="e.g. 50 Plates Vegetable Biryani, 20 Loaves Bread")
    category = models.CharField(max_length=30, choices=FOOD_CATEGORY_CHOICES, default='cooked')
    quantity = models.FloatField(help_text="Numeric quantity amount")
    quantity_unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default='servings')
    servings_estimate = models.PositiveIntegerField(
        default=10,
        help_text="Estimated number of people who can be fed"
    )

    preparation_datetime = models.DateTimeField(
        help_text="When was this food prepared or packed?"
    )
    expiry_datetime = models.DateTimeField(
        help_text="Safe consumption deadline / perishable expiry"
    )
    storage_instructions = models.TextField(
        blank=True,
        help_text="e.g. Keep refrigerated, avoid direct sunlight, consume warm"
    )

    # Pickup Location Details
    pickup_address = models.TextField()
    pickup_city = models.CharField(max_length=100, default='Mumbai')
    pickup_state = models.CharField(max_length=100, default='Maharashtra')
    pickup_pincode = models.CharField(max_length=10)
    pickup_contact_name = models.CharField(max_length=150)
    pickup_contact_phone = models.CharField(max_length=15)
    pickup_latitude = models.FloatField(default=19.0760)
    pickup_longitude = models.FloatField(default=72.8777)

    # Status, Priority & Reasoning
    description = models.TextField(blank=True, help_text="Detailed description of food items")
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_PENDING)
    urgency = models.CharField(max_length=20, choices=URGENCY_CHOICES, default='medium')
    rejection_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.food_name} ({self.quantity} {self.quantity_unit}) - {self.get_status_display()}"

    @property
    def hours_until_expiry(self):
        """Calculate remaining hours until safe consumption deadline."""
        now = timezone.now()
        if self.expiry_datetime > now:
            delta = self.expiry_datetime - now
            return round(delta.total_seconds() / 3600, 1)
        return 0.0

    @property
    def is_expired(self):
        return timezone.now() >= self.expiry_datetime

    @property
    def is_active(self):
        """Active if not delivered, completed, rejected, or cancelled."""
        return self.status not in [self.STATUS_COMPLETED, self.STATUS_DELIVERED, self.STATUS_REJECTED, self.STATUS_CANCELLED]


class DonationImage(models.Model):
    """
    Food photos uploaded by donors for verification and AI inspection.
    """
    donation = models.ForeignKey(Donation, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='donations/%Y/%m/')
    caption = models.CharField(max_length=150, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for Donation #{self.donation.id} ({self.donation.food_name})"
