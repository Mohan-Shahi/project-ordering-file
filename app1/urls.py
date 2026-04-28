from django.urls import path

from . import views

urlpatterns = [
    path('', views.landing_page, name='landing'),
    path('hotel/<int:id>/', views.hotel_detail, name='hotel_detail'),
    path('login/', views.login, name='login'),
    path('register/', views.register, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('orders/', views.orders, name='orders'),
    path('add/<int:food_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart, name='cart'),
    path('success/', views.success, name='success'),
    path('increase/<int:item_id>/', views.increase_quantity, name='increase_quantity'),
    path('decrease/<int:item_id>/', views.decrease_quantity, name='decrease_quantity'),
    path('remove/<int:item_id>/', views.remove_item, name='remove_item'),
    path('rider/', views.rider_register, name='rider'),
    path('rider-login/', views.rider_login, name='rider_login'),
    path('rider-dashboard/', views.rider_dashboard, name='rider_dashboard'),
    path('rider-logout/', views.rider_logout, name='rider_logout'),
    path('cancel-order/<int:order_id>/', views.cancel_order_customer, name='cancel_order_customer'),
    path('admin_panel/', views.admin_panel, name='admin_panel'),
    path('admin_order/', views.admin_orders, name='admin_order'),
    path('admin_order/<int:order_id>/update/', views.admin_update_order, name='admin_update_order'),
    path('checkout/', views.checkout, name='checkout'),
    path('place-order/', views.place_order, name='place_order'),
]
