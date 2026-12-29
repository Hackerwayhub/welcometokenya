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
# 1. SAFARI COMPANY (Operator / Tour Company)
# ============================================================
class SafariCompany(models.Model):
    """
    Safari tour operators / companies.
    One company can have many safari packages.
    """

    COMPANY_TYPE_CHOICES = [
        ('tour_operator', 'Tour Operator'),
        ('travel_agency', 'Travel Agency'),
        ('lodge_owner', 'Lodge / Camp Owner'),
        ('freelance_guide', 'Freelance Guide'),
    ]

    # Core Info
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    company_type = models.CharField(max_length=30, choices=COMPANY_TYPE_CHOICES,
                                    default='tour_operator')
    logo = models.ImageField(upload_to='safaris/companies/logos/', blank=True, null=True)
    cover_image = models.ImageField(upload_to='safaris/companies/covers/', blank=True, null=True)

    # Contact
    contact_person = models.CharField(max_length=100, blank=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    phone = models.CharField(max_length=15, validators=[phone_validator])
    whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    website = models.URLField(blank=True, null=True)

    # Location
    headquarters = models.CharField(max_length=200, blank=True,
                                    help_text="e.g. Nairobi, Kenya")
    address = models.CharField(max_length=300, blank=True, null=True)

    # Credentials
    license_number = models.CharField(max_length=100, blank=True,
                                      help_text="Tourism regulatory license number")
    year_established = models.PositiveIntegerField(blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)

    # Stats
    total_safaris = models.PositiveIntegerField(default=0)
    total_reviews = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0)

    # Admin contact (for masked bookings)
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # User (owner account)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='safari_companies',
                            null=True, blank=True, verbose_name='Company Owner')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f"{self.name}-{uuid.uuid4().hex[:8]}")
        if self.user and not self.email:
            self.email = self.user.email
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('safari_company_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.phone}"

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "Safari Company"
        verbose_name_plural = "Safari Companies"


# ============================================================
# 2. SAFARI PACKAGE (The main listing — like Listing model)
# ============================================================
class SafariPackage(models.Model):
    """
    Safari tour packages — the main listing model.
    Follows the same pattern as listings.Listing.
    """

    SAFARI_TYPE_CHOICES = [
        ('game_drive', 'Game Drive Safari'),
        ('migration', 'Wildebeest Migration'),
        ('luxury', 'Luxury Safari'),
        ('budget', 'Budget Safari'),
        ('camping', 'Camping Safari'),
        ('walking', 'Walking Safari'),
        ('birding', 'Birding Safari'),
        ('photography', 'Photography Safari'),
        ('family', 'Family Safari'),
        ('honeymoon', 'Honeymoon Safari'),
        ('cultural', 'Cultural Safari'),
        ('beach_safari', 'Beach & Safari Combo'),
        ('mountain', 'Mountain / Hiking Safari'),
        ('day_trip', 'Day Trip Safari'),
    ]

    DESTINATION_CHOICES = [
        ('maasai_mara', 'Maasai Mara National Reserve'),
        ('amboseli', 'Amboseli National Park'),
        ('tsavo_east', 'Tsavo East National Park'),
        ('tsavo_west', 'Tsavo West National Park'),
        ('lake_nakuru', 'Lake Nakuru National Park'),
        ('lake_naivasha', 'Lake Naivasha'),
        ('hells_gate', "Hell's Gate National Park"),
        ('nairobi_np', 'Nairobi National Park'),
        ('samburu', 'Samburu National Reserve'),
        ('ol_pejeta', 'Ol Pejeta Conservancy'),
        ('aberdares', 'Aberdare National Park'),
        ('mt_kenya', 'Mount Kenya'),
        ('diani', 'Diani Beach'),
        ('mombasa', 'Mombasa'),
        ('lamu', 'Lamu'),
        ('watamu', 'Watamu'),
        ('kakamega', 'Kakamega Forest'),
        ('serengeti', 'Serengeti (Tanzania)'),
        ('ngorongoro', 'Ngorongoro Crater (Tanzania)'),
        ('kilimanjaro', 'Mount Kilimanjaro (Tanzania)'),
        ('zanzibar', 'Zanzibar'),
        ('other', 'Other'),
    ]

    DURATION_CHOICES = [
        ('day_trip', 'Day Trip (1 day)'),
        ('2_days', '2 Days / 1 Night'),
        ('3_days', '3 Days / 2 Nights'),
        ('4_days', '4 Days / 3 Nights'),
        ('5_days', '5 Days / 4 Nights'),
        ('7_days', '7 Days / 6 Nights'),
        ('10_days', '10+ Days'),
        ('custom', 'Custom Duration'),
    ]

    GROUP_TYPE_CHOICES = [
        ('private', 'Private Safari'),
        ('shared', 'Shared Group Safari'),
        ('small_group', 'Small Group (max 6)'),
        ('large_group', 'Large Group (7+)'),
    ]

    DIFFICULTY_CHOICES = [
        ('easy', 'Easy / Relaxed'),
        ('moderate', 'Moderate'),
        ('challenging', 'Challenging / Adventure'),
    ]

    LISTING_TYPE_CHOICES = [
        ('free', 'Free Listing'),
        ('featured', 'Featured Listing'),
    ]

    # Core Info
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    safari_type = models.CharField(max_length=30, choices=SAFARI_TYPE_CHOICES)
    destination = models.CharField(max_length=30, choices=DESTINATION_CHOICES)
    specific_location = models.CharField(max_length=200, blank=True,
                                        help_text="Specific camp/lodge/area")
    duration = models.CharField(max_length=20, choices=DURATION_CHOICES)
    duration_days = models.PositiveIntegerField(default=1, help_text="Number of days")
    duration_nights = models.PositiveIntegerField(default=0, help_text="Number of nights")
    group_type = models.CharField(max_length=20, choices=GROUP_TYPE_CHOICES,
                                  default='private')
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES,
                                  default='easy')

    # Company / Operator
    company = models.ForeignKey(SafariCompany, on_delete=models.CASCADE,
                                related_name='packages', null=True, blank=True)
    company_name = models.CharField(max_length=200, blank=True,
                                    help_text="Override if not linked to company")

    # Group Size
    min_guests = models.PositiveIntegerField(default=1)
    max_guests = models.PositiveIntegerField(default=6)
    min_age = models.PositiveIntegerField(default=0, help_text="Minimum age (years)")

    # Pricing
    price_per_person = models.DecimalField(max_digits=12, decimal_places=2,
                                           help_text="Price per person (KES)")
    price_child = models.DecimalField(max_digits=10, decimal_places=2, blank=True,
                                      null=True, help_text="Child price (KES)")
    single_supplement = models.DecimalField(max_digits=10, decimal_places=2, default=0,
                                            help_text="Single room supplement (KES)")
    deposit_required = models.DecimalField(max_digits=10, decimal_places=2, blank=True,
                                           null=True, help_text="Deposit required (KES)")
    price_includes = models.TextField(blank=True, help_text="What's included (comma-separated)")
    price_excludes = models.TextField(blank=True, help_text="What's excluded (comma-separated)")

    # Listing Type & Featured
    listing_type = models.CharField(max_length=20, choices=LISTING_TYPE_CHOICES,
                                    default='free')
    featured_payment_amount = models.DecimalField(max_digits=10, decimal_places=2,
                                                   default=2000.00)
    is_featured = models.BooleanField(default=False)

    # Safaris specifics
    includes_park_fees = models.BooleanField(default=True, help_text="Park entry fees included")
    includes_accommodation = models.BooleanField(default=True)
    includes_meals = models.BooleanField(default=True)
    includes_transport = models.BooleanField(default=True, help_text="4x4 safari vehicle")
    includes_guide = models.BooleanField(default=True)
    includes_flights = models.BooleanField(default=False, help_text="Domestic flights included")
    includes_airport_transfer = models.BooleanField(default=False)

    # Accommodation
    accommodation_type = models.CharField(
        max_length=50, blank=True,
        choices=[
            ('luxury_lodge', 'Luxury Lodge'),
            ('tented_camp', 'Tented Camp'),
            ('budget_camp', 'Budget Camp'),
            ('hotel', 'Hotel'),
            ('homestay', 'Homestay'),
            ('camping', 'Camping'),
            ('mixed', 'Mixed Accommodation'),
        ]
    )
    accommodation_name = models.CharField(max_length=200, blank=True,
                                          help_text="Lodge/camp name")

    # Itinerary (stored as JSON list of day objects, or use SafariItineraryDay model)
    itinerary_summary = models.TextField(blank=True)

    # Available dates
    available_from = models.DateField(blank=True, null=True)
    available_to = models.DateField(blank=True, null=True)
    departure_days = models.CharField(max_length=100, blank=True,
                                      help_text="e.g. Daily, Mon/Wed/Fri, On request")

    # Contact / Host
    host_name = models.CharField(max_length=100, blank=True)
    host_email = models.EmailField(max_length=255, blank=True, null=True)
    host_phone = models.CharField(max_length=15, validators=[phone_validator])
    host_whatsapp = models.CharField(max_length=15, validators=[phone_validator])
    admin_contact = models.CharField(max_length=15, default='+254798246467',
                                     validators=[phone_validator])

    # Images
    main_image = models.ImageField(upload_to='safaris/main/')
    image_2 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_4 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_5 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_6 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_7 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)
    image_8 = models.ImageField(upload_to='safaris/extra/', blank=True, null=True)

    # Virtual tour
    virtual_tour_url = models.URLField(blank=True, null=True)
    youtube_video_id = models.CharField(max_length=50, blank=True, null=True)

    # Map
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    whatsapp_group_link = models.URLField(blank=True, null=True)

    # Status
    is_approved = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    bookings_count = models.PositiveIntegerField(default=0)
    total_reviews = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0)

    # User relationship
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='safari_packages',
        verbose_name='Package Owner', null=True, blank=True
    )

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        listing_type_display = "Featured" if self.is_featured else "Free"
        return f"[{listing_type_display}] {self.title} - {self.get_destination_display()}"

    def save(self, *args, **kwargs):
        # Auto set is_featured from listing_type
        self.is_featured = (self.listing_type == 'featured')

        # Auto-fill from user
        if self.user and not self.host_email:
            self.host_email = self.user.email
        if self.user and not self.host_name:
            full_name = f"{self.user.first_name} {self.user.last_name}".strip()
            self.host_name = full_name if full_name else self.user.username

        # Auto-fill company info
        if self.company:
            if not self.company_name:
                self.company_name = self.company.name
            if not self.host_phone and self.company.phone:
                self.host_phone = self.company.phone
            if not self.host_whatsapp and self.company.whatsapp:
                self.host_whatsapp = self.company.whatsapp

        if not self.slug:
            self.slug = slugify(f"{self.title}-{uuid.uuid4().hex[:8]}")

        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('safari_detail', kwargs={'slug': self.slug})

    def whatsapp_link(self):
        return f"https://wa.me/{self.host_whatsapp.replace('+', '')}"

    def call_link(self):
        return f"tel:{self.host_phone}"

    def admin_whatsapp_link(self):
        """WhatsApp link with admin number, booking message, and masked host code"""
        message = "Hello bnb.co.ke! I'd like to book this safari:\n"
        message += f"Safari: {self.title}\n"
        message += f"Destination: {self.get_destination_display()} - {self.specific_location}\n"
        message += f"Duration: {self.get_duration_display()}\n"
        message += f"Company: {self.company_name or 'N/A'}\n"

        if self.price_per_person:
            message += f"Price: KES {self.price_per_person:,.0f}/person\n"

        message += f"Group Type: {self.get_group_type_display()}\n"
        message += f"\nView: https://bnb.co.ke/safari/{self.slug}/\n"

        # Masked host contact code
        host_num = str(self.host_phone).replace('+', '').replace(' ', '')
        if host_num.startswith('254'):
            host_num = host_num[3:]
        elif host_num.startswith('0'):
            host_num = host_num[1:]
        formatted_num = f"{host_num[:3]}-{host_num[3:6]}-{host_num[6:]}" if len(host_num) >= 9 else host_num
        hex_suffix = uuid.uuid5(uuid.NAMESPACE_DNS, str(self.id)).hex[:4].upper()
        message += f"\nRef: BNB-SAF-{formatted_num}-{hex_suffix}"

        return f"https://wa.me/{self.admin_contact.replace('+', '')}?text={urllib.parse.quote(message)}"

    def admin_call_link(self):
        return f"tel:{self.admin_contact}"

    @property
    def all_images(self):
        images = []
        for field in ['main_image', 'image_2', 'image_3', 'image_4',
                      'image_5', 'image_6', 'image_7', 'image_8']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    @property
    def formatted_price(self):
        if self.price_per_person:
            return f"KES {self.price_per_person:,.0f}/person"
        return "Price on request"

    @property
    def listing_type_display(self):
        return "Featured" if self.listing_type == 'featured' else "Free"

    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = "Safari Package"
        verbose_name_plural = "Safari Packages"


