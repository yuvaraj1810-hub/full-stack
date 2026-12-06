"""
Order views — COD/UPI checkout, customer order history, admin order management.
"""
import uuid
from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import status, filters
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.models import Cart, CartItem
from apps.products.models import Inventory, InventoryMovement
from apps.users.models import Address

from .models import Order, OrderItem, OrderStatusHistory, Coupon
from .serializers import (
    OrderSerializer, OrderListSerializer,
    CODCheckoutSerializer, UPICheckoutSerializer, GatewayCheckoutSerializer,
    AdminOrderStatusUpdateSerializer, CouponSerializer,
)


class IsAdminOrStaff(IsAdminUser):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.is_staff or request.user.is_superuser))


def _address_snapshot(address: Address) -> dict:
    return {
        'id': address.id,
        'full_name': address.full_name,
        'phone': address.phone,
        'address_line1': address.address_line1,
        'address_line2': address.address_line2,
        'city': address.city,
        'state': address.state,
        'pincode': address.pincode,
        'country': address.country,
    }


def _validate_coupon(code: str, subtotal_paise: int):
    """Validate coupon code server-side. Returns (coupon, discount_paise, error_message)."""
    clean_code = (code or '').strip().upper()
    if not clean_code:
        return None, 0, None
    try:
        coupon = Coupon.objects.get(code=clean_code, is_active=True)
    except Coupon.DoesNotExist:
        return None, 0, 'Invalid or inactive coupon code.'

    now = timezone.now()
    if coupon.valid_from and now < coupon.valid_from:
        return None, 0, 'This coupon is not active yet.'
    if coupon.valid_until and now > coupon.valid_until:
        return None, 0, 'This coupon has expired.'
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return None, 0, 'This coupon has reached its usage limit.'
    if subtotal_paise < coupon.min_order_paise:
        return None, 0, f'Minimum order of ₹{coupon.min_order_paise / 100:.0f} required for this coupon.'

    discount = coupon.calculate_discount_paise(subtotal_paise)
    return coupon, discount, None


def _calculate_pricing(cart_items, discount_paise: int = 0):
    """
    Server-side price calculation. Returns dict with paise values.
    Shipping: free above ₹499, else ₹49.
    Tax: 18% GST on subtotal (illustrative flat rate).
    """
    subtotal = sum(item.variant.price_paise * item.quantity for item in cart_items)
    shipping = 0 if subtotal >= 49900 else 4900
    tax = int(subtotal * 0.18)
    applied_discount = max(0, min(discount_paise, subtotal))
    total = max(0, subtotal + shipping + tax - applied_discount)
    return {
        'subtotal_paise': subtotal,
        'shipping_paise': shipping,
        'tax_paise': tax,
        'discount_paise': applied_discount,
        'total_paise': total,
    }


