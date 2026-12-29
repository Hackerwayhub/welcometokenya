from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.db.models import Count

from .models import (
    TransferService,
    CarHire,
    SGRBooking,
    FlightBooking,
    TravelBooking,
    TravelReview,
)


# ============================================================
# INLINES
# ============================================================
class TravelReviewInline(admin.TabularInline):
    model = TravelReview
    extra = 0
    fields = ('user', 'rating', 'comment', 'created_at')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    show_change_link = True
    max_num = 50
    can_delete = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('user')


class TravelBookingInline(admin.TabularInline):
    model = TravelBooking
    extra = 0
    fields = ('guest_name', 'guest_email', 'guest_phone',
              'travel_date', 'return_date', 'number_of_adults',
              'status', 'total_price', 'created_at')
    readonly_fields = ('created_at', 'total_price')
    ordering = ('-created_at',)
    show_change_link = True
    max_num = 100
    can_delete = True


# ============================================================
# 1. TRANSFER SERVICE ADMIN
# ============================================================
@admin.register(TransferService)
class TransferServiceAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'transfer_type', 'vehicle_type', 'pickup_location',
        'dropoff_location', 'base_price', 'max_passengers',
        'is_approved', 'is_featured', 'is_verified', 'is_available',
        'views_count', 'bookings_count', 'created_at', 'main_image_preview'
    )
    list_filter = (
        'transfer_type', 'vehicle_type', 'pickup_location',
        'dropoff_location', 'is_approved', 'is_featured', 'is_verified',
        'is_available', 'is_wheelchair_accessible', 'has_ac', 'has_wifi',
        'has_baby_seat', 'created_at'
    )
    search_fields = (
        'title', 'description', 'vehicle_model',
        'pickup_address', 'dropoff_address',
        'host_name', 'host_email', 'host_phone', 'host_whatsapp'
    )
    list_editable = ('is_approved', 'is_verified', 'is_featured', 'is_available')
    readonly_fields = (
        'slug', 'views_count', 'bookings_count',
        'created_at', 'updated_at',
        'main_image_preview', 'image_2_preview', 'image_3_preview', 'image_4_preview',
        'admin_whatsapp_link_display'
    )
    date_hierarchy = 'created_at'
    list_per_page = 20
    save_on_top = True
    inlines = [TravelBookingInline, TravelReviewInline]
    fieldsets = (
        ('Core Info', {
            'fields': ('title', 'description', 'slug')
        }),
        ('Transfer Details', {
            'fields': ('transfer_type', 'vehicle_type', 'vehicle_model')
        }),
        ('Route', {
            'fields': ('pickup_location', 'pickup_address',
                       'dropoff_location', 'dropoff_address', 'distance_km')
        }),
        ('Capacity', {
            'fields': ('max_passengers', 'max_luggage')
        }),
        ('Pricing', {
            'fields': ('base_price', 'price_per_km',
                       'night_surcharge', 'free_waiting_minutes',
                       'waiting_fee_per_hour')
        }),
        ('Features', {
            'fields': ('features', 'is_wheelchair_accessible',
                       'has_ac', 'has_wifi', 'has_baby_seat')
        }),
        ('Contact / Host', {
            'fields': ('host_name', 'host_email', 'host_phone',
                       'host_whatsapp', 'admin_contact')
        }),
        ('Status & Stats', {
            'fields': ('is_approved', 'is_featured', 'is_verified',
                       'is_available', 'views_count', 'bookings_count')
        }),
        ('Availability', {
            'fields': ('operating_hours', 'advance_booking_hours')
        }),
        ('Images', {
            'fields': ('main_image', 'main_image_preview',
                       'image_2', 'image_2_preview',
                       'image_3', 'image_3_preview',
                       'image_4', 'image_4_preview')
        }),
        ('Ownership', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = [
        'mark_approved', 'mark_unapproved',
        'mark_verified', 'mark_unverified',
        'mark_featured', 'mark_unfeatured',
        'mark_available', 'mark_unavailable'
    ]

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Main'

    def image_2_preview(self, obj):
        if obj.image_2:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_2.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_2_preview.short_description = 'Image 2'

    def image_3_preview(self, obj):
        if obj.image_3:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_3.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_3_preview.short_description = 'Image 3'

    def image_4_preview(self, obj):
        if obj.image_4:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_4.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_4_preview.short_description = 'Image 4'

    def admin_whatsapp_link_display(self, obj):
        if obj.pk:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">Open WhatsApp booking link</a>',
                obj.admin_whatsapp_link()
            )
        return '—'
    admin_whatsapp_link_display.short_description = 'Admin WhatsApp'

    @admin.action(description='Approve selected transfers')
    def mark_approved(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} transfer(s) approved.')

    @admin.action(description='Unapprove selected transfers')
    def mark_unapproved(self, request, queryset):
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} transfer(s) unapproved.')

    @admin.action(description='Mark selected transfers as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} transfer(s) marked verified.')

    @admin.action(description='Mark selected transfers as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} transfer(s) marked unverified.')

    @admin.action(description='Feature selected transfers')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} transfer(s) featured.')

    @admin.action(description='Unfeature selected transfers')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} transfer(s) unfeatured.')

    @admin.action(description='Mark selected transfers as available')
    def mark_available(self, request, queryset):
        updated = queryset.update(is_available=True)
        self.message_user(request, f'{updated} transfer(s) marked available.')

    @admin.action(description='Mark selected transfers as unavailable')
    def mark_unavailable(self, request, queryset):
        updated = queryset.update(is_available=False)
        self.message_user(request, f'{updated} transfer(s) marked unavailable.')


