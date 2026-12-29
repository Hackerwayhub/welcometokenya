from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.db.models import Q, Avg, Count, F
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.urls import reverse
from django.templatetags.static import static
from django.template.loader import render_to_string, get_template
from django.template import TemplateDoesNotExist
from django.utils.html import strip_tags
from django.conf import settings
import json
import logging

from .models import (
    TransferService,
    SGRBooking,
    FlightBooking,
    CarHire,
    TravelBooking,
    TravelReview,
)
from .forms import TravelBookingForm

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


def _page_suffix(page_obj):
    """Return ' - Page N' for page 2+, else ''."""
    num = getattr(page_obj, "number", 1) or 1
    return f" - Page {num}" if num > 1 else ""


# ============================================================
# SHARED BOOKING PROCESSING HELPER
# ============================================================
def _process_travel_booking(request, service_obj, service_type):
    """
    Shared booking flow for all 4 detail views.

    Returns:
      - ('success', None) if the booking was saved and the user was redirected
      - ('error', form)   if validation failed — caller should re-render with form
      - ('get', form)     if this is a GET request — caller should render unbound form

    The `service_type` is one of: 'transfer', 'sgr', 'flight', 'car_hire'
    """
    fk_field = {
        'transfer': 'transfer_service',
        'sgr': 'sgr_booking',
        'flight': 'flight_booking',
        'car_hire': 'car_hire',
    }[service_type]

    # ---- POST ----
    if request.method == 'POST':
        form = TravelBookingForm(
            request.POST,
            service_type=service_type,
            service_obj=service_obj,
            user=request.user if request.user.is_authenticated else None,
        )

        if form.is_valid():
            booking = form.save(commit=False)
            setattr(booking, fk_field, service_obj)
            booking.service_type = service_type
            if request.user.is_authenticated:
                booking.user = request.user

            # ---- Compute total price ----
            total = _compute_booking_total(booking, service_obj, service_type)
            if hasattr(booking, 'total_price'):
                booking.total_price = total

            booking.save()

            # ---- Bump bookings_count ----
            type(service_obj).objects.filter(pk=service_obj.pk).update(
                bookings_count=F('bookings_count') + 1
            )

            # ---- Emails ----
            _send_booking_emails(request, booking, service_obj, service_type, total)

            messages.success(
                request,
                f"🎉 Your booking request has been received! "
                f"Reference: #{getattr(booking, 'booking_ref', booking.pk)}. "
                f"We'll contact you shortly."
            )
            return ('success', None)

        # Form invalid → return to re-render with errors
        return ('error', form)

    # ---- GET ----
    initial = {}
    if request.user.is_authenticated:
        initial = {
            'guest_name': (
                f"{request.user.first_name} {request.user.last_name}".strip()
                or request.user.username
            ),
            'guest_email': request.user.email,
        }
    form = TravelBookingForm(
        initial=initial,
        service_type=service_type,
        service_obj=service_obj,
        user=request.user if request.user.is_authenticated else None,
    )
    return ('get', form)


def _compute_booking_total(booking, service_obj, service_type):
    """
    Compute the total price for a booking based on the service type.

    Uses the correct field names on TravelBooking:
      - number_of_adults / number_of_children / number_of_infants
      - rental_days / needs_driver / travel_date / return_date / pickup_time
    """

    # ---- TRANSFER ----
    if service_type == 'transfer':
        base = service_obj.base_price or 0
        total = base

        # Optional night surcharge
        try:
            pickup_time = getattr(booking, 'pickup_time', None)
            night = getattr(service_obj, 'night_surcharge', 0) or 0
            if pickup_time and night and (pickup_time.hour >= 22 or pickup_time.hour < 6):
                total += night
        except Exception:
            pass
        return total

    # ---- SGR ----
    if service_type == 'sgr':
        adults   = getattr(booking, 'number_of_adults', 1) or 1
        children = getattr(booking, 'number_of_children', 0) or 0
        infants  = getattr(booking, 'number_of_infants', 0) or 0
        return (
            (service_obj.adult_price or 0) * adults
            + (getattr(service_obj, 'child_price', 0) or 0) * children
            + (getattr(service_obj, 'infant_price', 0) or 0) * infants
            + (getattr(service_obj, 'booking_fee', 0) or 0)
        )

    # ---- FLIGHT ----
    if service_type == 'flight':
        adults   = getattr(booking, 'number_of_adults', 1) or 1
        children = getattr(booking, 'number_of_children', 0) or 0
        infants  = getattr(booking, 'number_of_infants', 0) or 0
        return (
            (service_obj.adult_price or 0) * adults
            + (getattr(service_obj, 'child_price', 0) or 0) * children
            + (getattr(service_obj, 'infant_price', 0) or 0) * infants
            + (getattr(service_obj, 'taxes_and_fees', 0) or 0)
            + (getattr(service_obj, 'booking_fee', 0) or 0)
        )

    # ---- CAR HIRE ----
    if service_type == 'car_hire':
        daily = service_obj.price_per_day or 0

        # Prefer explicit rental_days, else compute from date range
        days = getattr(booking, 'rental_days', None)
        if not days:
            start = getattr(booking, 'travel_date', None)
            end = getattr(booking, 'return_date', None)
            if start and end:
                days = (end - start).days
            else:
                days = 1
        days = days or 1

        total = daily * days

        # Driver fee — per day if chauffeur requested
        if getattr(booking, 'needs_driver', False):
            driver_fee = getattr(service_obj, 'driver_fee_per_day', 0) or 0
            total += driver_fee * days

        # Delivery fee (once, not per day)
        total += getattr(service_obj, 'delivery_fee', 0) or 0

        return total

    return 0