@transaction.atomic
def _create_order(request, address, payment_method, idempotency_key=None, coupon_code=''):
    """
    Core order creation logic used by COD, UPI, and Gateway checkouts.
    Returns (order, error_response).
    """
    # Idempotency: return existing order if key matches
    if idempotency_key:
        try:
            existing = Order.objects.get(idempotency_key=idempotency_key)
            return existing, None
        except Order.DoesNotExist:
            pass

    # Get cart
    try:
        cart = Cart.objects.prefetch_related(
            'items__variant__inventory',
            'items__variant__product',
        ).get(user=request.user)
    except Cart.DoesNotExist:
        return None, Response({'success': False, 'message': 'Cart is empty'}, status=400)

    cart_items = list(cart.items.select_related('variant__inventory', 'variant__product').all())
    if not cart_items:
        return None, Response({'success': False, 'message': 'Cart is empty'}, status=400)

    # Validate stock and lock inventory rows
    inventory_ids = [item.variant.id for item in cart_items]
    inventories = {
        inv.variant_id: inv
        for inv in Inventory.objects.select_for_update().filter(variant_id__in=inventory_ids)
    }

    for item in cart_items:
        inv = inventories.get(item.variant_id)
        if not inv:
            return None, Response({
                'success': False,
                'message': f'Inventory not found for {item.variant.sku}'
            }, status=400)
        if inv.available_quantity < item.quantity:
            return None, Response({
                'success': False,
                'message': f'Insufficient stock for {item.variant.product.name} ({item.variant.sku}). '
                           f'Available: {inv.available_quantity}, Requested: {item.quantity}'
            }, status=400)

    subtotal = sum(item.variant.price_paise * item.quantity for item in cart_items)
    coupon, discount_paise, coupon_err = _validate_coupon(coupon_code, subtotal)
    if coupon_err:
        return None, Response({'success': False, 'message': coupon_err}, status=400)

    # Calculate pricing server-side
    pricing = _calculate_pricing(cart_items, discount_paise=discount_paise)

    # Create order
    order_number = Order.generate_order_number()
    order = Order.objects.create(
        order_number=order_number,
        idempotency_key=idempotency_key or uuid.uuid4(),
        customer=request.user,
        shipping_address_id=address.id,
        shipping_address_snapshot=_address_snapshot(address),
        payment_method=payment_method,
        payment_status=Order.PAYMENT_STATUS_PENDING,
        status=Order.STATUS_PLACED,
        coupon_code=coupon.code if coupon else '',
        **pricing,
    )

    if coupon:
        Coupon.objects.filter(pk=coupon.pk).update(used_count=F('used_count') + 1)

    # Create order items and reserve inventory
    for item in cart_items:
        inv = inventories[item.variant_id]
        OrderItem.objects.create(
            order=order,
            variant=item.variant,
            product_name=item.variant.product.name,
            sku=item.variant.sku,
            variant_attributes=item.variant.attributes,
            unit_price_paise=item.variant.price_paise,
            quantity=item.quantity,
            total_paise=item.variant.price_paise * item.quantity,
        )
        # Reserve inventory
        old_reserved = inv.reserved_quantity
        inv.reserved_quantity += item.quantity
        inv.save()
        InventoryMovement.objects.create(
            inventory=inv,
            movement_type='RESERVE',
            quantity_change=-item.quantity,
            quantity_before=inv.quantity,
            quantity_after=inv.quantity,
            reference=order_number,
            created_by=request.user,
        )

    # Record initial status history
    OrderStatusHistory.objects.create(
        order=order,
        from_status='',
        to_status=Order.STATUS_PLACED,
        payment_status=Order.PAYMENT_STATUS_PENDING,
        notes=f'Order placed via {payment_method}',
        changed_by=request.user,
    )

    # Clear the cart
    cart.items.all().delete()

    return order, None


# ─── COD CHECKOUT ─────────────────────────────────────────────────────────────

class CODCheckoutView(APIView):
    """POST /api/v1/checkout/cod/"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CODCheckoutSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        address = serializer._address
        idempotency_key = serializer.validated_data.get('idempotency_key')
        coupon_code = serializer.validated_data.get('coupon_code', '')

        order, error = _create_order(
            request, address, Order.PAYMENT_METHOD_COD, idempotency_key, coupon_code=coupon_code
        )
        if error:
            return error

        return Response({
            'success': True,
            'order_number': order.order_number,
            'payment_method': order.payment_method,
            'payment_status': order.payment_status,
            'order_status': order.status,
            'total_paise': order.total_paise,
            'order_id': order.id,
        }, status=status.HTTP_201_CREATED)


# ─── UPI CHECKOUT ─────────────────────────────────────────────────────────────

class UPICheckoutView(APIView):
    """POST /api/v1/checkout/upi/ — creates pending order and returns payment reference"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = UPICheckoutSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        address = serializer._address
        idempotency_key = serializer.validated_data.get('idempotency_key')
        coupon_code = serializer.validated_data.get('coupon_code', '')

        order, error = _create_order(
            request, address, Order.PAYMENT_METHOD_UPI, idempotency_key, coupon_code=coupon_code
        )
        if error:
            return error

        # Create a payment record
        from apps.payments.models import Payment
        payment = Payment.objects.create(
            order=order,
            payment_method=Order.PAYMENT_METHOD_UPI,
            amount_paise=order.total_paise,
            status=Payment.STATUS_PENDING,
        )

        return Response({
            'success': True,
            'order_number': order.order_number,
            'order_id': order.id,
            'payment_id': payment.id,
            'payment_method': order.payment_method,
            'payment_status': order.payment_status,
            'total_paise': order.total_paise,
            'message': 'Order created. Complete UPI payment to confirm.',
        }, status=status.HTTP_201_CREATED)