# ============================================================
# 2. CAR HIRE ADMIN
# ============================================================
@admin.register(CarHire)
class CarHireAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'car_type', 'make', 'model', 'year',
        'transmission', 'fuel_type', 'rental_type',
        'price_per_day', 'pickup_location',
        'is_approved', 'is_featured', 'is_verified', 'is_available',
        'views_count', 'bookings_count', 'created_at', 'main_image_preview'
    )
    list_filter = (
        'car_type', 'transmission', 'fuel_type', 'rental_type',
        'pickup_location', 'is_approved', 'is_featured', 'is_verified',
        'is_available', 'with_driver', 'insurance_included',
        'has_ac', 'has_gps', 'has_wifi', 'has_child_seat',
        'is_wheelchair_accessible', 'created_at'
    )
    search_fields = (
        'title', 'description', 'make', 'model',
        'registration_number', 'pickup_address',
        'host_name', 'host_email', 'host_phone', 'host_whatsapp'
    )
    list_editable = ('is_approved', 'is_verified', 'is_featured', 'is_available')
    readonly_fields = (
        'slug', 'views_count', 'bookings_count',
        'created_at', 'updated_at',
        'main_image_preview', 'image_2_preview', 'image_3_preview',
        'image_4_preview', 'image_5_preview', 'image_6_preview',
        'image_count_display', 'admin_whatsapp_link_display'
    )
    date_hierarchy = 'created_at'
    list_per_page = 20
    save_on_top = True
    inlines = [TravelBookingInline, TravelReviewInline]
    fieldsets = (
        ('Core Info', {
            'fields': ('title', 'description', 'slug')
        }),
        ('Vehicle', {
            'fields': ('car_type', 'make', 'model', 'year',
                       'color', 'registration_number')
        }),
        ('Specs', {
            'fields': ('transmission', 'fuel_type',
                       'seats', 'doors', 'luggage_capacity')
        }),
        ('Rental Type', {
            'fields': ('rental_type', 'with_driver', 'driver_fee_per_day')
        }),
        ('Pricing', {
            'fields': ('price_per_day', 'price_per_week', 'price_per_month',
                       'extra_km_rate', 'free_km_per_day', 'security_deposit')
        }),
        ('Delivery', {
            'fields': ('pickup_location', 'pickup_address', 'delivery_fee')
        }),
        ('Requirements', {
            'fields': ('min_driver_age', 'min_license_years',
                       'advance_booking_hours')
        }),
        ('Features', {
            'fields': ('features', 'has_ac', 'has_gps', 'has_wifi',
                       'has_child_seat', 'is_wheelchair_accessible')
        }),
        ('Insurance & Terms', {
            'fields': ('insurance_included', 'insurance_details', 'fuel_policy')
        }),
        ('Contact / Host', {
            'fields': ('host_name', 'host_email', 'host_phone',
                       'host_whatsapp', 'admin_contact')
        }),
        ('Status & Stats', {
            'fields': ('is_approved', 'is_featured', 'is_verified',
                       'is_available', 'views_count', 'bookings_count')
        }),
        ('Images', {
            'fields': ('main_image', 'main_image_preview',
                       'image_2', 'image_2_preview',
                       'image_3', 'image_3_preview',
                       'image_4', 'image_4_preview',
                       'image_5', 'image_5_preview',
                       'image_6', 'image_6_preview',
                       'image_count_display')
        }),
        ('Ownership', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = [
        'mark_approved', 'mark_unapproved',
        'mark_verified', 'mark_unverified',
        'mark_featured', 'mark_unfeatured',
        'mark_available', 'mark_unavailable'
    ]

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Main'

    def image_2_preview(self, obj):
        if obj.image_2:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_2.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_2_preview.short_description = 'Image 2'

    def image_3_preview(self, obj):
        if obj.image_3:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_3.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_3_preview.short_description = 'Image 3'

    def image_4_preview(self, obj):
        if obj.image_4:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_4.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_4_preview.short_description = 'Image 4'

    def image_5_preview(self, obj):
        if obj.image_5:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_5.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_5_preview.short_description = 'Image 5'

    def image_6_preview(self, obj):
        if obj.image_6:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_6.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_6_preview.short_description = 'Image 6'

    def image_count_display(self, obj):
        return obj.image_count
    image_count_display.short_description = 'Total Images'

    def admin_whatsapp_link_display(self, obj):
        if obj.pk:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">Open WhatsApp booking link</a>',
                obj.admin_whatsapp_link()
            )
        return '—'
    admin_whatsapp_link_display.short_description = 'Admin WhatsApp'

    @admin.action(description='Approve selected cars')
    def mark_approved(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} car(s) approved.')

    @admin.action(description='Unapprove selected cars')
    def mark_unapproved(self, request, queryset):
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} car(s) unapproved.')

    @admin.action(description='Mark selected cars as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} car(s) marked verified.')

    @admin.action(description='Mark selected cars as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} car(s) marked unverified.')

    @admin.action(description='Feature selected cars')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} car(s) featured.')

    @admin.action(description='Unfeature selected cars')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} car(s) unfeatured.')

    @admin.action(description='Mark selected cars as available')
    def mark_available(self, request, queryset):
        updated = queryset.update(is_available=True)
        self.message_user(request, f'{updated} car(s) marked available.')

    @admin.action(description='Mark selected cars as unavailable')
    def mark_unavailable(self, request, queryset):
        updated = queryset.update(is_available=False)
        self.message_user(request, f'{updated} car(s) marked unavailable.')


