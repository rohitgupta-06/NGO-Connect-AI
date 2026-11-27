from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import UserProfile, DonorProfile
from ngos.models import NGOProfile


class CustomLoginForm(forms.Form):
    """
    Custom clean login form allowing login via Username or Email.
    """
    username = forms.CharField(
        label="Username or Email",
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'Enter your username or email',
            'autocomplete': 'username',
            'required': True
        })
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
            'required': True
        })
    )


class DonorRegistrationForm(forms.ModelForm):
    """
    Registration form for Food Donors.
    Creates User, UserProfile, and DonorProfile atomically.
    """
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. rohit_donor'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'e.g. donor@example.com'})
    )
    first_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Rohit'})
    )
    last_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Sharma'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Minimum 8 characters'})
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat your password'})
    )

    class Meta:
        model = DonorProfile
        fields = [
            'donor_type',
            'organization_name',
            'phone',
            'address',
            'city',
            'state',
            'pincode',
        ]
        widgets = {
            'donor_type': forms.Select(attrs={'class': 'form-select'}),
            'organization_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Leave blank if individual'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10-digit mobile number'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Building, Street, Landmark'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Mumbai'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Maharashtra'}),
            'pincode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '6-digit pincode'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
        }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username=username).exists():
            raise ValidationError("This username is already taken. Please choose another.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError("An account with this email address already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', "Passwords do not match.")

        if password and len(password) < 6:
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
        UserProfile.objects.create(user=user, role=UserProfile.ROLE_DONOR)

        donor_profile = super().save(commit=False)
        donor_profile.user = user
        if commit:
            donor_profile.save()
        return user


class NGORegistrationForm(forms.ModelForm):
    """
    Registration form for NGO Managers.
    Creates User, UserProfile, and NGOProfile atomically.
    """
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. helpinghands_ngo'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'e.g. contact@helpinghands.org'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Minimum 8 characters'})
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Repeat your password'})
    )

    class Meta:
        model = NGOProfile
        fields = [
            'organization_name',
            'registration_number',
            'contact_person',
            'phone',
            'email',
            'address',
            'city',
            'state',
            'pincode',
            'capacity_kg_per_day',
            'operating_hours',
        ]
        widgets = {
            'organization_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Helping Hands Foundation'}),
            'registration_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Darpan / Trust / Society Reg. No.'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Manager / Director Name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Official contact phone'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Official NGO email'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Drop-off center / Head office address'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Mumbai'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Maharashtra'}),
            'pincode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '6-digit pincode'}),
            'capacity_kg_per_day': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 500'}),
            'operating_hours': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 09:00 AM - 09:00 PM'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
        }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username=username).exists():
            raise ValidationError("This username is already taken. Please choose another.")
        return username

    def clean_registration_number(self):
        reg = self.cleaned_data.get('registration_number')
        if NGOProfile.objects.filter(registration_number=reg).exists():
            raise ValidationError("An NGO with this registration number is already registered.")
        return reg

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', "Passwords do not match.")

        if password and len(password) < 6:
            self.add_error('password', "Password must be at least 6 characters long.")

        return cleaned_data

    @transaction.atomic
    def save(self, commit=True):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            email=self.cleaned_data['email'],
            password=self.cleaned_data['password'],
            first_name=self.cleaned_data['contact_person'],
        )
        UserProfile.objects.create(user=user, role=UserProfile.ROLE_NGO_MANAGER)

        ngo_profile = super().save(commit=False)
        ngo_profile.user = user
        if commit:
            ngo_profile.save()
        return user


class DonorProfileUpdateForm(forms.ModelForm):
    """Form for editing Donor profile."""
    first_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))

    class Meta:
        model = DonorProfile
        fields = [
            'donor_type',
            'organization_name',
            'phone',
            'address',
            'city',
            'state',
            'pincode',
            'latitude',
            'longitude',
            'avatar',
        ]
        widgets = {
            'donor_type': forms.Select(attrs={'class': 'form-select'}),
            'organization_name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state': forms.TextInput(attrs={'class': 'form-control'}),
            'pincode': forms.TextInput(attrs={'class': 'form-control'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
        }


class NGOProfileUpdateForm(forms.ModelForm):
    """Form for editing NGO Manager profile."""
    class Meta:
        model = NGOProfile
        fields = [
            'organization_name',
            'registration_number',
            'contact_person',
            'phone',
            'email',
            'address',
            'city',
            'state',
            'pincode',
            'capacity_kg_per_day',
            'operating_hours',
            'latitude',
            'longitude',
            'logo',
        ]
        widgets = {
            'organization_name': forms.TextInput(attrs={'class': 'form-control'}),
            'registration_number': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state': forms.TextInput(attrs={'class': 'form-control'}),
            'pincode': forms.TextInput(attrs={'class': 'form-control'}),
            'capacity_kg_per_day': forms.NumberInput(attrs={'class': 'form-control'}),
            'operating_hours': forms.TextInput(attrs={'class': 'form-control'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
        }
