from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import transaction

from accounts.decorators import employee_required, ngo_manager_required
from donations.models import Donation
from notifications.models import Notification
from .models import DeliveryAssignment, DeliveryOTP, DeliveryTracking


@employee_required
def verify_pickup_otp(request, assignment_id):
    """
    Employee verifies the 6-digit Pickup OTP provided by the donor at collection.
    - Limits incorrect attempts (max 5).
    - Checks 30-min expiration.
    - Transitions donation status to 'picked_up' -> 'out_for_delivery'.
    - Logs tracking timestamp and notifies donor and NGO.
    """
    assignment = get_object_or_404(
        DeliveryAssignment.objects.select_related('donation', 'donation__donor', 'employee'),
        pk=assignment_id
    )

    # Task isolation security
    if assignment.employee.user != request.user:
        messages.error(request, "Access denied. You can only verify tasks assigned to you.")
        return redirect('employees:my_tasks')

    # Status check
    if assignment.status not in [DeliveryAssignment.STATUS_ACCEPTED, DeliveryAssignment.STATUS_PICKUP_IN_PROGRESS, DeliveryAssignment.STATUS_ASSIGNED]:
        messages.warning(request, f"This pickup is already in status: {assignment.get_status_display()}.")
        return redirect('employees:task_detail', pk=assignment.id)

    pickup_otp = assignment.otps.filter(
        otp_type=DeliveryOTP.OTP_TYPE_PICKUP
    ).first()

    if not pickup_otp:
        messages.error(request, "No Pickup OTP was generated for this assignment. Please contact management.")
        return redirect('employees:task_detail', pk=assignment.id)

    if request.method == 'POST':
        # Accept either single field or combined multi-digit inputs
        entered_otp = request.POST.get('entered_otp', '').strip()
        if not entered_otp:
            digits = [request.POST.get(f'otp_{i}', '') for i in range(1, 7)]
            entered_otp = "".join(digits).strip()

        if not entered_otp or len(entered_otp) != 6:
            messages.error(request, "Please enter a valid 6-digit OTP.")
            return render(request, 'deliveries/verify_pickup_otp.html', {
                'assignment': assignment,
                'donation': assignment.donation,
                'otp_record': pickup_otp,
            })

        is_success, msg = pickup_otp.verify(entered_otp)

        if not is_success:
            messages.error(request, msg)
            return render(request, 'deliveries/verify_pickup_otp.html', {
                'assignment': assignment,
                'donation': assignment.donation,
                'otp_record': pickup_otp,
            })

        # OTP Successful! Update state
        with transaction.atomic():
            now = timezone.now()
            donation = assignment.donation

            # Transition assignment & donation
            assignment.status = DeliveryAssignment.STATUS_OUT_FOR_DELIVERY
            assignment.picked_up_at = now
            assignment.save()

            donation.status = Donation.STATUS_OUT_FOR_DELIVERY
            donation.save()

            # Record tracking milestones
            DeliveryTracking.objects.create(
                assignment=assignment,
                status="Picked Up (OTP Verified)",
                location_note=f"Verified with donor {donation.pickup_contact_name} at {donation.pickup_address}"
            )
            DeliveryTracking.objects.create(
                assignment=assignment,
                status="Out for Delivery",
                location_note=f"In transit to {donation.accepted_by_ngo.organization_name}"
            )

            # Notify Donor
            Notification.objects.create(
                user=donation.donor,
                title="Food Picked Up Successfully",
                message=(
                    f"Your food donation '{donation.food_name}' was collected by "
                    f"{request.user.get_full_name()}. The parcel is now in transit to the NGO."
                ),
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/donations/{donation.id}/track/"
            )

            # Notify NGO Manager
            if donation.accepted_by_ngo:
                Notification.objects.create(
                    user=donation.accepted_by_ngo.user,
                    title="Food Collected by Staff",
                    message=(
                        f"Staff member {request.user.get_full_name()} verified pickup OTP for "
                        f"'{donation.food_name}' and is now en route to the NGO."
                    ),
                    notification_type=Notification.TYPE_INFO,
                    link=f"/donations/{donation.id}/track/"
                )

        messages.success(request, "Pickup OTP Verified! Parcel is marked as Picked Up & Out for Delivery.")
        return redirect('employees:task_detail', pk=assignment.id)

    return render(request, 'deliveries/verify_pickup_otp.html', {
        'assignment': assignment,
        'donation': assignment.donation,
        'otp_record': pickup_otp,
    })