# ============================================================
# 3. SGR BOOKING ADMIN
# ============================================================
@admin.register(SGRBooking)
class SGRBookingAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'route', 'train_class',
        'departure_station', 'arrival_station',
        'departure_time', 'arrival_time', 'duration_hours',
        'adult_price', 'seats_available', 'total_seats',
        'booking_status', 'is_approved', 'is_featured', 'is_verified',
        'views_count', 'bookings_count', 'created_at', 'main_image_preview'
    )
    list_filter = (
        'route', 'train_class', 'departure_station', 'arrival_station',
        'booking_status', 'is_approved', 'is_featured', 'is_verified',
        'has_wifi', 'has_power_outlets', 'has_air_conditioning',
        'has_food_service', 'has_restroom', 'has_luggage_rack',
        'has_entertainment', 'created_at'
    )
    search_fields = (
        'title', 'description', 'operating_days',
        'host_name', 'host_email', 'host_phone', 'host_whatsapp'
    )
    list_editable = ('is_approved', 'is_verified', 'is_featured',
                     'seats_available', 'booking_status')
    readonly_fields = (
        'slug', 'views_count', 'bookings_count',
        'created_at', 'updated_at',
        'main_image_preview', 'image_2_preview', 'image_3_preview',
        'is_available_display', 'admin_whatsapp_link_display'
    )
    date_hierarchy = 'created_at'
    list_per_page = 20
    save_on_top = True
    inlines = [TravelBookingInline, TravelReviewInline]
    fieldsets = (
        ('Core Info', {
            'fields': ('title', 'description', 'slug')
        }),
        ('Route & Class', {
            'fields': ('route', 'train_class',
                       'departure_station', 'arrival_station')
        }),
        ('Schedule', {
            'fields': ('departure_time', 'arrival_time',
                       'duration_hours', 'operating_days')
        }),
        ('Pricing', {
            'fields': ('adult_price', 'child_price', 'infant_price',
                       'booking_fee')
        }),
        ('Seats', {
            'fields': ('total_seats', 'seats_available', 'booking_status')
        }),
        ('Amenities', {
            'fields': ('has_wifi', 'has_power_outlets', 'has_air_conditioning',
                       'has_food_service', 'has_restroom',
                       'has_luggage_rack', 'has_entertainment')
        }),
        ('Contact / Host', {
            'fields': ('host_name', 'host_email', 'host_phone',
                       'host_whatsapp', 'admin_contact')
        }),
        ('Status & Stats', {
            'fields': ('is_approved', 'is_featured', 'is_verified',
                       'views_count', 'bookings_count')
        }),
        ('Images', {
            'fields': ('main_image', 'main_image_preview',
                       'image_2', 'image_2_preview',
                       'image_3', 'image_3_preview')
        }),
        ('Ownership', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = [
        'mark_approved', 'mark_unapproved',
        'mark_verified', 'mark_unverified',
        'mark_featured', 'mark_unfeatured'
    ]

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Main'

    def image_2_preview(self, obj):
        if obj.image_2:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_2.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_2_preview.short_description = 'Image 2'

    def image_3_preview(self, obj):
        if obj.image_3:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_3.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_3_preview.short_description = 'Image 3'

    def is_available_display(self, obj):
        return obj.is_available
    is_available_display.boolean = True
    is_available_display.short_description = 'Available'

    def admin_whatsapp_link_display(self, obj):
        if obj.pk:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">Open WhatsApp booking link</a>',
                obj.admin_whatsapp_link()
            )
        return '—'
    admin_whatsapp_link_display.short_description = 'Admin WhatsApp'

    @admin.action(description='Approve selected SGR schedules')
    def mark_approved(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} SGR schedule(s) approved.')

    @admin.action(description='Unapprove selected SGR schedules')
    def mark_unapproved(self, request, queryset):
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} SGR schedule(s) unapproved.')

    @admin.action(description='Mark selected SGR as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} SGR schedule(s) marked verified.')

    @admin.action(description='Mark selected SGR as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} SGR schedule(s) marked unverified.')

    @admin.action(description='Feature selected SGR schedules')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} SGR schedule(s) featured.')

    @admin.action(description='Unfeature selected SGR schedules')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} SGR schedule(s) unfeatured.')