class CouponValidateView(APIView):
    """POST /api/v1/coupons/validate/ — validate coupon against user's current cart"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = (request.data.get('code') or '').strip().upper()
        if not code:
            return Response({'success': False, 'message': 'Coupon code is required.'}, status=400)
        try:
            cart = Cart.objects.prefetch_related('items__variant').get(user=request.user)
            subtotal = sum(item.variant.price_paise * item.quantity for item in cart.items.all())
        except Cart.DoesNotExist:
            subtotal = 0

        coupon, discount_paise, err = _validate_coupon(code, subtotal)
        if err:
            return Response({'success': False, 'message': err}, status=400)

        return Response({
            'success': True,
            'data': {
                'code': coupon.code,
                'description': coupon.description,
                'discount_type': coupon.discount_type,
                'discount_value': coupon.discount_value,
                'discount_paise': discount_paise,
            }
        })


class GatewayCheckoutView(APIView):
    """POST /api/v1/checkout/gateway/ — configurable card/online payment gateway checkout"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        provider = getattr(settings, 'PAYMENT_GATEWAY_PROVIDER', '')
        key_id = getattr(settings, 'PAYMENT_GATEWAY_KEY_ID', '')
        key_secret = getattr(settings, 'PAYMENT_GATEWAY_KEY_SECRET', '')
        if not (provider and key_id and key_secret):
            return Response({
                'success': False,
                'configured': False,
                'message': 'Online payment gateway is not configured on this server. Set PAYMENT_GATEWAY_PROVIDER, PAYMENT_GATEWAY_KEY_ID, and PAYMENT_GATEWAY_KEY_SECRET in environment variables.',
            }, status=503)

        serializer = GatewayCheckoutSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        address = serializer._address
        idempotency_key = serializer.validated_data.get('idempotency_key')
        coupon_code = serializer.validated_data.get('coupon_code', '')

        order, error = _create_order(
            request, address, Order.PAYMENT_METHOD_GATEWAY, idempotency_key, coupon_code=coupon_code
        )
        if error:
            return error

        from apps.payments.models import Payment
        payment = Payment.objects.create(
            order=order,
            payment_method=Order.PAYMENT_METHOD_GATEWAY,
            amount_paise=order.total_paise,
            status=Payment.STATUS_PENDING,
        )

        return Response({
            'success': True,
            'configured': True,
            'provider': provider,
            'key_id': key_id,
            'order_id': order.id,
            'order_number': order.order_number,
            'payment_id': str(payment.id),
            'amount_paise': order.total_paise,
            'currency': order.currency,
        }, status=status.HTTP_201_CREATED)


# ─── CUSTOMER ORDER HISTORY ───────────────────────────────────────────────────

class CustomerOrderListView(APIView):
    """GET /api/v1/orders/ — customer's own orders only"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (
            Order.objects
            .filter(customer=request.user)
            .prefetch_related('items')
            .order_by('-created_at')
        )
        paginator = PageNumberPagination()
        paginator.page_size = 10
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(OrderListSerializer(page, many=True).data)


class CustomerOrderDetailView(APIView):
    """GET /api/v1/orders/{id}/ — customer's own order detail"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            # Enforce ownership at queryset level
            order = (
                Order.objects
                .filter(pk=pk, customer=request.user)
                .prefetch_related('items', 'status_history')
                .get()
            )
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=404)
        return Response({'success': True, 'data': OrderSerializer(order).data})


# ─── ADMIN ORDER MANAGEMENT ───────────────────────────────────────────────────

