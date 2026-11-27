from django.db import models
from django.contrib.auth.models import User
from ngos.models import NGOProfile


class EmployeeProfile(models.Model):
    """
    Profile for an NGO Employee who handles pickup and delivery operations.
    Each employee account is created and managed by the corresponding NGO Manager.
    """
    VEHICLE_CHOICES = [
        ('bike', 'Motorcycle / Bike'),
        ('scooter', 'Scooter'),
        ('van', 'Delivery Van / Mini Truck'),
        ('auto', 'Three Wheeler / Auto'),
        ('car', 'Four Wheeler / Car'),
        ('foot', 'On Foot / Public Transit'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='employee_profile')
    ngo = models.ForeignKey(NGOProfile, on_delete=models.CASCADE, related_name='employees')
    employee_id = models.CharField(max_length=50, help_text="Internal NGO Employee/Volunteer ID")
    phone = models.CharField(max_length=15)
    address = models.TextField(blank=True)
    vehicle_type = models.CharField(max_length=20, choices=VEHICLE_CHOICES, default='bike')
    vehicle_number = models.CharField(max_length=30, blank=True, help_text="e.g. MH-01-AB-1234")
    is_available = models.BooleanField(default=True, help_text="Is the employee available for new pickup assignments?")
    is_active = models.BooleanField(default=True, help_text="Is this employee active in this NGO?")
    current_latitude = models.FloatField(default=19.0760, null=True, blank=True)
    current_longitude = models.FloatField(default=72.8777, null=True, blank=True)
    avatar = models.ImageField(upload_to='profiles/employees/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']
        verbose_name = "NGO Employee Profile"
        verbose_name_plural = "NGO Employee Profiles"
        unique_together = ('ngo', 'employee_id')

    def __str__(self):
        full_name = self.user.get_full_name() or self.user.username
        return f"{full_name} [{self.employee_id}] - {self.ngo.organization_name}"

    @property
    def active_tasks_count(self):
        return self.assignments.filter(is_active=True).exclude(
            status__in=['delivered', 'completed', 'cancelled']
        ).count()