# ============================================================
# 4. FLIGHT BOOKING ADMIN
# ============================================================
@admin.register(FlightBooking)
class FlightBookingAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'airline', 'flight_number', 'flight_type', 'trip_type',
        'cabin_class', 'departure_airport', 'arrival_airport',
        'departure_date', 'departure_time',
        'adult_price', 'seats_available', 'booking_status',
        'is_approved', 'is_featured', 'is_verified',
        'views_count', 'bookings_count', 'created_at', 'main_image_preview'
    )
    list_filter = (
        'flight_type', 'trip_type', 'cabin_class', 'airline',
        'departure_airport', 'arrival_airport', 'booking_status',
        'is_approved', 'is_featured', 'is_verified',
        'has_wifi', 'has_meal', 'has_entertainment',
        'has_power_outlet', 'has_extra_legroom', 'created_at'
    )
    search_fields = (
        'title', 'description', 'flight_number',
        'host_name', 'host_email', 'host_phone', 'host_whatsapp'
    )
    list_editable = ('is_approved', 'is_verified', 'is_featured',
                     'seats_available', 'booking_status')
    readonly_fields = (
        'slug', 'views_count', 'bookings_count',
        'created_at', 'updated_at',
        'main_image_preview', 'image_2_preview', 'image_3_preview',
        'all_in_price_display', 'is_available_display',
        'admin_whatsapp_link_display'
    )
    date_hierarchy = 'departure_date'
    list_per_page = 20
    save_on_top = True
    inlines = [TravelBookingInline, TravelReviewInline]
    fieldsets = (
        ('Core Info', {
            'fields': ('title', 'description', 'slug')
        }),
        ('Flight Details', {
            'fields': ('flight_type', 'trip_type', 'cabin_class',
                       'airline', 'flight_number')
        }),
        ('Route', {
            'fields': ('departure_airport', 'arrival_airport')
        }),
        ('Schedule', {
            'fields': ('departure_date', 'departure_time',
                       'arrival_date', 'arrival_time', 'duration_hours')
        }),
        ('Return (Round Trip)', {
            'fields': ('return_date', 'return_time'),
            'classes': ('collapse',)
        }),
        ('Pricing', {
            'fields': ('adult_price', 'child_price', 'infant_price',
                       'taxes_and_fees', 'booking_fee')
        }),
        ('Seats', {
            'fields': ('total_seats', 'seats_available', 'booking_status')
        }),
        ('Baggage', {
            'fields': ('hand_baggage_kg', 'checked_baggage_kg')
        }),
        ('Amenities', {
            'fields': ('has_wifi', 'has_meal', 'has_entertainment',
                       'has_power_outlet', 'has_extra_legroom')
        }),
        ('Contact / Host', {
            'fields': ('host_name', 'host_email', 'host_phone',
                       'host_whatsapp', 'admin_contact')
        }),
        ('Status & Stats', {
            'fields': ('is_approved', 'is_featured', 'is_verified',
                       'views_count', 'bookings_count')
        }),
        ('Images', {
            'fields': ('main_image', 'main_image_preview',
                       'image_2', 'image_2_preview',
                       'image_3', 'image_3_preview')
        }),
        ('Ownership', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = [
        'mark_approved', 'mark_unapproved',
        'mark_verified', 'mark_unverified',
        'mark_featured', 'mark_unfeatured'
    ]

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Main'

    def image_2_preview(self, obj):
        if obj.image_2:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_2.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_2_preview.short_description = 'Image 2'

    def image_3_preview(self, obj):
        if obj.image_3:
            return format_html(
                '<img src="{}" style="max-height:50px;max-width:80px;border-radius:4px;" />',
                obj.image_3.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    image_3_preview.short_description = 'Image 3'

    def all_in_price_display(self, obj):
        if obj.pk:
            return obj.all_in_price
        return '—'
    all_in_price_display.short_description = 'All-in Price (adult)'

    def is_available_display(self, obj):
        return obj.is_available
    is_available_display.boolean = True
    is_available_display.short_description = 'Available'

    def admin_whatsapp_link_display(self, obj):
        if obj.pk:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">Open WhatsApp booking link</a>',
                obj.admin_whatsapp_link()
            )
        return '—'
    admin_whatsapp_link_display.short_description = 'Admin WhatsApp'

    @admin.action(description='Approve selected flights')
    def mark_approved(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} flight(s) approved.')

    @admin.action(description='Unapprove selected flights')
    def mark_unapproved(self, request, queryset):
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} flight(s) unapproved.')

    @admin.action(description='Mark selected flights as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} flight(s) marked verified.')

    @admin.action(description='Mark selected flights as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} flight(s) marked unverified.')

    @admin.action(description='Feature selected flights')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} flight(s) featured.')

    @admin.action(description='Unfeature selected flights')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} flight(s) unfeatured.')


