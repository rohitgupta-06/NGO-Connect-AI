from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.db import transaction

from accounts.decorators import ngo_manager_required, employee_required
from donations.models import Donation
from deliveries.models import DeliveryAssignment, DeliveryTracking, DeliveryOTP
from notifications.models import Notification
from .models import EmployeeProfile
from .forms import EmployeeCreateForm, EmployeeUpdateForm


# ============================================================================
# NGO MANAGER SECTION: Employee Staff Management
# ============================================================================

@ngo_manager_required
def employee_list(request):
    """
    Displays all employees and delivery volunteers registered under the NGO.
    Shows active task counts, vehicle types, and availability status.
    """
    ngo_profile = request.user.ngo_profile
    employees = ngo_profile.employees.select_related('user').all()

    return render(request, 'employees/employee_list.html', {
        'employees': employees,
        'ngo_profile': ngo_profile,
    })


@ngo_manager_required
def add_employee(request):
    """
    Allows the NGO Manager to register a new employee or delivery volunteer.
    Auto-creates login credentials and links to the NGO.
    """
    ngo_profile = request.user.ngo_profile

    if request.method == 'POST':
        form = EmployeeCreateForm(request.POST, ngo_profile=ngo_profile)
        if form.is_valid():
            employee = form.save()
            messages.success(
                request,
                f"Employee account '{employee.user.get_full_name() or employee.user.username}' "
                f"[{employee.employee_id}] created successfully! They can now log in."
            )
            return redirect('employees:employee_list')
    else:
        # Suggest an employee ID (e.g. EMP-01, EMP-02...)
        existing_count = ngo_profile.employees.count() + 1
        suggested_id = f"EMP-{existing_count:02d}"
        form = EmployeeCreateForm(ngo_profile=ngo_profile, initial={'employee_id': suggested_id})

    return render(request, 'employees/add_employee.html', {
        'form': form,
        'ngo_profile': ngo_profile,
    })


@ngo_manager_required
def edit_employee(request, pk):
    """
    Allows the NGO Manager to update an employee's profile and contact details.
    """
    employee = get_object_or_404(EmployeeProfile, pk=pk, ngo=request.user.ngo_profile)

    if request.method == 'POST':
        form = EmployeeUpdateForm(request.POST, instance=employee)
        if form.is_valid():
            with transaction.atomic():
                employee = form.save()
                employee.user.first_name = form.cleaned_data['first_name']
                employee.user.last_name = form.cleaned_data['last_name']
                employee.user.email = form.cleaned_data['email']
                employee.user.is_active = form.cleaned_data['is_active']
                employee.user.save()
                employee.save()

            messages.success(request, f"Employee records for {employee.user.get_full_name()} updated.")
            return redirect('employees:employee_list')
    else:
        initial_data = {
            'first_name': employee.user.first_name,
            'last_name': employee.user.last_name,
            'email': employee.user.email,
        }
        form = EmployeeUpdateForm(instance=employee, initial=initial_data)

    return render(request, 'employees/edit_employee.html', {
        'form': form,
        'employee': employee,
    })


@ngo_manager_required
def toggle_employee_status(request, pk):
    """Toggles active/deactivated state of an employee account."""
    employee = get_object_or_404(EmployeeProfile, pk=pk, ngo=request.user.ngo_profile)
    employee.is_active = not employee.is_active
    employee.user.is_active = employee.is_active
    employee.user.save()
    employee.save()

    status_str = "activated" if employee.is_active else "deactivated"
    messages.info(request, f"Employee {employee.user.username} has been {status_str}.")
    return redirect('employees:employee_list')


@ngo_manager_required
def toggle_employee_availability(request, pk):
    """Toggles on-duty/off-duty availability of an employee."""
    employee = get_object_or_404(EmployeeProfile, pk=pk, ngo=request.user.ngo_profile)
    employee.is_available = not employee.is_available
    employee.save()

    status_str = "Available on duty" if employee.is_available else "Off duty / Busy"
    messages.info(request, f"{employee.user.get_full_name()} is now marked as {status_str}.")
    return redirect('employees:employee_list')


