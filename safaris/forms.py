from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import date
from .models import SafariPackage, SafariBooking, SafariCompany, SafariReview


# ============================================================
# SHARED WIDGET / STYLE HELPERS
# ============================================================
def _add_class(field, css_class='form-control'):
    """Add a CSS class to any widget (safely)."""
    existing = field.widget.attrs.get('class', '')
    field.widget.attrs['class'] = f'{existing} {css_class}'.strip()
    return field


# ============================================================
# SAFARI PACKAGE FORM (create / edit)
# ============================================================
class SafariPackageForm(forms.ModelForm):
    """
    Form for creating / editing a SafariPackage.
    Used in safari_create and safari_edit views.
    """

    class Meta:
        model = SafariPackage
        fields = [
            # Core
            'title', 'description',
            'safari_type', 'destination', 'specific_location',
            'duration', 'duration_days', 'duration_nights',
            'group_type', 'difficulty',

            # Company
            'company', 'company_name',

            # Group size
            'min_guests', 'max_guests', 'min_age',

            # Pricing
            'price_per_person', 'price_child',
            'single_supplement', 'deposit_required',
            'price_includes', 'price_excludes',

            # Listing type
            'listing_type',

            # Inclusions
            'includes_park_fees', 'includes_accommodation',
            'includes_meals', 'includes_transport',
            'includes_guide', 'includes_flights',
            'includes_airport_transfer',

            # Accommodation
            'accommodation_type', 'accommodation_name',

            # Itinerary summary
            'itinerary_summary',

            # Availability
            'available_from', 'available_to', 'departure_days',

            # Contact
            'host_name', 'host_email', 'host_phone', 'host_whatsapp',

            # Images
            'main_image', 'image_2', 'image_3', 'image_4',
            'image_5', 'image_6', 'image_7', 'image_8',

            # Virtual tour
            'virtual_tour_url', 'youtube_video_id',

            # Map & links
            'latitude', 'longitude', 'whatsapp_group_link',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'price_includes': forms.Textarea(attrs={'rows': 3}),
            'price_excludes': forms.Textarea(attrs={'rows': 3}),
            'itinerary_summary': forms.Textarea(attrs={'rows': 6}),
            'specific_location': forms.TextInput(attrs={'placeholder': 'e.g. Mara North Conservancy'}),
            'departure_days': forms.TextInput(attrs={'placeholder': 'e.g. Daily, Mon/Wed/Fri, On request'}),
            'available_from': forms.DateInput(attrs={'type': 'date'}),
            'available_to': forms.DateInput(attrs={'type': 'date'}),
            'host_phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'host_whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'youtube_video_id': forms.TextInput(attrs={'placeholder': 'e.g. dQw4w9WgXcQ'}),
            'virtual_tour_url': forms.URLInput(attrs={'placeholder': 'https://...'}),
            'whatsapp_group_link': forms.URLInput(attrs={'placeholder': 'https://chat.whatsapp.com/...'}),
            'latitude': forms.NumberInput(attrs={'step': '0.000001'}),
            'longitude': forms.NumberInput(attrs={'step': '0.000001'}),
        }

        labels = {
            'title': 'Safari Title',
            'safari_type': 'Safari Type',
            'destination': 'Destination',
            'specific_location': 'Specific Location / Camp',
            'duration': 'Duration Category',
            'duration_days': 'Number of Days',
            'duration_nights': 'Number of Nights',
            'group_type': 'Group Type',
            'difficulty': 'Difficulty Level',
            'company': 'Linked Safari Company (optional)',
            'company_name': 'Company Name (if not linked)',
            'min_guests': 'Minimum Guests',
            'max_guests': 'Maximum Guests',
            'min_age': 'Minimum Age (years)',
            'price_per_person': 'Price Per Person (KES)',
            'price_child': 'Child Price (KES)',
            'single_supplement': 'Single Room Supplement (KES)',
            'deposit_required': 'Deposit Required (KES)',
            'price_includes': "What's Included (comma-separated)",
            'price_excludes': "What's Excluded (comma-separated)",
            'listing_type': 'Listing Type',
            'includes_park_fees': 'Park fees included',
            'includes_accommodation': 'Accommodation included',
            'includes_meals': 'Meals included',
            'includes_transport': '4x4 Safari vehicle included',
            'includes_guide': 'Professional guide included',
            'includes_flights': 'Domestic flights included',
            'includes_airport_transfer': 'Airport transfer included',
            'accommodation_type': 'Accommodation Type',
            'accommodation_name': 'Lodge / Camp Name',
            'itinerary_summary': 'Itinerary Summary (day-by-day)',
            'available_from': 'Available From',
            'available_to': 'Available To',
            'departure_days': 'Departure Days',
            'host_name': 'Host / Contact Name',
            'host_email': 'Contact Email',
            'host_phone': 'Contact Phone',
            'host_whatsapp': 'WhatsApp Number',
            'main_image': 'Main Image',
            'image_2': 'Image 2',
            'image_3': 'Image 3',
            'image_4': 'Image 4',
            'image_5': 'Image 5',
            'image_6': 'Image 6',
            'image_7': 'Image 7',
            'image_8': 'Image 8',
            'virtual_tour_url': 'Virtual Tour URL',
            'youtube_video_id': 'YouTube Video ID',
            'latitude': 'Latitude',
            'longitude': 'Longitude',
            'whatsapp_group_link': 'WhatsApp Group Link',
        }

        help_texts = {
            'company': 'Link to an existing Safari Company, or leave blank and fill company_name.',
            'price_includes': 'e.g. Park fees, meals, accommodation, transport',
            'price_excludes': 'e.g. International flights, tips, personal items',
            'itinerary_summary': 'Brief overview — detailed days can be added via admin.',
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

        optional_fields = [
            'company', 'company_name', 'price_child', 'single_supplement',
            'deposit_required', 'price_includes', 'price_excludes',
            'accommodation_type', 'accommodation_name', 'itinerary_summary',
            'available_from', 'available_to', 'departure_days',
            'host_email', 'virtual_tour_url', 'youtube_video_id',
            'latitude', 'longitude', 'whatsapp_group_link',
            'specific_location',
        ]
        for name in optional_fields:
            if name in self.fields:
                self.fields[name].required = False

        for i in range(2, 9):
            fname = f'image_{i}'
            if fname in self.fields:
                self.fields[fname].required = False

    def clean(self):
        cleaned = super().clean()

        days = cleaned.get('duration_days') or 0
        nights = cleaned.get('duration_nights') or 0
        if nights > days:
            raise ValidationError('Nights cannot exceed days.')

        min_g = cleaned.get('min_guests') or 0
        max_g = cleaned.get('max_guests') or 0
        if max_g and min_g > max_g:
            raise ValidationError('Minimum guests cannot exceed maximum guests.')

        avail_from = cleaned.get('available_from')
        avail_to = cleaned.get('available_to')
        if avail_from and avail_to and avail_to < avail_from:
            raise ValidationError('"Available To" cannot be before "Available From".')

        price = cleaned.get('price_per_person')
        if price is not None and price <= 0:
            raise ValidationError('Price per person must be greater than zero.')

        return cleaned


# ============================================================
# SAFARI BOOKING FORM (public inquiry)
# ============================================================
class SafariBookingForm(forms.ModelForm):
    """
    Public booking / inquiry form for a SafariPackage.

    Accepts two optional kwargs:
      - safari : the SafariPackage being booked (used for guest caps)
      - user   : the logged-in user (used to prefill name/email)
    """

    class Meta:
        model = SafariBooking
        fields = [
            'guest_name', 'guest_email', 'guest_phone',
            'start_date', 'end_date',
            'number_of_adults', 'number_of_children', 'number_of_infants',
            'inquiry_type',
            'message', 'special_requests',
        ]

        widgets = {
            'guest_name': forms.TextInput(attrs={
                'placeholder': 'Your full name',
                'id': 'guest_name',
                'class': 'form-control',
            }),
            'guest_email': forms.EmailInput(attrs={
                'placeholder': 'you@example.com',
                'id': 'guest_email',
                'class': 'form-control',
            }),
            'guest_phone': forms.TextInput(attrs={
                'placeholder': '+254712345678',
                'id': 'guest_phone',
                'class': 'form-control',
            }),
            'start_date': forms.DateInput(attrs={
                'type': 'date',
                'id': 'start_date',
                'class': 'form-control',
            }),
            'end_date': forms.DateInput(attrs={
                'type': 'date',
                'id': 'end_date',
                'class': 'form-control',
            }),
            'number_of_adults': forms.NumberInput(attrs={
                'min': 1,
                'id': 'number_of_adults',
                'class': 'form-control',
            }),
            'number_of_children': forms.NumberInput(attrs={
                'min': 0,
                'id': 'number_of_children',
                'class': 'form-control',
            }),
            'number_of_infants': forms.NumberInput(attrs={
                'min': 0,
                'id': 'number_of_infants',
                'class': 'form-control',
            }),
            'inquiry_type': forms.Select(attrs={
                'id': 'inquiry_type',
                'class': 'form-select',
            }),
            'message': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Tell us about your dream safari...',
                'id': 'message',
                'class': 'form-control',
            }),
            'special_requests': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Dietary needs, accessibility, celebrations, etc.',
                'id': 'special_requests',
                'class': 'form-control',
            }),
        }

        labels = {
            'guest_name': 'Full Name',
            'guest_email': 'Email Address',
            'guest_phone': 'Phone / WhatsApp',
            'start_date': 'Preferred Start Date',
            'end_date': 'Preferred End Date',
            'number_of_adults': 'Adults',
            'number_of_children': 'Children',
            'number_of_infants': 'Infants',
            'inquiry_type': 'Inquiry Type',
            'message': 'Your Message',
            'special_requests': 'Special Requests',
        }

    def __init__(self, *args, **kwargs):
        # ← THE FIX: pop the extra kwargs BEFORE calling super()
        self.safari = kwargs.pop('safari', None)
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        # Add CSS classes
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, forms.Select):
                _add_class(field, 'form-select')
            else:
                _add_class(field, 'form-control')

        # Set defaults
        self.fields['number_of_adults'].initial = 2
        self.fields['number_of_children'].initial = 0
        self.fields['number_of_infants'].initial = 0
        self.fields['inquiry_type'].initial = 'booking'

        # Range validation
        self.fields['number_of_adults'].widget.attrs['min'] = 1
        self.fields['number_of_adults'].widget.attrs['max'] = 50
        self.fields['number_of_children'].widget.attrs['min'] = 0
        self.fields['number_of_children'].widget.attrs['max'] = 20
        self.fields['number_of_infants'].widget.attrs['min'] = 0
        self.fields['number_of_infants'].widget.attrs['max'] = 10

        # Fresh min date per request
        if 'start_date' in self.fields:
            self.fields['start_date'].widget.attrs['min'] = date.today().isoformat()
        if 'end_date' in self.fields:
            self.fields['end_date'].widget.attrs['min'] = date.today().isoformat()

        # Prefill for logged-in users
        if self.user and self.user.is_authenticated:
            if not self.initial.get('guest_email'):
                self.fields['guest_email'].initial = self.user.email
            if not self.initial.get('guest_name'):
                full_name = (
                    f"{self.user.first_name} {self.user.last_name}".strip()
                    or self.user.username
                )
                self.fields['guest_name'].initial = full_name

        # Cap adults at safari.max_guests
        if self.safari:
            max_g = getattr(self.safari, 'max_guests', None)
            if max_g:
                self.fields['number_of_adults'].widget.attrs['max'] = max_g
            min_g = getattr(self.safari, 'min_guests', None)
            if min_g:
                self.fields['number_of_adults'].widget.attrs['min'] = min_g
                self.fields['number_of_adults'].initial = min_g

    def clean(self):
        cleaned = super().clean()

        start = cleaned.get('start_date')
        end = cleaned.get('end_date')

        if bool(start) != bool(end):
            raise ValidationError(
                'Please provide both start and end dates, or leave both blank.'
            )

        if start and end and end < start:
            raise ValidationError('End date cannot be before start date.')

        if start and start < timezone.now().date():
            raise ValidationError('Start date cannot be in the past.')

        adults = cleaned.get('number_of_adults') or 0
        if adults < 1:
            raise ValidationError('At least one adult is required.')

        # Capacity check
        if self.safari and getattr(self.safari, 'max_guests', None):
            total = (
                (cleaned.get('number_of_adults') or 0)
                + (cleaned.get('number_of_children') or 0)
                + (cleaned.get('number_of_infants') or 0)
            )
            if total > self.safari.max_guests:
                raise ValidationError(
                    f'This safari accommodates up to {self.safari.max_guests} guests.'
                )

        return cleaned