class AdminOrderListView(APIView):
    """GET /api/v1/admin/orders/"""
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        qs = (
            Order.objects
            .select_related('customer')
            .prefetch_related('items')
            .order_by('-created_at')
        )
        # Filters
        order_status = request.query_params.get('status')
        payment_status = request.query_params.get('payment_status')
        payment_method = request.query_params.get('payment_method')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        search = request.query_params.get('search')

        if order_status:
            qs = qs.filter(status=order_status)
        if payment_status:
            qs = qs.filter(payment_status=payment_status)
        if payment_method:
            qs = qs.filter(payment_method=payment_method)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        if search:
            qs = qs.filter(
                Q(order_number__icontains=search) |
                Q(customer__email__icontains=search) |
                Q(customer__first_name__icontains=search) |
                Q(customer__last_name__icontains=search)
            )

        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(OrderListSerializer(page, many=True).data)


class AdminOrderDetailView(APIView):
    """GET /api/v1/admin/orders/{id}/"""
    permission_classes = [IsAdminOrStaff]

    def get(self, request, pk):
        try:
            order = (
                Order.objects
                .select_related('customer')
                .prefetch_related('items', 'status_history__changed_by')
                .get(pk=pk)
            )
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=404)
        return Response({'success': True, 'data': OrderSerializer(order).data})


class AdminOrderStatusUpdateView(APIView):
    """PATCH /api/v1/admin/orders/{id}/status/"""
    permission_classes = [IsAdminOrStaff]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            order = Order.objects.select_for_update().get(pk=pk)
        except Order.DoesNotExist:
            return Response({'success': False, 'message': 'Order not found'}, status=404)

        serializer = AdminOrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        old_status = order.status
        new_status = data.get('status')
        new_payment_status = data.get('payment_status')
        notes = data.get('notes', '')

        if new_status and new_status != old_status:
            if not order.can_transition_to(new_status):
                return Response({
                    'success': False,
                    'message': f'Invalid transition: {old_status} → {new_status}. '
                               f'Allowed: {Order.VALID_TRANSITIONS.get(old_status, [])}'
                }, status=400)
            order.status = new_status

            # When delivered, commit reserved inventory
            if new_status == Order.STATUS_DELIVERED:
                for item in order.items.select_related('variant__inventory').all():
                    try:
                        inv = Inventory.objects.select_for_update().get(variant=item.variant)
                        inv.quantity -= item.quantity
                        inv.reserved_quantity -= item.quantity
                        inv.save()
                        InventoryMovement.objects.create(
                            inventory=inv,
                            movement_type='SALE',
                            quantity_change=-item.quantity,
                            quantity_before=inv.quantity + item.quantity,
                            quantity_after=inv.quantity,
                            reference=order.order_number,
                            created_by=request.user,
                        )
                    except Inventory.DoesNotExist:
                        pass

            # When cancelled, release reserved inventory
            if new_status == Order.STATUS_CANCELLED:
                for item in order.items.select_related('variant__inventory').all():
                    try:
                        inv = Inventory.objects.select_for_update().get(variant=item.variant)
                        inv.reserved_quantity = max(0, inv.reserved_quantity - item.quantity)
                        inv.save()
                        InventoryMovement.objects.create(
                            inventory=inv,
                            movement_type='RELEASE',
                            quantity_change=item.quantity,
                            quantity_before=inv.quantity,
                            quantity_after=inv.quantity,
                            reference=order.order_number,
                            created_by=request.user,
                        )
                    except Inventory.DoesNotExist:
                        pass

        if new_payment_status:
            # COD: only staff can mark as COLLECTED
            if order.payment_method == Order.PAYMENT_METHOD_COD and new_payment_status == Order.PAYMENT_STATUS_COLLECTED:
                order.payment_status = Order.PAYMENT_STATUS_COLLECTED
            elif new_payment_status in [s[0] for s in Order.PAYMENT_STATUS_CHOICES]:
                order.payment_status = new_payment_status

        tracking = data.get('tracking_number')
        if tracking is not None:
            order.tracking_number = tracking
        courier = data.get('courier_name')
        if courier is not None:
            order.courier_name = courier
        tracking_url = data.get('tracking_url')
        if tracking_url is not None:
            order.tracking_url = tracking

        order.save()

        OrderStatusHistory.objects.create(
            order=order,
            from_status=old_status,
            to_status=order.status,
            payment_status=order.payment_status,
            notes=notes,
            changed_by=request.user,
        )

        return Response({
            'success': True,
            'message': 'Order updated',
            'data': {
                'order_number': order.order_number,
                'status': order.status,
                'payment_status': order.payment_status,
            }
        })


