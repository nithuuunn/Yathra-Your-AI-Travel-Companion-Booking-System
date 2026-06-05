from django.contrib import admin
from django.db.models import Sum
from django.contrib.auth.models import User  

# 🔥 IMPORT ContactInfo HERE 🔥
from .models import Destination, Booking, Payment, UserPreference, Review, ChatMessage, FakeBank, ContactInfo

# 1. Custom Display for Destinations
class DestinationAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price_per_person', 'is_available')
    list_filter = ('category', 'is_available', 'best_season')
    search_fields = ('name', 'location')

# ==========================================
# 2. Custom Display for Bookings
# ==========================================
class BookingAdmin(admin.ModelAdmin):
    list_display = ('user', 'destination', 'booking_date', 'status', 'total_cost')
    list_filter = ('status', 'booking_date')
    list_editable = ('status',) 

    # 🔥 REMOVE "ADD BOOKING" BUTTON ONLY 🔥
    def has_add_permission(self, request):
        return False

# ==========================================
# 3. Custom Display for Payments (READ-ONLY)
# ==========================================
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'get_user', 'get_destination', 'amount_paid', 'status')
    list_filter = ('status',)
    search_fields = ('transaction_id', 'booking__user__username', 'booking__destination__name')

    def get_user(self, obj):
        return obj.booking.user.username
    get_user.short_description = 'User'

    def get_destination(self, obj):
        return obj.booking.destination.name
    get_destination.short_description = 'Destination'

    # 🔥 PREVENT ADDING NEW PAYMENTS 🔥
    def has_add_permission(self, request):
        return False

    # 🔥 PREVENT EDITING EXISTING PAYMENTS 🔥
    def has_change_permission(self, request, obj=None):
        return False

    # 🔥 PREVENT DELETING PAYMENTS 🔥
    def has_delete_permission(self, request, obj=None):
        return False


# ==========================================
# 4. Custom Display for Reviews
# ==========================================
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('user', 'destination', 'rating', 'get_comment', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('user__username', 'destination__name', 'comment')

    def get_comment(self, obj):
        if obj.comment and len(obj.comment) > 50:
            return obj.comment[:50] + "..."
        return obj.comment
    get_comment.short_description = 'User Comment'


# ==========================================
# 5. Custom Display for Fake Bank (READ-ONLY)
# ==========================================
class FakeBankAdmin(admin.ModelAdmin):
    list_display = ('account_holder', 'upi_id', 'card_number', 'card_balance', 'upi_balance')
    search_fields = ('account_holder', 'upi_id', 'card_number')

    # 🔥 PREVENT ADDING NEW ACCOUNTS 🔥
    def has_add_permission(self, request):
        return False

    # 🔥 PREVENT EDITING EXISTING ACCOUNTS 🔥
    def has_change_permission(self, request, obj=None):
        return False

    # 🔥 PREVENT DELETING ACCOUNTS 🔥
    def has_delete_permission(self, request, obj=None):
        return False

# ==========================================
# 6. Custom Display for Contact Info
# ==========================================
class ContactInfoAdmin(admin.ModelAdmin):
    list_display = ('email', 'phone', 'whatsapp_number')
    
    # Prevent admin from creating multiple contact pages, just edit the first one
    def has_add_permission(self, request):
        if self.model.objects.count() >= 1:
            return False
        return super().has_add_permission(request)


# 7. Register them all
admin.site.register(Destination, DestinationAdmin)
admin.site.register(Booking, BookingAdmin)
admin.site.register(Payment, PaymentAdmin) 
admin.site.register(UserPreference)
admin.site.register(Review, ReviewAdmin) 
admin.site.register(FakeBank, FakeBankAdmin) 
admin.site.register(ContactInfo, ContactInfoAdmin) # <-- NEW REGISTRATION


# ==========================================
# 8. CUSTOM ADMIN DASHBOARD INJECTION
# ==========================================
original_index = admin.site.index

def custom_admin_index(request, extra_context=None):
    extra_context = extra_context or {}
    
    extra_context['total_bookings'] = Booking.objects.count()
    extra_context['total_users'] = User.objects.count() 
    extra_context['pending_bookings'] = Booking.objects.filter(status='PENDING').count()
    
    revenue_data = Payment.objects.filter(status='SUCCESS').aggregate(Sum('amount_paid'))
    extra_context['total_revenue'] = revenue_data['amount_paid__sum'] or 0

    extra_context['recent_bookings'] = Booking.objects.all().order_by('-created_at')[:6] 
    
    # Get the count of unread messages for the bell icon
    if request.user.is_authenticated:
        extra_context['unread_chat_count'] = ChatMessage.objects.filter(receiver=request.user, is_read=False).count()
    else:
        extra_context['unread_chat_count'] = 0
    
    return original_index(request, extra_context)

admin.site.index = custom_admin_index