def _send_booking_emails(request, booking, service_obj, service_type, total):
    """Send guest + host confirmation emails. Skip gracefully if templates missing."""
    try:
        subject = f"Booking Confirmation - #{getattr(booking, 'booking_ref', booking.pk)}"
        title = getattr(service_obj, 'title', None) or str(service_obj)

        base_context = {
            'booking': booking,
            'service': service_obj,
            'service_type': service_type,
            'service_title': title,
            'booking_ref': getattr(booking, 'booking_ref', f"TB{booking.pk:06d}"),
            'guest_name': booking.guest_name,
            'guest_email': booking.guest_email,
            'guest_phone': booking.guest_phone,
            'total_price': f"{total:,.2f}",
            'site_url': getattr(settings, 'SITE_URL', 'https://bnb.co.ke'),
        }

        # ---- Guest email ----
        try:
            get_template(f'emails/{service_type}_booking_confirmation.html')
            guest_html = render_to_string(
                f'emails/{service_type}_booking_confirmation.html',
                base_context,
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
                f"Guest confirmation sent for {service_type} booking {booking.pk}"
            )
        except TemplateDoesNotExist:
            logger.warning(
                f"Skipping guest email: "
                f"emails/{service_type}_booking_confirmation.html not found"
            )

        # ---- Host email ----
        host_email = (
            getattr(service_obj, 'host_email', None)
            or getattr(service_obj, 'company_email', None)
            or getattr(getattr(service_obj, 'company', None), 'email', None)
        )
        if host_email:
            try:
                get_template(f'emails/{service_type}_booking_host_notification.html')
                host_html = render_to_string(
                    f'emails/{service_type}_booking_host_notification.html',
                    base_context,
                )
                send_mail(
                    subject=f'New Booking - #{getattr(booking, "booking_ref", booking.pk)}',
                    message=strip_tags(host_html),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[host_email],
                    html_message=host_html,
                    fail_silently=False,
                )
                logger.info(
                    f"Host notification sent for {service_type} booking {booking.pk}"
                )
            except TemplateDoesNotExist:
                logger.warning(
                    f"Skipping host email: "
                    f"emails/{service_type}_booking_host_notification.html not found"
                )
    except Exception as e:
        import traceback
        traceback.print_exc()
        logger.error(
            f"Failed to send {service_type} booking emails for booking {booking.pk}: {e}",
            exc_info=True,
        )
        messages.warning(
            request,
            'Your booking was saved, but we could not send the confirmation email.',
        )


def _build_share_context(request, obj, service_type):
    """Return share_image_url, share_url, share_title, share_description."""
    if getattr(obj, 'main_image', None):
        share_image_url = request.build_absolute_uri(obj.main_image.url)
    else:
        share_image_url = request.build_absolute_uri(static('images/open.jpg'))

    url_names = {
        'transfer': 'transfer_detail',
        'sgr': 'sgr_detail',
        'flight': 'flight_detail',
        'car_hire': 'car_hire_detail',
    }
    share_url = request.build_absolute_uri(
        reverse(url_names[service_type], kwargs={'slug': obj.slug})
    )

    title = getattr(obj, 'title', None) or str(obj)
    desc = _truncate(getattr(obj, 'description', '') or '', 160)
    if not desc:
        desc = f"Book {title} on {BRAND}."

    return {
        'share_title': title,
        'share_description': desc,
        'share_image_url': share_image_url,
        'share_url': share_url,
    }


