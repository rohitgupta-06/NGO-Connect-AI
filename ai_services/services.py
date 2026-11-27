from datetime import timedelta
from django.utils import timezone
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from typing import Any, Dict

from donations.models import Donation
from deliveries.models import DeliveryAssignment
from employees.models import EmployeeProfile
from ngos.models import NGOProfile


def generate_donation_description(
    food_name: str,
    category: str,
    quantity: float,
    quantity_unit: str,
    storage: str = "",
    dietary_notes: str = "",
    servings_estimate: int = None,
) -> str:
    """
    Build a structured donation summary using only donor-provided facts.
    """
    cat_descriptors = {
        'cooked': 'Cooked meal donation',
        'raw': 'Raw grocery donation',
        'bakery': 'Bakery and snack donation',
        'packaged': 'Packaged food donation',
        'fruits_veg': 'Fruit and vegetable donation',
        'dairy': 'Dairy donation',
        'beverages': 'Beverage donation',
        'other': 'Assorted food provisions'
    }

    intro = cat_descriptors.get(category, 'Food donation package')
    desc_parts = [
        f"{intro}: {food_name.strip()}, {quantity} {quantity_unit}."
    ]

    if storage and storage.strip():
        desc_parts.append(f"Storage & Handling: {storage.strip()}.")

    if dietary_notes and dietary_notes.strip():
        desc_parts.append(f"Donor notes: {dietary_notes.strip()}.")

    if servings_estimate is None:
        servings_estimate = int(quantity) if quantity_unit == 'servings' else None
    if servings_estimate:
        desc_parts.append(
            f"Estimated Impact: donor-estimated servings for approximately {servings_estimate} people."
        )

    return " ".join(desc_parts)


def analyze_food_priority(
    food_name: str,
    category: str,
    preparation_datetime,
    expiry_datetime,
    storage_instructions: str = ""
) -> Dict[str, Any]:
    """
    Food Priority & Perishability Analysis:
    Analyzes preparation time, food category decay profile, safe consumption deadline,
    and storage instructions to assign an intelligent urgency score and recommendations.

    Food Safety Principle:
    AI provides risk classification and logistics urgency prioritization.
    AI does not certify food safety; human physical inspection is mandatory.
    """
    now = timezone.now()

    # Time remaining until safe consumption deadline
    if expiry_datetime > now:
        hours_remaining = round((expiry_datetime - now).total_seconds() / 3600.0, 1)
    else:
        hours_remaining = 0.0

    food_age_hours = max(0.0, (now - preparation_datetime).total_seconds() / 3600.0)
    total_window_hours = max(
        0.0, (expiry_datetime - preparation_datetime).total_seconds() / 3600.0
    )

    # Category Decay Multipliers (perishability coefficient)
    decay_weights = {
        'cooked': 1.5,      # Spoils fastest
        'dairy': 1.4,       # High bacterial sensitivity
        'fruits_veg': 1.1,  # Moderate perishability
        'bakery': 1.0,      # Standard room temp shelf life
        'beverages': 0.8,   # Sealed beverages
        'packaged': 0.5,    # Preserved canned/dry goods
        'raw': 0.4,         # Grains and raw staples (long life)
        'other': 1.0,
    }
    category_multiplier = decay_weights.get(category, 1.0)

    # Base decay score (0.0 to 10.0 scale)
    if hours_remaining <= 0:
        urgency_score = 10.0
        urgency_level = 'critical'
    elif hours_remaining <= 3.0:
        urgency_score = 9.5
        urgency_level = 'critical'
    elif hours_remaining <= 6.0:
        urgency_score = min(9.0, 7.5 + (category_multiplier * 1.0))
        urgency_level = 'critical' if urgency_score >= 8.5 else 'high'
    elif hours_remaining <= 12.0:
        urgency_score = min(8.0, 5.0 + (category_multiplier * 1.5))
        urgency_level = 'high'
    elif hours_remaining <= 24.0:
        urgency_score = min(6.0, 3.0 + (category_multiplier * 1.2))
        urgency_level = 'medium'
    else:
        urgency_score = max(1.0, 3.0 - (hours_remaining / 48.0))
        urgency_level = 'low'

    if total_window_hours > 0:
        age_ratio = min(1.0, food_age_hours / total_window_hours)
        urgency_score += age_ratio * category_multiplier
        if urgency_score >= 8.5:
            urgency_level = 'critical'
        elif urgency_score >= 6.5:
            urgency_level = 'high'
        elif urgency_score >= 4.0:
            urgency_level = 'medium'

    urgency_score = round(min(10.0, max(1.0, urgency_score)), 1)

    # Logistics handling recommendations
    recommendations = []
    if urgency_level == 'critical':
        recommendations.append("URGENT: Expedited dispatch required. Collect and distribute within 1 to 2 hours.")
    elif urgency_level == 'high':
        recommendations.append("High priority: Allocate immediate pickup window to prevent spoilage.")
    elif urgency_level == 'medium':
        recommendations.append("Standard transit: Coordinate pickup in regular operating batch.")
    else:
        recommendations.append("Flexible schedule: Item has extended shelf stability.")

    if category in ['cooked', 'dairy']:
        recommendations.append("Use insulated or climate-controlled transport containers.")

    reasoning = (
        f"Item '{food_name}' classified under '{category}' with {hours_remaining} hours "
        f"remaining before the donor-provided deadline and an estimated age of "
        f"{round(food_age_hours, 1)} hours. Category weighting is {category_multiplier}x."
    )

    safety_disclaimer = (
        "Mandatory Food Safety Notice: This priority analysis is an automated logistics estimation "
        "derived from donor timestamps and category decay profiles. AI does not certify microbiological "
        "or sensory food safety. Human physical and sensory inspection is MANDATORY before distribution."
    )

    return {
        'urgency_score': urgency_score,
        'urgency_level': urgency_level,
        'urgency_tier': urgency_level,
        'hours_remaining': hours_remaining,
        'food_age_hours': round(food_age_hours, 1),
        'reasoning': reasoning,
        'recommendations': recommendations,
        'logistics_recommendations': recommendations,
        'safety_disclaimer': safety_disclaimer,
    }


