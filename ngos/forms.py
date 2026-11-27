from django import forms
from .models import NGORequirement


class NGORequirementForm(forms.ModelForm):
    """
    Form for NGO Managers to set category and capacity requirements.
    Used by the AI matching engine to suggest matching donations.
    """
    class Meta:
        model = NGORequirement
        fields = [
            'food_category',
            'min_quantity',
            'max_quantity',
            'urgency_level',
            'notes',
            'is_active',
        ]
        widgets = {
            'food_category': forms.Select(attrs={'class': 'form-select'}),
            'min_quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': 'any',
                'placeholder': 'Minimum quantity accepted (e.g. 5)'
            }),
            'max_quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': 'any',
                'placeholder': 'Maximum batch capacity (e.g. 500)'
            }),
            'urgency_level': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Special criteria: only vegetarian food, dry grains only, package intact...'
            }),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        min_qty = cleaned_data.get('min_quantity')
        max_qty = cleaned_data.get('max_quantity')

        if min_qty is not None and max_qty is not None:
            if min_qty > max_qty:
                self.add_error('max_quantity', "Maximum quantity cannot be less than minimum quantity.")
        return cleaned_data


class DonationRejectForm(forms.Form):
    """
    Form for recording the formal reason when an NGO manager rejects a donation.
    """
    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Please state the reason (e.g., Daily distribution capacity reached, distance too far, cannot handle perishable cooked food today...)'
        }),
        required=True,
        help_text="This reason will be shared with the donor for transparency."
    )
