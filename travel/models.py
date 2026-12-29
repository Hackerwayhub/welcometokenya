from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.conf import settings
from django.utils.text import slugify
import uuid
import urllib.parse


# ============================================================
# SHARED VALIDATORS
# ============================================================
phone_validator = RegexValidator(
    regex=r'^\+?1?\d{9,15}$',
    message="Phone number must be entered in the format: '+254712345678'"
)


# ============================================================
# 1. AIRPORT / SGR TRANSFER
# ============================================================
class TransferService(models.Model):
    """
    JKIA Airport Transfers & SGR (Madaraka Express) Transfers
    Covers pickups/drops between airports, SGR stations, hotels, and homes.
    """

    TRANSFER_TYPE_CHOICES = [
        ('jkia_pickup', 'JKIA Airport Pickup'),
        ('jkia_dropoff', 'JKIA Airport Dropoff'),
        ('sgr_pickup', 'SGR Station Pickup'),
        ('sgr_dropoff', 'SGR Station Dropoff'),
        ('hotel_transfer', 'Hotel / Home Transfer'),
        ('city_tour_transfer', 'City Tour Transfer'),
    ]

    VEHICLE_TYPE_CHOICES = [
        ('sedan', 'Sedan (1-3 passengers)'),
        ('suv', 'SUV (1-5 passengers)'),
        ('van', 'Van (1-10 passengers)'),
        ('minibus', 'Minibus (1-14 passengers)'),
        ('bus', 'Bus (15+ passengers)'),
    ]

    PICKUP_LOCATIONS = [
        ('jkia_terminal_1a', 'JKIA Terminal 1A'),
        ('jkia_terminal_1b', 'JKIA Terminal 1B'),
        ('jkia_terminal_1c', 'JKIA Terminal 1C'),
        ('jkia_terminal_2', 'JKIA Terminal 2'),
        ('wilson_airport', 'Wilson Airport'),
        ('sgr_nairobi_terminus', 'SGR Nairobi Terminus (Syokimau)'),
        ('sgr_mombasa_terminus', 'SGR Mombasa Terminus (Miritini)'),
        ('sgr_vip', 'SGR VIP Lounge'),
        ('nairobi_cbd', 'Nairobi CBD'),
        ('westlands', 'Westlands'),
        ('kilimani', 'Kilimani'),
        ('karen', 'Karen'),
        ('runda', 'Runda'),
        ('mombasa', 'Mombasa'),
        ('diani', 'Diani'),
        ('naivasha', 'Naivasha'),
        ('nakuru', 'Nakuru'),
        ('other', 'Other (specify in address)'),
    ]

    SERVICE_FEATURES = [
        ('meet_greet', 'Meet & Greet with Signage'),
        ('flight_tracking', 'Real-time Flight Tracking'),
        ('child_seat', 'Child Seat Available'),
        ('wifi_onboard', 'Onboard Wi-Fi'),
        ('water_bottles', 'Complimentary Water'),
        ('english_driver', 'English-speaking Driver'),
        ('swahili_driver', 'Swahili-speaking Driver'),
        ('luggage_assistance', 'Luggage Assistance'),
        ('24_7_support', '24/7 Support'),
        ('fixed_price', 'Fixed Price (No Hidden Fees)'),
    ]

    # Core Info
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    transfer_type = models.CharField(max_length=30, choices=TRANSFER_TYPE_CHOICES)
    vehicle_type = models.CharField(max_length=20, choices=VEHICLE_TYPE_CHOICES, default='sedan')
    vehicle_model = models.CharField(max_length=100, blank=True,
                                     help_text="e.g. Toyota Premio, Mercedes E-Class")

    # Route
    pickup_location = models.CharField(max_length=50, choices=PICKUP_LOCATIONS)
    pickup_address = models.CharField(max_length=300, blank=True, null=True,
                                     help_text="Exact pickup address")
    dropoff_location = models.CharField(max_length=50, choices=PICKUP_LOCATIONS)
    dropoff_address = models.CharField(max_length=300, blank=True, null=True,
                                      help_text="Exact dropoff address")
    distance_km = models.DecimalField(max_digits=6, decimal_places=1, blank=True, null=True)

    # Capacity
    max_passengers = models.PositiveIntegerField(default=3)
    max_luggage = models.PositiveIntegerField(default=3, help_text="Max large suitcases")

    # Pricing
    base_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Base price (KES)")
    price_per_km = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True,
                                      help_text="Extra per km (KES)")
    night_surcharge = models.DecimalField(max_digits=8, decimal_places=2, default=0,
                                         help_text="Surcharge for 10pm-6am (KES)")
    free_waiting_minutes = models.PositiveIntegerField(
        default=60,
        help_text="Free waiting time (minutes) before fee applies"
    )
    waiting_fee_per_hour = models.DecimalField(
        max_digits=8, decimal_places=2, default=0,
        help_text="Fee per extra hour of waiting (KES)"
    )

    # Features (store list of feature keys from SERVICE_FEATURES)
    features = models.JSONField(default=list, blank=True)

    is_wheelchair_accessible = models.BooleanField(default=False)
    has_ac = models.BooleanField(default=True)
    has_wifi = models.BooleanField(default=False)
    has_baby_seat = models.BooleanField(default=False)

    # Contact
    host_name = models.CharField(max_length=100, blank=True)
    host_email = models.EmailField(max_length=255, blank=True, null=True)
    host_phone = models.CharField(max_length=15, validators=[phone_validator])
    host_whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # Status
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    bookings_count = models.PositiveIntegerField(default=0)

    # Availability
    is_available = models.BooleanField(default=True)
    operating_hours = models.CharField(max_length=100, default='24/7',
                                      help_text="e.g. 24/7 or 6am-10pm")
    advance_booking_hours = models.PositiveIntegerField(
        default=2, help_text="Min hours notice required"
    )

    # Images
    main_image = models.ImageField(upload_to='travel/transfers/main/')
    image_2 = models.ImageField(upload_to='travel/transfers/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='travel/transfers/extra/', blank=True, null=True)
    image_4 = models.ImageField(upload_to='travel/transfers/extra/', blank=True, null=True)

    # User
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transfer_services',
                            null=True, blank=True, verbose_name='Service Owner')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_transfer_type_display()} - {self.get_vehicle_type_display()} ({self.base_price} KES)"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f"{self.title}-{uuid.uuid4().hex[:8]}")
        if self.user and not self.host_email:
            self.host_email = self.user.email
        if self.user and not self.host_name:
            full_name = f"{self.user.first_name} {self.user.last_name}".strip()
            self.host_name = full_name if full_name else self.user.username
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('transfer_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.host_whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.host_phone}"

    def admin_whatsapp_link(self):
        message = "Hello bnb.co.ke! I'd like to book a transfer:\n"
        message += f"Service: {self.title}\n"
        message += f"Type: {self.get_transfer_type_display()}\n"
        message += f"Vehicle: {self.get_vehicle_type_display()}\n"
        message += f"Pickup: {self.get_pickup_location_display()} - {self.pickup_address or ''}\n"
        message += f"Dropoff: {self.get_dropoff_location_display()} - {self.dropoff_address or ''}\n"
        message += f"Price: KES {self.base_price:,.0f}\n"
        message += f"\nView: https://bnb.co.ke/transfer/{self.slug}/\n"

        host_num = str(self.host_phone).replace('+', '').replace(' ', '')
        if host_num.startswith('254'):
            host_num = host_num[3:]
        elif host_num.startswith('0'):
            host_num = host_num[1:]
        formatted_num = f"{host_num[:3]}-{host_num[3:6]}-{host_num[6:]}" if len(host_num) >= 9 else host_num
        hex_suffix = uuid.uuid5(uuid.NAMESPACE_DNS, str(self.id)).hex[:4].upper()
        message += f"\nRef: BNB-TR-{formatted_num}-{hex_suffix}"

        return f"https://wa.me/{self.admin_contact.replace('+', '')}?text={urllib.parse.quote(message)}"

    def admin_call_link(self):
        return f"tel:{self.admin_contact}"

    @property
    def formatted_price(self):
        return f"KES {self.base_price:,.0f}"

    # ---- NEW: image helpers (fixes _transfer_card.html rendering) ----
    @property
    def all_images(self):
        """Return all non-empty image fields for this transfer."""
        images = []
        for field in ['main_image', 'image_2', 'image_3', 'image_4']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "Transfer Service"
        verbose_name_plural = "Transfer Services"


# ============================================================
# 2. CAR HIRE (Self-drive & Chauffeur-driven rentals)
# ============================================================
class CarHire(models.Model):
    """
    Car hire / rental services.
    Covers self-drive, chauffeur-driven, and long-term rentals.
    """

    CAR_TYPE_CHOICES = [
        ('economy', 'Economy'),
        ('compact', 'Compact'),
        ('sedan', 'Sedan'),
        ('suv', 'SUV'),
        ('luxury', 'Luxury'),
        ('van', 'Van / Minivan'),
        ('minibus', 'Minibus (14-seater)'),
        ('bus', 'Bus (25+ seater)'),
        ('pickup', 'Pickup Truck'),
        ('4x4', '4x4 Safari Vehicle'),
    ]

    TRANSMISSION_CHOICES = [
        ('automatic', 'Automatic'),
        ('manual', 'Manual'),
    ]

    FUEL_TYPE_CHOICES = [
        ('petrol', 'Petrol'),
        ('diesel', 'Diesel'),
        ('hybrid', 'Hybrid'),
        ('electric', 'Electric'),
    ]

    RENTAL_TYPE_CHOICES = [
        ('self_drive', 'Self-Drive'),
        ('chauffeur', 'Chauffeur-Driven'),
        ('both', 'Both Available'),
    ]

    PICKUP_LOCATION_CHOICES = [
        ('nairobi_cbd', 'Nairobi CBD'),
        ('jkia_airport', 'JKIA Airport'),
        ('wilson_airport', 'Wilson Airport'),
        ('westlands', 'Westlands'),
        ('kilimani', 'Kilimani'),
        ('karen', 'Karen'),
        ('runda', 'Runda'),
        ('mombasa', 'Mombasa'),
        ('diani', 'Diani'),
        ('naivasha', 'Naivasha'),
        ('nakuru', 'Nakuru'),
        ('eldoret', 'Eldoret'),
        ('kisumu', 'Kisumu'),
        ('other', 'Other (specify in address)'),
    ]

    CAR_FEATURES = [
        ('ac', 'Air Conditioning'),
        ('gps', 'GPS Navigation'),
        ('bluetooth', 'Bluetooth Audio'),
        ('child_seat', 'Child Seat Available'),
        ('wifi', 'Onboard Wi-Fi'),
        ('sunroof', 'Sunroof'),
        ('leather_seats', 'Leather Seats'),
        ('reverse_camera', 'Reverse Camera'),
        ('cruise_control', 'Cruise Control'),
        ('roof_rack', 'Roof Rack'),
        ('tow_hitch', 'Tow Hitch'),
        ('unlimited_mileage', 'Unlimited Mileage'),
        ('cross_border', 'Cross-Border Allowed'),
    ]

    # Core Info
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    car_type = models.CharField(max_length=20, choices=CAR_TYPE_CHOICES)
    make = models.CharField(max_length=100, help_text="e.g. Toyota")
    model = models.CharField(max_length=100, help_text="e.g. Prado, Premio, Rav4")
    year = models.PositiveIntegerField(blank=True, null=True, help_text="Year of manufacture")
    color = models.CharField(max_length=50, blank=True)
    registration_number = models.CharField(max_length=20, blank=True,
                                            help_text="Optional - only shown on booking")

    # Specs
    transmission = models.CharField(max_length=20, choices=TRANSMISSION_CHOICES,
                                    default='automatic')
    fuel_type = models.CharField(max_length=20, choices=FUEL_TYPE_CHOICES,
                                 default='petrol')
    seats = models.PositiveIntegerField(default=5)
    doors = models.PositiveIntegerField(default=4)
    luggage_capacity = models.PositiveIntegerField(default=3,
                                                   help_text="Max large suitcases")

    # Rental Type
    rental_type = models.CharField(max_length=20, choices=RENTAL_TYPE_CHOICES,
                                   default='both')
    with_driver = models.BooleanField(default=False,
                                     help_text="Driver included (chauffeur)")
    driver_fee_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=0,
                                             help_text="Chauffeur fee per day (KES)")

    # Pricing
    price_per_day = models.DecimalField(max_digits=10, decimal_places=2,
                                        help_text="Daily rate (KES)")
    price_per_week = models.DecimalField(max_digits=10, decimal_places=2, blank=True,
                                         null=True, help_text="Weekly rate (KES) - discount")
    price_per_month = models.DecimalField(max_digits=10, decimal_places=2, blank=True,
                                         null=True, help_text="Monthly rate (KES) - discount")
    extra_km_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0,
                                       help_text="Extra per km beyond free limit (KES)")
    free_km_per_day = models.PositiveIntegerField(default=0,
                                                  help_text="Free km per day (0 = unlimited)")
    security_deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0,
                                           help_text="Refundable security deposit (KES)")

    # Delivery
    pickup_location = models.CharField(max_length=50, choices=PICKUP_LOCATION_CHOICES)
    pickup_address = models.CharField(max_length=300, blank=True, null=True)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0,
                                       help_text="Delivery/pickup fee (KES)")

    # Requirements
    min_driver_age = models.PositiveIntegerField(default=23,
                                                 help_text="Min age for self-drive")
    min_license_years = models.PositiveIntegerField(default=2,
                                                    help_text="Min years with valid license")
    advance_booking_hours = models.PositiveIntegerField(default=4,
                                                       help_text="Min hours notice")

    # Features
    features = models.JSONField(default=list, blank=True,
                                help_text="List of feature keys from CAR_FEATURES")
    has_ac = models.BooleanField(default=True)
    has_gps = models.BooleanField(default=False)
    has_wifi = models.BooleanField(default=False)
    has_child_seat = models.BooleanField(default=False)
    is_wheelchair_accessible = models.BooleanField(default=False)

    # Insurance & Terms
    insurance_included = models.BooleanField(default=True)
    insurance_details = models.TextField(blank=True,
                                         help_text="Insurance coverage details")
    fuel_policy = models.CharField(
        max_length=50, blank=True,
        choices=[
            ('full_to_full', 'Full-to-Full'),
            ('same_to_same', 'Same-to-Same'),
            ('prepaid', 'Prepaid Fuel'),
        ],
        default='full_to_full'
    )

    # Contact
    host_name = models.CharField(max_length=100, blank=True)
    host_email = models.EmailField(max_length=255, blank=True, null=True)
    host_phone = models.CharField(max_length=15, validators=[phone_validator])
    host_whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # Status
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    views_count = models.PositiveIntegerField(default=0)
    bookings_count = models.PositiveIntegerField(default=0)

    # Images
    main_image = models.ImageField(upload_to='travel/cars/main/')
    image_2 = models.ImageField(upload_to='travel/cars/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='travel/cars/extra/', blank=True, null=True)
    image_4 = models.ImageField(upload_to='travel/cars/extra/', blank=True, null=True)
    image_5 = models.ImageField(upload_to='travel/cars/extra/', blank=True, null=True)
    image_6 = models.ImageField(upload_to='travel/cars/extra/', blank=True, null=True)

    # User
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='car_hires',
                            null=True, blank=True, verbose_name='Car Owner')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.make} {self.model} ({self.year}) - {self.get_car_type_display()} - KES {self.price_per_day}/day"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(
                f"car-{self.make}-{self.model}-{uuid.uuid4().hex[:8]}"
            )
        if not self.title:
            year_str = f" {self.year}" if self.year else ""
            self.title = f"{self.make} {self.model}{year_str}"
        if self.user and not self.host_email:
            self.host_email = self.user.email
        if self.user and not self.host_name:
            full_name = f"{self.user.first_name} {self.user.last_name}".strip()
            self.host_name = full_name if full_name else self.user.username
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('car_hire_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.host_whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.host_phone}"

    def admin_whatsapp_link(self):
        message = "Hello bnb.co.ke! I'd like to hire a car:\n"
        message += f"Car: {self.title}\n"
        message += f"Type: {self.get_car_type_display()}\n"
        message += f"Transmission: {self.get_transmission_display()}\n"
        message += f"Rental: {self.get_rental_type_display()}\n"
        message += f"Pickup: {self.get_pickup_location_display()}\n"
        message += f"Price: KES {self.price_per_day:,.0f}/day\n"
        if self.with_driver:
            message += f"Driver fee: KES {self.driver_fee_per_day:,.0f}/day\n"
        message += f"\nView: https://bnb.co.ke/car-hire/{self.slug}/\n"

        # Masked ref
        host_num = str(self.host_phone).replace('+', '').replace(' ', '')
        if host_num.startswith('254'):
            host_num = host_num[3:]
        elif host_num.startswith('0'):
            host_num = host_num[1:]
        formatted_num = f"{host_num[:3]}-{host_num[3:6]}-{host_num[6:]}" if len(host_num) >= 9 else host_num
        hex_suffix = uuid.uuid5(uuid.NAMESPACE_DNS, str(self.id)).hex[:4].upper()
        message += f"\nRef: BNB-CAR-{formatted_num}-{hex_suffix}"

        return f"https://wa.me/{self.admin_contact.replace('+', '')}?text={urllib.parse.quote(message)}"

    def admin_call_link(self):
        return f"tel:{self.admin_contact}"

    @property
    def formatted_price(self):
        return f"KES {self.price_per_day:,.0f}/day"

    @property
    def all_images(self):
        images = []
        for field in ['main_image', 'image_2', 'image_3',
                      'image_4', 'image_5', 'image_6']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    @property
    def full_name(self):
        year_str = f" ({self.year})" if self.year else ""
        return f"{self.make} {self.model}{year_str}"

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "Car Hire"
        verbose_name_plural = "Car Hires"


# ============================================================
# 3. SGR BOOKING (Madaraka Express Train Tickets)
# ============================================================
class SGRBooking(models.Model):
    """
    SGR (Madaraka Express) Train Ticket Bookings
    Nairobi <-> Mombasa, Nairobi <-> Suswa, etc.
    """

    ROUTE_CHOICES = [
        ('nairobi_mombasa', 'Nairobi → Mombasa'),
        ('mombasa_nairobi', 'Mombasa → Nairobi'),
        ('nairobi_suswa', 'Nairobi → Suswa'),
        ('suswa_nairobi', 'Suswa → Nairobi'),
        ('nairobi_vip_mombasa', 'Nairobi VIP → Mombasa VIP'),
        ('mombasa_vip_nairobi', 'Mombasa VIP → Nairobi VIP'),
    ]

    TRAIN_CLASS_CHOICES = [
        ('economy', 'Economy Class'),
        ('first_class', 'First Class'),
        ('vip', 'VIP Class'),
    ]

    STATION_CHOICES = [
        ('nairobi_terminus', 'Nairobi Terminus (Syokimau)'),
        ('mombasa_terminus', 'Mombasa Terminus (Miritini)'),
        ('suswa_terminus', 'Suswa Terminus'),
        ('mtito_andei', 'Mtito Andei'),
        ('vip_lounge_nairobi', 'VIP Lounge - Nairobi'),
        ('vip_lounge_mombasa', 'VIP Lounge - Mombasa'),
    ]

    BOOKING_STATUS_CHOICES = [
        ('available', 'Available'),
        ('sold_out', 'Sold Out'),
        ('limited', 'Limited Seats'),
    ]

    # Core Info
    title = models.CharField(max_length=200, default='SGR Ticket', blank=True)
    description = models.TextField(blank=True)
    route = models.CharField(max_length=30, choices=ROUTE_CHOICES)
    train_class = models.CharField(max_length=20, choices=TRAIN_CLASS_CHOICES)
    departure_station = models.CharField(max_length=30, choices=STATION_CHOICES)
    arrival_station = models.CharField(max_length=30, choices=STATION_CHOICES)

    # Schedule
    departure_time = models.TimeField()
    arrival_time = models.TimeField()
    duration_hours = models.DecimalField(max_digits=4, decimal_places=1, default=5.5)
    operating_days = models.CharField(
        max_length=50,
        default='daily',
        help_text="e.g. daily, mon-fri, weekends"
    )

    # Pricing
    adult_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Adult ticket price (KES)")
    child_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True,
                                     help_text="Child (3-11 yrs) price (KES)")
    infant_price = models.DecimalField(max_digits=10, decimal_places=2, default=0,
                                      help_text="Infant (<3 yrs) price")
    booking_fee = models.DecimalField(max_digits=8, decimal_places=2, default=100,
                                     help_text="Service/booking fee (KES)")

    # Seats
    total_seats = models.PositiveIntegerField(default=100)
    seats_available = models.PositiveIntegerField(default=100)
    booking_status = models.CharField(max_length=20, choices=BOOKING_STATUS_CHOICES, default='available')

    # Amenities
    has_wifi = models.BooleanField(default=False)
    has_power_outlets = models.BooleanField(default=True)
    has_air_conditioning = models.BooleanField(default=True)
    has_food_service = models.BooleanField(default=True)
    has_restroom = models.BooleanField(default=True)
    has_luggage_rack = models.BooleanField(default=True)
    has_entertainment = models.BooleanField(default=False)

    # Contact
    host_name = models.CharField(max_length=100, blank=True)
    host_email = models.EmailField(max_length=255, blank=True, null=True)
    host_phone = models.CharField(max_length=15, validators=[phone_validator])
    host_whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # Status
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    bookings_count = models.PositiveIntegerField(default=0)

    # Images
    main_image = models.ImageField(upload_to='travel/sgr/main/')
    image_2 = models.ImageField(upload_to='travel/sgr/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='travel/sgr/extra/', blank=True, null=True)

    # User
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sgr_bookings',
                            null=True, blank=True, verbose_name='Service Owner')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_route_display()} - {self.get_train_class_display()} ({self.departure_time})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f"sgr-{self.route}-{self.train_class}-{uuid.uuid4().hex[:8]}")
        if self.user and not self.host_email:
            self.host_email = self.user.email
        if self.user and not self.host_name:
            full_name = f"{self.user.first_name} {self.user.last_name}".strip()
            self.host_name = full_name if full_name else self.user.username

        # Auto-update booking status based on seats
        if self.seats_available == 0:
            self.booking_status = 'sold_out'
        elif self.seats_available < 10:
            self.booking_status = 'limited'
        else:
            self.booking_status = 'available'

        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('sgr_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.host_whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.host_phone}"

    def admin_whatsapp_link(self):
        message = "Hello bnb.co.ke! I'd like to book an SGR ticket:\n"
        message += f"Route: {self.get_route_display()}\n"
        message += f"Class: {self.get_train_class_display()}\n"
        message += f"Departure: {self.departure_time.strftime('%H:%M')} - {self.get_departure_station_display()}\n"
        message += f"Arrival: {self.arrival_time.strftime('%H:%M')} - {self.get_arrival_station_display()}\n"
        message += f"Adult Price: KES {self.adult_price:,.0f}\n"
        message += f"\nView: https://bnb.co.ke/sgr/{self.slug}/\n"

        host_num = str(self.host_phone).replace('+', '').replace(' ', '')
        if host_num.startswith('254'):
            host_num = host_num[3:]
        elif host_num.startswith('0'):
            host_num = host_num[1:]
        formatted_num = f"{host_num[:3]}-{host_num[3:6]}-{host_num[6:]}" if len(host_num) >= 9 else host_num
        hex_suffix = uuid.uuid5(uuid.NAMESPACE_DNS, str(self.id)).hex[:4].upper()
        message += f"\nRef: BNB-SGR-{formatted_num}-{hex_suffix}"

        return f"https://wa.me/{self.admin_contact.replace('+', '')}?text={urllib.parse.quote(message)}"

    def admin_call_link(self):
        return f"tel:{self.admin_contact}"

    @property
    def formatted_price(self):
        return f"KES {self.adult_price:,.0f} / adult"

    @property
    def is_available(self):
        return self.booking_status != 'sold_out' and self.seats_available > 0

    # ---- NEW: image helpers ----
    @property
    def all_images(self):
        images = []
        for field in ['main_image', 'image_2', 'image_3']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "SGR Booking"
        verbose_name_plural = "SGR Bookings"


# ============================================================
# 4. FLIGHT BOOKING
# ============================================================
class FlightBooking(models.Model):
    """
    Domestic & International Flight Bookings
    Kenya Airways, Jambojet, Fly540, Safarilink, etc.
    """

    FLIGHT_TYPE_CHOICES = [
        ('domestic', 'Domestic Flight'),
        ('international', 'International Flight'),
        ('charter', 'Private Charter'),
        ('helicopter', 'Helicopter Transfer'),
    ]

    TRIP_TYPE_CHOICES = [
        ('one_way', 'One Way'),
        ('round_trip', 'Round Trip'),
        ('multi_city', 'Multi-City'),
    ]

    CABIN_CLASS_CHOICES = [
        ('economy', 'Economy'),
        ('premium_economy', 'Premium Economy'),
        ('business', 'Business Class'),
        ('first', 'First Class'),
    ]

    AIRLINE_CHOICES = [
        ('kenya_airways', 'Kenya Airways'),
        ('jambojet', 'Jambojet'),
        ('fly540', 'Fly540'),
        ('safarilink', 'Safarilink'),
        ('airkenya', 'AirKenya Express'),
        ('flysax', 'Fly-SAX'),
        ('ethiopian', 'Ethiopian Airlines'),
        ('emirates', 'Emirates'),
        ('qatar', 'Qatar Airways'),
        ('other', 'Other'),
    ]

    AIRPORT_CHOICES = [
        ('nbo', 'Nairobi - Jomo Kenyatta (NBO)'),
        ('mba', 'Mombasa - Moi International (MBA)'),
        ('kis', 'Kisumu (KIS)'),
        ('eld', 'Eldoret (EDL)'),
        ('wjr', 'Wajir (WJR)'),
        ('lkg', 'Lokichogio (LKG)'),
        ('mal', 'Malindi (MYD)'),
        ('lamu', 'Lamu (LAU)'),
        ('uki', 'Ukunda/Diani (UKA)'),
        ('wilson', 'Wilson Airport (WIL)'),
        ('mara', 'Maasai Mara (MRE)'),
        ('amboseli', 'Amboseli (ASV)'),
        ('nanyuki', 'Nanyuki (NYK)'),
        ('other', 'Other'),
    ]

    BOOKING_STATUS_CHOICES = [
        ('available', 'Available'),
        ('sold_out', 'Sold Out'),
        ('limited', 'Limited Seats'),
    ]

    # Core Info
    title = models.CharField(max_length=200, default='', blank=True)
    description = models.TextField(blank=True)
    flight_type = models.CharField(max_length=20, choices=FLIGHT_TYPE_CHOICES)
    trip_type = models.CharField(max_length=20, choices=TRIP_TYPE_CHOICES, default='one_way')
    cabin_class = models.CharField(max_length=20, choices=CABIN_CLASS_CHOICES, default='economy')
    airline = models.CharField(max_length=30, choices=AIRLINE_CHOICES)
    flight_number = models.CharField(max_length=20, blank=True)

    # Route
    departure_airport = models.CharField(max_length=20, choices=AIRPORT_CHOICES)
    arrival_airport = models.CharField(max_length=20, choices=AIRPORT_CHOICES)

    # Schedule
    departure_date = models.DateField()
    departure_time = models.TimeField()
    arrival_date = models.DateField(blank=True, null=True)
    arrival_time = models.TimeField(blank=True, null=True)
    duration_hours = models.DecimalField(max_digits=4, decimal_places=1, blank=True, null=True)

    # Return (for round trip)
    return_date = models.DateField(blank=True, null=True)
    return_time = models.TimeField(blank=True, null=True)

    # Pricing
    adult_price = models.DecimalField(max_digits=12, decimal_places=2, help_text="Adult ticket price (KES)")
    child_price = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    infant_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    taxes_and_fees = models.DecimalField(max_digits=10, decimal_places=2, default=0,
                                        help_text="Taxes & fees (KES)")
    booking_fee = models.DecimalField(max_digits=8, decimal_places=2, default=200,
                                     help_text="Service/booking fee (KES)")

    # Seats
    total_seats = models.PositiveIntegerField(default=50)
    seats_available = models.PositiveIntegerField(default=50)
    booking_status = models.CharField(max_length=20, choices=BOOKING_STATUS_CHOICES, default='available')

    # Baggage
    hand_baggage_kg = models.PositiveIntegerField(default=7)
    checked_baggage_kg = models.PositiveIntegerField(default=23)

    # Amenities
    has_wifi = models.BooleanField(default=False)
    has_meal = models.BooleanField(default=True)
    has_entertainment = models.BooleanField(default=False)
    has_power_outlet = models.BooleanField(default=False)
    has_extra_legroom = models.BooleanField(default=False)

    # Contact
    host_name = models.CharField(max_length=100, blank=True)
    host_email = models.EmailField(max_length=255, blank=True, null=True)
    host_phone = models.CharField(max_length=15, validators=[phone_validator])
    host_whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # Status
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    bookings_count = models.PositiveIntegerField(default=0)

    # Images
    main_image = models.ImageField(upload_to='travel/flights/main/')
    image_2 = models.ImageField(upload_to='travel/flights/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='travel/flights/extra/', blank=True, null=True)

    # User
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='flight_bookings',
                            null=True, blank=True, verbose_name='Service Owner')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_airline_display()} - {self.departure_airport} → {self.arrival_airport} ({self.departure_date})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(
                f"flight-{self.airline}-{self.departure_airport}-{self.arrival_airport}-{uuid.uuid4().hex[:8]}"
            )
        if not self.title:
            self.title = f"{self.get_airline_display()} {self.get_departure_airport_display()} → {self.get_arrival_airport_display()}"
        if self.user and not self.host_email:
            self.host_email = self.user.email
        if self.user and not self.host_name:
            full_name = f"{self.user.first_name} {self.user.last_name}".strip()
            self.host_name = full_name if full_name else self.user.username

        # Auto-update booking status
        if self.seats_available == 0:
            self.booking_status = 'sold_out'
        elif self.seats_available < 10:
            self.booking_status = 'limited'
        else:
            self.booking_status = 'available'

        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('flight_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.host_whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.host_phone}"

    def admin_whatsapp_link(self):
        message = "Hello bnb.co.ke! I'd like to book a flight:\n"
        message += f"Airline: {self.get_airline_display()}\n"
        message += f"Route: {self.get_departure_airport_display()} → {self.get_arrival_airport_display()}\n"
        message += f"Trip Type: {self.get_trip_type_display()}\n"
        message += f"Class: {self.get_cabin_class_display()}\n"
        message += f"Departure: {self.departure_date} at {self.departure_time.strftime('%H:%M')}\n"
        if self.return_date:
            message += f"Return: {self.return_date}\n"
        message += f"Adult Price: KES {self.adult_price:,.0f}\n"
        message += f"\nView: https://bnb.co.ke/flight/{self.slug}/\n"

        host_num = str(self.host_phone).replace('+', '').replace(' ', '')
        if host_num.startswith('254'):
            host_num = host_num[3:]
        elif host_num.startswith('0'):
            host_num = host_num[1:]
        formatted_num = f"{host_num[:3]}-{host_num[3:6]}-{host_num[6:]}" if len(host_num) >= 9 else host_num
        hex_suffix = uuid.uuid5(uuid.NAMESPACE_DNS, str(self.id)).hex[:4].upper()
        message += f"\nRef: BNB-FL-{formatted_num}-{hex_suffix}"

        return f"https://wa.me/{self.admin_contact.replace('+', '')}?text={urllib.parse.quote(message)}"

    def admin_call_link(self):
        return f"tel:{self.admin_contact}"

    @property
    def formatted_price(self):
        return f"KES {self.adult_price:,.0f} / adult"

    @property
    def is_available(self):
        return self.booking_status != 'sold_out' and self.seats_available > 0

    @property
    def all_in_price(self):
        """Total price including taxes and fees"""
        total = self.adult_price + self.taxes_and_fees + self.booking_fee
        return f"KES {total:,.0f}"

    # ---- NEW: image helpers ----
    @property
    def all_images(self):
        images = []
        for field in ['main_image', 'image_2', 'image_3']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "Flight Booking"
        verbose_name_plural = "Flight Bookings"


# ============================================================
# 5. TRAVEL BOOKING (universal booking/inquiry)
# ============================================================
class TravelBooking(models.Model):
    """
    Universal booking/inquiry model for Transfers, SGR, Flights, and Car Hire.
    """

    SERVICE_TYPE_CHOICES = [
        ('transfer', 'Airport/SGR Transfer'),
        ('sgr', 'SGR Train Ticket'),
        ('flight', 'Flight Ticket'),
        ('car_hire', 'Car Hire'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
    ]

    # Which service is being booked
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES)

    # Optional FKs (only one will be set based on service_type)
    transfer_service = models.ForeignKey(
        TransferService, on_delete=models.CASCADE,
        related_name='bookings', null=True, blank=True
    )
    sgr_booking = models.ForeignKey(
        SGRBooking, on_delete=models.CASCADE,
        related_name='bookings', null=True, blank=True
    )
    flight_booking = models.ForeignKey(
        FlightBooking, on_delete=models.CASCADE,
        related_name='bookings', null=True, blank=True
    )
    car_hire = models.ForeignKey(
        CarHire, on_delete=models.CASCADE,
        related_name='bookings', null=True, blank=True
    )

    # Guest info
    guest_name = models.CharField(max_length=100)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20, validators=[phone_validator])

    # Booking details
    travel_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)
    number_of_adults = models.PositiveIntegerField(default=1)
    number_of_children = models.PositiveIntegerField(default=0)
    number_of_infants = models.PositiveIntegerField(default=0)

    # Transfer-specific
    pickup_time = models.TimeField(null=True, blank=True)
    flight_number = models.CharField(max_length=20, blank=True, null=True,
                                     help_text="For airport pickups - flight number for tracking")

    # Car hire-specific
    rental_days = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Number of rental days (for car hire)"
    )
    needs_driver = models.BooleanField(
        default=False,
        help_text="Does the guest want a chauffeur?"
    )
    driver_license_number = models.CharField(
        max_length=50, blank=True, null=True,
        help_text="Required for self-drive car hire"
    )

    special_requests = models.TextField(blank=True)

    # Pricing
    total_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_at_inquiry = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    message = models.TextField(blank=True)

    # User
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='travel_bookings', verbose_name='Guest Account'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Travel Booking'
        verbose_name_plural = 'Travel Bookings'

    def __str__(self):
        service = self.get_service_type_display()
        return f"Travel #{self.id} - {self.guest_name} - {service}"

    def clean(self):
        """Ensure exactly one service FK is set."""
        super().clean()
        service_fks = [
            self.transfer_service,
            self.sgr_booking,
            self.flight_booking,
            self.car_hire,
        ]
        set_fks = [fk for fk in service_fks if fk is not None]
        if len(set_fks) != 1:
            raise ValidationError(
                "Exactly one of transfer_service, sgr_booking, "
                "flight_booking, or car_hire must be set."
            )

    def save(self, *args, **kwargs):
        # Auto-set service_type based on which FK is set
        if self.transfer_service:
            self.service_type = 'transfer'
        elif self.sgr_booking:
            self.service_type = 'sgr'
        elif self.flight_booking:
            self.service_type = 'flight'
        elif self.car_hire:
            self.service_type = 'car_hire'

        # ============================================================
        # PRICE CALCULATION
        # ============================================================

        # Transfer
        if self.service_type == 'transfer' and self.transfer_service:
            self.price_at_inquiry = self.transfer_service.base_price
            self.total_price = self.transfer_service.base_price

        # SGR
        elif self.service_type == 'sgr' and self.sgr_booking:
            self.price_at_inquiry = self.sgr_booking.adult_price
            self.total_price = (
                self.sgr_booking.adult_price * self.number_of_adults +
                (self.sgr_booking.child_price or 0) * self.number_of_children +
                self.sgr_booking.booking_fee
            )

        # Flight
        elif self.service_type == 'flight' and self.flight_booking:
            self.price_at_inquiry = self.flight_booking.adult_price
            self.total_price = (
                self.flight_booking.adult_price * self.number_of_adults +
                (self.flight_booking.child_price or 0) * self.number_of_children +
                self.flight_booking.taxes_and_fees +
                self.flight_booking.booking_fee
            )

        # Car Hire
        elif self.service_type == 'car_hire' and self.car_hire:
            car = self.car_hire
            self.price_at_inquiry = car.price_per_day

            # Calculate rental days from dates if not manually set
            if not self.rental_days and self.travel_date and self.return_date:
                self.rental_days = (self.return_date - self.travel_date).days

            days = self.rental_days or 1
            total = car.price_per_day * days

            # Apply weekly discount if ≥7 days and weekly rate set
            if days >= 7 and car.price_per_week:
                weeks = days // 7
                remaining_days = days % 7
                total = (car.price_per_week * weeks) + (car.price_per_day * remaining_days)

            # Apply monthly discount if ≥30 days and monthly rate set
            if days >= 30 and car.price_per_month:
                months = days // 30
                remaining_days = days % 30
                total = (car.price_per_month * months) + (car.price_per_day * remaining_days)

            # Add driver fee if needed
            if self.needs_driver and car.driver_fee_per_day:
                total += car.driver_fee_per_day * days

            # Add delivery fee
            if car.delivery_fee:
                total += car.delivery_fee

            self.total_price = total

        super().save(*args, **kwargs)

    @property
    def booking_ref(self):
        return f"TRV{self.id:06d}"

    @property
    def total_passengers(self):
        return self.number_of_adults + self.number_of_children + self.number_of_infants

    @property
    def formatted_total_price(self):
        if self.total_price:
            return f"KES {self.total_price:,.2f}"
        return 'N/A'

    @property
    def service_name(self):
        if self.transfer_service:
            return self.transfer_service.title
        elif self.sgr_booking:
            return f"SGR - {self.sgr_booking.get_route_display()}"
        elif self.flight_booking:
            return self.flight_booking.title
        elif self.car_hire:
            return self.car_hire.title
        return 'N/A'


