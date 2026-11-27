from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.index, name='index'),
    path('donor/', views.donor_overview, name='donor_overview'),
    path('ngo/', views.ngo_overview, name='ngo_overview'),
    path('employee/', views.employee_overview, name='employee_overview'),
]
