import random
import hashlib
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from donations.models import Donation
from employees.models import EmployeeProfile


class DeliveryAssignment(models.Model):
    """
    Delivery task assigned to an NGO Employee for collecting food
    from a donor and delivering it to the NGO premises.
    Enforces the rule: One active assignment per donation at a time.
    """
    STATUS_ASSIGNED = 'assigned'
    STATUS_ACCEPTED = 'accepted'
    STATUS_PICKUP_IN_PROGRESS = 'pickup_in_progress'
    STATUS_PICKED_UP = 'picked_up'
    STATUS_OUT_FOR_DELIVERY = 'out_for_delivery'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_ASSIGNED, 'Assigned to Employee'),
        (STATUS_ACCEPTED, 'Accepted by Employee'),
        (STATUS_PICKUP_IN_PROGRESS, 'On the way to Donor'),
        (STATUS_PICKED_UP, 'Food Collected from Donor'),
        (STATUS_OUT_FOR_DELIVERY, 'In Transit to NGO'),
        (STATUS_DELIVERED, 'Delivered to NGO'),
        (STATUS_CANCELLED, 'Assignment Cancelled'),
    ]

    donation = models.OneToOneField(
        Donation,
        on_delete=models.CASCADE,
        related_name='delivery_assignment',
        help_text="One donation has exactly one delivery assignment"
    )
    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.CASCADE,
        related_name='assignments'
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_assignments'
    )

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_ASSIGNED)
    pickup_notes = models.TextField(blank=True, help_text="Notes recorded during collection")
    delivery_notes = models.TextField(blank=True, help_text="Notes recorded upon handover")

    assigned_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(
        default=True,
        help_text="Flag to mark active vs archived/completed assignments"
    )

    class Meta:
        ordering = ['-assigned_at']

    def __str__(self):
        return f"Assignment #{self.id} - {self.donation.food_name} -> {self.employee.user.get_full_name() or self.employee.user.username}"


class DeliveryTracking(models.Model):
    """
    Timestamped tracking breadcrumb / log for complete delivery progress audit.
    Records every status milestone with optional geo coordinates.
    """
    assignment = models.ForeignKey(
        DeliveryAssignment,
        on_delete=models.CASCADE,
        related_name='tracking_logs'
    )
    status = models.CharField(max_length=40)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    location_note = models.CharField(max_length=255, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"Tracking #{self.id}: {self.status} at {self.timestamp.strftime('%Y-%m-%d %H:%M')}"


class DeliveryOTP(models.Model):
    """
    Two-step secure OTP verification system:
    1. Pickup OTP: Verified when Employee collects food from Donor.
    2. Delivery OTP: Verified when Employee hands over food to NGO Manager/Receiver.

    Security features:
    - Random 6-digit code.
    - Stored as a secure SHA-256 hash.
    - Expiry limit (default 30 mins).
    - Max attempts limit (default 5) to prevent brute force attacks.
    - Timestamped verification records.
    """
    OTP_TYPE_PICKUP = 'pickup'
    OTP_TYPE_DELIVERY = 'delivery'

    OTP_TYPE_CHOICES = [
        (OTP_TYPE_PICKUP, 'Pickup OTP (Donor -> Employee)'),
        (OTP_TYPE_DELIVERY, 'Delivery OTP (NGO -> Employee)'),
    ]

    assignment = models.ForeignKey(
        DeliveryAssignment,
        on_delete=models.CASCADE,
        related_name='otps'
    )
    otp_type = models.CharField(max_length=15, choices=OTP_TYPE_CHOICES)
    otp_hash = models.CharField(max_length=128, help_text="SHA-256 hash of the generated OTP")
    recipient_code = models.CharField(max_length=10, blank=True, help_text="Stored temporarily to display only to authorized party (Donor for pickup, NGO for delivery).")
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=5)
    is_verified = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        status = "Verified" if self.is_verified else "Pending"
        return f"{self.get_otp_type_display()} for Assignment #{self.assignment.id} [{status}]"

    @staticmethod
    def hash_code(plain_otp: str) -> str:
        """Helper to generate a secure SHA-256 hash of the OTP string."""
        return hashlib.sha256(plain_otp.strip().encode('utf-8')).hexdigest()

    @classmethod
    def create_for_assignment(cls, assignment, otp_type: str, expiry_minutes: int = 30):
        """
        Creates a new OTP record with a randomly generated 6-digit number.
        Returns the tuple: (DeliveryOTP instance, plain_otp string).
        The plain OTP is returned only once to display/send to the authorized party.
        """
        plain_otp = f"{random.randint(100000, 999999)}"
        expires_at = timezone.now() + timedelta(minutes=expiry_minutes)

        otp_instance = cls.objects.create(
            assignment=assignment,
            otp_type=otp_type,
            otp_hash=cls.hash_code(plain_otp),
            recipient_code=plain_otp,
            expires_at=expires_at,
        )
        return otp_instance, plain_otp

    def verify(self, entered_otp: str) -> tuple[bool, str]:
        """
        Validates entered OTP string against the stored hash.
        Checks attempt limits, expiration, and prior verification.
        Returns: (is_success: bool, error_or_success_message: str)
        """
        if self.is_verified:
            return False, "This OTP has already been verified."

        if timezone.now() > self.expires_at:
            return False, "This OTP has expired. Please request a new OTP."

        if self.attempts >= self.max_attempts:
            return False, f"Maximum verification attempts ({self.max_attempts}) exceeded. Contact management."

        # Increment attempt counter
        self.attempts += 1

        if self.hash_code(entered_otp) == self.otp_hash:
            self.is_verified = True
            self.verified_at = timezone.now()
            self.recipient_code = ""  # Clear recipient display code upon successful verification
            self.save(update_fields=['attempts', 'is_verified', 'verified_at', 'recipient_code'])
            return True, "OTP successfully verified!"
        else:
            self.save(update_fields=['attempts'])
            remaining = self.max_attempts - self.attempts
            return False, f"Incorrect OTP. {remaining} attempt(s) remaining."