# ============================================================
# TRANSFER VIEWS
# ============================================================
def transfer_list(request):
    """List all transfer services with filters."""
    transfers = TransferService.objects.filter(
        is_approved=True, is_available=True
    ).select_related('user')

    q = request.GET.get('q', '').strip()
    transfer_type = request.GET.get('transfer_type', '').strip()
    vehicle_type = request.GET.get('vehicle_type', '').strip()
    pickup_location = request.GET.get('pickup_location', '').strip()
    dropoff_location = request.GET.get('dropoff_location', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if q:
        transfers = transfers.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(vehicle_model__icontains=q)
        )
    if transfer_type:
        transfers = transfers.filter(transfer_type=transfer_type)
    if vehicle_type:
        transfers = transfers.filter(vehicle_type=vehicle_type)
    if pickup_location:
        transfers = transfers.filter(pickup_location=pickup_location)
    if dropoff_location:
        transfers = transfers.filter(dropoff_location=dropoff_location)
    if max_price:
        transfers = transfers.filter(base_price__lte=max_price)

    paginator = Paginator(transfers, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_suffix = _page_suffix(page_obj)

    type_label = dict(TransferService.TRANSFER_TYPE_CHOICES).get(transfer_type, transfer_type)
    pickup_label = dict(TransferService.PICKUP_LOCATIONS).get(pickup_location, pickup_location)
    dropoff_label = dict(TransferService.PICKUP_LOCATIONS).get(dropoff_location, dropoff_location)

    if pickup_label and dropoff_label:
        title = f"{pickup_label} to {dropoff_label} Transfers{page_suffix} | {BRAND}"
        meta_description = (
            f"Book a transfer from {pickup_label} to {dropoff_label}, Kenya. "
            f"Compare verified vehicles, prices and operators. "
            f"Direct booking with trusted providers on {BRAND}."
        )
    elif pickup_label:
        title = f"Transfers from {pickup_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Transfers departing {pickup_label}, Kenya — airport, SGR and city transfers. "
            f"Verified vehicles, fixed prices and direct booking on {BRAND}."
        )
    elif type_label:
        title = f"{type_label} Transfers in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {type_label.lower()} transfers across Kenya. "
            f"Verified vehicles, fixed prices and direct booking on {BRAND}, "
            f"your Kenyan travel partner."
        )
    elif q:
        title = f'Search: "{q}" — Kenya Transfers{page_suffix} | {BRAND}'
        meta_description = (
            f'Transfers matching "{q}" across Kenya. '
            f"Compare verified vehicles and prices on {BRAND}."
        )
    else:
        title = f"Kenya Airport, SGR & City Transfers{page_suffix} | {BRAND}"
        meta_description = (
            "Book verified airport, SGR and city transfers across Kenya — "
            "Mombasa, Nairobi, Diani, Naivasha and more. Fixed prices, trusted "
            "drivers and direct booking on welcometokenya."
        )

    context = {
        'page_obj': page_obj,
        'transfers': page_obj,
        'total_count': transfers.count(),
        'transfer_type_choices': TransferService.TRANSFER_TYPE_CHOICES,
        'vehicle_type_choices': TransferService.VEHICLE_TYPE_CHOICES,
        'pickup_location_choices': TransferService.PICKUP_LOCATIONS,
        'q': q,
        'selected_transfer_type': transfer_type,
        'selected_vehicle_type': vehicle_type,
        'selected_pickup': pickup_location,
        'selected_dropoff': dropoff_location,
        'max_price': max_price,
        'current_filters': {
            'category': 'transfers',
            'q': q,
            'transfer_type': transfer_type,
            'vehicle_type': vehicle_type,
            'pickup_location': pickup_location,
            'dropoff_location': dropoff_location,
        },
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'travel/transfer_list.html', context)


