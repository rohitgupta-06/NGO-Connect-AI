from django.urls import path
from . import views

app_name = 'employees'

urlpatterns = [
    # NGO Manager Management Routes
    path('', views.employee_list, name='employee_list'),
    path('add/', views.add_employee, name='add_employee'),
    path('edit/<int:pk>/', views.edit_employee, name='edit_employee'),
    path('toggle-status/<int:pk>/', views.toggle_employee_status, name='toggle_status'),
    path('toggle-availability/<int:pk>/', views.toggle_employee_availability, name='toggle_availability'),
    path('assign/<int:donation_id>/', views.assign_delivery, name='assign_delivery'),

    # Employee Self-Service & Tasks (Task Isolation Enforced)
    path('my-tasks/', views.my_tasks, name='my_tasks'),
    path('tasks/<int:pk>/', views.task_detail, name='task_detail'),
    path('tasks/<int:pk>/accept/', views.accept_task, name='accept_task'),
    path('tasks/<int:pk>/start-pickup/', views.start_pickup, name='start_pickup'),
    path('history/', views.my_history, name='my_history'),
    path('toggle-my-duty/', views.toggle_my_availability, name='toggle_my_duty'),
]
