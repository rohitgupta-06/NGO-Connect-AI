import math
from typing import Any, Dict, Optional

from django.conf import settings

from ngos.models import NGOProfile


def calculate_haversine_distance(
    lat1: Optional[float],
    lon1: Optional[float],
    lat2: Optional[float],
    lon2: Optional[float],
) -> Optional[float]:
    """Return great-circle distance in kilometers, or None for invalid coordinates."""
    coordinates = (lat1, lon1, lat2, lon2)
    if any(value is None or not math.isfinite(value) for value in coordinates):
        return None
    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        return None
    if not (-180 <= lon1 <= 180 and -180 <= lon2 <= 180):
        return None

    earth_radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    haversine = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    central_angle = 2 * math.atan2(
        math.sqrt(haversine), math.sqrt(max(0.0, 1.0 - haversine))
    )
    return round(earth_radius_km * central_angle, 1)


def evaluate_ngo_match(donation, ngo_profile) -> Dict[str, Any]:
    """Score an NGO against a donation and explain the factors used."""
    score = 0
    reasons = []
    distance = calculate_haversine_distance(
        donation.pickup_latitude,
        donation.pickup_longitude,
        ngo_profile.latitude,
        ngo_profile.longitude,
    )

    if distance is None:
        reasons.append("Distance unavailable because location coordinates are incomplete")
    elif distance <= 5:
        score += 40
        reasons.append(f"Very close proximity ({distance} km away)")
    elif distance <= 15:
        score += 30
        reasons.append(f"Nearby neighborhood ({distance} km away)")
    elif distance <= 30:
        score += 20
        reasons.append(f"Within delivery radius ({distance} km away)")
    elif distance <= 50:
        score += 10
        reasons.append(f"Extended range ({distance} km away)")
    else:
        reasons.append(f"Far distance ({distance} km away)")

    active_requirements = list(ngo_profile.requirements.filter(is_active=True))
    category_requirements = [
        requirement for requirement in active_requirements
        if requirement.food_category in ('all', donation.category)
    ]
    matching_requirement = next(
        (
            requirement for requirement in category_requirements
            if requirement.min_quantity <= donation.quantity <= requirement.max_quantity
        ),
        category_requirements[0] if category_requirements else None,
    )

    if matching_requirement:
        score += 30
        reasons.append(
            f"Matches the NGO's '{matching_requirement.get_food_category_display()}' requirement"
        )
        if matching_requirement.min_quantity <= donation.quantity <= matching_requirement.max_quantity:
            score += 20
            reasons.append(
                f"Quantity fits its stated batch range "
                f"({matching_requirement.min_quantity:g}–{matching_requirement.max_quantity:g})"
            )
        else:
            reasons.append("Quantity is outside the NGO's stated batch range")
        urgency_rank = {'low': 0, 'medium': 1, 'high': 2, 'critical': 3}
        if urgency_rank.get(donation.urgency, 0) >= urgency_rank.get(
            matching_requirement.urgency_level, 0
        ):
            score += 10
            reasons.append("Donation urgency aligns with the NGO's stated demand")
    elif active_requirements:
        reasons.append("Food category does not match the NGO's active requirements")
    elif donation.quantity_unit == 'kg' and donation.quantity <= ngo_profile.capacity_kg_per_day:
        score += 15
        reasons.append(
            f"Quantity fits the stated daily capacity ({ngo_profile.capacity_kg_per_day} kg)"
        )
    elif not active_requirements:
        score += 10
        reasons.append("No category-specific acceptance requirements are listed")

    available_staff = ngo_profile.employees.filter(is_active=True, is_available=True).count()
    if available_staff:
        score += 10
        reasons.append(f"{available_staff} active employee(s) currently available")
    else:
        reasons.append("No active employee is currently marked available")

    score = min(100, max(0, score))
    return {
        'match_score': score,
        'distance_km': distance,
        'reasoning': "; ".join(reasons) + ".",
        'is_recommended': score >= 60,
    }


def recommend_ngos_for_donation(donation, limit=None):
    """Return JSON-safe ranked NGO suggestions for a donation."""
    limit = limit or settings.AI_MAX_SUGGESTIONS
    recommendations = []
    ngos = NGOProfile.objects.filter(is_verified=True).select_related('user').prefetch_related(
        'requirements', 'employees'
    )
    for ngo in ngos:
        match = evaluate_ngo_match(donation, ngo)
        recommendations.append({
            'ngo_id': ngo.pk,
            'organization_name': ngo.organization_name,
            'city': ngo.city,
            'has_distance': match['distance_km'] is not None,
            **match,
        })

    recommendations.sort(
        key=lambda item: (
            -item['match_score'],
            item['distance_km'] is None,
            item['distance_km'] if item['distance_km'] is not None else math.inf,
        )
    )
    return recommendations[:limit]


def evaluate_employee_assignment(donation, employee_profile) -> Dict[str, Any]:
    """Score an employee using availability, workload, distance, vehicle, and urgency."""
    score = 0
    reasons = []

    if employee_profile.is_available and employee_profile.is_active:
        score += 30
        reasons.append("Available on duty")
    else:
        reasons.append("Currently marked off-duty or inactive")

    active_tasks = employee_profile.active_tasks_count
    if active_tasks == 0:
        score += 30
        reasons.append("No active assignments")
    elif active_tasks == 1:
        score += 20
        reasons.append("1 active assignment")
    elif active_tasks == 2:
        score += 10
        reasons.append("2 active assignments")
    else:
        reasons.append(f"{active_tasks} active assignments (high workload)")

    employee_lat = (
        employee_profile.current_latitude
        if employee_profile.current_latitude is not None
        else employee_profile.ngo.latitude
    )
    employee_lon = (
        employee_profile.current_longitude
        if employee_profile.current_longitude is not None
        else employee_profile.ngo.longitude
    )
    distance = calculate_haversine_distance(
        employee_lat,
        employee_lon,
        donation.pickup_latitude,
        donation.pickup_longitude,
    )
    if distance is None:
        reasons.append("Distance unavailable because location coordinates are incomplete")
    elif distance <= 5:
        score += 25
        reasons.append(f"Nearby ({distance} km away)")
    elif distance <= 15:
        score += 15
        reasons.append(f"Reasonable distance ({distance} km away)")
    elif distance <= 30:
        score += 10
        reasons.append(f"Moderate distance ({distance} km away)")
    else:
        reasons.append(f"Far location ({distance} km away)")

    large_batch = donation.quantity > 50 or donation.servings_estimate > 50
    if large_batch and employee_profile.vehicle_type in ('van', 'auto', 'car'):
        score += 15
        reasons.append("Vehicle is suited to a larger batch")
    elif large_batch:
        score += 5
        reasons.append("Vehicle may be limited for a larger batch")
    elif employee_profile.vehicle_type in ('bike', 'scooter'):
        score += 15
        reasons.append("Two-wheeler is suitable for a small, quick pickup")
    else:
        score += 10
        reasons.append(f"Vehicle: {employee_profile.get_vehicle_type_display()}")

    if donation.urgency in ('critical', 'high') and employee_profile.is_available and active_tasks == 0:
        score += 5
        reasons.append("Available with no active assignments for an urgent donation")

    score = min(100, max(0, score))
    return {
        'employee': employee_profile,
        'suitability_score': score,
        'distance_km': distance,
        'has_distance': distance is not None,
        'active_tasks': active_tasks,
        'reasoning': "; ".join(reasons) + ".",
        'is_recommended': (
            employee_profile.is_active
            and employee_profile.is_available
            and score >= 65
        ),
    }