# ============================================================
# SAFARI COMPANY FORM (optional — for creating companies)
# ============================================================
class SafariCompanyForm(forms.ModelForm):
    """
    Form for creating/editing a SafariCompany.
    """

    class Meta:
        model = SafariCompany
        fields = [
            'name', 'description', 'company_type',
            'logo', 'cover_image',
            'contact_person', 'email', 'phone', 'whatsapp', 'website',
            'headquarters', 'address',
            'license_number', 'year_established',
        ]

        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'address': forms.Textarea(attrs={'rows': 2}),
            'phone': forms.TextInput(attrs={'placeholder': '+254712345678'}),
            'whatsapp': forms.TextInput(attrs={'placeholder': '+254712345678'}),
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
            'logo', 'cover_image', 'website', 'address',
            'license_number', 'year_established', 'contact_person',
        ]:
            if name in self.fields:
                self.fields[name].required = False


# ============================================================
# SAFARI REVIEW FORM (optional — for template-based reviews)
# ============================================================
class SafariReviewForm(forms.ModelForm):
    """
    Form for SafariReview.
    (The API view uses JSON, but this can be used in templates too.)
    """

    class Meta:
        model = SafariReview
        fields = ['rating', 'title', 'comment', 'visited_date']

        widgets = {
            'rating': forms.Select(choices=[
                (5, '★★★★★ Excellent'),
                (4, '★★★★ Very Good'),
                (3, '★★★ Average'),
                (2, '★★ Poor'),
                (1, '★ Terrible'),
            ]),
            'title': forms.TextInput(attrs={'placeholder': 'e.g. "Amazing experience!"'}),
            'comment': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Share your experience...'
            }),
            'visited_date': forms.DateInput(attrs={'type': 'date'}),
        }

        labels = {
            'rating': 'Your Rating',
            'title': 'Review Title',
            'comment': 'Your Review',
            'visited_date': 'Date You Visited',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Select):
                _add_class(field, 'form-select')
            else:
                _add_class(field, 'form-control')

        self.fields['title'].required = False
        self.fields['visited_date'].required = False