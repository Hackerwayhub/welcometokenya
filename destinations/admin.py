# destinations/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import reverse

from .models import Destination


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'category', 'region', 'location',
        'is_featured', 'is_published', 'views_count',
        'image_count_display', 'main_image_preview', 'created_at'
    )
    list_filter = (
        'category', 'region', 'is_featured', 'is_published', 'created_at'
    )
    search_fields = (
        'name', 'description', 'location', 'highlights', 'best_time_to_visit'
    )
    list_editable = ('is_featured', 'is_published')
    readonly_fields = (
        'slug', 'views_count', 'created_at', 'updated_at',
        'main_image_preview', 'image_count_display'
    )
    # NOTE: Do NOT add prepopulated_fields = {'slug': ('name',)} while 'slug'
    # is in readonly_fields — that causes KeyError('slug') in the admin add view.
    # Destination.save() generates the slug automatically.

    fieldsets = (
        ('Core Info', {
            'fields': ('name', 'description', 'category', 'region',
                       'location', 'slug')
        }),
        ('Highlights & Best Time', {
            'fields': ('highlights', 'best_time_to_visit')
        }),
        ('Media', {
            'fields': (
                'main_image', 'main_image_preview',
                'image_2', 'image_3', 'image_4',
                'image_count_display'
            )
        }),
        ('Map Coordinates', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('Visibility & Stats', {
            'fields': ('is_featured', 'is_published', 'views_count')
        }),
        ('Owner', {
            'fields': ('user',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    actions = ['mark_featured', 'mark_unfeatured', 'publish', 'unpublish']
    date_hierarchy = 'created_at'
    list_per_page = 25
    save_on_top = True

    def main_image_preview(self, obj):
        if obj.main_image:
            return format_html(
                '<img src="{}" style="max-height:60px;max-width:100px;border-radius:4px;" />',
                obj.main_image.url
            )
        return mark_safe('<span style="color:#999;">—</span>')
    main_image_preview.short_description = 'Preview'

    def image_count_display(self, obj):
        return obj.image_count
    image_count_display.short_description = 'Total Images'

    @admin.action(description='Feature selected destinations')
    def mark_featured(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, f'{updated} destination(s) featured.')

    @admin.action(description='Unfeature selected destinations')
    def mark_unfeatured(self, request, queryset):
        updated = queryset.update(is_featured=False)
        self.message_user(request, f'{updated} destination(s) unfeatured.')

    @admin.action(description='Publish selected destinations')
    def publish(self, request, queryset):
        updated = queryset.update(is_published=True)
        self.message_user(request, f'{updated} destination(s) published.')

    @admin.action(description='Unpublish selected destinations')
    def unpublish(self, request, queryset):
        updated = queryset.update(is_published=False)
        self.message_user(request, f'{updated} destination(s) unpublished.')