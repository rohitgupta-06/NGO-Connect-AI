from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import UserProfile
from .models import EmployeeProfile


class EmployeeCreateForm(forms.ModelForm):
    """
    Form used by NGO Managers to create employee/delivery volunteer accounts.
    Creates User, UserProfile (role='employee'), and EmployeeProfile atomically.
    """
    first_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Login Username'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Official or Personal Email'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Temporary Password (min 6 chars)'})
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm Password'})
    )

    class Meta:
        model = EmployeeProfile
        fields = [
            'employee_id',
            'phone',
            'vehicle_type',
            'vehicle_number',
            'address',
            'is_available',
        ]
        widgets = {
            'employee_id': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. EMP-101 or VOL-05'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '10-digit mobile number'
            }),
            'vehicle_type': forms.Select(attrs={'class': 'form-select'}),
            'vehicle_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. MH-02-AB-1234'
            }),
            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Residential or operational area'
            }),
            'is_available': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, ngo_profile=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ngo_profile = ngo_profile

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username=username).exists():
            raise ValidationError("A user with this username already exists.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError("A user with this email address already exists.")
        return email

    def clean_employee_id(self):
        emp_id = self.cleaned_data.get('employee_id')
        if self.ngo_profile:
            if EmployeeProfile.objects.filter(ngo=self.ngo_profile, employee_id=emp_id).exists():
                raise ValidationError("An employee with this ID already exists in your organization.")
        return emp_id

    def clean(self):
        cleaned_data = super().clean()
        pw = cleaned_data.get('password')
        cpw = cleaned_data.get('confirm_password')
        if pw and cpw and pw != cpw:
            self.add_error('confirm_password', "Passwords do not match.")
        if pw and len(pw) < 6:
            self.add_error('password', "Password must be at least 6 characters long.")
        return cleaned_data

    @transaction.atomic
    def save(self, commit=True):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            email=self.cleaned_data['email'],
            password=self.cleaned_data['password'],
            first_name=self.cleaned_data['first_name'],
            last_name=self.cleaned_data['last_name'],
        )
        UserProfile.objects.create(
            user=user,
            role=UserProfile.ROLE_EMPLOYEE,
        )

        employee_profile = super().save(commit=False)
        employee_profile.user = user
        employee_profile.ngo = self.ngo_profile
        if commit:
            employee_profile.save()
        return employee_profile


class EmployeeUpdateForm(forms.ModelForm):
    """
    Form for NGO Managers to update employee information.
    """
    first_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))

    class Meta:
        model = EmployeeProfile
        fields = [
            'phone',
            'vehicle_type',
            'vehicle_number',
            'address',
            'is_available',
            'is_active',
        ]
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'vehicle_type': forms.Select(attrs={'class': 'form-select'}),
            'vehicle_number': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'is_available': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
