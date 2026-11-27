from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import (
    CustomLoginForm,
    DonorRegistrationForm,
    NGORegistrationForm,
    DonorProfileUpdateForm,
    NGOProfileUpdateForm,
)
from .models import UserProfile


def login_view(request):
    """
    Unified Login View for all 3 user roles:
    - Donors
    - NGO Managers
    - NGO Employees
    Supports login via Username OR Email.
    """
    if request.user.is_authenticated:
        return redirect('accounts:redirect_after_login')

    next_url = request.GET.get('next', '')

    if request.method == 'POST':
        form = CustomLoginForm(request.POST)
        if form.is_valid():
            login_input = form.cleaned_data['username'].strip()
            password = form.cleaned_data['password']

            # Check if login_input is an email address
            username_to_auth = login_input
            if '@' in login_input:
                user_match = User.objects.filter(email__iexact=login_input).first()
                if user_match:
                    username_to_auth = user_match.username

            user = authenticate(request, username=username_to_auth, password=password)

            if user is not None:
                if user.is_active:
                    login(request, user)
                    messages.success(
                        request,
                        f"Welcome back, {user.get_full_name() or user.username}!"
                    )
                    # Safe redirection to next or role-based dashboard
                    if next_url and next_url.startswith('/'):
                        return redirect(next_url)
                    return redirect('accounts:redirect_after_login')
                else:
                    messages.error(request, "Your account has been deactivated. Please contact support.")
            else:
                messages.error(request, "Invalid username/email or password. Please try again.")
    else:
        form = CustomLoginForm()

    return render(request, 'accounts/login.html', {
        'form': form,
        'next': next_url,
    })


def logout_view(request):
    """Logs out the user and redirects to the public home page."""
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect('home')


def register_choice_view(request):
    """Role selection hub for new registrations."""
    if request.user.is_authenticated:
        return redirect('accounts:redirect_after_login')
    return render(request, 'accounts/register.html')


def register_donor_view(request):
    """Registration view for Food Donors."""
    if request.user.is_authenticated:
        return redirect('accounts:redirect_after_login')

    if request.method == 'POST':
        form = DonorRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome to NGO Connect AI, {user.first_name}! Your Donor account has been created."
            )
            return redirect('accounts:redirect_after_login')
    else:
        form = DonorRegistrationForm()

    return render(request, 'accounts/register_donor.html', {'form': form})


def register_ngo_view(request):
    """Registration view for NGO Managers."""
    if request.user.is_authenticated:
        return redirect('accounts:redirect_after_login')

    if request.method == 'POST':
        form = NGORegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                "Congratulations! Your NGO Manager account has been registered successfully."
            )
            return redirect('accounts:redirect_after_login')
    else:
        form = NGORegistrationForm()

    return render(request, 'accounts/register_ngo.html', {'form': form})

@login_required
def redirect_after_login(request):
    """
    Central router that directs users to their respective role dashboards.
    - Donor -> /dashboard/donor/
    - NGO Manager -> /dashboard/ngo/
    - Employee -> /dashboard/employee/
    - Superuser / Staff -> /admin/ or /dashboard/
    """
    user = request.user

    if user.is_superuser:
        return redirect('/admin/')

    profile = getattr(user, 'profile', None)
    if not profile:
        # Fallback if profile wasn't created
        return redirect('home')

    if profile.role == UserProfile.ROLE_DONOR:
        return redirect('dashboard:donor_overview')
    elif profile.role == UserProfile.ROLE_NGO_MANAGER:
        return redirect('dashboard:ngo_overview')
    elif profile.role == UserProfile.ROLE_EMPLOYEE:
        return redirect('dashboard:employee_overview')

    return redirect('home')


@login_required
def profile_view(request):
    """View and update profile details based on active role."""
    user = request.user
    profile = getattr(user, 'profile', None)

    donor_form = None
    ngo_form = None

    if profile and profile.role == UserProfile.ROLE_DONOR:
        donor_profile = getattr(user, 'donor_profile', None)
        if request.method == 'POST':
            donor_form = DonorProfileUpdateForm(request.POST, request.FILES, instance=donor_profile)
            if donor_form.is_valid():
                donor_profile = donor_form.save(commit=False)
                user.first_name = donor_form.cleaned_data['first_name']
                user.last_name = donor_form.cleaned_data['last_name']
                user.email = donor_form.cleaned_data['email']
                user.save()
                donor_profile.save()
                messages.success(request, "Your profile has been updated successfully.")
                return redirect('accounts:profile')
        else:
            initial_data = {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
            }
            donor_form = DonorProfileUpdateForm(instance=donor_profile, initial=initial_data)

    elif profile and profile.role == UserProfile.ROLE_NGO_MANAGER:
        ngo_profile = getattr(user, 'ngo_profile', None)
        if request.method == 'POST':
            ngo_form = NGOProfileUpdateForm(request.POST, request.FILES, instance=ngo_profile)
            if ngo_form.is_valid():
                ngo_form.save()
                messages.success(request, "NGO Profile updated successfully.")
                return redirect('accounts:profile')
        else:
            ngo_form = NGOProfileUpdateForm(instance=ngo_profile)

    return render(request, 'accounts/profile.html', {
        'donor_form': donor_form,
        'ngo_form': ngo_form,
        'profile': profile,
    })


@login_required
def change_password_view(request):
    """Allows authenticated users to change their password safely."""
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Keep the user logged in
            messages.success(request, "Your password has been changed successfully!")
            return redirect('accounts:profile')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/change_password.html', {'form': form})
