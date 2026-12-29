from django.urls import path
from . import views

urlpatterns = [
    path('', views.travel_home, name='travel_home'),

    path('transfers/', views.transfer_list, name='transfer_list'),
    path('transfer/<slug:slug>/', views.transfer_detail, name='transfer_detail'),

    path('sgr/', views.sgr_list, name='sgr_list'),
    path('sgr/<slug:slug>/', views.sgr_detail, name='sgr_detail'),

    path('flights/', views.flight_list, name='flight_list'),
    path('flight/<slug:slug>/', views.flight_detail, name='flight_detail'),

    path('car-hire/', views.car_hire_list, name='car_hire_list'),
    path('car-hire/<slug:slug>/', views.car_hire_detail, name='car_hire_detail'),

    path('book/<str:service_type>/<slug:slug>/',
         views.travel_booking_create, name='travel_booking_create'),
    path('booking/success/<int:booking_id>/',
         views.travel_booking_success, name='travel_booking_success'),


    path('my-bookings/', views.my_travel_bookings, name='my_travel_bookings'),
    path('create/', views.create_travel_listing, name='create_travel_listing'),

    path('review/<str:service_type>/<slug:slug>/',
         views.travel_review_create, name='travel_review_create'),
]