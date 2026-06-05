from django.db import models
from django.contrib.auth.models import User

# 1. DESTINATION MODEL (Admin Manages This)
class Destination(models.Model):
    CATEGORY_CHOICES = [
        ('Beach', 'Beach'),
        ('Hill', 'Hill Station'),
        ('Adventure', 'Adventure'),
        ('Heritage', 'Heritage'),
        ('Pilgrimage', 'Pilgrimage'),
        ('Cultural', 'Cultural'),
    ]
    
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=200)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    description = models.TextField(help_text="Detailed text for AI analysis")
    
    # Strict Filter Fields
    price_per_person = models.DecimalField(max_digits=10, decimal_places=2)
    best_season = models.CharField(max_length=100) # e.g., "Winter", "All Year"
    
    duration = models.CharField(max_length=50, default="3 Days", help_text="e.g. '3 Days', '1 Week', '4N/5D'")
    
    # Manual Capacity Toggle
    is_available = models.BooleanField(default=True, help_text="Uncheck to mark as Sold Out")
    
    image = models.ImageField(upload_to='destinations/')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

# 2. BOOKING MODEL (Approve-First Workflow)
class Booking(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending Approval'),        # Step 1: User requests
        ('APPROVED', 'Approved - Pay Now'),     # Step 2: Admin accepts
        ('CONFIRMED', 'Booking Confirmed'),     # Step 3: User pays (Dummy)
        ('REJECTED', 'Rejected by Admin'),      # Alternative Step 2
        ('CANCELLED', 'Cancelled by User'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE)
    booking_date = models.DateField()
    number_of_people = models.IntegerField()
    total_cost = models.DecimalField(max_digits=10, decimal_places=2)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    admin_remark = models.TextField(blank=True, null=True) # If rejected, why?

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.destination.name}"

# 3. PAYMENT MODEL (Dummy Payment)
class Payment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    transaction_id = models.CharField(max_length=100)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='SUCCESS')

    def __str__(self):
        return f"Payment for {self.booking.id}"

# 4. USER PREFERENCE MODEL (Expanded for Advanced AI)
class UserPreference(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    
    interests = models.TextField(blank=True, null=True) 
    min_budget = models.IntegerField(default=0)
    max_budget = models.IntegerField(default=50000)
    seasons = models.TextField(blank=True, null=True)
    duration = models.IntegerField(default=3)
    
    def __str__(self):
        return f"{self.user.username}'s Preferences"

# 5. THE REVIEW MODEL
class Review(models.Model):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(default=5) # 1 to 5 stars
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Review by {self.user.username} for {self.destination.name}"

# ==========================================
# 6. THE CHAT MODEL
# ==========================================
class ChatMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.sender.username} to {self.receiver.username}: {self.message[:20]}"
    
# ==========================================
# 7. FAKE BANK MODEL (Updated for Split Balances)
# ==========================================
class FakeBank(models.Model):
    account_holder = models.CharField(max_length=100)
    
    # UPI Details
    upi_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    
    # Card Details
    card_number = models.CharField(max_length=20, blank=True, null=True, unique=True)
    expiry_date = models.CharField(max_length=5, blank=True, null=True, help_text="MM/YY")
    cvv = models.CharField(max_length=4, blank=True, null=True)
    
    # SEPARATED BALANCES
    upi_balance = models.DecimalField(max_digits=10, decimal_places=2, default=50000.00)
    card_balance = models.DecimalField(max_digits=10, decimal_places=2, default=50000.00)

    # 🔥 THIS CHANGES THE NAME IN THE ADMIN PANEL 🔥
    class Meta:
        verbose_name = "Wallet"
        verbose_name_plural = "Wallets"

    def __str__(self):
        return f"{self.account_holder} - Card: ₹{self.card_balance} | UPI: ₹{self.upi_balance}"

# ==========================================
# 8. SECURITY & WALLET MODELS
# ==========================================
class UserSecurity(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='security')
    security_question = models.CharField(max_length=255, default="What is your favorite place?")
    security_answer = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.user.username}'s Security Info"
    
class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wallet')
    
    upi_account = models.ForeignKey('FakeBank', on_delete=models.SET_NULL, null=True, blank=True, related_name='upi_wallets')
    card_account = models.ForeignKey('FakeBank', on_delete=models.SET_NULL, null=True, blank=True, related_name='card_wallets')

    def __str__(self):
        return f"{self.user.username}'s Wallet"

# ==========================================
# 9. CONTACT INFORMATION (Admin Editable)
# ==========================================
class ContactInfo(models.Model):
    address = models.TextField(default="123 Yathra Street, Tech City, Kerala, India")
    phone = models.CharField(max_length=20, default="+91 98765 43210")
    email = models.EmailField(default="support@yathra.com")
    
    # WhatsApp requires country code without the '+' symbol
    whatsapp_number = models.CharField(max_length=20, default="919876543210", help_text="Enter number with country code, NO spaces or + signs (e.g., 919876543210)")

    class Meta:
        verbose_name = "Contact Info"
        verbose_name_plural = "Contact Info"

    def __str__(self):
        return "Yathra Contact Details"