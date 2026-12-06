"""
Product views — public endpoints and admin endpoints.
"""
from django.db import transaction
from django.db.models import Avg, Count, F, Min, Q
from django.utils.text import slugify
from django.utils.crypto import get_random_string
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, status, filters
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Category, Product, ProductVariant, ProductImage,
    Inventory, InventoryMovement, WishlistItem, ProductReview,
)
from .serializers import (
    CategorySerializer, PublicProductSerializer, ProductSerializer,
    AdminProductCreateSerializer, AdminProductUpdateSerializer,
    InventoryAdjustSerializer, InventoryMovementSerializer,
    WishlistItemSerializer, ProductReviewSerializer,
)


# ─── PERMISSIONS ──────────────────────────────────────────────────────────────

class IsAdminOrStaff(IsAdminUser):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.is_staff or request.user.is_superuser))


# ─── PUBLIC ENDPOINTS ─────────────────────────────────────────────────────────

class PublicProductListView(generics.ListAPIView):
    """GET /api/v1/products/ — public storefront catalog with advanced filters & sorting"""
    serializer_class = PublicProductSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['category']
    search_fields = ['name', 'description', 'category__name', 'variants__sku']

    def get_queryset(self):
        qs = (
            Product.objects
            .filter(is_active=True, variants__is_active=True)
            .select_related('category')
            .prefetch_related('variants__inventory', 'images', 'reviews')
            .annotate(
                min_variant_price=Min('variants__price_paise', filter=Q(variants__is_active=True)),
                avg_rating=Avg('reviews__rating'),
                review_total=Count('reviews', distinct=True),
            )
            .distinct()
        )
        params = self.request.query_params
        min_price = params.get('min_price_paise') or params.get('min_price')
        max_price = params.get('max_price_paise') or params.get('max_price')
        in_stock = params.get('in_stock')
        min_rating = params.get('min_rating')
        ordering = params.get('ordering', '-created_at')

        if min_price and min_price.isdigit():
            val = int(min_price)
            if 'min_price' in params and 'min_price_paise' not in params:
                val *= 100
            qs = qs.filter(min_variant_price__gte=val)
        if max_price and max_price.isdigit():
            val = int(max_price)
            if 'max_price' in params and 'max_price_paise' not in params:
                val *= 100
            qs = qs.filter(min_variant_price__lte=val)
        if in_stock and in_stock.lower() == 'true':
            qs = qs.filter(
                variants__is_active=True,
                variants__inventory__quantity__gt=F('variants__inventory__reserved_quantity'),
            )
        if min_rating:
            try:
                qs = qs.filter(avg_rating__gte=float(min_rating))
            except ValueError:
                pass

        ordering_map = {
            'price_asc': 'min_variant_price',
            'price_desc': '-min_variant_price',
            'rating': '-avg_rating',
            'name': 'name',
            'newest': '-created_at',
            '-created_at': '-created_at',
            'created_at': 'created_at',
        }
        return qs.order_by(ordering_map.get(ordering, '-created_at'))


class PublicProductDetailView(generics.RetrieveAPIView):
    """GET /api/v1/products/{slug}/"""
    serializer_class = PublicProductSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return (
            Product.objects
            .filter(is_active=True)
            .select_related('category')
            .prefetch_related('variants__inventory', 'images')
        )


class CategoryListView(generics.ListAPIView):
    """GET /api/v1/categories/"""
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    queryset = Category.objects.filter(is_active=True)


