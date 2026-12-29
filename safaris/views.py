# safaris/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Avg, Count, F
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.conf import settings
from django.urls import reverse
from django.templatetags.static import static
from django.template.loader import render_to_string
from django.utils.html import strip_tags
import json
import logging

from .models import (
    SafariCompany,
    SafariPackage,
    SafariItineraryDay,
    SafariBooking,
    SafariReview,
)

from .forms import (
    SafariPackageForm,
    SafariBookingForm,
    SafariCompanyForm,
    SafariReviewForm,
)

logger = logging.getLogger(__name__)


# ============================================================
# SEO HELPERS
# ============================================================
BRAND = "welcometokenya"


def _truncate(text, length=160):
    """Trim a string to ~length chars on a word boundary, with an ellipsis."""
    if not text:
        return ""
    text = " ".join(str(text).split())
    if len(text) <= length:
        return text
    return text[: length - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


# ============================================================
# SAFARI PACKAGE VIEWS
# ============================================================
def safari_list(request):
    """Public list of safari packages with filters."""
    safaris = SafariPackage.objects.filter(is_approved=True).select_related(
        'company', 'user'
    )

    q = request.GET.get('q', '').strip()
    safari_type = request.GET.get('safari_type', '').strip()
    destination = request.GET.get('destination', '').strip()
    duration = request.GET.get('duration', '').strip()
    group_type = request.GET.get('group_type', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    featured_only = request.GET.get('featured') == '1'

    if q:
        safaris = safaris.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(specific_location__icontains=q) |
            Q(company_name__icontains=q)
        )
    if safari_type:
        safaris = safaris.filter(safari_type=safari_type)
    if destination:
        safaris = safaris.filter(destination=destination)
    if duration:
        safaris = safaris.filter(duration=duration)
    if group_type:
        safaris = safaris.filter(group_type=group_type)
    if min_price:
        safaris = safaris.filter(price_per_person__gte=min_price)
    if max_price:
        safaris = safaris.filter(price_per_person__lte=max_price)
    if featured_only:
        safaris = safaris.filter(is_featured=True)

    paginator = Paginator(safaris, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    type_label = dict(SafariPackage.SAFARI_TYPE_CHOICES).get(safari_type, safari_type)
    dest_label = dict(SafariPackage.DESTINATION_CHOICES).get(destination, destination)
    duration_label = dict(SafariPackage.DURATION_CHOICES).get(duration, duration)
    group_label = dict(SafariPackage.GROUP_TYPE_CHOICES).get(group_type, group_type)

    page_num = page_obj.number if page_obj and page_obj.number else 1
    page_suffix = f" - Page {page_num}" if page_num > 1 else ""

    if dest_label and type_label:
        title = f"{type_label} Safaris in {dest_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Book {type_label.lower()} safaris in {dest_label}, Kenya. "
            f"Compare verified safari packages, itineraries and prices. "
            f"Direct booking with trusted operators on {BRAND}, your Kenyan travel partner."
        )
    elif dest_label:
        title = f"Kenya Safaris in {dest_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Explore safari packages in {dest_label}, Kenya — from budget to luxury. "
            f"Verified operators, real itineraries and direct booking on {BRAND}, "
            f"your Kenyan travel partner."
        )
    elif type_label:
        title = f"{type_label} Safaris in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Discover {type_label.lower()} safaris across Kenya. Compare verified "
            f"packages, itineraries and prices, and book direct with trusted operators "
            f"on {BRAND}."
        )
    elif duration_label:
        title = f"{duration_label} Safaris in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {duration_label.lower()} safari packages across Kenya. "
            f"Verified operators, real itineraries and direct booking on {BRAND}, "
            f"your Kenyan travel partner."
        )
    elif group_label:
        title = f"{group_label} Safaris in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Find {group_label.lower()} safari packages across Kenya. "
            f"Verified operators, real itineraries and direct booking on {BRAND}."
        )
    elif q:
        title = f'Search: "{q}" — Kenya Safaris{page_suffix} | {BRAND}'
        meta_description = (
            f'Safari packages matching "{q}" across Kenya. '
            f"Compare verified operators, itineraries and prices on {BRAND}."
        )
    elif featured_only:
        title = f"Featured Kenya Safaris{page_suffix} | {BRAND}"
        meta_description = (
            "Hand-picked featured safari packages across Kenya — verified operators, "
            "real itineraries and direct booking on welcometokenya, your Kenyan travel partner."
        )
    else:
        title = f"Kenya Safari Packages & Tours{page_suffix} | {BRAND}"
        meta_description = (
            "Browse verified safari packages across Kenya — Maasai Mara, Amboseli, "
            "Tsavo, Samburu and more. Compare itineraries and prices, and book direct "
            "with trusted operators on welcometokenya."
        )
    context = {
        'page_obj': page_obj,
        'safaris': page_obj,
        'total_count': safaris.count(),
        'safari_type_choices': SafariPackage.SAFARI_TYPE_CHOICES,
        'destination_choices': SafariPackage.DESTINATION_CHOICES,
        'duration_choices': SafariPackage.DURATION_CHOICES,
        'group_type_choices': SafariPackage.GROUP_TYPE_CHOICES,
        'q': q,
        'selected_safari_type': safari_type,
        'selected_destination': destination,
        'selected_duration': duration,
        'selected_group_type': group_type,
        'min_price': min_price,
        'max_price': max_price,
        'featured_only': featured_only,
        'current_filters': {
            'category': 'safari',
            'destination': destination,
            'safari_type': safari_type,
            'duration': duration,
            'group_type': group_type,
            'q': q,
        },
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'safaris/safari_list.html', context)


