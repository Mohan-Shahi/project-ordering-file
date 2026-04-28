from django.contrib import admin

from .models import Customer, FoodItems, Hotel, Order, OrderItem, Rider


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'hotel', 'rider', 'status', 'created_at')
    list_filter = ('status', 'hotel', 'rider', 'created_at')
    search_fields = ('customer__username', 'customer__email', 'hotel__hotel_name', 'rider__name')
    ordering = ('-created_at',)
    inlines = [OrderItemInline]


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'number', 'created_at')
    search_fields = ('username', 'email', 'number')
    ordering = ('-created_at',)


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ('hotel_name', 'location')
    search_fields = ('hotel_name', 'location')


@admin.register(FoodItems)
class FoodItemsAdmin(admin.ModelAdmin):
    list_display = ('food_name', 'hotel_name', 'category', 'price')
    list_filter = ('hotel_name', 'category')
    search_fields = ('food_name', 'hotel_name__hotel_name')


@admin.register(Rider)
class RiderAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'status')
    list_filter = ('status',)
    search_fields = ('name', 'email')
