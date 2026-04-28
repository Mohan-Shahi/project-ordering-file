from django.contrib.auth.hashers import check_password, make_password
from django.db import models


class Customer(models.Model):
    username = models.CharField(max_length=50, unique=True)
    email = models.EmailField(unique=True)
    number = models.CharField(max_length=10)
    password = models.CharField(max_length=256)
    created_at = models.DateTimeField(auto_now_add=True)

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.username


class Hotel(models.Model):
    hotel_name = models.CharField(max_length=100)
    image = models.ImageField(default='image', upload_to='hotel_imeges/')
    hotel_background_image = models.ImageField(
        default='Background images',
        upload_to='hotel_bacground_images/',
    )
    location = models.CharField(default='location', max_length=100)

    def __str__(self):
        return self.hotel_name


class FoodItems(models.Model):
    CATEGORY = [
        ('MOMO Items', 'MOMO Items'),
        ('Chowmin Items', 'Chowmin Items'),
        ('Special Items', 'Special Items'),
        ('Fried_rice Items', 'Fried_rice Items'),
        ('Chicken Items', 'Chicken Items'),
        ('Salad Items', 'Salad Items'),
    ]

    hotel_name = models.ForeignKey(Hotel, on_delete=models.CASCADE)
    category = models.CharField(max_length=50, choices=CATEGORY)
    food_name = models.CharField(max_length=50)
    food_image = models.ImageField(upload_to='food_images/')
    price = models.DecimalField(default=0, decimal_places=2, max_digits=7)

    def __str__(self):
        return self.food_name


class Rider(models.Model):
    STATUS = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    national_id_image = models.ImageField(default='image', upload_to='rider_docs/national_id/')
    driving_license_image = models.ImageField(default='image', upload_to='rider_docs/license/')
    password = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=STATUS, default='Pending')

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.name


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rider_assigned', 'Rider Assigned'),
        ('out_for_delivery', 'Out for Delivery'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE)
    rider = models.ForeignKey(Rider, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_price(self):
        return sum(item.total_price() for item in self.orderitem_set.all())

    def __str__(self):
        return f'Order #{self.id} - {self.customer.username} - {self.status}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    food = models.ForeignKey(FoodItems, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)

    def total_price(self):
        return self.food.price * self.quantity


class Cart(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    food = models.ForeignKey(FoodItems, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f'{self.customer} - {self.food}'
