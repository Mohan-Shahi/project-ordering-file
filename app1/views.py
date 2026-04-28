from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Customer, FoodItems, Hotel, Order, OrderItem, Rider
from .restrict import redirect_if_logged_in


ADMIN_ORDER_PREFETCH = Prefetch(
    'orderitem_set',
    queryset=OrderItem.objects.select_related('food', 'food__hotel_name'),
)


def _current_customer(request):
    customer_id = request.session.get('customer_id')
    if not customer_id:
        return None
    return Customer.objects.filter(id=customer_id).first()


def _current_rider(request):
    rider_id = request.session.get('rider_id')
    if not rider_id:
        return None
    return Rider.objects.filter(id=rider_id).first()


def _superuser_candidate(identifier):
    if not identifier:
        return None
    return User.objects.filter(
        Q(username__iexact=identifier) | Q(email__iexact=identifier),
        is_superuser=True,
    ).first()


def _order_items_text(order):
    item_lines = []
    for item in order.orderitem_set.select_related('food').all():
        item_lines.append(f"- {item.food.food_name} x {item.quantity}")
    return "\n".join(item_lines) if item_lines else '- No items listed'


def _send_rider_assignment_email(order, rider):
    customer_name = order.customer.username if order.customer_id else 'Customer'
    message = (
        f"Hello {rider.name},\n\n"
        f"You have been assigned for this delivery food order.\n\n"
        f"Order ID: #{order.id}\n"
        f"Customer: {customer_name}\n"
        f"Hotel: {order.hotel.hotel_name}\n"
        f"Status: {order.get_status_display()}\n"
        f"Items:\n{_order_items_text(order)}\n\n"
        f"Please check your rider dashboard for the latest updates."
    )

    send_mail(
        subject=f'Delivery Assignment for Order #{order.id}',
        message=message,
        from_email=None,
        recipient_list=[rider.email],
        fail_silently=False,
    )


def _send_customer_rider_assigned_email(order, rider):
    if not order.customer or not order.customer.email:
        return

    message = (
        f"Hello {order.customer.username},\n\n"
        f"A rider has been assigned to your order.\n\n"
        f"Order ID: #{order.id}\n"
        f"Hotel: {order.hotel.hotel_name}\n"
        f"Assigned Rider: {rider.name}\n"
        f"Current Status: {order.get_status_display()}\n"
        f"Items:\n{_order_items_text(order)}\n\n"
        f"Thank you for ordering with us."
    )

    send_mail(
        subject=f'Rider Assigned for Order #{order.id}',
        message=message,
        from_email=None,
        recipient_list=[order.customer.email],
        fail_silently=False,
    )


def _send_rider_out_for_delivery_email(order, rider):
    customer_name = order.customer.username if order.customer_id else 'Customer'
    message = (
        f"Hello {rider.name},\n\n"
        f"Order #{order.id} is now marked as Out for Delivery.\n\n"
        f"Customer: {customer_name}\n"
        f"Hotel: {order.hotel.hotel_name}\n"
        f"Items:\n{_order_items_text(order)}\n\n"
        f"Please deliver the order as soon as possible."
    )

    send_mail(
        subject=f'Order #{order.id} is Out for Delivery',
        message=message,
        from_email=None,
        recipient_list=[rider.email],
        fail_silently=False,
    )


def landing_page(request):
    hotel = Hotel.objects.all()
    username = request.session.get('customer_username')
    return render(request, 'app1/landing.html', {'username': username, 'hotel': hotel})


def hotel_detail(request, id):
    hotel = get_object_or_404(Hotel, id=id)
    username = request.session.get('customer_username')

    context = {
        'username': username,
        'hotel': hotel,
        'chowmin_item': FoodItems.objects.filter(hotel_name=hotel, category='Chowmin Items'),
        'momo_item': FoodItems.objects.filter(hotel_name=hotel, category='MOMO Items'),
        'salad_item': FoodItems.objects.filter(hotel_name=hotel, category='Salad Items'),
        'special_item': FoodItems.objects.filter(hotel_name=hotel, category='Special Items'),
        'fryrice_item': FoodItems.objects.filter(hotel_name=hotel, category='Fried_rice Items'),
        'chicken_item': FoodItems.objects.filter(hotel_name=hotel, category='Chicken Items'),
    }
    return render(request, 'app1/hotel_detail.html', context)


@redirect_if_logged_in
def login(request):
    if request.session.get('rider_id'):
        return redirect('rider_dashboard')

    if request.method == 'POST':
        identifier = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        admin_candidate = _superuser_candidate(identifier)
        if admin_candidate:
            user = authenticate(request, username=admin_candidate.username, password=password)
            if user is not None and user.is_superuser:
                request.session.pop('customer_id', None)
                request.session.pop('customer_username', None)
                request.session.pop('rider_id', None)
                request.session.pop('rider_name', None)
                auth_login(request, user)
                return redirect('admin_panel')

        customer = Customer.objects.filter(email__iexact=identifier).first()
        if customer and customer.check_password(password):
            auth_logout(request)
            request.session['customer_id'] = customer.id
            request.session['customer_username'] = customer.username
            request.session.pop('rider_id', None)
            request.session.pop('rider_name', None)
            return redirect('landing')

        messages.error(request, 'Invalid login credentials.')
        return redirect('login')

    return render(request, 'app1/login.html')


