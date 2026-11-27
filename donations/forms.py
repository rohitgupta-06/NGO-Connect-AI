from django import forms
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import Donation, DonationImage


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class DonationCreateForm(forms.ModelForm):
    """
    Form for food donors to create a new donation listing.
    Includes food details, preparation/expiry timestamps, address, and food photos.
    """
    images = forms.FileField(
        required=False,
        help_text="Upload one or more clear photos of the food (JPG, PNG).",
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'multiple': True,
            'accept': 'image/*'
        })
    )

    class Meta:
        model = Donation
        fields = [
            'food_name',
            'category',
            'quantity',
            'quantity_unit',
            'servings_estimate',
            'preparation_datetime',
            'expiry_datetime',
            'storage_instructions',
            'description',
            'pickup_address',
            'pickup_city',
            'pickup_state',
            'pickup_pincode',
            'pickup_contact_name',
            'pickup_contact_phone',
            'pickup_latitude',
            'pickup_longitude',
        ]
        widgets = {
            'food_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 50 Plates Vegetable Biryani, 20 Loaves Bread'
            }),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 50',
                'min': '0.5',
                'step': 'any'
            }),
            'quantity_unit': forms.Select(attrs={'class': 'form-select'}),
            'servings_estimate': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 50',
                'min': '1'
            }),
            'preparation_datetime': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'expiry_datetime': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'storage_instructions': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Keep refrigerated below 5°C, or keep sealed'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Provide any additional details: dietary notes, packaging condition, ingredients...'
            }),
            'pickup_address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Complete street address, building/flat number, landmark'
            }),
            'pickup_city': forms.TextInput(attrs={'class': 'form-control'}),
            'pickup_state': forms.TextInput(attrs={'class': 'form-control'}),
            'pickup_pincode': forms.TextInput(attrs={'class': 'form-control'}),
            'pickup_contact_name': forms.TextInput(attrs={'class': 'form-control'}),
            'pickup_contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'pickup_latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'pickup_longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
        }

    def clean_quantity(self):
        quantity = self.cleaned_data.get('quantity')
        if quantity is not None and quantity <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        return quantity

    def clean_servings_estimate(self):
        servings = self.cleaned_data.get('servings_estimate')
        if servings is not None and servings <= 0:
            raise ValidationError("Estimated servings must be at least 1 person.")
        return servings

    def clean(self):
        cleaned_data = super().clean()
        prep_time = cleaned_data.get('preparation_datetime')
        expiry_time = cleaned_data.get('expiry_datetime')
        now = timezone.now()

        if prep_time and expiry_time:
            if expiry_time <= prep_time:
                self.add_error('expiry_datetime', "Expiry deadline must be after preparation time.")

            if expiry_time <= now:
                self.add_error('expiry_datetime', "Safe consumption deadline cannot be in the past.")

        return cleaned_data
