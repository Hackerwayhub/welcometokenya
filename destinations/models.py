from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.utils.text import slugify
import uuid


phone_validator = RegexValidator(
    regex=r'^\+?1?\d{9,15}$',
    message="Phone number must be entered in the format: '+254712345678'"
)


class Destination(models.Model):
    """
    A destination / place in Kenya or East Africa.
    Shown on the Destinations listing and detail pages.
    """

    CATEGORY_CHOICES = [
        ('national_park', 'National Park'),
        ('national_reserve', 'National Reserve'),
        ('conservancy', 'Conservancy'),
        ('beach', 'Beach / Coast'),
        ('mountain', 'Mountain / Hiking'),
        ('lake', 'Lake'),
        ('city', 'City / Town'),
        ('island', 'Island'),
        ('cultural', 'Cultural Site'),
        ('other', 'Other'),
    ]

    REGION_CHOICES = [
        ('coast', 'Coast'),
        ('nairobi', 'Nairobi'),
        ('central', 'Central'),
        ('rift_valley', 'Rift Valley'),
        ('eastern', 'Eastern'),
        ('north_eastern', 'North Eastern'),
        ('western', 'Western'),
        ('nyanza', 'Nyanza'),
        ('northern', 'Northern Kenya'),
        ('tanzania', 'Tanzania'),
        ('uganda', 'Uganda'),
    ]

    # Core info
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='national_park')
    region = models.CharField(max_length=30, choices=REGION_CHOICES, blank=True)
    location = models.CharField(max_length=200, blank=True,
                                help_text="e.g. Narok County, Kenya")

    # Highlights
    highlights = models.TextField(blank=True,
                                  help_text="Comma-separated highlights")
    best_time_to_visit = models.CharField(max_length=200, blank=True,
                                          help_text="e.g. July - October (migration)")

    # Media
    main_image = models.ImageField(upload_to='destinations/main/', blank=True, null=True)
    image_2 = models.ImageField(upload_to='destinations/extra/', blank=True, null=True)
    image_3 = models.ImageField(upload_to='destinations/extra/', blank=True, null=True)
    image_4 = models.ImageField(upload_to='destinations/extra/', blank=True, null=True)

    # Map
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)

    # ---- Booking / pricing (optional) -------------------------------------
    price_per_person = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True,
        help_text="Leave blank to show 'Price on request'.")
    price_child = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True,
        help_text="Optional child price.")
    max_guests = models.PositiveIntegerField(
        default=20, help_text="Maximum guests per booking.")

    # ---- Contact (optional — buttons hide when blank) ---------------------
    contact_whatsapp = models.CharField(
        max_length=20, blank=True,
        help_text="Digits only, e.g. 254712345678")
    contact_phone = models.CharField(
        max_length=20, blank=True,
        help_text="e.g. +254712345678")

    # Status
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    views_count = models.PositiveIntegerField(default=0)

    # Owner / creator
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name='destinations')

    # Meta
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured', 'name']
        verbose_name = 'Destination'
        verbose_name_plural = 'Destinations'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f"{self.name}-{uuid.uuid4().hex[:8]}")
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('destination_detail', kwargs={'slug': self.slug})

    @property
    def all_images(self):
        images = []
        for field in ['main_image', 'image_2', 'image_3', 'image_4']:
            img = getattr(self, field)
            if img:
                images.append(img)
        return images

    @property
    def image_count(self):
        return len(self.all_images)

    # ---- Convenience properties used by the template ----------------------
    @property
    def whatsapp_link(self):
        """Full wa.me URL, or empty string if no number configured."""
        if not self.contact_whatsapp:
            return ''
        digits = ''.join(ch for ch in self.contact_whatsapp if ch.isdigit())
        if not digits:
            return ''
        text = f"Hi, I'm interested in {self.name}"
        from urllib.parse import quote
        return f"https://wa.me/{digits}?text={quote(text)}"

    @property
    def phone_link(self):
        """tel: URL, or empty string if no number configured."""
        if not self.contact_phone:
            return ''
        return f"tel:{self.contact_phone}"


class DestinationBooking(models.Model):
    """
    A booking / inquiry submitted from a Destination detail page
    via the progressive booking sheet.
    """

    STATUS_CHOICES = [
        ('new', 'New'),
        ('contacted', 'Contacted'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ]

    INQUIRY_TYPE_CHOICES = [
        ('booking', 'Booking request'),
        ('quote', 'Request a quote'),
        ('info', 'General inquiry'),
    ]

    destination = models.ForeignKey(
        Destination, on_delete=models.CASCADE, related_name='bookings')

    # Travel details
    start_date = models.DateField()
    end_date = models.DateField()
    number_of_adults = models.PositiveIntegerField(default=1)
    number_of_children = models.PositiveIntegerField(default=0)
    number_of_infants = models.PositiveIntegerField(default=0)

    # Contact
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=30)

    # Extra
    inquiry_type = models.CharField(
        max_length=20, choices=INQUIRY_TYPE_CHOICES, blank=True)
    message = models.TextField(blank=True)
    special_requests = models.TextField(blank=True)

    # Workflow
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='new')
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='destination_bookings')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Destination Booking'
        verbose_name_plural = 'Destination Bookings'
        indexes = [
            models.Index(fields=['destination', '-created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.guest_name} → {self.destination.name} ({self.start_date})"

    @property
    def total_guests(self):
        return self.number_of_adults + self.number_of_children + self.number_of_infants

    @property
    def total_price(self):
        """Rough estimate; None if destination has no price configured."""
        dest = self.destination
        if dest.price_per_person is None and dest.price_child is None:
            return None
        adult_total = (self.number_of_adults or 0) * (dest.price_per_person or 0)
        child_total = (self.number_of_children or 0) * (dest.price_child or 0)
        return adult_total + child_total