@redirect_if_logged_in
def register(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        number = request.POST.get('number', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confrim-password', '')

        if password != confirm_password:
            messages.error(request, 'Password did not match.')
            return redirect('register')

        if Customer.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('register')

        if Customer.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Email already exists.')
            return redirect('register')

        customer = Customer(username=username, email=email, number=number)
        customer.set_password(password)
        customer.save()

        messages.success(request, 'Account created successfully. Please log in.')
        return redirect('login')

    return render(request, 'app1/register.html')


def rider_login(request):
    if request.session.get('rider_id'):
        return redirect('rider_dashboard')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        rider = Rider.objects.filter(email__iexact=email).first()
        if not rider or not rider.check_password(password):
            messages.error(request, 'Invalid rider email or password.')
            return redirect('rider_login')

        if rider.status != 'Approved':
            messages.error(request, 'Your rider account is not approved yet.')
            return redirect('rider_login')

        auth_logout(request)
        request.session.flush()
        request.session['rider_id'] = rider.id
        request.session['rider_name'] = rider.name
        return redirect('rider_dashboard')

    return render(request, 'app1/rider_login.html')


def rider_logout(request):
    request.session.flush()
    return redirect('rider_login')


def logout_view(request):
    auth_logout(request)
    request.session.flush()
    return redirect('landing')


def add_to_cart(request, food_id):
    customer = _current_customer(request)
    if not customer:
        return JsonResponse(
            {'message': 'Login required', 'redirect_url': '/login/'},
            status=401,
        )

    food = get_object_or_404(FoodItems.objects.select_related('hotel_name'), id=food_id)
    pending_order = Order.objects.filter(customer=customer, status='pending').first()

    if pending_order and pending_order.hotel_id != food.hotel_name_id:
        return JsonResponse(
            {
                'message': 'Finish or cancel your current cart before ordering from another hotel.',
            },
            status=400,
        )

    if not pending_order:
        pending_order = Order.objects.create(
            customer=customer,
            hotel=food.hotel_name,
            status='pending',
        )

    item, created = OrderItem.objects.get_or_create(order=pending_order, food=food)
    if not created:
        item.quantity += 1
        item.save(update_fields=['quantity'])

    return JsonResponse({'message': 'Item added to cart.'})


def cart(request):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    order = (
        Order.objects.select_related('hotel')
        .filter(customer=customer, status='pending')
        .first()
    )

    items = []
    total = 0
    if order:
        items = OrderItem.objects.select_related('food').filter(order=order)
        total = sum(item.total_price() for item in items)

    return render(request, 'app1/cart.html', {'items': items, 'total': total, 'order': order})


def checkout(request):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    order = (
        Order.objects.select_related('hotel')
        .filter(customer=customer, status='pending')
        .first()
    )
    if not order:
        messages.info(request, 'Your cart is empty.')
        return redirect('cart')

    items = order.orderitem_set.select_related('food').all()
    total = sum(item.total_price() for item in items)

    return render(request, 'app1/checkout.html', {'order': order, 'items': items, 'total': total})


@require_POST
def place_order(request):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    order = Order.objects.filter(customer=customer, status='pending').first()
    if not order:
        messages.info(request, 'Your cart is empty.')
        return redirect('cart')

    items = order.orderitem_set.all()
    if not items.exists():
        messages.info(request, 'Please add at least one item before checkout.')
        return redirect('cart')

    if not order.hotel_id:
        order.hotel = items.first().food.hotel_name

    order.status = 'accepted'
    order.save()
    messages.success(request, 'Order placed successfully.')
    return redirect('success')


@require_POST
def increase_quantity(request, item_id):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    item = get_object_or_404(
        OrderItem,
        id=item_id,
        order__customer=customer,
        order__status='pending',
    )
    item.quantity += 1
    item.save(update_fields=['quantity'])
    return redirect('cart')


@require_POST
def decrease_quantity(request, item_id):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    item = get_object_or_404(
        OrderItem,
        id=item_id,
        order__customer=customer,
        order__status='pending',
    )

    if item.quantity > 1:
        item.quantity -= 1
        item.save(update_fields=['quantity'])
    else:
        item.delete()

    return redirect('cart')


@require_POST
def remove_item(request, item_id):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    item = get_object_or_404(
        OrderItem,
        id=item_id,
        order__customer=customer,
        order__status='pending',
    )
    item.delete()
    return redirect('cart')


def orders(request):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    customer_orders = (
        Order.objects.select_related('hotel', 'rider')
        .prefetch_related(ADMIN_ORDER_PREFETCH)
        .filter(customer=customer)
        .order_by('-created_at')
    )

    return render(request, 'app1/orders.html', {'orders': customer_orders})


def success(request):
    return render(request, 'app1/success.html')


def rider_register(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        national_id_image = request.FILES.get('national_id_image')
        driving_license_image = request.FILES.get('driving_license_image')
        password = request.POST.get('password', '')

        if Rider.objects.filter(email__iexact=email).exists():
            messages.error(request, 'A rider with this email already exists.')
            return redirect('rider')

        if not national_id_image or not driving_license_image:
            messages.error(request, 'Please upload both required documents.')
            return redirect('rider')

        rider = Rider(
            name=name,
            email=email,
            national_id_image=national_id_image,
            driving_license_image=driving_license_image,
            status='Pending',
        )
        rider.set_password(password)
        rider.save()

        try:
            send_mail(
                subject='New Rider Registration',
                message=f'New rider {name} has registered. Please review in admin panel.',
                from_email=None,
                recipient_list=['pmdmoonton470@gmail.com'],
                fail_silently=False,
            )
        except Exception:
            messages.warning(request, 'Rider saved, but email notification is not configured.')

        messages.success(request, 'Rider registration submitted successfully.')
        return redirect('login')

    return render(request, 'app1/rider_register.html')


def rider_dashboard(request):
    rider = _current_rider(request)
    if not rider:
        return redirect('rider_login')

    rider_orders = (
        Order.objects.select_related('customer', 'hotel')
        .prefetch_related(ADMIN_ORDER_PREFETCH)
        .filter(rider=rider)
        .order_by('-created_at')
    )

    context = {
        'rider': rider,
        'assigned_orders': rider_orders.filter(status='rider_assigned'),
        'out_for_delivery_orders': rider_orders.filter(status='out_for_delivery'),
        'completed_orders': rider_orders.filter(status='completed'),
        'all_orders': rider_orders,
    }
    return render(request, 'app1/rider_dashboard.html', context)


@require_POST
def cancel_order_customer(request, order_id):
    customer = _current_customer(request)
    if not customer:
        return redirect('login')

    order = get_object_or_404(Order, id=order_id, customer=customer)

    if order.status == 'pending':
        order.status = 'cancelled'
        order.save(update_fields=['status'])
        messages.success(request, 'Order cancelled successfully.')
    else:
        messages.error(request, 'Only pending orders can be cancelled.')

    return redirect('orders')


def admin_panel(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('login')

    orders = (
        Order.objects.select_related('customer', 'hotel', 'rider')
        .prefetch_related(ADMIN_ORDER_PREFETCH)
        .order_by('-created_at')
    )

    context = {
        'superuser_name': request.user.username,
        'total_orders': orders.count(),
        'pending': orders.filter(status='pending').count(),
        'accepted': orders.filter(status='accepted').count(),
        'completed': orders.filter(status='completed').count(),
        'cancelled': orders.filter(status='cancelled').count(),
        'approved_riders': Rider.objects.filter(status='Approved').count(),
        'pending_riders': Rider.objects.filter(status='Pending').count(),
        'recent_orders': orders[:8],
    }
    return render(request, 'app1/admin_panel.html', context)


def admin_orders(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('login')

    orders = (
        Order.objects.select_related('customer', 'hotel', 'rider')
        .prefetch_related(ADMIN_ORDER_PREFETCH)
        .order_by('-created_at')
    )
    riders = Rider.objects.filter(status='Approved').order_by('name')

    return render(
        request,
        'app1/admin_orders.html',
        {
            'orders': orders,
            'riders': riders,
            'status_choices': Order.STATUS_CHOICES,
            'superuser_name': request.user.username,
        },
    )


@require_POST
def admin_update_order(request, order_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('login')

    order = get_object_or_404(Order, id=order_id)
    valid_statuses = {choice[0] for choice in Order.STATUS_CHOICES}
    status = request.POST.get('status', order.status)
    rider_id = request.POST.get('rider_id', '').strip()

    if status not in valid_statuses:
        messages.error(request, 'Invalid order status selected.')
        return redirect('admin_order')

    previous_rider_id = order.rider_id
    previous_status = order.status

    rider = None
    if rider_id:
        rider = get_object_or_404(Rider, id=rider_id, status='Approved')

    if status == 'rider_assigned' and rider is None:
        messages.error(request, 'Please select an approved rider before assigning the order.')
        return redirect('admin_order')

    if rider is not None and status == 'accepted':
        status = 'rider_assigned'

    order.rider = rider
    order.status = status
    order.save()

    feedback = [f'Order #{order.id} updated successfully.']

    if rider is not None and previous_rider_id != rider.id:
        try:
            _send_rider_assignment_email(order, rider)
            feedback.append(f'Assignment email sent to rider {rider.email}.')
        except Exception:
            feedback.append('Rider assignment email could not be sent.')

        try:
            _send_customer_rider_assigned_email(order, rider)
            feedback.append(f'Customer notification sent to {order.customer.email}.')
        except Exception:
            feedback.append('Customer assignment email could not be sent.')

    if rider is not None and status == 'out_for_delivery' and previous_status != 'out_for_delivery':
        try:
            _send_rider_out_for_delivery_email(order, rider)
            feedback.append('Out-for-delivery email sent to rider.')
        except Exception:
            feedback.append('Out-for-delivery rider email could not be sent.')

    messages.success(request, ' '.join(feedback))
    return redirect('admin_order')