def transfer_detail(request, slug):
    """Detail page for a transfer service — handles GET + POST booking sheet."""
    transfer = get_object_or_404(
        TransferService.objects.select_related('user'),
        slug=slug, is_approved=True,
    )

    status, form_or_booking = _process_travel_booking(request, transfer, 'transfer')
    if status == 'success':
        return redirect('transfer_detail', slug=transfer.slug)
    booking_form = form_or_booking

    if request.method == 'GET':
        TransferService.objects.filter(pk=transfer.pk).update(
            views_count=F('views_count') + 1
        )
        transfer.refresh_from_db(fields=['views_count'])

    pickup = transfer.pickup_location
    dropoff = transfer.dropoff_location
    route = f"{pickup} to {dropoff}" if (pickup and dropoff) else transfer.title
    title = f"{transfer.title} — {route} Transfer | {BRAND}"

    meta_description = _truncate(getattr(transfer, 'description', ''), 160)
    if not meta_description:
        meta_description = (
            f"Book a verified transfer {route}, Kenya. "
            f"View vehicle details, pricing and availability on {BRAND}."
        )

    share_ctx = _build_share_context(request, transfer, 'transfer')

    context = {
        'transfer': transfer,
        'booking_form': booking_form,
        'title': title,
        'meta_description': meta_description,
        **share_ctx,
    }
    return render(request, 'travel/transfer_detail.html', context)


# ============================================================
# SGR VIEWS
# ============================================================
def sgr_list(request):
    """List all SGR schedules."""
    sgr_bookings = SGRBooking.objects.filter(is_approved=True).select_related('user')

    q = request.GET.get('q', '').strip()
    route = request.GET.get('route', '').strip()
    train_class = request.GET.get('train_class', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if q:
        sgr_bookings = sgr_bookings.filter(
            Q(title__icontains=q) | Q(description__icontains=q)
        )
    if route:
        sgr_bookings = sgr_bookings.filter(route=route)
    if train_class:
        sgr_bookings = sgr_bookings.filter(train_class=train_class)
    if max_price:
        sgr_bookings = sgr_bookings.filter(adult_price__lte=max_price)

    paginator = Paginator(sgr_bookings, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_suffix = _page_suffix(page_obj)

    route_label = dict(SGRBooking.ROUTE_CHOICES).get(route, route)
    class_label = dict(SGRBooking.TRAIN_CLASS_CHOICES).get(train_class, train_class)

    if route_label and class_label:
        title = f"SGR {route_label} — {class_label} Tickets{page_suffix} | {BRAND}"
        meta_description = (
            f"Book {class_label.lower()} SGR tickets on the {route_label} route. "
            f"Compare schedules and prices, and book direct on {BRAND}."
        )
    elif route_label:
        title = f"SGR Tickets — {route_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Book SGR tickets on the {route_label} route. "
            f"Compare schedules, classes and prices, and book direct on {BRAND}."
        )
    elif class_label:
        title = f"SGR {class_label} Tickets{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {class_label.lower()} SGR tickets across Kenya. "
            f"Compare schedules and prices, and book direct on {BRAND}."
        )
    elif q:
        title = f'Search: "{q}" — SGR Tickets{page_suffix} | {BRAND}'
        meta_description = (
            f'SGR schedules matching "{q}". '
            f"Compare classes and prices on {BRAND}."
        )
    else:
        title = f"SGR Train Tickets Kenya — Nairobi to Mombasa{page_suffix} | {BRAND}"
        meta_description = (
            "Book SGR train tickets in Kenya — Nairobi to Mombasa, first class, "
            "business and economy. Compare schedules and prices, and book direct "
            "on welcometokenya, your Kenyan travel partner."
        )

    context = {
        'page_obj': page_obj,
        'sgr_bookings': page_obj,
        'total_count': sgr_bookings.count(),
        'route_choices': SGRBooking.ROUTE_CHOICES,
        'train_class_choices': SGRBooking.TRAIN_CLASS_CHOICES,
        'q': q,
        'selected_route': route,
        'selected_class': train_class,
        'max_price': max_price,
        'current_filters': {
            'category': 'sgr',
            'q': q,
            'route': route,
            'train_class': train_class,
        },
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'travel/sgr_list.html', context)


