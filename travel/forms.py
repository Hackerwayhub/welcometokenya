from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import date
from .models import (
    TransferService,
    SGRBooking,
    FlightBooking,
    CarHire,
    TravelBooking,
    TravelReview,
)


# ============================================================
# SHARED WIDGET / STYLE HELPERS
# ============================================================
def _add_class(field, css_class='form-control'):
    existing = field.widget.attrs.get('class', '')
    field.widget.attrs['class'] = f'{existing} {css_class}'.strip()
    return field


# ============================================================
# UNIVERSAL TRAVEL BOOKING FORM
# ============================================================
class TravelBookingForm(forms.ModelForm):
    """
    Universal booking form — adapts to service_type.

    service_type ∈ {'transfer', 'sgr', 'flight', 'car_hire'}

    Accepts optional kwargs:
      - service_type : str    — which fields to show
      - service_obj  : Model  — the TransferService/SGRBooking/FlightBooking/CarHire
                                being booked (used for capacity caps + initials)
      - user         : User   — logged-in user (prefills name/email)
    """

    def __init__(self, *args, service_type='transfer', **kwargs):
        # ← THE FIX: pop extra kwargs BEFORE calling super()
        self.service_type = service_type
        self.service_obj = kwargs.pop('service_obj', None)
        self.user = kwargs.pop('user', None)

        super().__init__(*args, **kwargs)

        # ============================================================
        # ★ FIX: bind the service FK on the instance BEFORE validation runs.
        # TravelBooking.clean() requires exactly one FK set, so it must be
        # set here — the view's setattr() happens after is_valid() and is
        # too late. This makes form.is_valid() pass for all 4 service types.
        # ============================================================
        if self.service_obj is not None:
            fk_map = {
                'transfer': 'transfer_service',
                'sgr':      'sgr_booking',
                'flight':   'flight_booking',
                'car_hire': 'car_hire',
            }
            fk_name = fk_map.get(service_type)
            if fk_name:
                setattr(self.instance, fk_name, self.service_obj)
                self.instance.service_type = service_type

        # ---- Base fields everyone needs ----
        base_fields = [
            'guest_name', 'guest_email', 'guest_phone',
            'number_of_adults', 'number_of_children', 'number_of_infants',
            'message', 'special_requests',
        ]

        # ---- Service-specific extras ----
        extra_fields = {
            'transfer': ['travel_date', 'pickup_time', 'flight_number'],
            'sgr': ['travel_date'],
            'flight': ['travel_date', 'return_date'],
            'car_hire': ['travel_date', 'return_date', 'rental_days',
                         'needs_driver', 'driver_license_number'],
        }

        # Only keep the fields relevant to this service_type
        allowed = set(base_fields + extra_fields.get(service_type, []))
        for fname in list(self.fields.keys()):
            if fname not in allowed:
                del self.fields[fname]

        # ---- Apply classes + id attrs to every widget ----
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                _add_class(field, 'form-select')
            else:
                _add_class(field, 'form-control')
            # ★ Add id attr for the booking sheet JS to find by ID
            if 'id' not in widget.attrs:
                widget.attrs['id'] = name

        # ---- Min / max hints ----
        if 'number_of_adults' in self.fields:
            self.fields['number_of_adults'].widget.attrs.update({'min': 1, 'max': 50})
            self.fields['number_of_adults'].initial = 1
        if 'number_of_children' in self.fields:
            self.fields['number_of_children'].widget.attrs.update({'min': 0, 'max': 20})
            self.fields['number_of_children'].initial = 0
        if 'number_of_infants' in self.fields:
            self.fields['number_of_infants'].widget.attrs.update({'min': 0, 'max': 10})
            self.fields['number_of_infants'].initial = 0
        if 'rental_days' in self.fields:
            self.fields['rental_days'].widget.attrs.update({'min': 1, 'max': 365})

        # ---- Fresh min dates per request ----
        for fname in ('travel_date', 'return_date'):
            if fname in self.fields:
                self.fields[fname].widget.attrs['min'] = date.today().isoformat()

        # ---- Service-specific tweaks ----
        if service_type == 'transfer':
            if 'pickup_time' in self.fields:
                self.fields['pickup_time'].widget = forms.TimeInput(
                    attrs={'type': 'time', 'id': 'pickup_time', 'class': 'form-control'}
                )
            if 'flight_number' in self.fields:
                self.fields['flight_number'].help_text = (
                    'If this is an airport pickup, add your flight number '
                    'so we can track it.'
                )

        if service_type == 'car_hire':
            if 'needs_driver' in self.fields:
                self.fields['needs_driver'].label = (
                    'I want a chauffeur (driver included)'
                )
            if 'driver_license_number' in self.fields:
                self.fields['driver_license_number'].help_text = (
                    'Required for self-drive rentals. Must be valid for at least 2 years.'
                )

        if service_type == 'flight':
            if 'return_date' in self.fields:
                self.fields['return_date'].help_text = (
                    'Only if you are booking a round trip.'
                )

        # ---- Prefill for logged-in users ----
        if self.user and self.user.is_authenticated:
            if 'guest_email' in self.fields and not self.initial.get('guest_email'):
                self.fields['guest_email'].initial = self.user.email
            if 'guest_name' in self.fields and not self.initial.get('guest_name'):
                full_name = (
                    f"{self.user.first_name} {self.user.last_name}".strip()
                    or self.user.username
                )
                self.fields['guest_name'].initial = full_name

        # ---- Capacity capping from service_obj ----
        if self.service_obj:
            if service_type == 'transfer':
                max_p = getattr(self.service_obj, 'max_passengers', None)
                if max_p and 'number_of_adults' in self.fields:
                    self.fields['number_of_adults'].widget.attrs['max'] = max_p
                    self.fields['number_of_adults'].initial = 1

            if service_type == 'sgr':
                total_seats = getattr(self.service_obj, 'seats_available', None)
                if total_seats and 'number_of_adults' in self.fields:
                    self.fields['number_of_adults'].widget.attrs['max'] = total_seats

            if service_type == 'flight':
                total_seats = getattr(self.service_obj, 'seats_available', None)
                if total_seats and 'number_of_adults' in self.fields:
                    self.fields['number_of_adults'].widget.attrs['max'] = total_seats

    class Meta:
        model = TravelBooking
        fields = '__all__'  # trimmed dynamically in __init__

        widgets = {
            'guest_name': forms.TextInput(attrs={'placeholder': 'Your full name'}),
            'guest_email': forms.EmailInput(attrs={'placeholder': 'you@example.com'}),
            'guest_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'travel_date': forms.DateInput(attrs={'type': 'date'}),
            'return_date': forms.DateInput(attrs={'type': 'date'}),
            'pickup_time': forms.TimeInput(attrs={'type': 'time'}),
            'flight_number': forms.TextInput(attrs={'placeholder': 'e.g. KQ100'}),
            'rental_days': forms.NumberInput(attrs={'min': 1}),
            'message': forms.Textarea(attrs={'rows': 4}),
            'special_requests': forms.Textarea(attrs={'rows': 3}),
        }

        labels = {
            'guest_name': 'Full Name',
            'guest_email': 'Email Address',
            'guest_phone': 'Phone / WhatsApp',
            'travel_date': 'Travel Date',
            'return_date': 'Return Date',
            'pickup_time': 'Pickup Time',
            'flight_number': 'Flight Number',
            'rental_days': 'Number of Rental Days',
            'needs_driver': 'Include a Chauffeur',
            'driver_license_number': "Driver's License Number",
            'number_of_adults': 'Adults',
            'number_of_children': 'Children',
            'number_of_infants': 'Infants',
            'message': 'Message (optional)',
            'special_requests': 'Special Requests',
        }

    def clean(self):
        cleaned = super().clean()

        travel_date = cleaned.get('travel_date')
        return_date = cleaned.get('return_date')
        today = timezone.now().date()

        if travel_date and travel_date < today:
            raise ValidationError('Travel date cannot be in the past.')

        if travel_date and return_date and return_date < travel_date:
            raise ValidationError('Return date cannot be before travel date.')

        # ---- Car hire ----
        if self.service_type == 'car_hire':
            if not travel_date:
                raise ValidationError('Please provide a pickup date for car hire.')
            if not return_date and not cleaned.get('rental_days'):
                raise ValidationError(
                    'Please provide a return date OR the number of rental days.'
                )
            if not cleaned.get('needs_driver') and not cleaned.get('driver_license_number'):
                raise ValidationError(
                    "A driver's license number is required for self-drive rentals."
                )

        # ---- Transfer ----
        if self.service_type == 'transfer':
            if not cleaned.get('pickup_time'):
                raise ValidationError('Pickup time is required for transfers.')
            # Capacity check against max_passengers
            if self.service_obj:
                max_p = getattr(self.service_obj, 'max_passengers', None)
                if max_p:
                    total = (
                        (cleaned.get('number_of_adults') or 0)
                        + (cleaned.get('number_of_children') or 0)
                        + (cleaned.get('number_of_infants') or 0)
                    )
                    if total > max_p:
                        raise ValidationError(
                            f'This vehicle accommodates up to {max_p} passengers.'
                        )

        # ---- SGR ----
        if self.service_type == 'sgr' and not travel_date:
            raise ValidationError('Please pick your travel date.')

        # ---- Flight ----
        if self.service_type == 'flight' and not travel_date:
            raise ValidationError('Please pick your departure date.')

        # ---- At least 1 adult ----
        adults = cleaned.get('number_of_adults') or 0
        if adults < 1:
            raise ValidationError('At least one adult is required.')

        return cleaned


