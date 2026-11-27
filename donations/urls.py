from django.urls import path
from . import views

app_name = 'donations'

urlpatterns = [
    path('create/', views.create_donation, name='create'),
    path('my-donations/', views.my_donations, name='my_donations'),
    path('<int:pk>/', views.donation_detail, name='detail'),
    path('<int:pk>/track/', views.track_delivery, name='track'),
    path('<int:pk>/cancel/', views.cancel_donation, name='cancel'),
    path('history/', views.donation_history, name='history'),
]