def sgr_detail(request, slug):
    """Detail page for an SGR schedule — handles GET + POST booking sheet."""
    sgr = get_object_or_404(
        SGRBooking.objects.select_related('user'),
        slug=slug, is_approved=True,
    )

    status, form_or_booking = _process_travel_booking(request, sgr, 'sgr')
    if status == 'success':
        return redirect('sgr_detail', slug=sgr.slug)
    booking_form = form_or_booking

    if request.method == 'GET':
        SGRBooking.objects.filter(pk=sgr.pk).update(
            views_count=F('views_count') + 1
        )
        sgr.refresh_from_db(fields=['views_count'])

    route_label = dict(SGRBooking.ROUTE_CHOICES).get(sgr.route, sgr.route)
    class_label = dict(SGRBooking.TRAIN_CLASS_CHOICES).get(sgr.train_class, sgr.train_class)
    title = f"SGR {route_label} — {class_label} Ticket | {BRAND}"

    meta_description = _truncate(getattr(sgr, 'description', ''), 160)
    if not meta_description:
        meta_description = (
            f"Book {class_label.lower()} SGR tickets on the {route_label} route. "
            f"View schedule, fares and availability on {BRAND}."
        )

    share_ctx = _build_share_context(request, sgr, 'sgr')

    context = {
        'sgr': sgr,
        'booking_form': booking_form,
        'title': title,
        'meta_description': meta_description,
        **share_ctx,
    }
    return render(request, 'travel/sgr_detail.html', context)


# ============================================================
# FLIGHT VIEWS
# ============================================================
def flight_list(request):
    """List all flight schedules."""
    flights = FlightBooking.objects.filter(is_approved=True).select_related('user')

    q = request.GET.get('q', '').strip()
    flight_type = request.GET.get('flight_type', '').strip()
    airline = request.GET.get('airline', '').strip()
    cabin_class = request.GET.get('cabin_class', '').strip()
    departure_airport = request.GET.get('departure_airport', '').strip()
    arrival_airport = request.GET.get('arrival_airport', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if q:
        flights = flights.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(flight_number__icontains=q)
        )
    if flight_type:
        flights = flights.filter(flight_type=flight_type)
    if airline:
        flights = flights.filter(airline=airline)
    if cabin_class:
        flights = flights.filter(cabin_class=cabin_class)
    if departure_airport:
        flights = flights.filter(departure_airport=departure_airport)
    if arrival_airport:
        flights = flights.filter(arrival_airport=arrival_airport)
    if max_price:
        flights = flights.filter(adult_price__lte=max_price)

    paginator = Paginator(flights, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_suffix = _page_suffix(page_obj)

    type_label = dict(FlightBooking.FLIGHT_TYPE_CHOICES).get(flight_type, flight_type)
    airline_label = dict(FlightBooking.AIRLINE_CHOICES).get(airline, airline)
    cabin_label = dict(FlightBooking.CABIN_CLASS_CHOICES).get(cabin_class, cabin_class)
    dep_label = dict(FlightBooking.AIRPORT_CHOICES).get(departure_airport, departure_airport)
    arr_label = dict(FlightBooking.AIRPORT_CHOICES).get(arrival_airport, arrival_airport)

    if dep_label and arr_label:
        title = f"Flights from {dep_label} to {arr_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Book flights from {dep_label} to {arr_label}. "
            f"Compare airlines, schedules and fares, and book direct on {BRAND}."
        )
    elif airline_label:
        title = f"{airline_label} Flights — Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {airline_label} flights across Kenya. "
            f"Compare schedules and fares, and book direct on {BRAND}."
        )
    elif type_label:
        title = f"{type_label} Flights — Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {type_label.lower()} flights in Kenya. "
            f"Compare airlines, schedules and fares on {BRAND}."
        )
    elif q:
        title = f'Search: "{q}" — Kenya Flights{page_suffix} | {BRAND}'
        meta_description = (
            f'Flights matching "{q}" across Kenya. '
            f"Compare airlines and fares on {BRAND}."
        )
    else:
        title = f"Kenya Flights — Domestic & Regional Fares{page_suffix} | {BRAND}"
        meta_description = (
            "Compare domestic and regional flights across Kenya — Nairobi, Mombasa, "
            "Kisumu, Eldoret, Diani and more. Compare airlines and book direct on "
            "welcometokenya, your Kenyan travel partner."
        )

    context = {
        'page_obj': page_obj,
        'flights': page_obj,
        'total_count': flights.count(),
        'flight_type_choices': FlightBooking.FLIGHT_TYPE_CHOICES,
        'airline_choices': FlightBooking.AIRLINE_CHOICES,
        'cabin_class_choices': FlightBooking.CABIN_CLASS_CHOICES,
        'airport_choices': FlightBooking.AIRPORT_CHOICES,
        'q': q,
        'selected_flight_type': flight_type,
        'selected_airline': airline,
        'selected_cabin': cabin_class,
        'selected_departure': departure_airport,
        'selected_arrival': arrival_airport,
        'max_price': max_price,
        'current_filters': {
            'category': 'flights',
            'q': q,
            'flight_type': flight_type,
            'airline': airline,
            'cabin_class': cabin_class,
            'departure_airport': departure_airport,
            'arrival_airport': arrival_airport,
        },
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'travel/flight_list.html', context)


