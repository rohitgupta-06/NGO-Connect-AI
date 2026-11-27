from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum
from accounts.decorators import donor_required, ngo_manager_required, employee_required
from accounts.models import UserProfile
from donations.models import Donation
from deliveries.models import DeliveryAssignment


def index(request):
    """General dashboard router if user accesses /dashboard/ directly."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    return redirect('accounts:redirect_after_login')


@donor_required
def donor_overview(request):
    """
    Donor Dashboard Overview:
    Aggregates active donations, transit deliveries, total completed deliveries,
    estimated people fed, and recent donation activity.
    """
    user = request.user
    user_donations = Donation.objects.filter(donor=user)

    active_statuses = [
        Donation.STATUS_PENDING,
        Donation.STATUS_ACCEPTED,
        Donation.STATUS_ASSIGNED,
        Donation.STATUS_PICKUP_IN_PROGRESS,
        Donation.STATUS_PICKED_UP,
        Donation.STATUS_OUT_FOR_DELIVERY,
    ]

    transit_statuses = [
        Donation.STATUS_ASSIGNED,
        Donation.STATUS_PICKUP_IN_PROGRESS,
        Donation.STATUS_PICKED_UP,
        Donation.STATUS_OUT_FOR_DELIVERY,
    ]

    completed_statuses = [
        Donation.STATUS_DELIVERED,
        Donation.STATUS_COMPLETED,
    ]

    active_count = user_donations.filter(status__in=active_statuses).count()
    transit_count = user_donations.filter(status__in=transit_statuses).count()
    completed_count = user_donations.filter(status__in=completed_statuses).count()

    people_fed_agg = user_donations.filter(status__in=completed_statuses).aggregate(total=Sum('servings_estimate'))
    total_people_fed = people_fed_agg['total'] or 0

    recent_donations = user_donations.select_related('accepted_by_ngo').order_by('-created_at')[:6]

    return render(request, 'dashboard/donor_overview.html', {
        'donor_profile': getattr(user, 'donor_profile', None),
        'active_count': active_count,
        'transit_count': transit_count,
        'completed_count': completed_count,
        'total_people_fed': total_people_fed,
        'recent_donations': recent_donations,
    })


@ngo_manager_required
def ngo_overview(request):
    """
    NGO Manager Dashboard Overview:
    Live statistics on pending donations, accepted donations, active staff,
    in-transit deliveries, and quick-action incoming donations.
    """
    ngo_profile = getattr(request.user, 'ngo_profile', None)
    if ngo_profile is None:
        messages.error(
            request,
            "This account is not linked to an NGO profile. Please sign in with an NGO Manager account.",
        )
        if request.user.is_superuser:
            return redirect('/admin/')
        return redirect('home')

    pending_donations = Donation.objects.filter(status=Donation.STATUS_PENDING)
    available_count = pending_donations.count()

    accepted_donations_qs = Donation.objects.filter(accepted_by_ngo=ngo_profile)
    accepted_count = accepted_donations_qs.filter(status=Donation.STATUS_ACCEPTED).count()

    active_staff_count = ngo_profile.employees.filter(is_active=True).count()
    available_staff_count = ngo_profile.employees.filter(is_active=True, is_available=True).count()

    transit_count = DeliveryAssignment.objects.filter(
        donation__accepted_by_ngo=ngo_profile,
        is_active=True
    ).exclude(status__in=['delivered', 'cancelled']).count()

    # Recent pending donations available to accept
    recent_available = pending_donations.select_related('donor').order_by('-created_at')[:5]

    # Recent accepted donations
    recent_accepted = accepted_donations_qs.order_by('-updated_at')[:5]

    return render(request, 'dashboard/ngo_overview.html', {
        'ngo_profile': ngo_profile,
        'available_count': available_count,
        'accepted_count': accepted_count,
        'active_staff_count': active_staff_count,
        'available_staff_count': available_staff_count,
        'transit_count': transit_count,
        'recent_available': recent_available,
        'recent_accepted': recent_accepted,
    })


@employee_required
def employee_overview(request):
    """
    Employee Dashboard Overview:
    Live statistics on assigned tasks, pending pickups, completed deliveries,
    and direct quick links to active assignments (task isolation enforced).
    """
    employee = request.user.employee_profile

    assignments_qs = DeliveryAssignment.objects.filter(employee=employee, is_active=True)

    assigned_count = assignments_qs.exclude(status__in=['delivered', 'cancelled']).count()
    pending_pickups = assignments_qs.filter(status__in=['assigned', 'accepted', 'pickup_in_progress']).count()
    completed_count = DeliveryAssignment.objects.filter(employee=employee, status='delivered').count()

    recent_tasks = assignments_qs.select_related('donation', 'donation__donor').order_by('-assigned_at')[:5]

    return render(request, 'dashboard/employee_overview.html', {
        'employee_profile': employee,
        'assigned_count': assigned_count,
        'pending_pickups': pending_pickups,
        'completed_count': completed_count,
        'recent_tasks': recent_tasks,
    })