# ============================================================
# 5. TRAVEL BOOKING ADMIN (universal)
# ============================================================
@admin.register(TravelBooking)
class TravelBookingAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'service_type', 'service_name_display',
        'guest_name', 'guest_phone', 'guest_email',
        'travel_date', 'return_date',
        'number_of_adults', 'number_of_children',
        'total_price', 'status', 'created_at'
    )
    list_filter = (
        'service_type', 'status', 'travel_date', 'return_date',
        'created_at', 'needs_driver'
    )
    search_fields = (
        'guest_name', 'guest_email', 'guest_phone',
        'special_requests', 'message', 'flight_number',
        'driver_license_number'
    )
    list_editable = ('status',)
    readonly_fields = (
        'booking_ref', 'service_name_display', 'total_price',
        'price_at_inquiry', 'total_passengers_display',
        'created_at', 'updated_at'
    )
    autocomplete_fields = (
        'transfer_service', 'sgr_booking', 'flight_booking', 'car_hire'
    )
    date_hierarchy = 'created_at'
    list_per_page = 25
    list_select_related = (
        'transfer_service', 'sgr_booking', 'flight_booking',
        'car_hire', 'user'
    )
    fieldsets = (
        ('Booking Reference', {
            'fields': ('booking_ref', 'service_type')
        }),
        ('Service', {
            'fields': ('transfer_service', 'sgr_booking',
                       'flight_booking', 'car_hire',
                       'service_name_display'),
            'description': 'Set exactly one service FK. The service_type field '
                           'is auto-synced on save.'
        }),
        ('Guest Info', {
            'fields': ('guest_name', 'guest_email', 'guest_phone', 'user')
        }),
        ('Booking Details', {
            'fields': ('travel_date', 'return_date',
                       'number_of_adults', 'number_of_children',
                       'number_of_infants', 'total_passengers_display')
        }),
        ('Transfer-Specific', {
            'fields': ('pickup_time', 'flight_number'),
            'classes': ('collapse',)
        }),
        ('Car Hire-Specific', {
            'fields': ('rental_days', 'needs_driver',
                       'driver_license_number'),
            'classes': ('collapse',)
        }),
        ('Pricing', {
            'fields': ('price_at_inquiry', 'total_price')
        }),
        ('Status & Message', {
            'fields': ('status', 'message', 'special_requests')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = [
        'mark_confirmed', 'mark_cancelled',
        'mark_completed', 'mark_pending'
    ]

    def booking_ref(self, obj):
        if obj.pk:
            return obj.booking_ref
        return '—'
    booking_ref.short_description = 'Ref'

    def service_name_display(self, obj):
        if obj.pk:
            return obj.service_name
        return '—'
    service_name_display.short_description = 'Service'

    def total_passengers_display(self, obj):
        if obj.pk:
            return obj.total_passengers
        return 0
    total_passengers_display.short_description = 'Total Passengers'

    @admin.action(description='Mark selected bookings as confirmed')
    def mark_confirmed(self, request, queryset):
        updated = queryset.update(status='confirmed')
        self.message_user(request, f'{updated} booking(s) confirmed.')

    @admin.action(description='Mark selected bookings as cancelled')
    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status='cancelled')
        self.message_user(request, f'{updated} booking(s) cancelled.')

    @admin.action(description='Mark selected bookings as completed')
    def mark_completed(self, request, queryset):
        updated = queryset.update(status='completed')
        self.message_user(request, f'{updated} booking(s) completed.')

    @admin.action(description='Mark selected bookings as pending')
    def mark_pending(self, request, queryset):
        updated = queryset.update(status='pending')
        self.message_user(request, f'{updated} booking(s) reset to pending.')


# ============================================================
# 6. TRAVEL REVIEW ADMIN
# ============================================================
@admin.register(TravelReview)
class TravelReviewAdmin(admin.ModelAdmin):
    list_display = (
        'service_type', 'service_name_display', 'user',
        'rating', 'comment_preview', 'created_at'
    )
    list_filter = ('service_type', 'rating', 'created_at')
    search_fields = (
        'comment', 'user__username', 'user__email',
        'transfer_service__title', 'sgr_booking__title',
        'flight_booking__title', 'car_hire__title'
    )
    readonly_fields = ('created_at',)
    autocomplete_fields = (
        'transfer_service', 'sgr_booking', 'flight_booking',
        'car_hire', 'user'
    )
    date_hierarchy = 'created_at'
    list_per_page = 25
    list_select_related = (
        'transfer_service', 'sgr_booking', 'flight_booking',
        'car_hire', 'user'
    )
    fieldsets = (
        ('Service', {
            'fields': ('service_type',
                       'transfer_service', 'sgr_booking',
                       'flight_booking', 'car_hire'),
            'description': 'Set exactly one service FK. The service_type '
                           'field is auto-synced on save.'
        }),
        ('Review', {
            'fields': ('user', 'rating', 'comment')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

    def service_name_display(self, obj):
        if obj.transfer_service:
            return obj.transfer_service.title
        if obj.sgr_booking:
            return f"SGR - {obj.sgr_booking.get_route_display()}"
        if obj.flight_booking:
            return obj.flight_booking.title
        if obj.car_hire:
            return obj.car_hire.title
        return '—'
    service_name_display.short_description = 'Service'

    def comment_preview(self, obj):
        if not obj.comment:
            return '—'
        text = obj.comment.strip().replace('\n', ' ')
        if len(text) > 60:
            text = text[:60] + '…'
        return text
    comment_preview.short_description = 'Comment'


# ============================================================
# ADMIN SITE HEADER
# ============================================================
admin.site.site_header = 'bnb.co.ke — Travel Admin'
admin.site.site_title = 'bnb.co.ke Travel Admin'
admin.site.index_title = 'Travel Management'