def flight_detail(request, slug):
    """Detail page for a flight schedule — handles GET + POST booking sheet."""
    flight = get_object_or_404(
        FlightBooking.objects.select_related('user'),
        slug=slug, is_approved=True,
    )

    status, form_or_booking = _process_travel_booking(request, flight, 'flight')
    if status == 'success':
        return redirect('flight_detail', slug=flight.slug)
    booking_form = form_or_booking

    if request.method == 'GET':
        FlightBooking.objects.filter(pk=flight.pk).update(
            views_count=F('views_count') + 1
        )
        flight.refresh_from_db(fields=['views_count'])

    dep_label = dict(FlightBooking.AIRPORT_CHOICES).get(
        flight.departure_airport, flight.departure_airport
    )
    arr_label = dict(FlightBooking.AIRPORT_CHOICES).get(
        flight.arrival_airport, flight.arrival_airport
    )
    cabin_label = dict(FlightBooking.CABIN_CLASS_CHOICES).get(
        flight.cabin_class, flight.cabin_class
    )
    title = f"{dep_label} to {arr_label} — {cabin_label} Flight | {BRAND}"

    meta_description = _truncate(getattr(flight, 'description', ''), 160)
    if not meta_description:
        meta_description = (
            f"Book a {cabin_label.lower()} flight from {dep_label} to {arr_label}. "
            f"View schedule, fare and availability on {BRAND}."
        )

    share_ctx = _build_share_context(request, flight, 'flight')

    context = {
        'flight': flight,
        'booking_form': booking_form,
        'title': title,
        'meta_description': meta_description,
        **share_ctx,
    }
    return render(request, 'travel/flight_detail.html', context)


