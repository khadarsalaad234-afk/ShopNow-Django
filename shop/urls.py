
from django.urls import path
from . import views

urlpatterns = [

    # HOME
    path('', views.home, name='home'),

    # AUTHENTICATION
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # PRODUCTS
    path('products/', views.products, name='products'),
    path('product/<int:id>/', views.product_detail, name='product_detail'),

    # PRODUCT CRUD
    path('product/add/', views.product_create, name='product_create'),
    path('product/edit/<int:id>/', views.product_update, name='product_update'),
    path('product/delete/<int:id>/', views.product_delete, name='product_delete'),

    # CART
    path('add-to-cart/<int:id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart, name='cart'),

    # CHECKOUT
    path('checkout/', views.checkout, name='checkout'),

    # ORDER CONFIRMATION
    path(
        'order-confirmation/<int:id>/',
        views.order_confirmation,
        name='order_confirmation'
    ),

]
