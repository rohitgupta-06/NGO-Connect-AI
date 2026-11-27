from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.decorators import donor_required
from .models import Donation, DonationImage
from .forms import DonationCreateForm
from ai_services.models import AIAnalysis
from ai_services.services import analyze_food_priority, generate_donation_description
from ai_services.utils import recommend_ngos_for_donation
from notifications.models import Notification
from deliveries.models import DeliveryTracking, DeliveryOTP


@donor_required
def create_donation(request):
    """
    Allows a registered Food Donor to create a new donation listing.
    Pre-fills pickup location and contact info from the donor's profile.
    Automatically assigns initial AI urgency analysis.
    """
    donor_profile = getattr(request.user, 'donor_profile', None)

    if request.method == 'POST':
        form = DonationCreateForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                donation = form.save(commit=False)
                donation.donor = request.user

                donation.status = Donation.STATUS_PENDING
                donation.save()

                priority = analyze_food_priority(
                    food_name=donation.food_name,
                    category=donation.category,
                    preparation_datetime=donation.preparation_datetime,
                    expiry_datetime=donation.expiry_datetime,
                    storage_instructions=donation.storage_instructions,
                )
                donation.urgency = priority['urgency_level']
                donation.save(update_fields=['urgency', 'updated_at'])

                generated_description = generate_donation_description(
                    food_name=donation.food_name,
                    category=donation.category,
                    quantity=donation.quantity,
                    quantity_unit=donation.quantity_unit,
                    storage=donation.storage_instructions,
                    dietary_notes=donation.description,
                    servings_estimate=donation.servings_estimate,
                )

                # Process uploaded images (multiple files supported)
                images = request.FILES.getlist('images')
                for img in images:
                    DonationImage.objects.create(donation=donation, image=img)

                AIAnalysis.objects.create(
                    donation=donation,
                    predicted_urgency=priority['urgency_level'],
                    urgency_score=priority['urgency_score'],
                    urgency_reasoning=priority['reasoning'],
                    recommended_ngos_json=recommend_ngos_for_donation(donation),
                    generated_description=generated_description,
                    safety_disclaimer=priority['safety_disclaimer'],
                )

                # Send confirmation notification to donor
                Notification.objects.create(
                    user=request.user,
                    title="Donation Listed Successfully",
                    message=f"Your food donation '{donation.food_name}' has been posted and is now visible to nearby NGOs.",
                    notification_type=Notification.TYPE_SUCCESS,
                    link=f"/donations/{donation.id}/"
                )

            messages.success(
                request,
                f"Thank you! Your donation '{donation.food_name}' was created successfully and is awaiting NGO acceptance."
            )
            return redirect('donations:detail', pk=donation.pk)
    else:
        # Pre-fill contact & address details from DonorProfile
        initial_data = {}
        if donor_profile:
            initial_data = {
                'pickup_contact_name': request.user.get_full_name() or request.user.username,
                'pickup_contact_phone': donor_profile.phone,
                'pickup_address': donor_profile.address,
                'pickup_city': donor_profile.city,
                'pickup_state': donor_profile.state,
                'pickup_pincode': donor_profile.pincode,
                'pickup_latitude': donor_profile.latitude,
                'pickup_longitude': donor_profile.longitude,
            }
        form = DonationCreateForm(initial=initial_data)

    return render(request, 'donations/create_donation.html', {
        'form': form,
        'donor_profile': donor_profile,
    })


@donor_required
def my_donations(request):
    """
    Displays all donations submitted by the logged-in donor.
    Supports filtering by tab: all, active, completed, cancelled.
    """
    status_filter = request.GET.get('status', 'all')
    donations_qs = Donation.objects.filter(donor=request.user).select_related('accepted_by_ngo')

    active_statuses = [
        Donation.STATUS_PENDING,
        Donation.STATUS_ACCEPTED,
        Donation.STATUS_ASSIGNED,
        Donation.STATUS_PICKUP_IN_PROGRESS,
        Donation.STATUS_PICKED_UP,
        Donation.STATUS_OUT_FOR_DELIVERY,
    ]

    completed_statuses = [
        Donation.STATUS_DELIVERED,
        Donation.STATUS_COMPLETED,
    ]

    cancelled_statuses = [
        Donation.STATUS_CANCELLED,
        Donation.STATUS_REJECTED,
    ]

    if status_filter == 'active':
        donations_qs = donations_qs.filter(status__in=active_statuses)
    elif status_filter == 'completed':
        donations_qs = donations_qs.filter(status__in=completed_statuses)
    elif status_filter == 'cancelled':
        donations_qs = donations_qs.filter(status__in=cancelled_statuses)

    counts = {
        'all': Donation.objects.filter(donor=request.user).count(),
        'active': Donation.objects.filter(donor=request.user, status__in=active_statuses).count(),
        'completed': Donation.objects.filter(donor=request.user, status__in=completed_statuses).count(),
        'cancelled': Donation.objects.filter(donor=request.user, status__in=cancelled_statuses).count(),
    }

    return render(request, 'donations/my_donations.html', {
        'donations': donations_qs,
        'status_filter': status_filter,
        'counts': counts,
    })


