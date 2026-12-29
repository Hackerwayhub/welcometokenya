from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.db.models import Count, Avg

from .models import (
    SafariCompany,
    SafariPackage,
    SafariItineraryDay,
    SafariBooking,
    SafariReview,
)


# ============================================================
# INLINE ADMINS
# ============================================================
class SafariItineraryDayInline(admin.TabularInline):
    model = SafariItineraryDay
    extra = 1
    fields = ('day_number', 'title', 'accommodation', 'meals_included', 'activities', 'description')
    ordering = ('day_number',)
    show_change_link = True


class SafariReviewInline(admin.TabularInline):
    model = SafariReview
    extra = 0
    fields = ('user', 'rating', 'title', 'is_verified_booking', 'created_at')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    can_delete = True
    show_change_link = True
    max_num = 50


class SafariBookingInline(admin.TabularInline):
    model = SafariBooking
    extra = 0
    fields = ('guest_name', 'guest_email', 'guest_phone', 'start_date', 'end_date',
              'number_of_adults', 'number_of_children', 'status', 'created_at')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    show_change_link = True
    max_num = 100


class SafariPackageInline(admin.TabularInline):
    model = SafariPackage
    extra = 0
    fields = ('title', 'safari_type', 'destination', 'price_per_person',
              'is_approved', 'is_featured', 'is_verified')
    readonly_fields = ()
    show_change_link = True
    max_num = 100


# ============================================================
# SAFARI COMPANY ADMIN
# ============================================================
@admin.register(SafariCompany)
class SafariCompanyAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'company_type', 'headquarters', 'is_verified',
        'is_featured', 'total_safaris', 'total_reviews',
        'average_rating', 'package_count', 'created_at'
    )
    list_filter = (
        'company_type', 'is_verified', 'is_featured',
        'headquarters', 'created_at'
    )
    search_fields = (
        'name', 'description', 'contact_person', 'email',
        'phone', 'whatsapp', 'license_number', 'headquarters'
    )
    list_editable = ('is_verified', 'is_featured')
    readonly_fields = (
        'slug', 'total_safaris', 'total_reviews', 'average_rating',
        'created_at', 'updated_at', 'logo_preview', 'cover_preview'
    )
    # NOTE: prepopulated_fields removed — 'slug' is readonly and auto-generated
    # in SafariCompany.save(), so it cannot be prepopulated by the admin.
    inlines = [SafariPackageInline]
    fieldsets = (
        ('Core Info', {
            'fields': ('name', 'description', 'company_type', 'slug')
        }),
        ('Media', {
            'fields': ('logo', 'logo_preview', 'cover_image', 'cover_preview')
        }),
        ('Contact', {
            'fields': ('contact_person', 'email', 'phone', 'whatsapp', 'website')
        }),
        ('Location', {
            'fields': ('headquarters', 'address')
        }),
        ('Credentials', {
            'fields': ('license_number', 'year_established',
                       'is_verified', 'is_featured')
        }),
        ('Stats', {
            'fields': ('total_safaris', 'total_reviews', 'average_rating')
        }),
        ('Admin Contact', {
            'fields': ('admin_contact',),
            'classes': ('collapse',)
        }),
        ('Ownership', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_verified', 'mark_unverified', 'mark_featured', 'mark_unfeatured']
    date_hierarchy = 'created_at'
    list_per_page = 25

    def logo_preview(self, obj):
        if obj.logo:
            return format_html(
                '<img src="{}" style="max-height:80px;max-width:150px;border-radius:6px;" />',
                obj.logo.url
            )
        return mark_safe('<span style="color:#999;">No logo</span>')
    logo_preview.short_description = 'Logo Preview'

    def cover_preview(self, obj):
        if obj.cover_image:
            return format_html(
                '<img src="{}" style="max-height:80px;max-width:200px;border-radius:6px;" />',
                obj.cover_image.url
            )
        return mark_safe('<span style="color:#999;">No cover</span>')
    cover_preview.short_description = 'Cover Preview'

    def package_count(self, obj):
        count = obj.packages.count()
        if count:
            url = reverse('admin:safaris_safaripackage_changelist') + f'?company__id__exact={obj.id}'
            return format_html('<a href="{}">{} package{}</a>',
                               url, count, 's' if count != 1 else '')
        return '0'
    package_count.short_description = 'Packages'
    package_count.admin_order_field = 'packages__count'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(package_count_annotated=Count('packages'))

    @admin.action(description='Mark selected companies as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} company(s) marked verified.')

    @admin.action(description='Mark selected companies as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} company(s) marked unverified.')

    @admin.action(description='Mark selected companies as featured')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} company(s) marked featured.')

    @admin.action(description='Mark selected companies as not featured')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} company(s) unfeatured.')


