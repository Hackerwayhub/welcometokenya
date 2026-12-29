# Welcome to Kenya (`bnb.co.ke`)

A Django 6.0 web application for listing and booking Kenyan travel experiences — including **BnB / Holiday Homes**, **Safaris**, **Transfers / SGR / Flights / Car Hire**, and **Destinations**.

---

## Project Structure

```text
welcome-to-kenya/
├── auth/                           # Authentication app
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── bnb/                            # Django project configuration
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── blog/                           # Blog / travel guides app
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── urls.py
│   └── views.py
│
├── destinations/                   # 🆕 Destinations app
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py                    # DestinationAdmin (slug auto-generated)
│   ├── apps.py                     # DestinationsConfig
│   ├── forms.py                    # DestinationForm
│   ├── models.py                   # Destination
│   ├── sitemaps.py                 # DestinationSitemap
│   ├── tests.py
│   ├── urls.py                     # /destinations/ & /destinations/<slug>/
│   └── views.py                    # destination_list, destination_detail
│
├── listings/                       # BnB / Stays app (existing)
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── sitemaps.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── safaris/                        # Safaris app
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py                   # SafariCompany, SafariPackage, Itinerary, Booking, Review
│   ├── sitemaps.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── travel/                         # Travel app
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py                   # TransferService, CarHire, SGRBooking, FlightBooking, TravelBooking, TravelReview
│   ├── sitemaps.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── templates/
│   ├── auth/
│   │   ├── forgotpassword.html
│   │   ├── login.html
│   │   ├── password_reset_email.html
│   │   ├── profile.html
│   │   └── register.html
│   ├── blog/
│   ├── destinations/               # 🆕 Destination templates
│   │   ├── _destination_card.html
│   │   ├── create_destination.html
│   │   ├── destination_detail.html
│   │   ├── destination_list.html
│   │   └── edit_destination.html
│   ├── emails/
│   │   └── booking_confirmation.html
│   ├── faq/
│   ├── legal/
│   ├── listings/
│   │   ├── bnb_house_party.html
│   │   ├── book_via_whatsapp.html
│   │   ├── booking_confirmation.html
│   │   ├── booking_form.html
│   │   ├── edit_listing.html
│   │   ├── list.html
│   │   ├── listings_detail.html
│   │   ├── my_listings.html
│   │   └── bnb.html
│   ├── safaris/                    # Safari templates
│   │   ├── _safari_card.html
│   │   ├── create_safari.html
│   │   ├── edit_safari.html
│   │   ├── safari_booking_form.html
│   │   ├── safari_booking_success.html
│   │   ├── safari_company_detail.html
│   │   ├── safari_confirm_delete.html
│   │   ├── safari_detail.html
│   │   ├── safari_list.html
│   │   └── my_safaris.html
│   ├── travel/                     # Travel templates
│   │   ├── _car_hire_card.html
│   │   ├── _flight_card.html
│   │   ├── _sgr_card.html
│   │   ├── _transfer_card.html
│   │   ├── car_hire_detail.html
│   │   ├── car_hire_list.html
│   │   ├── create_travel_listing.html
│   │   ├── flight_detail.html
│   │   ├── flight_list.html
│   │   ├── sgr_detail.html
│   │   ├── sgr_list.html
│   │   ├── transfer_detail.html
│   │   ├── transfer_list.html
│   │   ├── travel_booking_form.html
│   │   ├── airport_transfer_list.html
│   │   ├── car_rental_detail.html
│   │   ├── car_rental_list.html
│   │   ├── sgr_booking_list.html
│   │   ├── bus_booking_list.html
│   │   └── my_travel_listings.html
│   ├── base.html
│   └── robots.txt
│
├── media/
│   ├── destinations/               # 🆕 Destination uploads
│   │   ├── main/
│   │   └── extra/
│   ├── listings/
│   ├── safaris/
│   │   ├── main/
│   │   ├── extra/
│   │   └── companies/
│   │       ├── logos/
│   │       └── covers/
│   ├── travel/
│   │   ├── cars/
│   │   │   ├── main/
│   │   │   └── extra/
│   │   ├── transfers/
│   │   │   ├── main/
│   │   │   └── extra/
│   │   ├── sgr/
│   │   │   ├── main/
│   │   │   └── extra/
│   │   └── flights/
│   │       ├── main/
│   │       └── extra/
│   ├── extra/
│   └── main/
│
├── static/
│   ├── css/
│   ├── fonts/
│   ├── images/
│   └── js/
│
├── staticfiles/
├── venv/
├── .env
├── .gitignore
├── db.sqlite3
├── manage.py
└── requirements.txt