# ============================================================
# 6. TRAVEL REVIEW (Optional but recommended)
# ============================================================
class TravelReview(models.Model):
    """Reviews for any travel service"""

    SERVICE_TYPE_CHOICES = [
        ('transfer', 'Transfer'),
        ('sgr', 'SGR'),
        ('flight', 'Flight'),
        ('car_hire', 'Car Hire'),
    ]

    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES)
    transfer_service = models.ForeignKey(
        TransferService, on_delete=models.CASCADE,
        related_name='reviews', null=True, blank=True
    )
    sgr_booking = models.ForeignKey(
        SGRBooking, on_delete=models.CASCADE,
        related_name='reviews', null=True, blank=True
    )
    flight_booking = models.ForeignKey(
        FlightBooking, on_delete=models.CASCADE,
        related_name='reviews', null=True, blank=True
    )
    car_hire = models.ForeignKey(
        CarHire, on_delete=models.CASCADE,
        related_name='reviews', null=True, blank=True
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='travel_reviews')
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating 1-5"
    )
    comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Travel Review'
        verbose_name_plural = 'Travel Reviews'

    def __str__(self):
        return f"{self.user.username} - {self.rating}/5 - {self.service_type}"

    def clean(self):
        super().clean()
        service_fks = [
            self.transfer_service,
            self.sgr_booking,
            self.flight_booking,
            self.car_hire,
        ]
        set_fks = [fk for fk in service_fks if fk is not None]
        if len(set_fks) != 1:
            raise ValidationError(
                "Exactly one of transfer_service, sgr_booking, "
                "flight_booking, or car_hire must be set."
            )