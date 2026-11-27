from django.urls import path
from . import views

app_name = 'ai_services'

urlpatterns = [
    path('insights/', views.ai_insights_view, name='insights'),
    path('api/generate-description/', views.api_generate_description, name='api_generate_description'),
    path('api/priority-check/', views.api_priority_check, name='api_priority_check'),
]
