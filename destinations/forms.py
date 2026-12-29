from django import forms
from django.utils import timezone

from .models import DestinationBooking


class DestinationBookingForm(forms.ModelForm):
    """
    Field names MUST match the selectors in destination_detail.html:
      start_date, end_date, number_of_adults, number_of_children,
      number_of_infants, guest_name, guest_email, guest_phone,
      inquiry_type, message, special_requests
    """

    start_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
        }),
    )
    end_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
        }),
    )
    number_of_adults = forms.IntegerField(
        min_value=1, initial=1,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1, 'max': 30, 'step': 1,
        }),
    )
    number_of_children = forms.IntegerField(
        min_value=0, initial=0, required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 0, 'max': 30, 'step': 1,
        }),
    )
    number_of_infants = forms.IntegerField(
        min_value=0, initial=0, required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 0, 'max': 10, 'step': 1,
        }),
    )
    guest_name = forms.CharField(
        max_length=120,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your full name',
            'autocomplete': 'name',
        }),
    )
    guest_email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'you@example.com',
            'autocomplete': 'email',
        }),
    )
    guest_phone = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '+254 7XX XXX XXX',
            'autocomplete': 'tel',
        }),
    )
    inquiry_type = forms.ChoiceField(
        required=False,
        choices=[
            ('', 'Select…'),
            ('booking', 'Booking request'),
            ('quote', 'Request a quote'),
            ('info', 'General inquiry'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Anything we should know?',
        }),
    )
    special_requests = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'Dietary needs, accessibility, etc.',
        }),
    )

    class Meta:
        model = DestinationBooking
        fields = [
            'start_date', 'end_date',
            'number_of_adults', 'number_of_children', 'number_of_infants',
            'guest_name', 'guest_email', 'guest_phone',
            'inquiry_type', 'message', 'special_requests',
        ]

    # ---- Validation -------------------------------------------------------
    def clean_start_date(self):
        d = self.cleaned_data['start_date']
        if d < timezone.now().date():
            raise forms.ValidationError('Start date cannot be in the past.')
        return d

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        adults = cleaned.get('number_of_adults') or 0
        children = cleaned.get('number_of_children') or 0

        if start and end and end < start:
            self.add_error('end_date', 'End date cannot be before start date.')

        if adults < 1:
            self.add_error('number_of_adults', 'At least 1 adult is required.')

        # Enforce destination.max_guests if we know the destination.
        # The view sets `form.instance.destination` before calling is_valid()
        # OR the destination is passed via __init__ below.
        dest = getattr(self.instance, 'destination', None)
        if dest and getattr(dest, 'max_guests', None):
            if adults + children > dest.max_guests:
                raise forms.ValidationError(
                    f'This destination allows a maximum of '
                    f'{dest.max_guests} guests.'
                )
        return cleaned