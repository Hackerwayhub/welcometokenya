from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, F
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.templatetags.static import static
from django.views.decorators.http import require_http_methods

from .forms import DestinationBookingForm
from .models import Destination


# ============================================================
# LIST — unchanged
# ============================================================
def destination_list(request):
    qs = Destination.objects.filter(is_published=True)

    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(slug=q) |
            Q(name__icontains=q) |
            Q(description__icontains=q) |
            Q(location__icontains=q) |
            Q(highlights__icontains=q)
        )

    category = request.GET.get('category', '').strip()
    if category:
        qs = qs.filter(category=category)

    region = request.GET.get('region', '').strip()
    if region:
        qs = qs.filter(region=region)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Resolve names for the visible search inputs
    selected_destination_name = ''
    if q:
        match = Destination.objects.filter(slug=q).first()
        if match:
            selected_destination_name = match.name
        else:
            match = Destination.objects.filter(name__iexact=q).first()
            if match:
                selected_destination_name = match.name
            else:
                selected_destination_name = q

    selected_category_name = ''
    if category:
        selected_category_name = dict(Destination.CATEGORY_CHOICES).get(category, category)

    selected_region_name = ''
    if region:
        selected_region_name = dict(Destination.REGION_CHOICES).get(region, region)

    destination_choices = [
        (d.slug, d.name)
        for d in Destination.objects.filter(is_published=True).order_by('name')
    ]
    category_choices = list(Destination.CATEGORY_CHOICES)
    region_choices = list(Destination.REGION_CHOICES)

    page_num = page_obj.number if page_obj and page_obj.number else 1
    page_suffix = f" - Page {page_num}" if page_num > 1 else ""

    if selected_destination_name:
        title = f"{selected_destination_name} Destinations{page_suffix} | welcometokemya"
        meta_description = (
            f"Explore {selected_destination_name} in Kenya — verified stays, safaris, "
            f"transfers and travel experiences. Book direct with welcometokemya, "
            f"your Kenyan travel partner."
        )
    elif selected_category_name:
        title = f"{selected_category_name} in Kenya{page_suffix} | welcometokemya"
        meta_description = (
            f"Browse {selected_category_name.lower()} destinations across Kenya. "
            f"Verified listings, real photos and direct booking with trusted hosts "
            f"on welcometokemya."
        )
    elif selected_region_name:
        title = f"Destinations in {selected_region_name}{page_suffix} | welcometokemya"
        meta_description = (
            f"Discover destinations in {selected_region_name}, Kenya — verified stays, "
            f"safaris, transfers and experiences. Book direct with welcometokemya, "
            f"your Kenyan travel partner."
        )
    else:
        title = f"Kenya Destinations & Travel Experiences{page_suffix} | welcometokemya"
        meta_description = (
            "Explore the best of Kenya — Maasai Mara, Diani Beach, Amboseli, Mount Kenya "
            "and more. Find verified stays, safaris, transfers and travel experiences "
            "with welcometokemya, your Kenyan travel partner."
        )

    context = {
        'destinations': page_obj.object_list,
        'page_obj': page_obj,
        'destination_choices': destination_choices,
        'category_choices': category_choices,
        'region_choices': region_choices,
        'selected_destination': q,
        'selected_destination_name': selected_destination_name,
        'selected_category': category,
        'selected_category_name': selected_category_name,
        'selected_region': region,
        'selected_region_name': selected_region_name,
        'query': q,
        'current_filters': {'category': 'destinations'},
        'title': title,
        'meta_description': meta_description,
    }
    return render(request, 'destinations/destination_list.html', context)


