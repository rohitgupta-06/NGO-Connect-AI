from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.utils import timezone

from accounts.decorators import ngo_manager_required
from donations.models import Donation
from deliveries.models import DeliveryAssignment, DeliveryTracking
from notifications.models import Notification
from ai_services.utils import evaluate_ngo_match
from .models import NGOProfile, NGORequirement
from .forms import NGORequirementForm, DonationRejectForm


@ngo_manager_required
def available_donations(request):
    """
    Feed of all pending food donations available for NGOs to accept.
    Evaluates AI matching recommendations based on proximity, category, and capacity.
    """
    ngo_profile = request.user.ngo_profile

    # Filter query parameters
    category = request.GET.get('category', '')
    urgency = request.GET.get('urgency', '')
    max_dist = request.GET.get('max_distance', '')

    donations_qs = Donation.objects.filter(
        status=Donation.STATUS_PENDING
    ).select_related('donor').prefetch_related('images')

    if category:
        donations_qs = donations_qs.filter(category=category)
    if urgency:
        donations_qs = donations_qs.filter(urgency=urgency)

    # Attach AI match evaluations
    matched_donations = []
    for d in donations_qs:
        match_info = evaluate_ngo_match(d, ngo_profile)

        # Distance filter
        if max_dist:
            try:
                if (
                    match_info['distance_km'] is not None
                    and match_info['distance_km'] > float(max_dist)
                ):
                    continue
            except ValueError:
                pass

        matched_donations.append({
            'donation': d,
            'match_score': match_info['match_score'],
            'distance_km': match_info['distance_km'],
            'has_distance': match_info['distance_km'] is not None,
            'reasoning': match_info['reasoning'],
            'is_recommended': match_info['is_recommended'],
        })

    # Sort by match score descending
    matched_donations.sort(key=lambda x: x['match_score'], reverse=True)

    return render(request, 'ngos/available_donations.html', {
        'matched_donations': matched_donations,
        'ngo_profile': ngo_profile,
        'selected_category': category,
        'selected_urgency': urgency,
        'selected_dist': max_dist,
        'categories': Donation.FOOD_CATEGORY_CHOICES,
        'urgency_choices': Donation.URGENCY_CHOICES,
    })


@ngo_manager_required
def accept_donation(request, pk):
    """
    Allows an NGO Manager to accept a pending food donation.
    Transitions donation status to 'accepted' and locks it to this NGO.
    """
    donation = get_object_or_404(Donation, pk=pk)
    ngo_profile = request.user.ngo_profile

    if donation.status != Donation.STATUS_PENDING:
        messages.error(request, f"This donation has already been {donation.get_status_display().lower()}.")
        return redirect('ngos:available_donations')

    if request.method == 'POST':
        with transaction.atomic():
            donation.accepted_by_ngo = ngo_profile
            donation.status = Donation.STATUS_ACCEPTED
            donation.save()

            # Notify donor
            Notification.objects.create(
                user=donation.donor,
                title="Donation Accepted!",
                message=(
                    f"Great news! Your donation '{donation.food_name}' was accepted by "
                    f"'{ngo_profile.organization_name}'. They are preparing employee pickup."
                ),
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/donations/{donation.id}/"
            )

            # Notify NGO manager
            Notification.objects.create(
                user=request.user,
                title="Donation Accepted",
                message=f"You accepted '{donation.food_name}'. Please assign a staff member for pickup.",
                notification_type=Notification.TYPE_INFO,
                link=f"/employees/assign/{donation.id}/"
            )

        messages.success(
            request,
            f"You have accepted the donation '{donation.food_name}'. Please assign an employee to collect it."
        )
        return redirect('employees:assign_delivery', donation_id=donation.id)

    # Render confirmation screen
    match_info = evaluate_ngo_match(donation, ngo_profile)
    return render(request, 'ngos/accept_confirmation.html', {
        'donation': donation,
        'ngo_profile': ngo_profile,
        'match_info': match_info,
    })


