from django.contrib import admin
from .models import UserProfile, DonorProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'created_at')
    list_filter = ('role', 'created_at')
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')


@admin.register(DonorProfile)
class DonorProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'organization_name', 'donor_type', 'city', 'phone', 'created_at')
    list_filter = ('donor_type', 'city', 'state')
    search_fields = ('user__username', 'organization_name', 'phone', 'city')