# ============================================================
# TRANSFER SERVICE FORM (create/edit)
# ============================================================
class TransferServiceForm(forms.ModelForm):
    """Form for creating/editing a TransferService."""

    class Meta:
        model = TransferService
        fields = [
            'title', 'description',
            'transfer_type', 'vehicle_type', 'vehicle_model',
            'pickup_location', 'pickup_address',
            'dropoff_location', 'dropoff_address', 'distance_km',
            'max_passengers', 'max_luggage',
            'base_price', 'price_per_km', 'night_surcharge',
            'free_waiting_minutes', 'waiting_fee_per_hour',
            'features', 'is_wheelchair_accessible',
            'has_ac', 'has_wifi', 'has_baby_seat',
            'host_name', 'host_email', 'host_phone', 'host_whatsapp',
            'is_available', 'operating_hours', 'advance_booking_hours',
            'main_image', 'image_2', 'image_3', 'image_4',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'pickup_address': forms.TextInput(attrs={'placeholder': 'e.g. JKIA Terminal 1A, Arrivals'}),
            'dropoff_address': forms.TextInput(attrs={'placeholder': 'e.g. Hilton Garden Inn, Nairobi'}),
            'host_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'host_whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'vehicle_model': forms.TextInput(attrs={'placeholder': 'e.g. Toyota Hiace, Mercedes E-Class'}),
            'operating_hours': forms.TextInput(attrs={'placeholder': 'e.g. 24/7 or 6am-10pm'}),
            'features': forms.Textarea(attrs={'rows': 2, 'placeholder': '["meet_greet", "flight_tracking"]'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                _add_class(field, 'form-select')
            elif isinstance(widget, forms.FileInput):
                _add_class(field, 'form-control-file')
            else:
                _add_class(field, 'form-control')

        for name in [
            'pickup_address', 'dropoff_address', 'distance_km',
            'price_per_km', 'night_surcharge', 'vehicle_model',
            'host_email', 'image_2', 'image_3', 'image_4',
            'features',
        ]:
            if name in self.fields:
                self.fields[name].required = False

        self.fields['operating_hours'].initial = '24/7'
        self.fields['free_waiting_minutes'].initial = 60
        self.fields['has_ac'].initial = True


# ============================================================
# SGR BOOKING FORM (create/edit schedule)
# ============================================================
class SGRBookingForm(forms.ModelForm):
    """Form for creating/editing an SGR schedule."""

    class Meta:
        model = SGRBooking
        fields = [
            'title', 'description',
            'route', 'train_class',
            'departure_station', 'arrival_station',
            'departure_time', 'arrival_time',
            'duration_hours', 'operating_days',
            'adult_price', 'child_price', 'infant_price', 'booking_fee',
            'total_seats', 'seats_available',
            'has_wifi', 'has_power_outlets', 'has_air_conditioning',
            'has_food_service', 'has_restroom', 'has_luggage_rack',
            'has_entertainment',
            'host_name', 'host_email', 'host_phone', 'host_whatsapp',
            'main_image', 'image_2', 'image_3',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'departure_time': forms.TimeInput(attrs={'type': 'time'}),
            'arrival_time': forms.TimeInput(attrs={'type': 'time'}),
            'operating_days': forms.TextInput(attrs={'placeholder': 'e.g. Daily, Mon-Fri'}),
            'host_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'host_whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                _add_class(field, 'form-select')
            elif isinstance(widget, forms.FileInput):
                _add_class(field, 'form-control-file')
            else:
                _add_class(field, 'form-control')

        for name in ['child_price', 'host_email', 'image_2', 'image_3']:
            if name in self.fields:
                self.fields[name].required = False

        self.fields['operating_days'].initial = 'daily'
        self.fields['booking_fee'].initial = 100

    def clean(self):
        cleaned = super().clean()
        dep = cleaned.get('departure_time')
        arr = cleaned.get('arrival_time')
        if dep and arr and arr == dep:
            raise ValidationError('Arrival time cannot equal departure time.')
        if cleaned.get('seats_available') and cleaned.get('total_seats'):
            if cleaned['seats_available'] > cleaned['total_seats']:
                raise ValidationError('Available seats cannot exceed total seats.')
        return cleaned


# ============================================================
# FLIGHT BOOKING FORM (create/edit)
# ============================================================
class FlightBookingForm(forms.ModelForm):
    """Form for creating/editing a flight schedule."""

    class Meta:
        model = FlightBooking
        fields = [
            'title', 'description',
            'flight_type', 'trip_type', 'cabin_class',
            'airline', 'flight_number',
            'departure_airport', 'arrival_airport',
            'departure_date', 'departure_time',
            'arrival_date', 'arrival_time', 'duration_hours',
            'return_date', 'return_time',
            'adult_price', 'child_price', 'infant_price',
            'taxes_and_fees', 'booking_fee',
            'total_seats', 'seats_available',
            'hand_baggage_kg', 'checked_baggage_kg',
            'has_wifi', 'has_meal', 'has_entertainment',
            'has_power_outlet', 'has_extra_legroom',
            'host_name', 'host_email', 'host_phone', 'host_whatsapp',
            'main_image', 'image_2', 'image_3',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'departure_date': forms.DateInput(attrs={'type': 'date'}),
            'arrival_date': forms.DateInput(attrs={'type': 'date'}),
            'return_date': forms.DateInput(attrs={'type': 'date'}),
            'departure_time': forms.TimeInput(attrs={'type': 'time'}),
            'arrival_time': forms.TimeInput(attrs={'type': 'time'}),
            'return_time': forms.TimeInput(attrs={'type': 'time'}),
            'flight_number': forms.TextInput(attrs={'placeholder': 'e.g. KQ100'}),
            'host_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'host_whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                _add_class(field, 'form-select')
            elif isinstance(widget, forms.FileInput):
                _add_class(field, 'form-control-file')
            else:
                _add_class(field, 'form-control')

        for name in [
            'title', 'description', 'flight_number',
            'arrival_date', 'arrival_time', 'duration_hours',
            'return_date', 'return_time',
            'child_price', 'host_email', 'image_2', 'image_3',
        ]:
            if name in self.fields:
                self.fields[name].required = False

        self.fields['taxes_and_fees'].initial = 0
        self.fields['booking_fee'].initial = 200
        self.fields['trip_type'].initial = 'one_way'

    def clean(self):
        cleaned = super().clean()

        dep_date = cleaned.get('departure_date')
        ret_date = cleaned.get('return_date')
        today = timezone.now().date()

        if dep_date and dep_date < today:
            raise ValidationError('Departure date cannot be in the past.')

        if cleaned.get('trip_type') == 'round_trip':
            if not ret_date:
                raise ValidationError('Return date is required for round-trip flights.')
            if ret_date < dep_date:
                raise ValidationError('Return date cannot be before departure date.')

        if cleaned.get('seats_available') and cleaned.get('total_seats'):
            if cleaned['seats_available'] > cleaned['total_seats']:
                raise ValidationError('Available seats cannot exceed total seats.')

        return cleaned


# ============================================================
# CAR HIRE FORM (create/edit)
# ============================================================
class CarHireForm(forms.ModelForm):
    """Form for creating/editing a CarHire listing."""

    class Meta:
        model = CarHire
        fields = [
            'title', 'description',
            'car_type', 'make', 'model', 'year', 'color', 'registration_number',
            'transmission', 'fuel_type', 'seats', 'doors', 'luggage_capacity',
            'rental_type', 'with_driver', 'driver_fee_per_day',
            'price_per_day', 'price_per_week', 'price_per_month',
            'extra_km_rate', 'free_km_per_day', 'security_deposit',
            'pickup_location', 'pickup_address', 'delivery_fee',
            'min_driver_age', 'min_license_years', 'advance_booking_hours',
            'features', 'has_ac', 'has_gps', 'has_wifi',
            'has_child_seat', 'is_wheelchair_accessible',
            'insurance_included', 'insurance_details', 'fuel_policy',
            'host_name', 'host_email', 'host_phone', 'host_whatsapp',
            'main_image', 'image_2', 'image_3', 'image_4', 'image_5', 'image_6',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'make': forms.TextInput(attrs={'placeholder': 'e.g. Toyota'}),
            'model': forms.TextInput(attrs={'placeholder': 'e.g. Prado'}),
            'registration_number': forms.TextInput(attrs={'placeholder': 'e.g. KDA 123A'}),
            'color': forms.TextInput(attrs={'placeholder': 'e.g. Pearl White'}),
            'pickup_address': forms.TextInput(attrs={'placeholder': 'e.g. Westlands, Nairobi'}),
            'host_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'host_whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'features': forms.Textarea(attrs={'rows': 2, 'placeholder': '["ac", "gps", "child_seat"]'}),
            'insurance_details': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                _add_class(field, 'form-select')
            elif isinstance(widget, forms.FileInput):
                _add_class(field, 'form-control-file')
            else:
                _add_class(field, 'form-control')

        for name in [
            'title', 'description', 'year', 'color', 'registration_number',
            'price_per_week', 'price_per_month',
            'pickup_address', 'delivery_fee',
            'insurance_details', 'features',
            'host_email', 'image_2', 'image_3', 'image_4', 'image_5', 'image_6',
        ]:
            if name in self.fields:
                self.fields[name].required = False

        self.fields['has_ac'].initial = True
        self.fields['insurance_included'].initial = True
        self.fields['min_driver_age'].initial = 23
        self.fields['min_license_years'].initial = 2
        self.fields['fuel_policy'].initial = 'full_to_full'
        self.fields['rental_type'].initial = 'both'

    def clean(self):
        cleaned = super().clean()

        daily = cleaned.get('price_per_day') or 0
        weekly = cleaned.get('price_per_week')
        if weekly and daily and weekly >= daily * 7:
            raise ValidationError(
                'Weekly price should be less than 7× daily price '
                '(otherwise there is no discount).'
            )

        monthly = cleaned.get('price_per_month')
        if monthly and daily and monthly >= daily * 30:
            raise ValidationError(
                'Monthly price should be less than 30× daily price.'
            )

        if cleaned.get('with_driver') and (cleaned.get('driver_fee_per_day') or 0) <= 0:
            raise ValidationError(
                'If a driver is included, please set the driver fee per day.'
            )

        return cleaned


# ============================================================
# TRAVEL REVIEW FORM (optional — for template-based reviews)
# ============================================================
class TravelReviewForm(forms.ModelForm):
    """
    Form for TravelReview.
    (API view uses JSON, but this can be used in templates too.)
    """

    class Meta:
        model = TravelReview
        fields = ['rating', 'comment']

        widgets = {
            'rating': forms.Select(choices=[
                (5, '★★★★★ Excellent'),
                (4, '★★★★ Very Good'),
                (3, '★★★ Average'),
                (2, '★★ Poor'),
                (1, '★ Terrible'),
            ]),
            'comment': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Share your experience...'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Select):
                _add_class(field, 'form-select')
            else:
                _add_class(field, 'form-control')
        self.fields['comment'].required = False