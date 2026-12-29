from django.urls import path
from . import views

urlpatterns = [
    path('', views.safari_list, name='safari_list'),
    path('create/', views.safari_create, name='safari_create'),
    path('<slug:slug>/', views.safari_detail, name='safari_detail'),
    path('<slug:slug>/edit/', views.safari_edit, name='safari_edit'),
    path('<slug:slug>/delete/', views.safari_delete, name='safari_delete'),
    path('<slug:slug>/book/', views.safari_booking_create, name='safari_booking_create'),
    path('booking/success/<int:booking_id>/', views.safari_booking_success, name='safari_booking_success'),
    path('company/<slug:slug>/', views.safari_company_detail, name='safari_company_detail'),
    path('<slug:slug>/review/', views.safari_review_create, name='safari_review_create'),
]