from django.db import models
from Face_Recog.models import *
import datetime


# Category Model 
class Category(models.Model):
    name = models.CharField(max_length=20)

    @staticmethod
    def get_all_categories():
        return Category.objects.all()


    def __str__(self):
        return self.name

# Product Category
class Product(models.Model):
    idProduct = models.IntegerField(primary_key=True, default='')
    name = models.CharField(max_length =50)
    price = models.IntegerField(default=0)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, default=1)
    description = models.CharField(max_length=200, default='')
    image = models.ImageField(upload_to = 'products/')
    

    @staticmethod
    def getProductsById(ids):
        return Product.objects.filter(idProduct__in =ids)

    @staticmethod
    def get_all_products():
        return Product.objects.all()

    @staticmethod
    def get_all_products_by_categoryid(category_id):
        if category_id:
            return Product.objects.filter(category = category_id)
        else:
            return Product.get_all_products()

    def __str__(self):
        return self.name


# Order model
class Order(models.Model):
    product = models.ForeignKey(Product,
                                on_delete=models.CASCADE)
    customer = models.ForeignKey(UserProfile,
                                 on_delete=models.CASCADE)
    quantity = models.IntegerField(default=0)
    price = models.IntegerField()
    date = models.DateField(default=datetime.datetime.today)
    status = models.BooleanField(default=False)

    def placeOrder(self):
        self.save()

    @staticmethod
    def get_orders_by_customer(customer_id):
        return Order.objects.filter(customer=customer_id).order_by('-date')


# Server-side source of truth for "who is currently in the store".
# Unlike request.session (tied to the customer's own browser), this lets a
# background service (e.g. the product-detection CV service) look up the
# currently active shopper independently of any browser request.
class Visit(models.Model):
    customer = models.ForeignKey(UserProfile, on_delete=models.CASCADE)
    entered_at = models.DateTimeField(auto_now_add=True)
    exited_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    # {str(idProduct): quantity} -- same shape as the old session-based cart,
    # but DB-backed so a background service (no browser session) can update it.
    cart_json = models.JSONField(default=dict)

    @staticmethod
    def get_active_visit():
        return Visit.objects.filter(is_active=True).order_by('-entered_at').first()

    @staticmethod
    def start(customer_id):
        return Visit.objects.create(customer_id=customer_id)

    def add_product(self, product_id):
        product_id = str(product_id)
        self.cart_json[product_id] = self.cart_json.get(product_id, 0) + 1
        self.save()

    def close(self):
        self.is_active = False
        self.exited_at = datetime.datetime.now()
        self.save()