# ============================================================
# SAFARI PACKAGE ADMIN
# ============================================================
@admin.register(SafariPackage)
class SafariPackageAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'safari_type', 'destination', 'duration',
        'price_per_person', 'company_name', 'listing_type',
        'is_featured', 'is_approved', 'is_verified',
        'views_count', 'bookings_count', 'average_rating',
        'created_at', 'main_image_preview'
    )
    list_filter = (
        'safari_type', 'destination', 'duration', 'group_type',
        'difficulty', 'listing_type', 'is_featured', 'is_approved',
        'is_verified', 'includes_park_fees', 'includes_accommodation',
        'includes_meals', 'includes_transport', 'includes_guide',
        'includes_flights', 'accommodation_type', 'created_at'
    )
    search_fields = (
        'title', 'description', 'specific_location', 'company_name',
        'host_name', 'host_email', 'host_phone', 'host_whatsapp',
        'itinerary_summary'
    )
    list_editable = (
        'is_approved', 'is_verified', 'is_featured'
    )
    readonly_fields = (
        'slug', 'views_count', 'bookings_count', 'total_reviews',
        'average_rating', 'created_at', 'updated_at',
        'main_image_preview', 'image_count_display', 'admin_whatsapp_link_display'
    )
    # NOTE: prepopulated_fields removed — 'slug' is readonly and auto-generated
    # in SafariPackage.save(), so it cannot be prepopulated by the admin.
    inlines = [SafariItineraryDayInline, SafariBookingInline, SafariReviewInline]
    date_hierarchy = 'created_at'
    list_per_page = 20
    save_on_top = True
    fieldsets = (
        ('Core Info', {
            'fields': ('title', 'description', 'safari_type', 'destination',
                       'specific_location', 'slug')
        }),
        ('Duration & Group', {
            'fields': ('duration', 'duration_days', 'duration_nights',
                       'group_type', 'difficulty', 'min_guests', 'max_guests',
                       'min_age')
        }),
        ('Company', {
            'fields': ('company', 'company_name')
        }),
        ('Pricing', {
            'fields': ('price_per_person', 'price_child', 'single_supplement',
                       'deposit_required', 'price_includes', 'price_excludes')
        }),
        ('Listing Type', {
            'fields': ('listing_type', 'featured_payment_amount', 'is_featured')
        }),
        ('Inclusions', {
            'fields': ('includes_park_fees', 'includes_accommodation',
                       'includes_meals', 'includes_transport',
                       'includes_guide', 'includes_flights',
                       'includes_airport_transfer')
        }),
        ('Accommodation', {
            'fields': ('accommodation_type', 'accommodation_name')
        }),
        ('Itinerary', {
            'fields': ('itinerary_summary',)
        }),
        ('Availability', {
            'fields': ('available_from', 'available_to', 'departure_days')
        }),
        ('Contact / Host', {
            'fields': ('host_name', 'host_email', 'host_phone',
                       'host_whatsapp', 'admin_contact')
        }),
        ('Media', {
            'fields': ('main_image', 'main_image_preview',
                       'image_2', 'image_3', 'image_4', 'image_5',
                       'image_6', 'image_7', 'image_8',
                       'image_count_display')
        }),
        ('Virtual Tour & Map', {
            'fields': ('virtual_tour_url', 'youtube_video_id',
                       'latitude', 'longitude', 'whatsapp_group_link'),
            'classes': ('collapse',)
        }),
        ('Status & Stats', {
            'fields': ('is_approved', 'is_verified',
                       'views_count', 'bookings_count',
                       'total_reviews', 'average_rating')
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
        'mark_free_listing', 'mark_featured_listing'
    ]

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Image'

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
    admin_whatsapp_link_display.short_description = 'Admin WhatsApp Link'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('company', 'user')

    @admin.action(description='Approve selected safari packages')
    def mark_approved(self, request, queryset):
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} package(s) approved.')

    @admin.action(description='Unapprove selected safari packages')
    def mark_unapproved(self, request, queryset):
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} package(s) unapproved.')

    @admin.action(description='Mark selected packages as verified')
    def mark_verified(self, request, queryset):
        updated = queryset.update(is_verified=True)
        self.message_user(request, f'{updated} package(s) marked verified.')

    @admin.action(description='Mark selected packages as unverified')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(is_verified=False)
        self.message_user(request, f'{updated} package(s) marked unverified.')

    @admin.action(description='Feature selected packages')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True, listing_type='featured')
        self.message_user(request, f'{updated} package(s) marked featured.')

    @admin.action(description='Unfeature selected packages')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False, listing_type='free')
        self.message_user(request, f'{updated} package(s) unfeatured.')

    @admin.action(description='Set listing type = Free')
    def mark_free_listing(self, request, queryset):
        updated = queryset.update(listing_type='free', is_featured=False)
        self.message_user(request, f'{updated} package(s) set to Free listing.')

    @admin.action(description='Set listing type = Featured')
    def mark_featured_listing(self, request, queryset):
        updated = queryset.update(listing_type='featured', is_featured=True)
        self.message_user(request, f'{updated} package(s) set to Featured listing.')


