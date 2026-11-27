from django.contrib import admin
from .models import DeliveryAssignment, DeliveryTracking, DeliveryOTP


class DeliveryTrackingInline(admin.TabularInline):
    model = DeliveryTracking
    extra = 0
    readonly_fields = ('status', 'latitude', 'longitude', 'location_note', 'timestamp')


class DeliveryOTPInline(admin.TabularInline):
    model = DeliveryOTP
    extra = 0
    readonly_fields = ('otp_type', 'otp_hash', 'attempts', 'max_attempts', 'is_verified', 'expires_at', 'verified_at')


@admin.register(DeliveryAssignment)
class DeliveryAssignmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'donation', 'employee', 'status', 'is_active', 'assigned_at', 'delivered_at')
    list_filter = ('status', 'is_active', 'assigned_at')
    search_fields = ('donation__food_name', 'employee__user__username', 'employee__employee_id')
    inlines = [DeliveryTrackingInline, DeliveryOTPInline]


@admin.register(DeliveryTracking)
class DeliveryTrackingAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'status', 'timestamp', 'location_note')
    list_filter = ('status', 'timestamp')


@admin.register(DeliveryOTP)
class DeliveryOTPAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'otp_type', 'is_verified', 'attempts', 'max_attempts', 'expires_at', 'verified_at')
    list_filter = ('otp_type', 'is_verified')