@employee_required
def verify_delivery_otp(request, assignment_id):
    """
    Employee verifies the 6-digit Delivery OTP provided by the authorized NGO receiver.
    - Transitions donation status to 'delivered' and 'completed'.
    - Sets delivered_at timestamp.
    - Releases employee back to zero active tasks.
    - Dispatches final completion notices to donor and NGO.
    """
    assignment = get_object_or_404(
        DeliveryAssignment.objects.select_related('donation', 'donation__donor', 'donation__accepted_by_ngo', 'employee'),
        pk=assignment_id
    )

    # Task isolation security
    if assignment.employee.user != request.user:
        messages.error(request, "Access denied. You can only verify tasks assigned to you.")
        return redirect('employees:my_tasks')

    # Status check
    if assignment.status not in [DeliveryAssignment.STATUS_PICKED_UP, DeliveryAssignment.STATUS_OUT_FOR_DELIVERY]:
        messages.warning(request, f"This delivery cannot be completed in its current status: {assignment.get_status_display()}.")
        return redirect('employees:task_detail', pk=assignment.id)

    delivery_otp = assignment.otps.filter(
        otp_type=DeliveryOTP.OTP_TYPE_DELIVERY
    ).first()

    if not delivery_otp:
        messages.error(request, "No Delivery OTP found for this assignment.")
        return redirect('employees:task_detail', pk=assignment.id)

    if request.method == 'POST':
        entered_otp = request.POST.get('entered_otp', '').strip()
        if not entered_otp:
            digits = [request.POST.get(f'otp_{i}', '') for i in range(1, 7)]
            entered_otp = "".join(digits).strip()

        if not entered_otp or len(entered_otp) != 6:
            messages.error(request, "Please enter a valid 6-digit Delivery OTP.")
            return render(request, 'deliveries/verify_delivery_otp.html', {
                'assignment': assignment,
                'donation': assignment.donation,
                'otp_record': delivery_otp,
            })

        is_success, msg = delivery_otp.verify(entered_otp)

        if not is_success:
            messages.error(request, msg)
            return render(request, 'deliveries/verify_delivery_otp.html', {
                'assignment': assignment,
                'donation': assignment.donation,
                'otp_record': delivery_otp,
            })

        # OTP Successful! Handover completed
        with transaction.atomic():
            now = timezone.now()
            donation = assignment.donation

            # Transition assignment
            assignment.status = DeliveryAssignment.STATUS_DELIVERED
            assignment.delivered_at = now
            assignment.is_active = False
            assignment.save()

            # Transition donation
            donation.status = Donation.STATUS_DELIVERED
            donation.save()

            # Record tracking log
            DeliveryTracking.objects.create(
                assignment=assignment,
                status="Delivered to NGO (Delivery OTP Verified)",
                location_note=f"Handed over at {donation.accepted_by_ngo.organization_name}"
            )

            # Completion notification for Donor
            Notification.objects.create(
                user=donation.donor,
                title="Donation Completed & Delivered!",
                message=(
                    f"Hurray! Your food donation '{donation.food_name}' has been successfully "
                    f"delivered to '{donation.accepted_by_ngo.organization_name}'. "
                    f"Thank you for helping feed ~{donation.servings_estimate} people!"
                ),
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/donations/{donation.id}/"
            )

            # Completion notification for NGO Manager
            Notification.objects.create(
                user=donation.accepted_by_ngo.user,
                title="Donation Delivery Received",
                message=(
                    f"Delivery executive {request.user.get_full_name()} has completed delivery "
                    f"for '{donation.food_name}' ({donation.quantity} {donation.get_quantity_unit_display()})."
                ),
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/donations/{donation.id}/"
            )

            # Notification for Employee
            Notification.objects.create(
                user=request.user,
                title="Delivery Task Completed",
                message=f"You successfully completed delivery for '{donation.food_name}'. Great job!",
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/employees/tasks/{assignment.id}/"
            )

        messages.success(
            request,
            f"Delivery successfully completed! '{donation.food_name}' is received at {donation.accepted_by_ngo.organization_name}."
        )
        return redirect('employees:my_history')

    return render(request, 'deliveries/verify_delivery_otp.html', {
        'assignment': assignment,
        'donation': assignment.donation,
        'otp_record': delivery_otp,
    })


@ngo_manager_required
def view_delivery_otp_for_ngo(request, assignment_id):
    """
    Allows the authorized NGO manager to view the Delivery OTP code
    to share verbally with the arriving employee upon physical handover.
    """
    assignment = get_object_or_404(
        DeliveryAssignment.objects.select_related('donation', 'employee'),
        pk=assignment_id,
        donation__accepted_by_ngo=request.user.ngo_profile
    )

    delivery_otp = assignment.otps.filter(
        otp_type=DeliveryOTP.OTP_TYPE_DELIVERY
    ).first()

    return render(request, 'deliveries/ngo_delivery_otp_modal.html', {
        'assignment': assignment,
        'donation': assignment.donation,
        'delivery_otp': delivery_otp,
    })
