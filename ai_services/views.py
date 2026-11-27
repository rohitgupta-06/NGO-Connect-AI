import json
import math

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.decorators import donor_required, ngo_manager_required
from donations.models import Donation
from .services import (
    generate_donation_description,
    analyze_food_priority,
    generate_ai_executive_report,
)


def _request_data(request):
    if request.content_type and request.content_type.startswith('application/json'):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None
    return request.POST


@donor_required
@require_POST
def api_generate_description(request):
    """Generate a factual, structured draft from donor-provided details."""
    data = _request_data(request)
    if data is None:
        return JsonResponse({'error': 'Request body must contain valid form or JSON data.'}, status=400)

    food_name_value = data.get('food_name', '')
    food_name = food_name_value.strip() if isinstance(food_name_value, str) else ''
    category = data.get('category', '')
    try:
        quantity = float(data.get('quantity', ''))
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Enter a valid donation quantity.'}, status=400)
    unit = data.get('quantity_unit', '')
    storage = data.get('storage_instructions', '')
    dietary = data.get('dietary_notes', '')

    if not isinstance(storage, str) or not isinstance(dietary, str):
        return JsonResponse({'error': 'Storage and dietary notes must be text.'}, status=400)
    if not food_name:
        return JsonResponse({'error': 'Please provide a food name first.'}, status=400)
    if (
        len(food_name) > 200
        or len(storage) > 4000
        or len(dietary) > 4000
        or not math.isfinite(quantity)
        or quantity <= 0
    ):
        return JsonResponse({'error': 'Food name or quantity is invalid.'}, status=400)
    if not isinstance(category, str) or category not in dict(Donation.FOOD_CATEGORY_CHOICES):
        return JsonResponse({'error': 'Choose a valid food category.'}, status=400)
    if not isinstance(unit, str) or unit not in dict(Donation.UNIT_CHOICES):
        return JsonResponse({'error': 'Choose a valid quantity unit.'}, status=400)
    try:
        servings_estimate = int(data['servings_estimate']) if data.get('servings_estimate') else None
        if servings_estimate is not None and servings_estimate <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Estimated servings must be a positive whole number.'}, status=400)

    ai_description = generate_donation_description(
        food_name=food_name,
        category=category,
        quantity=quantity,
        quantity_unit=unit,
        storage=storage,
        dietary_notes=dietary,
        servings_estimate=servings_estimate,
    )

    return JsonResponse({
        'success': True,
        'description': ai_description,
        'notice': 'Draft generated from your inputs. Review and edit it before publishing.',
    })


@donor_required
@require_POST
def api_priority_check(request):
    """Estimate logistics urgency; this endpoint never assesses food safety."""
    data = _request_data(request)
    if data is None:
        return JsonResponse({'error': 'Request body must contain valid form or JSON data.'}, status=400)

    food_name_value = data.get('food_name', 'Food Donation')
    food_name = food_name_value.strip() if isinstance(food_name_value, str) else ''
    category = data.get('category', 'cooked')
    prep_str = data.get('preparation_datetime')
    expiry_str = data.get('expiry_datetime')
    storage = data.get('storage_instructions', '')

    if (
        not isinstance(prep_str, str)
        or not isinstance(expiry_str, str)
        or not isinstance(storage, str)
        or len(storage) > 4000
        or len(food_name) > 200
    ):
        return JsonResponse({'error': 'Valid text datetimes and storage instructions are required.'}, status=400)
    try:
        prep_dt = parse_datetime(prep_str) if prep_str else None
        expiry_dt = parse_datetime(expiry_str) if expiry_str else None
    except ValueError:
        prep_dt = expiry_dt = None

    if (
        not (prep_dt and expiry_dt)
        or not isinstance(category, str)
        or category not in dict(Donation.FOOD_CATEGORY_CHOICES)
    ):
        return JsonResponse({'error': 'Valid preparation and expiry datetimes required.'}, status=400)
    if timezone.is_naive(prep_dt):
        prep_dt = timezone.make_aware(prep_dt, timezone.get_current_timezone())
    if timezone.is_naive(expiry_dt):
        expiry_dt = timezone.make_aware(expiry_dt, timezone.get_current_timezone())
    if prep_dt > timezone.now() or expiry_dt <= prep_dt or expiry_dt <= timezone.now():
        return JsonResponse({'error': 'Preparation and expiry times must describe a current, unexpired donation.'}, status=400)

    analysis = analyze_food_priority(
        food_name=food_name,
        category=category,
        preparation_datetime=prep_dt,
        expiry_datetime=expiry_dt,
        storage_instructions=storage
    )

    return JsonResponse({
        'success': True,
        'analysis': analysis
    })


@ngo_manager_required
def ai_insights_view(request):
    """
    AI Reports & Intelligent Insights Screen:
    Summarizes total donations, completed deliveries, distribution velocity,
    top employee response metrics, and 7-day predictive models.
    Clearly distinguishes actual historical data from AI predictions.
    """
    ngo_profile = getattr(request.user, 'ngo_profile', None)
    report = generate_ai_executive_report(ngo_profile=ngo_profile)

    return render(request, 'ai_services/insights.html', {
        'report': report,
        'ngo_profile': ngo_profile,
    })
