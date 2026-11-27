
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction

from .models import Product, Profile, CartItem, Order, OrderItem
from decimal import Decimal, InvalidOperation

# HOME
def home(request):

    featured_products = Product.objects.all()[:4]

    return render(request, 'home.html', {
        'featured_products': featured_products
    })


# REGISTER
def register(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == "POST":

        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not first_name or not last_name or not username or not email or not phone or not password or not confirm_password:
            messages.error(request, "All fields are required!")

        elif password != confirm_password:
            messages.error(request, "Passwords do not match!")

        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username already exists!")

        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already exists!")

        elif len(password) < 8:
            messages.error(request, "Password must contain at least 8 characters!")

        else:

            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name
            )

            Profile.objects.create(
                user=user,
                phone=phone
            )

            messages.success(request, "Account created successfully!")

            return redirect('login')

    return render(request, 'register.html')


# LOGIN
def login_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == "POST":

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            login(request, user)

            messages.success(request, "Login successful!")

            return redirect('home')

        else:
            messages.error(request, "Invalid username or password!")

    return render(request, 'login.html')


# PRODUCTS
def products(request):

    all_products = Product.objects.all()

    return render(request, 'products.html', {
        'products': all_products
    })


# PRODUCT DETAIL
def product_detail(request, id):

    product = get_object_or_404(Product, id=id)

    return render(request, 'product_detail.html', {
        'product': product
    })


# ADD TO CART
@login_required(login_url='login')
def add_to_cart(request, id):

    product = get_object_or_404(Product, id=id)

    if product.stock <= 0:
        messages.error(request, "Product is out of stock!")
        return redirect('product_detail', id=id)

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product,
        defaults={'quantity': 1}
    )

    if not created:

        if cart_item.quantity < product.stock:
            cart_item.quantity += 1
            cart_item.save()

        else:
            messages.error(request, "Not enough stock!")
            return redirect('cart')

    messages.success(request, "Product added to cart!")

    return redirect('cart')


# CART
@login_required(login_url='login')
def cart(request):

    cart_items = CartItem.objects.filter(user=request.user)

    cart_total = sum(item.subtotal for item in cart_items)

    return render(request, 'cart.html', {
        'cart_items': cart_items,
        'cart_total': cart_total
    })


# LOGOUT
def logout_view(request):

    logout(request)

    messages.success(request, "You have logged out successfully!")

    return redirect('home')


# CHECKOUT
@login_required(login_url='login')
def checkout(request):

    cart_items = CartItem.objects.filter(
        user=request.user
    ).select_related('product')

    cart_total = sum(item.subtotal for item in cart_items)

    if not cart_items.exists():
        messages.error(request, "Your cart is empty!")
        return redirect('cart')

    if request.method == "POST":

        full_name = request.POST.get('full_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()

        if not full_name or not phone or not address:
            messages.error(request, "Please fill in all delivery fields!")

            return render(request, 'checkout.html', {
                'cart_items': cart_items,
                'cart_total': cart_total
            })

        with transaction.atomic():

            locked_products = {}

            # CHECK STOCK
            for item in cart_items:

                product = Product.objects.select_for_update().get(
                    id=item.product_id
                )

                locked_products[item.product_id] = product

                if product.stock < item.quantity:

                    messages.error(
                        request,
                        f"Not enough stock for {product.name}!"
                    )

                    return redirect('cart')

            # CREATE ORDER
            order = Order.objects.create(
                user=request.user,
                full_name=full_name,
                phone=phone,
                address=address,
                total_price=cart_total
            )

            # CREATE ORDER ITEMS & UPDATE STOCK
            for item in cart_items:

                product = locked_products[item.product_id]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    price=product.price,
                    quantity=item.quantity
                )

                product.stock -= item.quantity

                product.save(update_fields=['stock'])

            # CLEAR CART
            cart_items.delete()

        messages.success(
            request,
            "Your order has been placed successfully!"
        )

        return redirect('order_confirmation', id=order.id)

    return render(request, 'checkout.html', {
        'cart_items': cart_items,
        'cart_total': cart_total
    })


# ORDER CONFIRMATION
@login_required(login_url='login')
def order_confirmation(request, id):

    order = get_object_or_404(
        Order,
        id=id,
        user=request.user
    )

    return render(request, 'order_confirmation.html', {
        'order': order
    })


# CREATE PRODUCT
@login_required(login_url='login')
def product_create(request):

    if not request.user.is_staff:
        messages.error(request, "You are not allowed to add products!")
        return redirect('products')

    if request.method == "POST":

        name = request.POST.get('name', '').strip()
        price = request.POST.get('price', '').strip()
        description = request.POST.get('description', '').strip()
        image_url = request.POST.get('image_url', '').strip()
        stock = request.POST.get('stock', '').strip()

        if not name or not price or not description or not stock:
            messages.error(request, "All required fields must be filled!")

        else:
            try:
                price = Decimal(price)
                stock = int(stock)

                if price <= 0:
                    messages.error(request, "Price must be greater than zero!")

                elif stock < 0:
                    messages.error(request, "Stock cannot be negative!")

                else:
                    Product.objects.create(
                        name=name,
                        price=price,
                        description=description,
                        image_url=image_url,
                        stock=stock
                    )

                    messages.success(request, "Product saved successfully!")
                    return redirect('products')

            except (InvalidOperation, ValueError):
                messages.error(request, "Please enter a valid price and stock!")

    return render(request, 'product_form.html')




# UPDATE PRODUCT
@login_required(login_url='login')
def product_update(request, id):

    if not request.user.is_staff:
        messages.error(request, "You are not allowed to edit products!")
        return redirect('products')

    product = get_object_or_404(Product, id=id)

    if request.method == "POST":

        name = request.POST.get('name', '').strip()
        price = request.POST.get('price', '').strip()
        description = request.POST.get('description', '').strip()
        image_url = request.POST.get('image_url', '').strip()
        stock = request.POST.get('stock', '').strip()

        if not name or not price or not description or not stock:
            messages.error(request, "All required fields must be filled!")

        else:
            try:
                price = Decimal(price)
                stock = int(stock)

                if price <= 0:
                    messages.error(request, "Price must be greater than zero!")

                elif stock < 0:
                    messages.error(request, "Stock cannot be negative!")

                else:
                    product.name = name
                    product.price = price
                    product.description = description
                    product.image_url = image_url
                    product.stock = stock

                    product.save()

                    messages.success(request, "Product updated successfully!")
                    return redirect('products')

            except (InvalidOperation, ValueError):
                messages.error(request, "Please enter a valid price and stock!")

    return render(request, 'product_form.html', {
        'product': product
    })




# DELETE PRODUCT
@login_required(login_url='login')
def product_delete(request, id):

    if not request.user.is_staff:
        messages.error(request, "You are not allowed to delete products!")
        return redirect('products')

    product = get_object_or_404(Product, id=id)

    if request.method == "POST":

        product.delete()

        messages.success(request, "Product deleted successfully!")

        return redirect('products')

    return render(request, 'product_delete.html', {
        'product': product
    })