@ngo_manager_required
def assign_delivery(request, donation_id):
    """
    Smart Employee Assignment View (AI-Assisted):
    - Ranks NGO employees by availability, proximity, workload, and vehicle suitability.
    - Prevents duplicate active assignments on the same donation.
    - Generates separate Pickup OTP and Delivery OTP upon confirmation.
    - Transitions donation status to 'employee_assigned'.
    - Dispatches instant notifications to employee and donor.
    """
    donation = get_object_or_404(Donation, pk=donation_id, accepted_by_ngo=request.user.ngo_profile)
    ngo_profile = request.user.ngo_profile

    # Prevent duplicate active assignment
    existing_assignment = getattr(donation, 'delivery_assignment', None)
    if existing_assignment and existing_assignment.is_active and existing_assignment.status not in ['cancelled']:
        messages.warning(
            request,
            f"This donation already has an active assignment with {existing_assignment.employee.user.get_full_name()}."
        )
        return redirect('donations:track', pk=donation.pk)

    if request.method == 'POST':
        employee_id_input = request.POST.get('employee_id')
        pickup_notes = request.POST.get('pickup_notes', '').strip()

        selected_employee = get_object_or_404(
            EmployeeProfile,
            id=employee_id_input,
            ngo=ngo_profile,
            is_active=True
        )
        if not selected_employee.is_available:
            messages.error(request, "Select an active employee who is currently available.")
            return redirect('employees:assign_delivery', donation_id=donation.pk)

        with transaction.atomic():
            # If a previous cancelled/inactive assignment existed, clean it up
            DeliveryAssignment.objects.filter(donation=donation).delete()

            assignment = DeliveryAssignment.objects.create(
                donation=donation,
                employee=selected_employee,
                assigned_by=request.user,
                status=DeliveryAssignment.STATUS_ASSIGNED,
                pickup_notes=pickup_notes,
                is_active=True
            )

            # Generate two separate secure OTPs
            pickup_otp, plain_pickup_otp = DeliveryOTP.create_for_assignment(
                assignment=assignment,
                otp_type=DeliveryOTP.OTP_TYPE_PICKUP
            )
            delivery_otp, plain_delivery_otp = DeliveryOTP.create_for_assignment(
                assignment=assignment,
                otp_type=DeliveryOTP.OTP_TYPE_DELIVERY
            )

            # Update donation status
            donation.status = Donation.STATUS_ASSIGNED
            donation.save()

            # Record initial tracking breadcrumb
            DeliveryTracking.objects.create(
                assignment=assignment,
                status="Employee Assigned",
                location_note=f"Assigned to {selected_employee.user.get_full_name() or selected_employee.user.username} ({selected_employee.employee_id})"
            )

            # Notify Employee
            Notification.objects.create(
                user=selected_employee.user,
                title="New Pickup Assignment",
                message=f"You have been assigned to pick up '{donation.food_name}' from {donation.pickup_address}.",
                notification_type=Notification.TYPE_ASSIGNMENT,
                link=f"/employees/tasks/{assignment.id}/"
            )

            # Notify Donor
            Notification.objects.create(
                user=donation.donor,
                title="Pickup Executive Assigned",
                message=(
                    f"Executive {selected_employee.user.get_full_name()} ({selected_employee.phone}) "
                    f"has been assigned to collect '{donation.food_name}'. Your Pickup OTP is ready on your tracking page."
                ),
                notification_type=Notification.TYPE_SUCCESS,
                link=f"/donations/{donation.id}/track/"
            )

        messages.success(
            request,
            f"Successfully assigned {selected_employee.user.get_full_name()} to collect '{donation.food_name}'. Pickup and Delivery OTPs generated."
        )
        return redirect('ngos:accepted_donations')

    # GET: Evaluate all active employees using AI ranking algorithm
    employees_qs = ngo_profile.employees.filter(is_active=True).select_related('user')
    from ai_services.utils import evaluate_employee_assignment

    ranked_employees = []
    for emp in employees_qs:
        analysis = evaluate_employee_assignment(donation, emp)
        ranked_employees.append(analysis)

    # Sort descending by suitability score
    ranked_employees.sort(
        key=lambda item: (
            item['employee'].is_available,
            item['is_recommended'],
            item['suitability_score'],
        ),
        reverse=True,
    )

    return render(request, 'employees/assign_delivery.html', {
        'donation': donation,
        'ngo_profile': ngo_profile,
        'ranked_employees': ranked_employees,
        'available_employee_count': sum(
            item['employee'].is_available for item in ranked_employees
        ),
    })


# ============================================================================
# EMPLOYEE DASHBOARD & TASK EXECUTION SECTION (Task Isolation Enforced)
# ============================================================================