class AdminCategoryListCreateView(APIView):
    """GET / POST /api/v1/admin/categories/"""
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        cats = Category.objects.all().order_by('name')
        return Response({'results': CategorySerializer(cats, many=True).data})

    def post(self, request):
        name = (request.data.get('name') or '').strip()
        if not name:
            return Response({'detail': 'Category name is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if Category.objects.filter(name__iexact=name).exists():
            return Response({'detail': f"Category '{name}' already exists."}, status=status.HTTP_400_BAD_REQUEST)

        base_slug = slugify(name) or 'category'
        slug = base_slug
        if Category.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{get_random_string(4).lower()}"

        cat = Category.objects.create(
            name=name,
            slug=slug,
            description=(request.data.get('description') or '').strip(),
            is_active=request.data.get('is_active', True),
        )
        return Response(CategorySerializer(cat).data, status=status.HTTP_201_CREATED)


class AdminCategoryDetailView(APIView):
    """PATCH / DELETE /api/v1/admin/categories/<int:pk>/"""
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, pk):
        try:
            cat = Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return Response({'detail': 'Category not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'name' in request.data and request.data['name'].strip():
            cat.name = request.data['name'].strip()
        if 'description' in request.data:
            cat.description = request.data['description'].strip()
        if 'is_active' in request.data:
            cat.is_active = bool(request.data['is_active'])
        cat.save()
        return Response(CategorySerializer(cat).data)

    def delete(self, request, pk):
        try:
            cat = Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return Response({'detail': 'Category not found.'}, status=status.HTTP_404_NOT_FOUND)

        if cat.products.exists():
            cat.is_active = False
            cat.save(update_fields=['is_active', 'updated_at'])
            return Response({'message': f"Category '{cat.name}' deactivated (has linked products)."})
        cat.delete()
        return Response({'message': f"Category '{cat.name}' deleted."})


# ─── ADMIN PRODUCT ENDPOINTS ──────────────────────────────────────────────────

class AdminProductListCreateView(APIView):
    """
    GET  /api/v1/admin/products/
    POST /api/v1/admin/products/
    """
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        qs = (
            Product.objects
            .select_related('category', 'created_by')
            .prefetch_related('variants__inventory', 'images')
            .order_by('-created_at')
        )
        # Optional filters
        is_active = request.query_params.get('is_active')
        category = request.query_params.get('category')
        search = request.query_params.get('search')
        if is_active is not None:
            qs = qs.filter(is_active=is_active.lower() == 'true')
        if category:
            qs = qs.filter(category_id=category)
        if search:
            qs = qs.filter(name__icontains=search)

        # Pagination
        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(qs, request)
        serializer = ProductSerializer(page, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)

    @transaction.atomic
    def post(self, request):
        serializer = AdminProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Build unique slug
        base_slug = slugify(data['name'])
        slug = base_slug
        counter = 1
        while Product.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{get_random_string(4)}"
            counter += 1

        # Create product
        product = Product.objects.create(
            name=data['name'],
            slug=slug,
            description=data.get('description', ''),
            category=serializer._category,
            is_active=data.get('is_active', True),
            created_by=request.user,
        )

        # Create variants and inventory
        for v_data in data['variants']:
            stock_quantity = v_data.pop('stock_quantity')
            variant = ProductVariant.objects.create(product=product, **v_data)
            inventory = Inventory.objects.create(variant=variant, quantity=stock_quantity)
            # Record initial stock movement
            InventoryMovement.objects.create(
                inventory=inventory,
                movement_type='RESTOCK',
                quantity_change=stock_quantity,
                quantity_before=0,
                quantity_after=stock_quantity,
                reference=f"Initial stock — product {product.id}",
                created_by=request.user,
            )

        # Reload with relations
        product.refresh_from_db()
        product_data = ProductSerializer(product, context={'request': request}).data

        return Response({
            'success': True,
            'message': 'Product created successfully',
            'data': {
                'id': product.id,
                'name': product.name,
                'slug': product.slug,
                'is_active': product.is_active,
                'product': product_data,
            }
        }, status=status.HTTP_201_CREATED)


class AdminProductDetailView(APIView):
    """
    GET    /api/v1/admin/products/{id}/
    PATCH  /api/v1/admin/products/{id}/
    DELETE /api/v1/admin/products/{id}/
    """
    permission_classes = [IsAdminOrStaff]

    def _get_product(self, pk):
        try:
            return (
                Product.objects
                .select_related('category', 'created_by')
                .prefetch_related('variants__inventory', 'images')
                .get(pk=pk)
            )
        except Product.DoesNotExist:
            return None

    def get(self, request, pk):
        product = self._get_product(pk)
        if not product:
            return Response({'success': False, 'message': 'Product not found'}, status=404)
        return Response({'success': True, 'data': ProductSerializer(product, context={'request': request}).data})

    @transaction.atomic
    def patch(self, request, pk):
        product = self._get_product(pk)
        if not product:
            return Response({'success': False, 'message': 'Product not found'}, status=404)
        serializer = AdminProductUpdateSerializer(product, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if 'is_active' in request.data:
            product.variants.update(is_active=product.is_active)
        return Response({'success': True, 'message': 'Product updated', 'data': ProductSerializer(product, context={'request': request}).data})

    @transaction.atomic
    def delete(self, request, pk):
        product = self._get_product(pk)
        if not product:
            return Response({'success': False, 'message': 'Product not found'}, status=404)
        product.delete()
        return Response({'success': True, 'message': 'Product permanently deleted'})


class AdminProductImageUploadView(APIView):
    """POST /api/v1/admin/products/{id}/images/ — multipart image upload"""
    permission_classes = [IsAdminOrStaff]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({'success': False, 'message': 'Product not found'}, status=404)

        images = request.FILES.getlist('images')
        if not images:
            return Response({'success': False, 'message': 'No images provided'}, status=400)

        created_images = []
        is_first = not product.images.exists()
        for i, image_file in enumerate(images):
            img = ProductImage.objects.create(
                product=product,
                image=image_file,
                alt_text=request.data.get('alt_text', product.name),
                is_primary=(is_first and i == 0),
                sort_order=product.images.count() + i,
            )
            created_images.append({
                'id': img.id,
                'url': request.build_absolute_uri(img.image.url) if img.image else None,
                'is_primary': img.is_primary,
            })

        return Response({'success': True, 'message': f'{len(created_images)} image(s) uploaded', 'images': created_images}, status=201)


class AdminInventoryAdjustView(APIView):
    """PATCH /api/v1/admin/inventory/{variant_id}/adjust/"""
    permission_classes = [IsAdminOrStaff]

    @transaction.atomic
    def patch(self, request, variant_id):
        try:
            inventory = Inventory.objects.select_for_update().get(variant_id=variant_id)
        except Inventory.DoesNotExist:
            return Response({'success': False, 'message': 'Inventory not found'}, status=404)

        serializer = InventoryAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_qty = serializer.validated_data['quantity']
        notes = serializer.validated_data['notes']

        old_qty = inventory.quantity
        change = new_qty - old_qty

        inventory.quantity = new_qty
        inventory.save()

        InventoryMovement.objects.create(
            inventory=inventory,
            movement_type='ADJUSTMENT',
            quantity_change=change,
            quantity_before=old_qty,
            quantity_after=new_qty,
            notes=notes,
            created_by=request.user,
        )

        return Response({
            'success': True,
            'message': 'Inventory adjusted',
            'data': {
                'sku': inventory.variant.sku,
                'quantity': new_qty,
                'available_quantity': inventory.available_quantity,
            }
        })


class WishlistListCreateView(APIView):
    """GET / POST /api/v1/wishlist/"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        items = (
            WishlistItem.objects
            .filter(user=request.user, product__is_active=True)
            .select_related('product__category')
            .prefetch_related('product__variants__inventory', 'product__images', 'product__reviews')
        )
        return Response({'results': WishlistItemSerializer(items, many=True).data})

    def post(self, request):
        product_id = request.data.get('product_id')
        try:
            product = Product.objects.get(pk=product_id, is_active=True)
        except (Product.DoesNotExist, ValueError, TypeError):
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        item, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
        return Response(
            WishlistItemSerializer(item).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WishlistDeleteView(APIView):
    """DELETE /api/v1/wishlist/<int:product_id>/"""
    permission_classes = [IsAuthenticated]

    def delete(self, request, product_id):
        deleted, _ = WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        if not deleted:
            return Response({'detail': 'Wishlist item not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': True, 'message': 'Removed from wishlist.'})


class ProductReviewListCreateView(APIView):
    """GET / POST /api/v1/products/<slug:slug>/reviews/"""

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request, slug):
        try:
            product = Product.objects.get(slug=slug, is_active=True)
        except Product.DoesNotExist:
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        reviews = product.reviews.select_related('user').all()
        agg = reviews.aggregate(avg=Avg('rating'), count=Count('id'))
        return Response({
            'average_rating': round(float(agg['avg']), 1) if agg['avg'] is not None else 0.0,
            'review_count': agg['count'] or 0,
            'results': ProductReviewSerializer(reviews, many=True).data,
        })

    def post(self, request, slug):
        try:
            product = Product.objects.get(slug=slug, is_active=True)
        except Product.DoesNotExist:
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = ProductReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        from apps.orders.models import OrderItem
        verified = OrderItem.objects.filter(
            order__customer=request.user,
            variant__product=product,
        ).exclude(order__status='CANCELLED').exists()

        review, created = ProductReview.objects.update_or_create(
            product=product,
            user=request.user,
            defaults={
                'rating': serializer.validated_data['rating'],
                'title': serializer.validated_data.get('title', '').strip(),
                'comment': serializer.validated_data.get('comment', '').strip(),
                'is_verified_purchase': verified,
            },
        )
        return Response(
            ProductReviewSerializer(review).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