# ============================================================
# CAR HIRE VIEWS
# ============================================================
def car_hire_list(request):
    """List all car hire services with filters."""
    cars = CarHire.objects.filter(
        is_approved=True, is_available=True
    ).select_related('user')

    q = request.GET.get('q', '').strip()
    car_type = request.GET.get('car_type', '').strip()
    transmission = request.GET.get('transmission', '').strip()
    fuel_type = request.GET.get('fuel_type', '').strip()
    rental_type = request.GET.get('rental_type', '').strip()
    pickup_location = request.GET.get('pickup_location', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if q:
        cars = cars.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(make__icontains=q) |
            Q(model__icontains=q)
        )
    if car_type:
        cars = cars.filter(car_type=car_type)
    if transmission:
        cars = cars.filter(transmission=transmission)
    if fuel_type:
        cars = cars.filter(fuel_type=fuel_type)
    if rental_type:
        cars = cars.filter(rental_type=rental_type)
    if pickup_location:
        cars = cars.filter(pickup_location=pickup_location)
    if max_price:
        cars = cars.filter(price_per_day__lte=max_price)

    paginator = Paginator(cars, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_suffix = _page_suffix(page_obj)

    type_label = dict(CarHire.CAR_TYPE_CHOICES).get(car_type, car_type)
    trans_label = dict(CarHire.TRANSMISSION_CHOICES).get(transmission, transmission)
    rental_label = dict(CarHire.RENTAL_TYPE_CHOICES).get(rental_type, rental_type)
    pickup_label = dict(CarHire.PICKUP_LOCATION_CHOICES).get(pickup_location, pickup_location)

    if pickup_label and type_label:
        title = f"{type_label} Car Hire in {pickup_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Rent a {type_label.lower()} in {pickup_label}, Kenya. "
            f"Compare cars, daily rates and rental terms. "
            f"Direct booking with trusted providers on {BRAND}."
        )
    elif pickup_label:
        title = f"Car Hire in {pickup_label}{page_suffix} | {BRAND}"
        meta_description = (
            f"Rent a car in {pickup_label}, Kenya — self-drive and chauffeur-driven. "
            f"Compare rates and book direct on {BRAND}."
        )
    elif type_label:
        title = f"{type_label} Car Hire in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {type_label.lower()} car hire across Kenya. "
            f"Compare daily rates, transmission and fuel options on {BRAND}."
        )
    elif rental_label:
        title = f"{rental_label} Car Hire in Kenya{page_suffix} | {BRAND}"
        meta_description = (
            f"Browse {rental_label.lower()} car hire options across Kenya. "
            f"Compare vehicles and daily rates on {BRAND}."
        )
    elif q:
        title = f'Search: "{q}" — Kenya Car Hire{page_suffix} | {BRAND}'
        meta_description = (
            f'Car hire matching "{q}" across Kenya. '
            f"Compare vehicles and daily rates on {BRAND}."
        )
    else:
        title = f"Kenya Car Hire — Self-Drive & Chauffeur{page_suffix} | {BRAND}"
        meta_description = (
            "Compare car hire across Kenya — self-drive and chauffeur-driven, "
            "SUVs, saloons and 4x4s. Trusted rental companies and direct booking "
            "on welcometokenya, your Kenyan travel partner."
        )

    context = {
        'page_obj': page_obj,
        'cars': page_obj,
        'total_count': cars.count(),
        'car_type_choices': CarHire.CAR_TYPE_CHOICES,
        'transmission_choices': CarHire.TRANSMISSION_CHOICES,
        'fuel_type_choices': CarHire.FUEL_TYPE_CHOICES,
        'rental_type_choices': CarHire.RENTAL_TYPE_CHOICES,
        'pickup_location_choices': CarHire.PICKUP_LOCATION_CHOICES,
        'q': q,
        'selected_car_type': car_type,
        'selected_transmission': transmission,
        'selected_fuel': fuel_type,
        'selected_rental_type': rental_type,
        'selected_pickup': pickup_location,
        'max_price': max_price,
        'current_filters': {
            'category': 'car_hire',
            'q': q,
            'car_type': car_type,
            'transmission': transmission,
            'fuel_type': fuel_type,
            'rental_type': rental_type,
            'pickup_location': pickup_location,
        },
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'travel/car_hire_list.html', context)


def car_hire_detail(request, slug):
    """Detail page for a car hire listing — handles GET + POST booking sheet."""
    car = get_object_or_404(
        CarHire.objects.select_related('user'),
        slug=slug, is_approved=True,
    )

    status, form_or_booking = _process_travel_booking(request, car, 'car_hire')
    if status == 'success':
        return redirect('car_hire_detail', slug=car.slug)
    booking_form = form_or_booking

    if request.method == 'GET':
        CarHire.objects.filter(pk=car.pk).update(
            views_count=F('views_count') + 1
        )
        car.refresh_from_db(fields=['views_count'])

    make_model = f"{car.make} {car.model}".strip() if (car.make or car.model) else car.title
    title = f"{make_model} Car Hire — {car.pickup_location} | {BRAND}"

    meta_description = _truncate(getattr(car, 'description', ''), 160)
    if not meta_description:
        meta_description = (
            f"Rent the {make_model} in {car.pickup_location}, Kenya. "
            f"View daily rate, transmission and rental terms on {BRAND}."
        )

    share_ctx = _build_share_context(request, car, 'car_hire')

    context = {
        'car': car,
        'booking_form': booking_form,
        'title': title,
        'meta_description': meta_description,
        **share_ctx,
    }
    return render(request, 'travel/car_hire_detail.html', context)


# ============================================================
# UNIVERSAL BOOKING (legacy — redirects to detail pages)
# ============================================================
def travel_booking_create(request, service_type, slug):
    """
    Legacy booking page — redirects to the detail page where the
    progressive booking sheet handles booking in-page.
    """
    url_names = {
        'transfer': 'transfer_detail',
        'sgr': 'sgr_detail',
        'flight': 'flight_detail',
        'car_hire': 'car_hire_detail',
    }
    if service_type not in url_names:
        messages.error(request, 'Invalid service type.')
        return redirect('travel_home')

    return redirect(url_names[service_type], slug=slug)


