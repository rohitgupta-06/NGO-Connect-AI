from django.urls import path
from . import views

app_name = 'deliveries'

urlpatterns = [
    path('verify-pickup/<int:assignment_id>/', views.verify_pickup_otp, name='verify_pickup_otp'),
    path('verify-delivery/<int:assignment_id>/', views.verify_delivery_otp, name='verify_delivery_otp'),
    path('ngo-otp/<int:assignment_id>/', views.view_delivery_otp_for_ngo, name='view_ngo_delivery_otp'),
]