@employee_required
def my_tasks(request):
    """
    Lists all active pickup and delivery assignments allocated to THIS logged-in employee.
    Enforces strict task isolation: Employee can NEVER see tasks of other employees.
    """
    employee = request.user.employee_profile

    active_tasks = DeliveryAssignment.objects.filter(
        employee=employee,
        is_active=True
    ).exclude(
        status__in=['delivered', 'cancelled']
    ).select_related('donation', 'donation__donor').order_by('-assigned_at')

    return render(request, 'employees/my_tasks.html', {
        'tasks': active_tasks,
        'employee': employee,
    })


@employee_required
def task_detail(request, pk):
    """
    Comprehensive task screen for the employee handling a pickup/delivery.
    Strictly isolated: Raises 403 / Access Denied if this task belongs to someone else.
    """
    assignment = get_object_or_404(
        DeliveryAssignment.objects.select_related('donation', 'donation__donor', 'employee'),
        pk=pk
    )

    # STRICT TASK ISOLATION SECURITY CHECK
    if assignment.employee.user != request.user:
        messages.error(request, "Access denied. You can only view and manage your own assigned tasks.")
        return redirect('employees:my_tasks')

    tracking_logs = assignment.tracking_logs.all()

    return render(request, 'employees/task_detail.html', {
        'assignment': assignment,
        'donation': assignment.donation,
        'tracking_logs': tracking_logs,
        'employee': request.user.employee_profile,
    })


@employee_required
def accept_task(request, pk):
    """
    Employee accepts the assigned pickup task.
    """
    assignment = get_object_or_404(DeliveryAssignment, pk=pk, employee=request.user.employee_profile)

    if assignment.status == DeliveryAssignment.STATUS_ASSIGNED:
        assignment.status = DeliveryAssignment.STATUS_ACCEPTED
        assignment.accepted_at = timezone.now()
        assignment.save()

        DeliveryTracking.objects.create(
            assignment=assignment,
            status="Task Accepted by Employee",
            location_note=f"Accepted by {request.user.get_full_name() or request.user.username}"
        )
        ngo = assignment.donation.accepted_by_ngo
        if ngo:
            Notification.objects.create(
                user=ngo.user,
                title="Employee Accepted Pickup Task",
                message=(
                    f"{request.user.get_full_name() or request.user.username} accepted "
                    f"the pickup for '{assignment.donation.food_name}'."
                ),
                notification_type=Notification.TYPE_ASSIGNMENT,
                link=f"/donations/{assignment.donation_id}/track/"
            )
        messages.success(request, f"You accepted pickup for '{assignment.donation.food_name}'.")

    return redirect('employees:task_detail', pk=assignment.pk)


@employee_required
def start_pickup(request, pk):
    """
    Employee indicates they are on their way to the donor's location.
    Updates donation status to 'pickup_in_progress'.
    """
    assignment = get_object_or_404(DeliveryAssignment, pk=pk, employee=request.user.employee_profile)

    with transaction.atomic():
        assignment.status = DeliveryAssignment.STATUS_PICKUP_IN_PROGRESS
        assignment.save()

        donation = assignment.donation
        donation.status = Donation.STATUS_PICKUP_IN_PROGRESS
        donation.save()

        DeliveryTracking.objects.create(
            assignment=assignment,
            status="Pickup In Progress",
            location_note=f"Executive is on the way to {donation.pickup_address}"
        )

        # Notify donor that delivery personnel is on the way
        Notification.objects.create(
            user=donation.donor,
            title="Pickup Executive En Route",
            message=f"{request.user.get_full_name()} is on the way to collect your food donation '{donation.food_name}'.",
            notification_type=Notification.TYPE_INFO,
            link=f"/donations/{donation.id}/track/"
        )

    messages.info(request, "Status updated: Heading to donor location.")
    return redirect('employees:task_detail', pk=assignment.pk)


@employee_required
def my_history(request):
    """
    Shows completed and historical delivery tasks completed by this employee.
    """
    employee = request.user.employee_profile
    completed_assignments = DeliveryAssignment.objects.filter(
        employee=employee,
        status__in=['delivered', 'cancelled']
    ).select_related('donation').order_by('-delivered_at', '-assigned_at')

    delivered_count = completed_assignments.filter(status='delivered').count()

    return render(request, 'employees/my_history.html', {
        'assignments': completed_assignments,
        'delivered_count': delivered_count,
        'employee': employee,
    })


@employee_required
def toggle_my_availability(request):
    """
    Allows the employee to toggle their own duty availability status (Available / Off Duty).
    """
    employee = request.user.employee_profile
    employee.is_available = not employee.is_available
    employee.save()

    status_str = "Available on Duty" if employee.is_available else "Off Duty"
    messages.success(request, f"Your status has been updated to: {status_str}")
    return redirect('dashboard:employee_overview')
