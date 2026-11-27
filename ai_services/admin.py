from django.contrib import admin
from .models import AIAnalysis


@admin.register(AIAnalysis)
class AIAnalysisAdmin(admin.ModelAdmin):
    list_display = ('donation', 'predicted_urgency', 'urgency_score', 'created_at')
    list_filter = ('predicted_urgency', 'created_at')
    search_fields = ('donation__food_name', 'urgency_reasoning')
    readonly_fields = ('created_at', 'updated_at')