def travel_booking_success(request, booking_id):
    """Booking success page (legacy — detail pages now redirect to themselves)."""
    booking = get_object_or_404(TravelBooking, pk=booking_id)
    context = {
        'booking': booking,
        'title': f"Booking Received | {BRAND}",
        'meta_description': (
            "Your travel booking request has been received. "
            "The provider will be in touch shortly."
        ),
        'noindex': True,
    }
    return render(request, 'travel/travel_booking_success.html', context)


# ============================================================
# MY BOOKINGS / MY LISTINGS
# ============================================================
@login_required
def my_travel_bookings(request):
    """List bookings made by the logged-in user."""
    bookings = TravelBooking.objects.filter(user=request.user).select_related(
        'transfer_service', 'sgr_booking', 'flight_booking', 'car_hire'
    ).order_by('-created_at')

    paginator = Paginator(bookings, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'bookings': page_obj,
        'total_count': bookings.count(),
        'title': f"My Travel Bookings | {BRAND}",
        'meta_description': "View and manage your travel bookings on welcometokenya.",
        'noindex': True,
    }
    return render(request, 'travel/my_travel_bookings.html', context)


@login_required
def create_travel_listing(request):
    """Landing page: choose which type of travel listing to create."""
    context = {
        'service_types': [
            {'key': 'transfer', 'label': 'Airport / SGR Transfer', 'icon': '🚐'},
            {'key': 'sgr', 'label': 'SGR Train Ticket', 'icon': '🚆'},
            {'key': 'flight', 'label': 'Flight Booking', 'icon': '✈️'},
            {'key': 'car_hire', 'label': 'Car Hire', 'icon': '🚗'},
        ],
        'title': f"List a Travel Service | {BRAND}",
        'meta_description': (
            "List a transfer, SGR ticket, flight or car hire on welcometokenya "
            "and reach travellers across Kenya."
        ),
        'noindex': True,
    }
    return render(request, 'travel/create_travel_listing.html', context)


# ============================================================
# TRAVEL REVIEW (JSON API)
# ============================================================
@login_required
@require_POST
def travel_review_create(request, service_type, slug):
    """AJAX endpoint to submit a review for any travel service."""
    service_map = {
        'transfer': (TransferService, 'transfer_service'),
        'sgr': (SGRBooking, 'sgr_booking'),
        'flight': (FlightBooking, 'flight_booking'),
        'car_hire': (CarHire, 'car_hire'),
    }

    if service_type not in service_map:
        return JsonResponse({'success': False, 'error': 'Invalid service type.'}, status=400)

    ModelClass, fk_field = service_map[service_type]
    service_obj = get_object_or_404(ModelClass, slug=slug)

    existing = TravelReview.objects.filter(
        **{fk_field: service_obj, 'user': request.user}
    )
    if existing.exists():
        return JsonResponse(
            {'success': False, 'error': 'You already reviewed this service.'},
            status=400
        )

    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
        rating = int(data.get('rating', 0))
        comment = data.get('comment', '').strip()

        if not (1 <= rating <= 5):
            return JsonResponse(
                {'success': False, 'error': 'Rating must be between 1 and 5.'},
                status=400
            )

        review = TravelReview.objects.create(
            service_type=service_type,
            user=request.user,
            rating=rating,
            comment=comment,
            **{fk_field: service_obj}
        )

        return JsonResponse({
            'success': True,
            'review': {
                'rating': review.rating,
                'comment': review.comment,
                'user': review.user.username,
                'created_at': review.created_at.strftime('%b %d, %Y'),
            },
        })
    except (ValueError, TypeError) as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ============================================================
# LANDING / HOME
# ============================================================
def travel_home(request):
    """Travel home page with featured listings from all 4 services."""
    context = {
        'featured_transfers': TransferService.objects.filter(
            is_approved=True, is_featured=True
        )[:4],
        'featured_sgr': SGRBooking.objects.filter(
            is_approved=True, is_featured=True
        )[:4],
        'featured_flights': FlightBooking.objects.filter(
            is_approved=True, is_featured=True
        )[:4],
        'featured_cars': CarHire.objects.filter(
            is_approved=True, is_featured=True
        )[:4],
        'title': f"Kenya Travel — Transfers, SGR, Flights & Car Hire | {BRAND}",
        'meta_description': (
            "Book verified transfers, SGR train tickets, flights and car hire across "
            "Kenya. Compare providers and prices, and book direct on welcometokenya, "
            "your Kenyan travel partner."
        ),
    }
    return render(request, 'travel/travel_home.html', context)