@login_required
def donation_detail(request, pk):
    """
    Comprehensive details page for a specific food donation.
    Accessible by:
    - The Donor who created it
    - The NGO Manager who accepted or is inspecting it
    - The Employee assigned to pick up/deliver it
    """
    donation = get_object_or_404(
        Donation.objects.select_related('donor', 'accepted_by_ngo', 'accepted_by_ngo__user').prefetch_related('images'),
        pk=pk
    )

    user = request.user
    user_profile = getattr(user, 'profile', None)

    # Permission check
    is_owner = (donation.donor == user)
    is_ngo_manager = (user_profile and user_profile.is_ngo_manager)
    is_assigned_employee = False

    assignment = getattr(donation, 'delivery_assignment', None)
    if assignment and assignment.employee.user == user:
        is_assigned_employee = True

    if not (is_owner or is_ngo_manager or is_assigned_employee or user.is_superuser):
        messages.error(request, "You do not have permission to view this donation.")
        return redirect('accounts:redirect_after_login')

    # Fetch active Pickup OTP if the donor is viewing and assignment is in progress
    pickup_otp = None
    if is_owner and assignment:
        pickup_otp = assignment.otps.filter(
            otp_type=DeliveryOTP.OTP_TYPE_PICKUP,
            is_verified=False
        ).first()

    return render(request, 'donations/donation_detail.html', {
        'donation': donation,
        'assignment': assignment,
        'pickup_otp': pickup_otp,
        'is_owner': is_owner,
        'is_ngo_manager': is_ngo_manager,
        'is_assigned_employee': is_assigned_employee,
    })


@login_required
def track_delivery(request, pk):
    """
    Live tracking view showing status milestones, interactive Leaflet map,
    and timestamped progress logs.
    """
    donation = get_object_or_404(
        Donation.objects.select_related('donor', 'accepted_by_ngo'),
        pk=pk
    )

    assignment = getattr(donation, 'delivery_assignment', None)
    tracking_logs = []
    pickup_otp = None

    if assignment:
        tracking_logs = assignment.tracking_logs.all()
        if donation.donor == request.user:
            pickup_otp = assignment.otps.filter(
                otp_type=DeliveryOTP.OTP_TYPE_PICKUP,
                is_verified=False
            ).first()

    return render(request, 'donations/track_delivery.html', {
        'donation': donation,
        'assignment': assignment,
        'tracking_logs': tracking_logs,
        'pickup_otp': pickup_otp,
    })


@donor_required
def cancel_donation(request, pk):
    """
    Allows a Donor to cancel their donation before it has been picked up.
    Can only cancel donations in 'pending' or 'accepted' status.
    """
    donation = get_object_or_404(Donation, pk=pk, donor=request.user)

    if donation.status in [Donation.STATUS_PICKED_UP, Donation.STATUS_OUT_FOR_DELIVERY, Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED]:
        messages.error(request, "This donation is already in transit or delivered and cannot be cancelled.")
        return redirect('donations:detail', pk=donation.pk)

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        with transaction.atomic():
            donation.status = Donation.STATUS_CANCELLED
            donation.rejection_reason = f"Cancelled by donor: {reason}" if reason else "Cancelled by donor"
            donation.save()

            # If an assignment existed, mark it inactive/cancelled
            assignment = getattr(donation, 'delivery_assignment', None)
            if assignment:
                assignment.status = 'cancelled'
                assignment.is_active = False
                assignment.save()

                DeliveryTracking.objects.create(
                    assignment=assignment,
                    status="Donation Cancelled by Donor",
                    location_note=reason
                )

                # Notify NGO
                if donation.accepted_by_ngo:
                    Notification.objects.create(
                        user=donation.accepted_by_ngo.user,
                        title="Donation Cancelled by Donor",
                        message=f"The donation '{donation.food_name}' was cancelled by the donor.",
                        notification_type=Notification.TYPE_WARNING
                    )

            Notification.objects.create(
                user=request.user,
                title="Donation Cancelled",
                message=f"Your donation '{donation.food_name}' has been cancelled.",
                notification_type=Notification.TYPE_INFO
            )

        messages.info(request, f"Donation '{donation.food_name}' has been cancelled.")
        return redirect('donations:my_donations')

    return render(request, 'donations/cancel_donation.html', {'donation': donation})


@donor_required
def donation_history(request):
    """
    Displays donor's completed and past donation history with impact metrics.
    """
    history_donations = Donation.objects.filter(
        donor=request.user,
        status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED, Donation.STATUS_CANCELLED, Donation.STATUS_REJECTED]
    ).select_related('accepted_by_ngo').order_by('-created_at')

    delivered_count = history_donations.filter(status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED]).count()
    total_meals = sum(d.servings_estimate for d in history_donations.filter(status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED]))

    return render(request, 'donations/donation_history.html', {
        'donations': history_donations,
        'delivered_count': delivered_count,
        'total_meals': total_meals,
    })