class AdminOrderHistoryView(APIView):
    """GET /api/v1/admin/orders/history/ — full paginated order history"""
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        qs = (
            Order.objects
            .select_related('customer')
            .prefetch_related('items', 'status_history')
            .order_by('-created_at')
        )
        # Same filters as list
        for param, field in [
            ('status', 'status'),
            ('payment_status', 'payment_status'),
            ('payment_method', 'payment_method'),
        ]:
            value = request.query_params.get(param)
            if value:
                qs = qs.filter(**{field: value})

        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        search = request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(order_number__icontains=search) |
                Q(customer__email__icontains=search) |
                Q(customer__first_name__icontains=search) |
                Q(customer__last_name__icontains=search)
            )

        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(OrderSerializer(page, many=True).data)


class CustomerOrderCancelView(APIView):
    """POST /api/v1/orders/<int:pk>/cancel/ — customer cancels own pre-shipped order"""
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        try:
            order = Order.objects.select_for_update().get(pk=pk, customer=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in (Order.STATUS_PLACED, Order.STATUS_CONFIRMED, Order.STATUS_PROCESSING):
            return Response(
                {'detail': f'Order in status {order.status} cannot be cancelled.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reason = (request.data.get('reason') or 'Cancelled by customer').strip()[:300]
        old_status = order.status
        order.status = Order.STATUS_CANCELLED
        order.cancellation_reason = reason

        # Release reserved inventory
        for item in order.items.select_related('variant').all():
            try:
                inv = Inventory.objects.select_for_update().get(variant=item.variant)
                inv.reserved_quantity = max(0, inv.reserved_quantity - item.quantity)
                inv.save()
                InventoryMovement.objects.create(
                    inventory=inv,
                    movement_type='RELEASE',
                    quantity_change=item.quantity,
                    quantity_before=inv.quantity,
                    quantity_after=inv.quantity,
                    reference=order.order_number,
                    notes=reason,
                    created_by=request.user,
                )
            except Inventory.DoesNotExist:
                pass

        # If already paid online, mark for refund
        if order.payment_status == Order.PAYMENT_STATUS_PAID:
            order.payment_status = Order.PAYMENT_STATUS_REFUNDED
            if hasattr(order, 'payment'):
                from apps.payments.models import Payment, PaymentEvent
                order.payment.status = Payment.STATUS_REFUNDED
                order.payment.save()
                PaymentEvent.objects.create(
                    payment=order.payment,
                    event_type='REFUNDED',
                    payload={'reason': reason},
                    notes=f'Auto-refund on customer cancellation: {reason}',
                    created_by=request.user,
                )
        elif order.payment_status == Order.PAYMENT_STATUS_PENDING:
            order.payment_status = Order.PAYMENT_STATUS_CANCELLED

        order.save()
        OrderStatusHistory.objects.create(
            order=order,
            from_status=old_status,
            to_status=order.status,
            payment_status=order.payment_status,
            notes=reason,
            changed_by=request.user,
        )
        return Response({'success': True, 'data': OrderSerializer(order).data})


class CustomerOrderReturnView(APIView):
    """POST /api/v1/orders/<int:pk>/return/ — customer requests return on delivered order"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, customer=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != Order.STATUS_DELIVERED:
            return Response(
                {'detail': 'Returns can only be requested for delivered orders.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.return_status != Order.RETURN_NONE:
            return Response(
                {'detail': f'Return already {order.return_status.lower()}.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reason = (request.data.get('reason') or '').strip()[:300]
        if not reason:
            return Response({'detail': 'Please provide a return reason.'}, status=status.HTTP_400_BAD_REQUEST)

        order.return_status = Order.RETURN_REQUESTED
        order.return_reason = reason
        order.save(update_fields=['return_status', 'return_reason', 'updated_at'])

        OrderStatusHistory.objects.create(
            order=order,
            from_status=order.status,
            to_status=order.status,
            payment_status=order.payment_status,
            notes=f'Return requested: {reason}',
            changed_by=request.user,
        )
        return Response({'success': True, 'data': OrderSerializer(order).data})


class CustomerOrderTrackingView(APIView):
    """GET /api/v1/orders/<int:pk>/tracking/ — shipment timeline & configurable courier tracking"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            order = (
                Order.objects
                .prefetch_related('status_history')
                .get(pk=pk, customer=request.user)
            )
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        courier_url = getattr(settings, 'COURIER_API_URL', '')
        courier_key = getattr(settings, 'COURIER_API_KEY', '')
        courier_configured = bool(courier_url and courier_key and order.tracking_number)

        return Response({
            'order_number': order.order_number,
            'status': order.status,
            'tracking_number': order.tracking_number,
            'courier_name': order.courier_name,
            'tracking_url': order.tracking_url,
            'return_status': order.return_status,
            'courier_integration_configured': courier_configured,
            'timeline': [
                {
                    'from_status': h.from_status,
                    'to_status': h.to_status,
                    'notes': h.notes,
                    'created_at': h.created_at,
                }
                for h in order.status_history.all()
            ],
        })


class AdminOrderReturnActionView(APIView):
    """PATCH /api/v1/admin/orders/<int:pk>/return/ — approve/reject/complete return"""
    permission_classes = [IsAdminOrStaff]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            order = Order.objects.select_for_update().get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        action = (request.data.get('return_status') or '').upper()
        if action not in (Order.RETURN_APPROVED, Order.RETURN_REJECTED, Order.RETURN_COMPLETED):
            return Response({'detail': 'Invalid return_status.'}, status=status.HTTP_400_BAD_REQUEST)

        old_status = order.status
        order.return_status = action
        if action == Order.RETURN_COMPLETED:
            order.status = Order.STATUS_RETURNED
            # Restock returned items
            for item in order.items.select_related('variant').all():
                try:
                    inv = Inventory.objects.select_for_update().get(variant=item.variant)
                    old_qty = inv.quantity
                    inv.quantity += item.quantity
                    inv.save()
                    InventoryMovement.objects.create(
                        inventory=inv,
                        movement_type='RETURN',
                        quantity_change=item.quantity,
                        quantity_before=old_qty,
                        quantity_after=inv.quantity,
                        reference=order.order_number,
                        created_by=request.user,
                    )
                except Inventory.DoesNotExist:
                    pass
        order.save()

        OrderStatusHistory.objects.create(
            order=order,
            from_status=old_status,
            to_status=order.status,
            payment_status=order.payment_status,
            notes=f'Return marked {action}',
            changed_by=request.user,
        )
        return Response({'success': True, 'data': OrderSerializer(order).data})


class AdminCouponListCreateView(APIView):
    """GET / POST /api/v1/admin/coupons/"""
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        coupons = Coupon.objects.all().order_by('-created_at')
        return Response({'results': CouponSerializer(coupons, many=True).data})

    def post(self, request):
        serializer = CouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = serializer.save()
        return Response(CouponSerializer(coupon).data, status=status.HTTP_201_CREATED)


class AdminCouponDetailView(APIView):
    """PATCH / DELETE /api/v1/admin/coupons/<int:pk>/"""
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, pk):
        try:
            coupon = Coupon.objects.get(pk=pk)
        except Coupon.DoesNotExist:
            return Response({'detail': 'Coupon not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = CouponSerializer(coupon, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        try:
            coupon = Coupon.objects.get(pk=pk)
        except Coupon.DoesNotExist:
            return Response({'detail': 'Coupon not found.'}, status=status.HTTP_404_NOT_FOUND)
        coupon.delete()
        return Response({'success': True, 'message': 'Coupon deleted.'})