def safari_detail(request, slug):
    """
    Public detail page for a safari package.

    Handles both GET (render + booking form) and POST (process booking
    submitted from the in-page progressive sheet).
    """
    safari = get_object_or_404(
        SafariPackage.objects.select_related('company', 'user'),
        slug=slug,
    )

    # ============================================================
    # BOOKING FORM SUBMISSION (from the in-page sheet)
    # ============================================================
    booking_form = None
    if request.method == 'POST':
        booking_form = SafariBookingForm(
            request.POST,
            safari=safari,
            user=request.user if request.user.is_authenticated else None,
        )

        if booking_form.is_valid():
            booking = booking_form.save(commit=False)
            booking.safari = safari
            if request.user.is_authenticated:
                booking.user = request.user

            # ---- Compute + persist totals ----
            adults = getattr(booking, 'number_of_adults', None) or 1
            children = getattr(booking, 'number_of_children', None) or 0
            price_pp = safari.price_per_person or 0
            price_ch = getattr(safari, 'price_child', None) or 0
            booking.total_price = (adults * price_pp) + (children * price_ch)

            booking.save()

            # ---- Bump the bookings counter ----
            SafariPackage.objects.filter(pk=safari.pk).update(
                bookings_count=F('bookings_count') + 1
            )

            # ---- Emails ----
            try:
                subject = f"Booking Confirmation - {booking.booking_ref}"
                base_context = {
                    'booking': booking,
                    'safari': safari,
                    'safari_title': safari.title,
                    'booking_ref': booking.booking_ref,
                    'guest_name': booking.guest_name,
                    'guest_email': booking.guest_email,
                    'guest_phone': booking.guest_phone,
                    'travel_date': getattr(booking, 'travel_date', None),
                    'adults': adults,
                    'children': children,
                    'total_price': f"{booking.total_price:,.2f}",
                    'price_per_person': f"{price_pp:,.2f}",
                    'site_url': getattr(settings, 'SITE_URL', 'https://bnb.co.ke'),
                }

                guest_html = render_to_string(
                    'emails/safari_booking_confirmation.html', base_context
                )
                guest_plain = strip_tags(guest_html)

                guest_recipients = [
                    booking.guest_email,
                    'booking.bnb.co.ke@gmail.com',
                ]
                seen = set()
                guest_recipients = [
                    e for e in guest_recipients
                    if e and not (e in seen or seen.add(e))
                ]

                send_mail(
                    subject=subject,
                    message=guest_plain,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=guest_recipients,
                    html_message=guest_html,
                    fail_silently=False,
                )
                logger.info(
                    f"Guest confirmation sent to {guest_recipients} "
                    f"for safari booking {booking.pk}"
                )

                company_email = getattr(safari, 'company_email', None) or getattr(
                    safari.company, 'email', None
                )
                if company_email and company_email not in guest_recipients:
                    host_html = render_to_string(
                        'emails/safari_booking_host_notification.html',
                        base_context,
                    )
                    send_mail(
                        subject=f'New Safari Booking - {booking.booking_ref}',
                        message=strip_tags(host_html),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[company_email],
                        html_message=host_html,
                        fail_silently=False,
                    )
                    logger.info(
                        f"Host notification sent to {company_email} "
                        f"for safari booking {booking.pk}"
                    )
            except Exception as e:
                import traceback
                traceback.print_exc()
                logger.error(
                    f"Failed to send safari booking emails for booking "
                    f"{booking.pk}: {e}",
                    exc_info=True,
                )
                messages.warning(
                    request,
                    'Your booking was saved, but we could not send the '
                    'confirmation email. Please contact support if you do not '
                    'receive it.',
                )

            messages.success(
                request,
                f"🎉 Your booking request #{booking.booking_ref} has been received! "
                f"We'll contact you on {booking.guest_phone} or {booking.guest_email}."
            )
            return redirect('safari_detail', slug=safari.slug)

        # If invalid → fall through and re-render with bound form
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'guest_name': (
                    f"{request.user.first_name} {request.user.last_name}".strip()
                    or request.user.username
                ),
                'guest_email': request.user.email,
            }
        booking_form = SafariBookingForm(
            initial=initial,
            safari=safari,
            user=request.user if request.user.is_authenticated else None,
        )

    # ============================================================
    # VIEWS COUNT (GET only)
    # ============================================================
    if request.method == 'GET':
        SafariPackage.objects.filter(pk=safari.pk).update(
            views_count=F('views_count') + 1
        )
        safari.refresh_from_db(fields=['views_count'])

    # ============================================================
    # CONTEXT
    # ============================================================
    itinerary_days = safari.itinerary_days.all().order_by('day_number')
    reviews = safari.reviews.select_related('user').all()
    related_safaris = SafariPackage.objects.filter(
        destination=safari.destination,
        is_approved=True,
    ).exclude(pk=safari.pk).select_related('company')[:4]

    days = itinerary_days.count()
    days_part = f"{days}-day " if days else ""
    type_label = dict(SafariPackage.SAFARI_TYPE_CHOICES).get(
        safari.safari_type, safari.safari_type
    )
    dest_label = dict(SafariPackage.DESTINATION_CHOICES).get(
        safari.destination, safari.destination
    )

    title = f"{safari.title} — {days_part}{type_label} Safari in {dest_label} | {BRAND}"

    meta_description = _truncate(safari.description, 160)
    if not meta_description:
        meta_description = (
            f"{days_part}{type_label} safari in {dest_label}, Kenya by "
            f"{safari.company_name}. View itinerary, inclusions and prices, and book "
            f"direct on {BRAND}."
        )

    # Share image
    if getattr(safari, 'main_image', None):
        share_image_url = request.build_absolute_uri(safari.main_image.url)
    else:
        share_image_url = request.build_absolute_uri(static('images/open.jpg'))

    share_url = request.build_absolute_uri(
        reverse('safari_detail', kwargs={'slug': safari.slug})
    )

    context = {
        'safari': safari,
        'itinerary_days': itinerary_days,
        'reviews': reviews,
        'related_safaris': related_safaris,
        'total_reviews': reviews.count(),
        'booking_form': booking_form,

        # SEO
        'title': title,
        'meta_description': meta_description,
        'seo_price': getattr(safari, 'price_per_person', None),
        'seo_currency': getattr(safari, 'currency', 'KES'),

        # OG / share
        'share_title': safari.title,
        'share_description': meta_description,
        'share_image_url': share_image_url,
        'share_url': share_url,
    }
    return render(request, 'safaris/safari_detail.html', context)