def generate_ai_executive_report(ngo_profile=None) -> Dict[str, Any]:
    """
    AI Reports & Analytics Engine:
    Compiles factual historical metrics and clearly demarcated predictive insights:
    - Historical actuals: total donations, completed deliveries, food volume, meals served.
    - Employee velocity and response rates.
    - Predictive projection: estimated food demand and distribution volume for the next 7 days.
    """
    now = timezone.now()

    if ngo_profile:
        donations_base = Donation.objects.filter(accepted_by_ngo=ngo_profile)
        assignments_base = DeliveryAssignment.objects.filter(donation__accepted_by_ngo=ngo_profile)
        employees_base = ngo_profile.employees.filter(is_active=True)
    else:
        donations_base = Donation.objects.all()
        assignments_base = DeliveryAssignment.objects.all()
        employees_base = EmployeeProfile.objects.filter(is_active=True)

    # Historical metrics (Factual)
    total_donations_count = donations_base.count()
    completed_deliveries_count = donations_base.filter(status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED]).count()
    in_transit_count = donations_base.filter(status__in=[Donation.STATUS_PICKED_UP, Donation.STATUS_OUT_FOR_DELIVERY]).count()

    total_servings = donations_base.filter(
        status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED]
    ).aggregate(total=Sum('servings_estimate'))['total'] or 0

    total_quantity_kg = donations_base.filter(
        status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED],
        quantity_unit='kg'
    ).aggregate(total=Sum('quantity'))['total'] or 0.0

    # Success rate
    if total_donations_count > 0:
        fulfillment_rate = round((completed_deliveries_count / total_donations_count) * 100.0, 1)
    else:
        fulfillment_rate = 0.0

    # Top employee performance (Factual)
    employee_delivery_counts = dict(
        assignments_base.filter(status=DeliveryAssignment.STATUS_DELIVERED)
        .values_list('employee_id')
        .annotate(count=Count('id'))
    )
    top_employees = []
    for emp in employees_base:
        emp_completed = employee_delivery_counts.get(emp.pk, 0)
        top_employees.append({
            'name': emp.user.get_full_name() or emp.user.username,
            'employee_id': emp.employee_id,
            'completed_deliveries': emp_completed,
            'vehicle': emp.get_vehicle_type_display(),
            'is_available': emp.is_available,
        })
    top_employees.sort(key=lambda x: x['completed_deliveries'], reverse=True)

    # Category distribution breakdown (Factual)
    category_counts = donations_base.values('category').annotate(count=Count('id')).order_by('-count')

    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    monthly_trends = list(
        donations_base.filter(created_at__gte=month_start - timedelta(days=180))
        .annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(donations=Count('id'))
        .order_by('month')
    )
    monthly_delivery_trends = list(
        assignments_base.filter(
            status=DeliveryAssignment.STATUS_DELIVERED,
            delivered_at__gte=month_start - timedelta(days=180),
        )
        .annotate(month=TruncMonth('delivered_at'))
        .values('month')
        .annotate(deliveries=Count('id'))
        .order_by('month')
    )
    monthly_activity = {}
    for row in monthly_trends:
        month_key = row['month'].strftime('%Y-%m')
        monthly_activity[month_key] = {
            'month': row['month'].strftime('%b %Y'),
            'donations': row['donations'],
            'deliveries': 0,
        }
    for row in monthly_delivery_trends:
        month_key = row['month'].strftime('%Y-%m')
        monthly_activity.setdefault(month_key, {
            'month': row['month'].strftime('%b %Y'),
            'donations': 0,
            'deliveries': 0,
        })['deliveries'] = row['deliveries']
    monthly_activity_trends = [
        monthly_activity[key] for key in sorted(monthly_activity)
    ]

    if ngo_profile:
        ngo_activity = [{
            'name': ngo_profile.organization_name,
            'total_donations': total_donations_count,
            'completed_deliveries': completed_deliveries_count,
            'active_employees': employees_base.count(),
            'available_employees': employees_base.filter(is_available=True).count(),
        }]
    else:
        ngo_activity = list(
            NGOProfile.objects.annotate(
                total_donations=Count('accepted_donations', distinct=True),
                completed_deliveries=Count(
                    'accepted_donations',
                    filter=Q(
                        accepted_donations__status__in=[
                            Donation.STATUS_DELIVERED,
                            Donation.STATUS_COMPLETED,
                        ]
                    ),
                    distinct=True,
                ),
                active_employees=Count(
                    'employees',
                    filter=Q(employees__is_active=True),
                    distinct=True,
                ),
            )
            .values(
                'organization_name',
                'total_donations',
                'completed_deliveries',
                'active_employees',
            )
            .order_by('-total_donations', 'organization_name')[:10]
        )

    # Simple baseline projection from observed delivery history; no fabricated fallback.
    history_start = now - timedelta(days=90)
    recent_completed = donations_base.filter(
        status__in=[Donation.STATUS_DELIVERED, Donation.STATUS_COMPLETED],
        updated_at__gte=history_start,
    )
    recent_servings = recent_completed.aggregate(total=Sum('servings_estimate'))['total'] or 0
    recent_batches = recent_completed.count()
    projected_7_day_servings = round(recent_servings / 90 * 7)
    projected_weekly_donations = round(recent_batches / 90 * 7)
    has_projection_basis = recent_batches > 0

    ai_executive_summary = (
        f"Historical summary: {completed_deliveries_count} deliveries completed, "
        f"{total_servings} donor-estimated servings distributed, and {fulfillment_rate}% "
        f"of {total_donations_count} donation records delivered or completed. "
        f"{len(top_employees)} active employees are included in this report."
    )

    if has_projection_basis:
        ai_predictive_note = (
            "Baseline estimate from the last 90 days of completed deliveries only: "
            f"about {projected_weekly_donations} batches and {projected_7_day_servings} "
            "donor-estimated servings over seven days. This is a simple historical average, "
            "not a guarantee or a machine-learning forecast."
        )
    else:
        ai_predictive_note = (
            "A seven-day baseline estimate is unavailable because there are no completed "
            "deliveries in the last 90 days."
        )

    return {
        'actuals': {
            'total_donations': total_donations_count,
            'completed_deliveries': completed_deliveries_count,
            'in_transit': in_transit_count,
            'total_servings': total_servings,
            'total_quantity_kg': round(total_quantity_kg, 1),
            'fulfillment_rate': fulfillment_rate,
            'top_employees': top_employees[:5],
            'category_counts': list(category_counts),
            'category_distribution': list(category_counts),
            'monthly_donation_trends': monthly_trends,
            'monthly_delivery_trends': monthly_delivery_trends,
            'monthly_activity_trends': monthly_activity_trends,
            'food_distributed': {
                'completed_batches': completed_deliveries_count,
                'donor_estimated_servings': total_servings,
                'quantity_kg': round(total_quantity_kg, 1),
            },
            'ngo_activity': ngo_activity,
        },
        'top_employees': top_employees[:5],
        'category_distribution': list(category_counts),
        'predictions': {
            'projected_7_day_servings': projected_7_day_servings,
            'projected_weekly_donations': projected_weekly_donations,
            'ai_predictive_note': ai_predictive_note,
            'model_confidence_pct': None,
            'has_projection_basis': has_projection_basis,
        },
        'executive_summary': ai_executive_summary,
        'generated_at': now,
    }