@ngo_manager_required
def reject_donation(request, pk):
    """
    Allows an NGO Manager to decline a donation with an explicit reason.
    """
    donation = get_object_or_404(Donation, pk=pk)

    if request.method == 'POST':
        form = DonationRejectForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data['reason']
            with transaction.atomic():
                donation.status = Donation.STATUS_REJECTED
                donation.rejection_reason = f"Declined by {request.user.ngo_profile.organization_name}: {reason}"
                donation.save()

                Notification.objects.create(
                    user=donation.donor,
                    title="Donation Declined",
                    message=(
                        f"Your donation '{donation.food_name}' was declined by "
                        f"{request.user.ngo_profile.organization_name}. Reason: {reason}"
                    ),
                    notification_type=Notification.TYPE_WARNING,
                    link=f"/donations/{donation.id}/"
                )

            messages.info(request, f"Donation '{donation.food_name}' was marked as declined.")
            return redirect('ngos:available_donations')
    else:
        form = DonationRejectForm()

    return render(request, 'ngos/reject_donation.html', {
        'donation': donation,
        'form': form,
    })


@ngo_manager_required
def accepted_donations(request):
    """
    Lists all donations currently accepted by this NGO.
    Categorized into:
    - Pending Staff Assignment
    - In Transit / Active Pickup
    - Successfully Delivered
    """
    ngo_profile = request.user.ngo_profile
    all_accepted = Donation.objects.filter(
        accepted_by_ngo=ngo_profile
    ).select_related('donor', 'delivery_assignment', 'delivery_assignment__employee').order_by('-updated_at')

    status_tab = request.GET.get('tab', 'unassigned')

    unassigned_list = [d for d in all_accepted if d.status == Donation.STATUS_ACCEPTED and not hasattr(d, 'delivery_assignment')]
    active_transit_list = [d for d in all_accepted if d.status in [
        Donation.STATUS_ASSIGNED,
        Donation.STATUS_PICKUP_IN_PROGRESS,
        Donation.STATUS_PICKED_UP,
        Donation.STATUS_OUT_FOR_DELIVERY,
    ]]
    delivered_list = [d for d in all_accepted if d.status in [
        Donation.STATUS_DELIVERED,
        Donation.STATUS_COMPLETED,
    ]]

    if status_tab == 'transit':
        donations = active_transit_list
    elif status_tab == 'delivered':
        donations = delivered_list
    else:
        donations = unassigned_list

    return render(request, 'ngos/accepted_donations.html', {
        'donations': donations,
        'status_tab': status_tab,
        'unassigned_count': len(unassigned_list),
        'transit_count': len(active_transit_list),
        'delivered_count': len(delivered_list),
    })


@ngo_manager_required
def delivery_monitoring(request):
    """
    Live monitoring screen for all ongoing deliveries.
    Shows employee assignments, current status, and route overview.
    """
    ngo_profile = request.user.ngo_profile

    active_assignments = DeliveryAssignment.objects.filter(
        donation__accepted_by_ngo=ngo_profile,
        is_active=True
    ).exclude(
        status__in=['delivered', 'cancelled']
    ).select_related('donation', 'employee', 'employee__user')

    return render(request, 'ngos/delivery_monitoring.html', {
        'assignments': active_assignments,
        'ngo_profile': ngo_profile,
    })


@ngo_manager_required
def manage_requirements(request):
    """
    Allows the NGO Manager to configure categories, minimums, maximums, and demand urgency.
    """
    ngo_profile = request.user.ngo_profile
    requirements = ngo_profile.requirements.all()

    if request.method == 'POST':
        form = NGORequirementForm(request.POST)
        if form.is_valid():
            req = form.save(commit=False)
            req.ngo = ngo_profile
            req.save()
            messages.success(request, f"New requirement for '{req.get_food_category_display()}' added successfully.")
            return redirect('ngos:manage_requirements')
    else:
        form = NGORequirementForm()

    return render(request, 'ngos/manage_requirements.html', {
        'requirements': requirements,
        'form': form,
        'ngo_profile': ngo_profile,
    })


@ngo_manager_required
def delete_requirement(request, pk):
    """Deletes an active NGO requirement entry."""
    req = get_object_or_404(NGORequirement, pk=pk, ngo=request.user.ngo_profile)
    req.delete()
    messages.info(request, "Requirement removed.")
    return redirect('ngos:manage_requirements')
