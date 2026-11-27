from django.urls import path
from . import views

app_name = 'ngos'

urlpatterns = [
    path('available/', views.available_donations, name='available_donations'),
    path('accept/<int:pk>/', views.accept_donation, name='accept_donation'),
    path('reject/<int:pk>/', views.reject_donation, name='reject_donation'),
    path('accepted/', views.accepted_donations, name='accepted_donations'),
    path('monitoring/', views.delivery_monitoring, name='delivery_monitoring'),
    path('requirements/', views.manage_requirements, name='manage_requirements'),
    path('requirements/delete/<int:pk>/', views.delete_requirement, name='delete_requirement'),
]
