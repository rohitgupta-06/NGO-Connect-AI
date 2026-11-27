from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('redirect/', views.redirect_after_login, name='redirect_after_login'),

    # Registration
    path('register/', views.register_choice_view, name='register'),
    path('register/donor/', views.register_donor_view, name='register_donor'),
    path('register/ngo/', views.register_ngo_view, name='register_ngo'),

    # Profile & Security
    path('profile/', views.profile_view, name='profile'),
    path('change-password/', views.change_password_view, name='change_password'),
]
