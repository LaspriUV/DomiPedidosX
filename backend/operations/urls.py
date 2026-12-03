from django.urls import path
from .tracking import TrackingEventsView, TrackingView
from .views import (CustomerDetailView, CustomerOrdersView, CustomerSearchView, DashboardView,
                    KitchenOccupancyView, OrderDetailView, OrderSearchView, SearchOptionsView)

urlpatterns = [
    path('orders/<int:pk>/tracking/', TrackingView.as_view(), name='order-tracking'),
    path('orders/<int:pk>/tracking/events/', TrackingEventsView.as_view(), name='order-tracking-events'),
    path('management/dashboard/', DashboardView.as_view(), name='admin-dashboard'),
    path('management/kitchen-occupancy/', KitchenOccupancyView.as_view(), name='admin-kitchen-occupancy'),
    path('management/search/options/', SearchOptionsView.as_view(), name='admin-search-options'),
    path('management/search/orders/', OrderSearchView.as_view(), name='admin-order-search'),
    path('management/search/orders/<int:pk>/', OrderDetailView.as_view(), name='admin-order-detail'),
    path('management/search/customers/', CustomerSearchView.as_view(), name='admin-customer-search'),
    path('management/search/customers/<int:pk>/', CustomerDetailView.as_view(), name='admin-customer-detail'),
    path('management/search/customers/<int:pk>/orders/', CustomerOrdersView.as_view(), name='admin-customer-orders'),
]