# ============================================================
# SAFARI ITINERARY DAY ADMIN
# ============================================================
@admin.register(SafariItineraryDay)
class SafariItineraryDayAdmin(admin.ModelAdmin):
    list_display = (
        'safari', 'day_number', 'title', 'accommodation',
        'meals_included', 'has_activities'
    )
    list_filter = ('safari', 'accommodation')
    search_fields = (
        'title', 'description', 'accommodation',
        'meals_included', 'activities', 'safari__title'
    )
    list_select_related = ('safari',)
    ordering = ('safari', 'day_number')
    list_per_page = 50
    autocomplete_fields = ['safari']

    def has_activities(self, obj):
        return bool(obj.activities)
    has_activities.boolean = True
    has_activities.short_description = 'Activities?'


# ============================================================
# SAFARI BOOKING ADMIN
# ============================================================
@admin.register(SafariBooking)
class SafariBookingAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'safari', 'guest_name', 'guest_phone', 'guest_email',
        'start_date', 'end_date', 'number_of_adults', 'number_of_children',
        'total_price', 'inquiry_type', 'status', 'created_at'
    )
    list_filter = (
        'status', 'inquiry_type', 'start_date', 'end_date',
        'created_at', 'safari__destination', 'safari__safari_type'
    )
    search_fields = (
        'guest_name', 'guest_email', 'guest_phone', 'message',
        'special_requests', 'safari__title'
    )
    list_editable = ('status',)
    readonly_fields = (
        'booking_ref', 'total_price', 'price_at_inquiry',
        'created_at', 'updated_at', 'total_guests_display',
        'number_of_days_display'
    )
    autocomplete_fields = ['safari']
    date_hierarchy = 'created_at'
    list_per_page = 25
    list_select_related = ('safari', 'user')
    fieldsets = (
        ('Booking Reference', {
            'fields': ('booking_ref',)
        }),
        ('Safari', {
            'fields': ('safari',)
        }),
        ('Guest Info', {
            'fields': ('guest_name', 'guest_email', 'guest_phone', 'user')
        }),
        ('Dates', {
            'fields': ('start_date', 'end_date',
                       'number_of_days_display')
        }),
        ('Guests', {
            'fields': ('number_of_adults', 'number_of_children',
                       'number_of_infants', 'total_guests_display')
        }),
        ('Pricing', {
            'fields': ('price_at_inquiry', 'total_price')
        }),
        ('Inquiry Details', {
            'fields': ('inquiry_type', 'message', 'special_requests')
        }),
        ('Status', {
            'fields': ('status',)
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
    booking_ref.short_description = 'Booking Ref'

    def total_guests_display(self, obj):
        if obj.pk:
            return obj.total_guests
        return 0
    total_guests_display.short_description = 'Total Guests'

    def number_of_days_display(self, obj):
        if obj.pk:
            return obj.number_of_days
        return 0
    number_of_days_display.short_description = 'Number of Days'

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
# SAFARI REVIEW ADMIN
# ============================================================
@admin.register(SafariReview)
class SafariReviewAdmin(admin.ModelAdmin):
    list_display = (
        'safari', 'user', 'rating', 'title',
        'is_verified_booking', 'visited_date', 'created_at'
    )
    list_filter = (
        'rating', 'is_verified_booking', 'visited_date',
        'created_at', 'safari__destination', 'safari__safari_type'
    )
    search_fields = (
        'title', 'comment', 'user__username',
        'user__email', 'safari__title'
    )
    list_editable = ('is_verified_booking',)
    readonly_fields = ('created_at', 'updated_at')
    autocomplete_fields = ['safari', 'user']
    date_hierarchy = 'created_at'
    list_per_page = 25
    list_select_related = ('safari', 'user')
    fieldsets = (
        ('Review', {
            'fields': ('safari', 'user', 'rating', 'title', 'comment')
        }),
        ('Verification', {
            'fields': ('is_verified_booking', 'visited_date')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_verified_booking', 'unmark_verified_booking']

    @admin.action(description='Mark reviews as verified bookings')
    def mark_verified_booking(self, request, queryset):
        updated = queryset.update(is_verified_booking=True)
        self.message_user(request, f'{updated} review(s) marked verified.')

    @admin.action(description='Mark reviews as NOT verified bookings')
    def unmark_verified_booking(self, request, queryset):
        updated = queryset.update(is_verified_booking=False)
        self.message_user(request, f'{updated} review(s) marked unverified.')


# ============================================================
# CUSTOMIZE ADMIN SITE HEADER (optional)
# ============================================================
admin.site.site_header = 'bnb.co.ke — Safaris Admin'
admin.site.site_title = 'bnb.co.ke Safaris Admin'
admin.site.index_title = 'Safari Management'