from django.db import models
from django.contrib.auth.models import User


class Notification(models.Model):
    """
    In-app notification system for Donors, NGO Managers, and Employees.
    Notifies users about donation status changes, employee assignments,
    OTP generation, and completed deliveries.
    """
    TYPE_INFO = 'info'
    TYPE_SUCCESS = 'success'
    TYPE_WARNING = 'warning'
    TYPE_ASSIGNMENT = 'assignment'
    TYPE_DELIVERY = 'delivery'
    TYPE_OTP = 'otp'

    NOTIFICATION_TYPE_CHOICES = [
        (TYPE_INFO, 'Information'),
        (TYPE_SUCCESS, 'Success'),
        (TYPE_WARNING, 'Urgent / Warning'),
        (TYPE_ASSIGNMENT, 'Task Assignment'),
        (TYPE_DELIVERY, 'Delivery Progress'),
        (TYPE_OTP, 'OTP Alert'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE_CHOICES,
        default=TYPE_INFO
    )
    link = models.CharField(max_length=255, blank=True, help_text="Direct URL to related page")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title} [{'Read' if self.is_read else 'Unread'}]"