# ============================================================
# SAFARI CREATE / EDIT / MY SAFARIS
# ============================================================
@login_required
def safari_create(request):
    """Create a new safari package (login required)."""
    if request.method == 'POST':
        form = SafariPackageForm(request.POST, request.FILES)
        if form.is_valid():
            safari = form.save(commit=False)
            safari.user = request.user
            safari.save()
            messages.success(request, f'Safari "{safari.title}" created successfully!')
            return redirect('safari_detail', slug=safari.slug)
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = SafariPackageForm()

    context = {
        'form': form,
        'is_edit': False,
        'title': f"List a Safari | {BRAND}",
        'meta_description': (
            "List your safari package on welcometokenya and reach travellers "
            "searching for verified Kenya safaris."
        ),
        'noindex': True,
    }
    return render(request, 'safaris/create_safari.html', context)


@login_required
def safari_edit(request, slug):
    """Edit an existing safari package (owner only)."""
    safari = get_object_or_404(SafariPackage, slug=slug)

    if safari.user != request.user and not request.user.is_staff:
        messages.error(request, "You don't have permission to edit this safari.")
        return redirect('safari_detail', slug=safari.slug)

    if request.method == 'POST':
        form = SafariPackageForm(request.POST, request.FILES, instance=safari)
        if form.is_valid():
            safari = form.save()
            messages.success(request, f'Safari "{safari.title}" updated successfully!')
            return redirect('safari_detail', slug=safari.slug)
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = SafariPackageForm(instance=safari)

    context = {
        'form': form,
        'safari': safari,
        'is_edit': True,
        'title': f"Edit: {safari.title} | {BRAND}",
        'meta_description': f'Edit your safari package "{safari.title}" on {BRAND}.',
        'noindex': True,
    }
    return render(request, 'safaris/edit_safari.html', context)


