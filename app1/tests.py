from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Customer, FoodItems, Hotel, Order, OrderItem, Rider


class CustomerAuthTests(TestCase):
    def test_customer_password_is_hashed_and_checked(self):
        customer = Customer(username='alice', email='alice@example.com', number='9800000000')
        customer.set_password('secret123')
        customer.save()

        self.assertNotEqual(customer.password, 'secret123')
        self.assertTrue(customer.check_password('secret123'))

    def test_customer_can_login_with_email(self):
        customer = Customer(username='bob', email='bob@example.com', number='9800000001')
        customer.set_password('secret123')
        customer.save()

        response = self.client.post(
            reverse('login'),
            {'email': 'bob@example.com', 'password': 'secret123'},
        )

        self.assertRedirects(response, reverse('landing'))
        session = self.client.session
        self.assertEqual(session['customer_id'], customer.id)


class OrderOwnershipTests(TestCase):
    def setUp(self):
        self.hotel = Hotel.objects.create(hotel_name='Hotel One', location='Surkhet')
        self.food = FoodItems.objects.create(
            hotel_name=self.hotel,
            category='MOMO Items',
            food_name='Buff Momo',
            price=120,
            food_image='food_images/test.jpg',
        )
        self.customer_one = Customer.objects.create(
            username='c1',
            email='c1@example.com',
            number='9800000002',
            password='hashed',
        )
        self.customer_two = Customer.objects.create(
            username='c2',
            email='c2@example.com',
            number='9800000003',
            password='hashed',
        )
        self.order = Order.objects.create(customer=self.customer_two, hotel=self.hotel, status='pending')
        self.item = OrderItem.objects.create(order=self.order, food=self.food, quantity=1)

    def test_customer_cannot_remove_someone_else_item(self):
        session = self.client.session
        session['customer_id'] = self.customer_one.id
        session['customer_username'] = self.customer_one.username
        session.save()

        response = self.client.post(reverse('remove_item', args=[self.item.id]))

        self.assertEqual(response.status_code, 404)
        self.assertTrue(OrderItem.objects.filter(id=self.item.id).exists())


class CheckoutFlowTests(TestCase):
    def test_checkout_and_place_order_flow(self):
        hotel = Hotel.objects.create(hotel_name='Hotel Checkout', location='Surkhet')
        customer = Customer(username='checkout', email='checkout@example.com', number='9800000004')
        customer.set_password('secret123')
        customer.save()
        food = FoodItems.objects.create(
            hotel_name=hotel,
            category='MOMO Items',
            food_name='Steam Momo',
            price=150,
            food_image='food_images/test.jpg',
        )
        order = Order.objects.create(customer=customer, hotel=hotel, status='pending')
        OrderItem.objects.create(order=order, food=food, quantity=2)

        client = Client(HTTP_HOST='127.0.0.1')
        session = client.session
        session['customer_id'] = customer.id
        session['customer_username'] = customer.username
        session.save()

        checkout_response = client.get(reverse('checkout'))
        self.assertEqual(checkout_response.status_code, 200)

        place_response = client.post(reverse('place_order'))
        self.assertRedirects(place_response, reverse('success'))

        order.refresh_from_db()
        self.assertEqual(order.status, 'accepted')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RiderFlowTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'secret123')
        self.hotel = Hotel.objects.create(hotel_name='Hotel Rider', location='Surkhet')
        self.customer = Customer(username='customer', email='customer@example.com', number='9800000005')
        self.customer.set_password('secret123')
        self.customer.save()
        self.food = FoodItems.objects.create(
            hotel_name=self.hotel,
            category='MOMO Items',
            food_name='Veg Momo',
            price=100,
            food_image='food_images/test.jpg',
        )
        self.order = Order.objects.create(customer=self.customer, hotel=self.hotel, status='accepted')
        OrderItem.objects.create(order=self.order, food=self.food, quantity=2)
        self.rider = Rider(name='Rider One', email='rider@example.com', status='Approved')
        self.rider.set_password('secret123')
        self.rider.national_id_image = 'rider_docs/national_id/test.jpg'
        self.rider.driving_license_image = 'rider_docs/license/test.jpg'
        self.rider.save()

    def test_admin_assignment_sends_rider_and_customer_emails(self):
        self.client.force_login(self.admin_user)

        response = self.client.post(
            reverse('admin_update_order', args=[self.order.id]),
            {'status': 'rider_assigned', 'rider_id': self.rider.id},
        )

        self.assertRedirects(response, reverse('admin_order'))
        self.order.refresh_from_db()
        self.assertEqual(self.order.rider_id, self.rider.id)
        self.assertEqual(self.order.status, 'rider_assigned')
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn(self.rider.email, mail.outbox[0].to + mail.outbox[1].to)
        self.assertIn(self.customer.email, mail.outbox[0].to + mail.outbox[1].to)

    def test_rider_can_login_and_open_dashboard(self):
        response = self.client.post(
            reverse('rider_login'),
            {'email': self.rider.email, 'password': 'secret123'},
        )

        self.assertRedirects(response, reverse('rider_dashboard'))
        dashboard = self.client.get(reverse('rider_dashboard'))
        self.assertEqual(dashboard.status_code, 200)


class AdminAccessTests(TestCase):
    def test_superuser_can_access_admin_panel(self):
        admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'secret123')
        self.client.force_login(admin_user)

        response = self.client.get(reverse('admin_panel'))

        self.assertEqual(response.status_code, 200)
