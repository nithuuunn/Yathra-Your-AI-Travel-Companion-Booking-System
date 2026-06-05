from django.urls import path
from . import views

urlpatterns = [
    # Main Dashboard
    path('', views.home_view, name='home'),
    path('preferences/', views.preferences_view, name='preferences'),
    
    # 🔥 NEW: ABOUT PAGE URL 🔥
    path('about/', views.about_view, name='about'),
    # 🔥 NEW: CONTACT PAGE URL 🔥
    path('contact/', views.contact_view, name='contact'),
    
    # Destination Details URL
    path('destination/<int:dest_id>/', views.destination_detail_view, name='destination_detail'),
    
    # Dedicated Reviews Page
    path('destination/<int:dest_id>/reviews/', views.destination_reviews_view, name='destination_reviews'),
    
    # Booking System URLS
    path('book/<int:dest_id>/', views.book_destination_view, name='book_destination'),
    path('my-bookings/', views.my_bookings_view, name='my_bookings'),
    path('cancel-booking/<int:booking_id>/', views.cancel_booking_view, name='cancel_booking'),
    
    # Payment URL
    path('payment/<int:booking_id>/', views.payment_view, name='payment'),
    
    # Admin Global Search URL
    path('global-search/', views.admin_global_search, name='admin_global_search'),
    
    # Review Submission URL
    path('add-review/<int:dest_id>/', views.add_review_view, name='add_review'),
    
    # ==========================================
    # --- CHAT SYSTEM URLS ---
    # ==========================================
    path('chat/', views.chat_view, name='chat_admin'),
    path('chat/<int:user_id>/', views.chat_view, name='chat_with_user'),
    
    # 🔥 NEW: AJAX CHATBOT URL 🔥
    path('chat/ajax-bot/', views.chatbot_ajax_view, name='chatbot_ajax'),
    
    # ==========================================
    # --- AUTHENTICATION & SECURITY URLS ---
    # ==========================================
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # 🔥 NEW: PASSWORD RESET FLOW 🔥
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('verify-security/', views.verify_security_view, name='verify_security'),
    path('reset-password/', views.reset_password_view, name='reset_password'),
    
    # ==========================================
    # --- WALLET SYSTEM URLS ---
    # ==========================================
    path('my-wallet/', views.my_wallet_view, name='my_wallet'),
    path('create-wallet/', views.create_wallet_view, name='create_wallet'),
    # 🔥 NEW: UNLINK WALLET ROUTE 🔥
    path('unlink-wallet/<str:method_type>/', views.unlink_wallet_view, name='unlink_wallet'),
    
]