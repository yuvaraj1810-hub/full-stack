from django.urls import path
from . import views

urlpatterns = [
    # Customer checkout & coupons
    path('checkout/cod/', views.CODCheckoutView.as_view(), name='checkout-cod'),
    path('checkout/upi/', views.UPICheckoutView.as_view(), name='checkout-upi'),
    path('checkout/gateway/', views.GatewayCheckoutView.as_view(), name='checkout-gateway'),
    path('coupons/validate/', views.CouponValidateView.as_view(), name='coupon-validate'),

    # Customer order history & tracking
    path('orders/', views.CustomerOrderListView.as_view(), name='customer-orders'),
    path('orders/<int:pk>/', views.CustomerOrderDetailView.as_view(), name='customer-order-detail'),
    path('orders/<int:pk>/cancel/', views.CustomerOrderCancelView.as_view(), name='customer-order-cancel'),
    path('orders/<int:pk>/return/', views.CustomerOrderReturnView.as_view(), name='customer-order-return'),
    path('orders/<int:pk>/tracking/', views.CustomerOrderTrackingView.as_view(), name='customer-order-tracking'),

    # Admin orders & coupons
    path('admin/orders/', views.AdminOrderListView.as_view(), name='admin-orders'),
    path('admin/orders/history/', views.AdminOrderHistoryView.as_view(), name='admin-order-history'),
    path('admin/orders/<int:pk>/', views.AdminOrderDetailView.as_view(), name='admin-order-detail'),
    path('admin/orders/<int:pk>/status/', views.AdminOrderStatusUpdateView.as_view(), name='admin-order-status'),
    path('admin/orders/<int:pk>/return/', views.AdminOrderReturnActionView.as_view(), name='admin-order-return'),
    path('admin/coupons/', views.AdminCouponListCreateView.as_view(), name='admin-coupons'),
    path('admin/coupons/<int:pk>/', views.AdminCouponDetailView.as_view(), name='admin-coupon-detail'),
]