# ============================================================
# DETAIL — now handles booking POST + passes booking_form
# ============================================================
@require_http_methods(['GET', 'POST'])
def destination_detail(request, slug):
    """
    Destination detail page.

    GET  → shows destination info + nearby inventory + empty booking form.
    POST → validates DestinationBookingForm. On success: saves + redirects
           (PRG pattern). On failure: re-renders with errors attached so
           the sheet re-opens on the step that has the error.
    """
    destination = get_object_or_404(Destination, slug=slug, is_published=True)

    # ---- Booking form handling ------------------------------------------
    if request.method == 'POST':
        form = DestinationBookingForm(request.POST)
        # Attach destination BEFORE is_valid() so clean() can enforce max_guests
        form.instance.destination = destination

        if form.is_valid():
            booking = form.save(commit=False)
            booking.destination = destination
            if request.user.is_authenticated:
                booking.user = request.user
            booking.save()

            messages.success(
                request,
                'Your booking request has been received. '
                'We will contact you shortly.'
            )
            return redirect('destination_detail', slug=destination.slug)
        # Invalid → fall through; sheet re-opens on offending step
    else:
        form = DestinationBookingForm()
        form.instance.destination = destination

    # ---- Views count (atomic) -------------------------------------------
    Destination.objects.filter(pk=destination.pk).update(
        views_count=F('views_count') + 1
    )
    destination.refresh_from_db(fields=['views_count'])

    # ---- Related destinations (same category) ---------------------------
    related = (
        Destination.objects
        .filter(is_published=True, category=destination.category)
        .exclude(pk=destination.pk)[:4]
    )

    # ---- Nearby listings (best-effort, safe if models are absent) -------
    nearby_listings = []
    nearby_safaris = []
    nearby_transfers = []
    nearby_cars = []

    try:
        from listings.models import Listing
        nearby_listings = list(
            Listing.objects.filter(
                is_approved=True,
                location__iexact=destination.name,
            ).order_by('-is_featured', '-created_at')[:4]
        )
    except Exception:
        pass

    try:
        from safaris.models import SafariPackage
        nearby_safaris = list(
            SafariPackage.objects.filter(
                is_approved=True,
                specific_location__icontains=destination.name,
            ).order_by('-is_featured', '-created_at')[:4]
        )
    except Exception:
        pass

    try:
        from travel.models import TransferService, CarHire
        nearby_transfers = list(
            TransferService.objects.filter(
                is_approved=True,
                pickup_location__iexact=destination.name,
            ).order_by('-is_featured', '-created_at')[:4]
        )
        nearby_cars = list(
            CarHire.objects.filter(
                is_approved=True,
                pickup_location__iexact=destination.name,
            ).order_by('-is_featured', '-created_at')[:4]
        )
    except Exception:
        pass

    # ---- Dynamic SEO title + description --------------------------------
    title = (
        f"{destination.name} — {destination.get_category_display()} in Kenya "
        f"| welcometokemya"
    )

    meta_description = (
        f"Discover {destination.name} in Kenya. "
        f"Explore verified stays, safaris, transfers and travel experiences around "
        f"{destination.name}. Book direct with welcometokemya, your Kenyan travel partner."
    )

    if destination.description:
        short = destination.description.strip().replace('\n', ' ')
        if len(short) > 160:
            short = short[:157].rstrip() + '…'
        meta_description = short

    # ---- Share / OG -----------------------------------------------------
    if destination.main_image:
        share_image_url = request.build_absolute_uri(destination.main_image.url)
    else:
        share_image_url = request.build_absolute_uri(static('images/open.jpg'))

    share_url = request.build_absolute_uri(
        reverse('destination_detail', kwargs={'slug': destination.slug})
    )

    context = {
        'destination': destination,
        'booking_form': form,              # ← THE FIX
        'related_destinations': related,
        'nearby_listings': nearby_listings,
        'nearby_safaris': nearby_safaris,
        'nearby_transfers': nearby_transfers,
        'nearby_cars': nearby_cars,
        'title': title,
        'meta_description': meta_description,
        'share_title': destination.name,
        'share_description': meta_description,
        'share_image_url': share_image_url,
        'share_url': share_url,
    }
    return render(request, 'destinations/destination_detail.html', context)