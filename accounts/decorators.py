from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from accounts.models import UserProfile


def role_required(*allowed_roles):
    """
    Decorator that checks whether the logged-in user possesses
    one of the allowed roles. Redirects to login or displays an access denied message.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in to access this page.")
                return redirect(f"/accounts/login/?next={request.path}")

            # Superusers always have unrestricted access
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # Check for role profile
            profile = getattr(request.user, 'profile', None)
            if not profile or profile.role not in allowed_roles:
                messages.error(request, "Access denied. You do not have permission to view this page.")
                return redirect('accounts:redirect_after_login')

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def donor_required(view_func):
    """Restricts view access exclusively to registered Food Donors."""
    return role_required(UserProfile.ROLE_DONOR)(view_func)


def ngo_manager_required(view_func):
    """Restricts view access exclusively to registered NGO Managers."""
    return role_required(UserProfile.ROLE_NGO_MANAGER)(view_func)


def employee_required(view_func):
    """Restricts view access exclusively to NGO Employees."""
    return role_required(UserProfile.ROLE_EMPLOYEE)(view_func)


def ngo_or_employee_required(view_func):
    """Allows either NGO Managers or NGO Employees."""
    return role_required(UserProfile.ROLE_NGO_MANAGER, UserProfile.ROLE_EMPLOYEE)(view_func)
