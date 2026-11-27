"""
URL configuration for ngo_connect_ai project.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView


urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # Public pages
    path('', TemplateView.as_view(template_name='home.html'), name='home'),
    path('about/', TemplateView.as_view(template_name='about.html'), name='about'),
    path('how-it-works/', TemplateView.as_view(template_name='how_it_works.html'), name='how_it_works'),
    path('contact/', include('contact_messages.urls')),

    # App URLs
    path('accounts/', include('accounts.urls')),
    path('donations/', include('donations.urls')),
    path('ngos/', include('ngos.urls')),
    path('employees/', include('employees.urls')),
    path('deliveries/', include('deliveries.urls')),
    path('ai/', include('ai_services.urls')),
    path('notifications/', include('notifications.urls')),
    path('dashboard/', include('dashboard.urls')),
]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
