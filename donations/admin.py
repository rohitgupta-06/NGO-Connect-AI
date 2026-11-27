from django.contrib import admin
from .models import Donation, DonationImage


class DonationImageInline(admin.TabularInline):
    model = DonationImage
    extra = 1


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('food_name', 'donor', 'category', 'quantity', 'quantity_unit', 'status', 'urgency', 'expiry_datetime', 'created_at')
    list_filter = ('status', 'category', 'urgency', 'pickup_city', 'created_at')
    search_fields = ('food_name', 'donor__username', 'pickup_contact_name', 'pickup_address')
    inlines = [DonationImageInline]
    date_hierarchy = 'created_at'


@admin.register(DonationImage)
class DonationImageAdmin(admin.ModelAdmin):
    list_display = ('donation', 'caption', 'uploaded_at')