@login_required
def safari_delete(request, slug):
    """Delete a safari package (owner only)."""
    safari = get_object_or_404(SafariPackage, slug=slug)

    if safari.user != request.user and not request.user.is_staff:
        messages.error(request, "You don't have permission to delete this safari.")
        return redirect('safari_detail', slug=safari.slug)

    if request.method == 'POST':
        title = safari.title
        safari.delete()
        messages.success(request, f'Safari "{title}" deleted.')
        return redirect('profile')

    return render(request, 'safaris/safari_confirm_delete.html', {
        'safari': safari,
        'title': f"Delete: {safari.title} | {BRAND}",
        'noindex': True,
    })


# ============================================================
# SAFARI BOOKING (legacy URL — redirects to detail page)
# ============================================================
def safari_booking_create(request, slug):
    """
    Legacy booking page — now redirects to the detail page where the
    progressive booking sheet handles booking in-page.
    """
    safari = get_object_or_404(SafariPackage, slug=slug)
    return redirect('safari_detail', slug=safari.slug)


def safari_booking_success(request, booking_id):
    """Booking success page."""
    booking = get_object_or_404(SafariBooking, pk=booking_id)
    context = {
        'booking': booking,
        'title': f"Booking Received | {BRAND}",
        'meta_description': (
            "Your safari booking request has been received. "
            "The operator will be in touch shortly."
        ),
        'noindex': True,
    }
    return render(request, 'safaris/safari_booking_success.html', context)


# ============================================================
# SAFARI COMPANY
# ============================================================
def safari_company_detail(request, slug):
    """Public page for a safari company with all its packages."""
    company = get_object_or_404(SafariCompany, slug=slug)
    packages = company.packages.filter(is_approved=True).order_by(
        '-is_featured', '-created_at'
    )

    paginator = Paginator(packages, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    page_num = page_obj.number if page_obj and page_obj.number else 1
    page_suffix = f" - Page {page_num}" if page_num > 1 else ""

    title = f"{company.name} — Kenya Safari Packages{page_suffix} | {BRAND}"

    meta_description = _truncate(getattr(company, 'description', ''), 160)
    if not meta_description:
        meta_description = (
            f"Browse verified safari packages from {company.name} across Kenya. "
            f"Compare itineraries and prices, and book direct on {BRAND}."
        )

    context = {
        'company': company,
        'page_obj': page_obj,
        'packages': page_obj,
        'total_count': packages.count(),
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'safaris/safari_company_detail.html', context)


# ============================================================
# SAFARI REVIEW (JSON API)
# ============================================================
@login_required
@require_POST
def safari_review_create(request, slug):
    """AJAX endpoint to submit a review."""
    safari = get_object_or_404(SafariPackage, slug=slug)

    if SafariReview.objects.filter(safari=safari, user=request.user).exists():
        return JsonResponse(
            {'success': False, 'error': 'You have already reviewed this safari.'},
            status=400
        )

    try:
        data = (
            json.loads(request.body)
            if request.content_type == 'application/json'
            else request.POST
        )
        rating = int(data.get('rating', 0))
        title = data.get('title', '').strip()
        comment = data.get('comment', '').strip()

        if not (1 <= rating <= 5):
            return JsonResponse(
                {'success': False, 'error': 'Rating must be between 1 and 5.'},
                status=400
            )

        review = SafariReview.objects.create(
            safari=safari,
            user=request.user,
            rating=rating,
            title=title,
            comment=comment,
        )

        stats = SafariReview.objects.filter(safari=safari).aggregate(
            avg=Avg('rating'), count=Count('id')
        )
        SafariPackage.objects.filter(pk=safari.pk).update(
            average_rating=round(stats['avg'] or 0, 2),
            total_reviews=stats['count'] or 0,
        )

        return JsonResponse({
            'success': True,
            'review': {
                'rating': review.rating,
                'title': review.title,
                'comment': review.comment,
                'user': review.user.username,
                'created_at': review.created_at.strftime('%b %d, %Y'),
            },
            'average_rating': round(stats['avg'] or 0, 2),
            'total_reviews': stats['count'] or 0,
        })
    except (ValueError, TypeError) as e:
        return JsonResponse(
            {'success': False, 'error': str(e)},
            status=400
        )