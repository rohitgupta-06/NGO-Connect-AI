from django.contrib import admin
from .models import NGOProfile, NGORequirement


class NGORequirementInline(admin.TabularInline):
    model = NGORequirement
    extra = 1


@admin.register(NGOProfile)
class NGOProfileAdmin(admin.ModelAdmin):
    list_display = ('organization_name', 'registration_number', 'contact_person', 'city', 'capacity_kg_per_day', 'is_verified')
    list_filter = ('is_verified', 'city', 'state')
    search_fields = ('organization_name', 'registration_number', 'contact_person', 'email', 'phone')
    inlines = [NGORequirementInline]


@admin.register(NGORequirement)
class NGORequirementAdmin(admin.ModelAdmin):
    list_display = ('ngo', 'food_category', 'min_quantity', 'max_quantity', 'urgency_level', 'is_active')
    list_filter = ('food_category', 'urgency_level', 'is_active')
    search_fields = ('ngo__organization_name', 'notes')
