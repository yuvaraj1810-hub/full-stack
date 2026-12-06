from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('products', views.PublicProductListView.as_view()),
    path('products/', views.PublicProductListView.as_view(), name='public-products'),
    path('products/<slug:slug>', views.PublicProductDetailView.as_view()),
    path('products/<slug:slug>/', views.PublicProductDetailView.as_view(), name='public-product-detail'),
    path('products/<slug:slug>/reviews/', views.ProductReviewListCreateView.as_view(), name='product-reviews'),
    path('wishlist/', views.WishlistListCreateView.as_view(), name='wishlist'),
    path('wishlist/<int:product_id>/', views.WishlistDeleteView.as_view(), name='wishlist-delete'),
    path('categories', views.CategoryListView.as_view()),
    path('categories/', views.CategoryListView.as_view(), name='categories'),

    # Admin
    path('admin/categories', views.AdminCategoryListCreateView.as_view()),
    path('admin/categories/', views.AdminCategoryListCreateView.as_view(), name='admin-categories'),
    path('admin/categories/<int:pk>', views.AdminCategoryDetailView.as_view()),
    path('admin/categories/<int:pk>/', views.AdminCategoryDetailView.as_view(), name='admin-category-detail'),
    path('admin/products', views.AdminProductListCreateView.as_view()),
    path('admin/products/', views.AdminProductListCreateView.as_view(), name='admin-products'),
    path('admin/products/<int:pk>', views.AdminProductDetailView.as_view()),
    path('admin/products/<int:pk>/', views.AdminProductDetailView.as_view(), name='admin-product-detail'),
    path('admin/products/<int:pk>/images', views.AdminProductImageUploadView.as_view()),
    path('admin/products/<int:pk>/images/', views.AdminProductImageUploadView.as_view(), name='admin-product-images'),
    path('admin/inventory/<int:variant_id>/adjust', views.AdminInventoryAdjustView.as_view()),
    path('admin/inventory/<int:variant_id>/adjust/', views.AdminInventoryAdjustView.as_view(), name='admin-inventory-adjust'),
]