# ============================================================
# 3. SAFARI ITINERARY DAY (Day-by-day breakdown)
# ============================================================
class SafariItineraryDay(models.Model):
    """
    Day-by-day itinerary for a safari package.
    Example: Day 1 - Nairobi to Maasai Mara, Day 2 - Full day game drive...
    """

    safari = models.ForeignKey(SafariPackage, on_delete=models.CASCADE,
                              related_name='itinerary_days')
    day_number = models.PositiveIntegerField()
    title = models.CharField(max_length=200, help_text="e.g. Nairobi to Maasai Mara")
    description = models.TextField(blank=True)
    accommodation = models.CharField(max_length=200, blank=True,
                                     help_text="Lodge/camp name for the night")
    meals_included = models.CharField(max_length=100, blank=True,
                                      help_text="e.g. Breakfast, Lunch, Dinner")
    activities = models.TextField(blank=True,
                                  help_text="e.g. Game drive, cultural visit")

    class Meta:
        ordering = ['day_number']
        unique_together = ('safari', 'day_number')
        verbose_name = "Itinerary Day"
        verbose_name_plural = "Itinerary Days"

    def __str__(self):
        return f"Day {self.day_number}: {self.title}"


# ============================================================
# 4. SAFARI BOOKING / INQUIRY
# ============================================================
class SafariBooking(models.Model):
    """
    Safari booking/inquiry — mirrors listings.Booking.
    """

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
    ]

    INQUIRY_TYPE_CHOICES = [
        ('booking', 'Booking Request'),
        ('quote', 'Request Quote'),
        ('custom', 'Custom Safari Inquiry'),
        ('viewing', 'Schedule Viewing'),
    ]

    safari = models.ForeignKey(SafariPackage, on_delete=models.CASCADE,
                              related_name='bookings')
    guest_name = models.CharField(max_length=100)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20, validators=[phone_validator])

    # Dates
    start_date = models.DateField(null=True, blank=True, help_text="Safari start date")
    end_date = models.DateField(null=True, blank=True, help_text="Safari end date")

    # Guests
    number_of_adults = models.PositiveIntegerField(default=1)
    number_of_children = models.PositiveIntegerField(default=0)
    number_of_infants = models.PositiveIntegerField(default=0)

    # Pricing (calculated)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_at_inquiry = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    # Inquiry
    inquiry_type = models.CharField(max_length=20, choices=INQUIRY_TYPE_CHOICES,
                                    default='booking')
    message = models.TextField(blank=True)
    special_requests = models.TextField(blank=True)

    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # User
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                            related_name='safari_bookings', verbose_name='Guest Account')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Safari Booking'
        verbose_name_plural = 'Safari Bookings'

    def __str__(self):
        return f"Safari #{self.id} - {self.guest_name} - {self.safari.title}"

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("End date cannot be before start date.")

    def save(self, *args, **kwargs):
        # Store price at inquiry
        if not self.price_at_inquiry and self.safari:
            self.price_at_inquiry = self.safari.price_per_person

        # Calculate total price
        if self.safari:
            adult_total = (self.safari.price_per_person or 0) * self.number_of_adults
            child_total = (self.safari.price_child or 0) * self.number_of_children
            self.total_price = adult_total + child_total

        super().save(*args, **kwargs)

    @property
    def booking_ref(self):
        return f"SAF{self.id:06d}"

    @property
    def total_guests(self):
        return self.number_of_adults + self.number_of_children + self.number_of_infants

    @property
    def formatted_total_price(self):
        if self.total_price:
            return f"KES {self.total_price:,.2f}"
        return 'N/A'

    @property
    def number_of_days(self):
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return self.safari.duration_days if self.safari else 0


# ============================================================
# 5. SAFARI REVIEW
# ============================================================
class SafariReview(models.Model):
    """Reviews/ratings for safari packages."""

    safari = models.ForeignKey(SafariPackage, on_delete=models.CASCADE,
                              related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                            related_name='safari_reviews')
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating 1-5"
    )
    title = models.CharField(max_length=200, blank=True)
    comment = models.TextField(blank=True)
    visited_date = models.DateField(blank=True, null=True)
    is_verified_booking = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('safari', 'user')
        verbose_name = 'Safari Review'
        verbose_name_plural = 'Safari Reviews'

    def __str__(self):
        return f"{self.user.username} - {self.rating}/5 - {self.safari.title}"