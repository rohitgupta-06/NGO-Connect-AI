from django.contrib import admin
from .models import EmployeeProfile


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'employee_id', 'ngo', 'phone', 'vehicle_type', 'is_available', 'is_active')
    list_filter = ('is_available', 'is_active', 'vehicle_type', 'ngo')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'employee_id', 'phone')
