from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from .models import ContactInfo, Destination, UserPreference, Booking, Payment, Review, ChatMessage, FakeBank, UserSecurity, Wallet
import uuid 

from django.db.models import Q, Avg, Count, OuterRef, Subquery
from django.contrib.admin.views.decorators import staff_member_required
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .forms import ReviewForm
import json
from django.http import JsonResponse

# ==========================================
# 🔥 HELPER: SMART NOTIFICATION SYSTEM 🔥
# ==========================================
def get_user_booking_state(user):
    """Creates a text snapshot of the user's current booking statuses."""
    if not user.is_authenticated: return ""
    bookings = Booking.objects.filter(user=user).order_by('id')
    return ",".join([f"{b.id}:{b.status}" for b in bookings])

def check_for_updates(request):
    """Checks if the admin changed a status while the user wasn't looking."""
    if not request.user.is_authenticated: return False
    current_state = get_user_booking_state(request.user)
    last_state = request.session.get('last_booking_state')
    if last_state is None:
        request.session['last_booking_state'] = current_state
        return False
    return current_state != last_state


# ==========================================
# 1. AUTHENTICATION & SECURITY VIEWS
# ==========================================
def signup_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            question = request.POST.get('security_question', 'What is your favorite place?')
            answer = request.POST.get('security_answer', '').strip().lower()
            UserSecurity.objects.create(user=user, security_question=question, security_answer=answer)
            
            login(request, user)
            request.session['last_booking_state'] = get_user_booking_state(user) 
            messages.success(request, f"Account created successfully! Welcome, {user.username}.")
            return redirect('home')
        else:
            messages.error(request, "Registration failed. Please correct the errors below.")
    else:
        form = UserCreationForm()
    return render(request, 'core/signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                request.session['last_booking_state'] = get_user_booking_state(user) 
                messages.info(request, f"Welcome back, {username}!")
                
                # 🔥 SMART REDIRECT: Send Admins to Dashboard, Users to Home 🔥
                if user.is_superuser or user.is_staff:
                    return redirect('/admin/')
                else:
                    return redirect('home')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, 'core/login.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.info(request, "You have successfully logged out.")
    return redirect('login')

# ==========================================
# PASSWORD RESET FLOW VIEWS 
# ==========================================
def forgot_password_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        try:
            user = User.objects.get(username=username)
            request.session['reset_user_id'] = user.id
            return redirect('verify_security')
        except User.DoesNotExist:
            messages.error(request, "Username not found in our system.")
    return render(request, 'core/forgot_password.html')

def verify_security_view(request):
    user_id = request.session.get('reset_user_id')
    if not user_id:
        return redirect('forgot_password')
    
    user = User.objects.get(id=user_id)
    try:
        security = user.security
    except UserSecurity.DoesNotExist:
        messages.error(request, "No security question is set for this account. Contact Admin.")
        return redirect('forgot_password')

    if request.method == 'POST':
        answer = request.POST.get('answer', '').strip().lower() 
        if answer == security.security_answer.lower():
            request.session['reset_verified'] = True
            return redirect('reset_password')
        else:
            messages.error(request, "Incorrect answer. Please try again.")

    return render(request, 'core/verify_security.html', {'question': security.security_question})

def reset_password_view(request):
    if not request.session.get('reset_verified'):
        return redirect('forgot_password')
        
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        if new_password == confirm_password and len(new_password) >= 6:
            user_id = request.session.get('reset_user_id')
            user = User.objects.get(id=user_id)
            user.set_password(new_password) 
            user.save()
            
            del request.session['reset_user_id']
            del request.session['reset_verified']
            
            messages.success(request, "Password successfully reset! You can now log in.")
            return redirect('login')
        else:
            messages.error(request, "Passwords do not match or are too short (minimum 6 characters).")
            
    return render(request, 'core/reset_password.html')


# ==========================================
# 2. PREFERENCES VIEW
# ==========================================
@login_required(login_url='login')
def preferences_view(request):
    available_tags = ['Beach', 'Hill Station', 'Adventure', 'Heritage', 'Cultural',  'Pilgrimage']
    available_seasons = ['Summer', 'Winter', 'Monsoon', 'Autumn', 'Spring', 'All Seasons']
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'reset':
            UserPreference.objects.filter(user=request.user).delete()
            messages.info(request, "Preferences reset! Showing all destinations.")
        else:
            interests = " ".join(request.POST.getlist('interests'))
            pref, created = UserPreference.objects.get_or_create(user=request.user)
            pref.interests = interests
            pref.min_budget = request.POST.get('min_budget', 0)
            pref.max_budget = request.POST.get('max_budget', 50000)
            pref.seasons = " ".join(request.POST.getlist('seasons'))
            pref.duration = request.POST.get('duration', 3)
            pref.save()
            messages.success(request, "Preferences updated! AI is personalizing your feed...")
        return redirect('home')

    return render(request, 'core/preferences.html', {
        'tags': available_tags, 
        'seasons': available_seasons,
        'show_booking_dot': check_for_updates(request) 
    })


# ==========================================
# 3. HOME VIEW 
# ==========================================
@login_required(login_url='login')
def home_view(request):
    destinations_qs = Destination.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        review_count=Count('reviews', distinct=True)
    )
    destinations = []
    
    try: user_pref = UserPreference.objects.get(user=request.user)
    except: user_pref = None

    if user_pref:
        budget_limit = int(user_pref.max_budget) * 1.1 
        destinations_qs = destinations_qs.filter(price_per_person__lte=budget_limit)

        if user_pref.interests:
            query = Q()
            for tag in user_pref.interests.split(): query |= Q(category__icontains=tag)
            destinations_qs = destinations_qs.filter(query)

        similarity_scores = [0] * len(destinations_qs)
        if user_pref.interests and destinations_qs.exists():
            corpus = [user_pref.interests] + [d.description + " " + d.category for d in destinations_qs]
            vectorizer = TfidfVectorizer()
            vectors = vectorizer.fit_transform(corpus)
            similarity_scores = cosine_similarity(vectors[0], vectors[1:]).flatten()

        for i, dest in enumerate(destinations_qs):
            base_score = int(similarity_scores[i] * 50)
            if user_pref.interests and any(tag in dest.category.lower() for tag in user_pref.interests.lower().split()):
                base_score = 50 
            
            season_score = 30 if user_pref.seasons and dest.best_season and (any(s in dest.best_season.lower() for s in user_pref.seasons.lower().split()) or "all" in dest.best_season.lower()) else 0
            
            duration_score = 10
            try:
                diff = abs(int(''.join(filter(str.isdigit, dest.duration))) - int(user_pref.duration))
                if diff == 0: duration_score = 20    
                elif diff <= 1: duration_score = 10  
            except: pass

            total_match = max(15, min(100, base_score + season_score + duration_score))
            destinations.append({
                'id': dest.id, 'name': dest.name, 'location': dest.location, 'category': dest.category,
                'image': dest.image, 'price': dest.price_per_person, 'season': dest.best_season,
                'duration': dest.duration, 'match_score': total_match, 'tags': [dest.category],
                'avg_rating': round(dest.avg_rating, 1) if dest.avg_rating else 0.0, 'review_count': dest.review_count,
                'is_available': dest.is_available
            })
        destinations.sort(key=lambda x: x['match_score'], reverse=True)
    else:
        for dest in destinations_qs:
            destinations.append({
                'id': dest.id, 'name': dest.name, 'location': dest.location, 'category': dest.category,
                'image': dest.image, 'price': dest.price_per_person, 'season': dest.best_season,
                'duration': dest.duration, 'match_score': 0, 'tags': [dest.category],
                'avg_rating': round(dest.avg_rating, 1) if dest.avg_rating else 0.0, 'review_count': dest.review_count,
                'is_available': dest.is_available
            })

    context = {
        'destinations': destinations, 
        'user': request.user, 
        'show_booking_dot': check_for_updates(request) 
    }
    return render(request, 'core/home.html', context)


# ==========================================
# 4. DESTINATION DETAIL & REVIEWS
# ==========================================
def destination_detail_view(request, dest_id):
    destination = get_object_or_404(Destination, id=dest_id)
    reviews = destination.reviews.all().order_by('-created_at')
    avg_rating = round(reviews.aggregate(Avg('rating'))['rating__avg'] or 0, 1)

    total_reviews = reviews.count()
    rating_breakdown = {star: round((reviews.filter(rating=star).count() / total_reviews) * 100) for star in range(5, 0, -1)} if total_reviews > 0 else {5:0, 4:0, 3:0, 2:0, 1:0}

    context = {
        'destination': destination, 'reviews': reviews[:5], 'avg_rating': avg_rating,
        'rating_breakdown': rating_breakdown, 'review_form': ReviewForm(), 'total_reviews': total_reviews,
        'show_booking_dot': check_for_updates(request)
    }
    return render(request, 'core/destination_detail.html', context)

@login_required(login_url='login')
def add_review_view(request, dest_id):
    destination = get_object_or_404(Destination, id=dest_id)
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.destination = destination
            review.user = request.user
            review.save()
            return redirect('destination_detail', dest_id=destination.id)
    return redirect('destination_detail', dest_id=destination.id)

@login_required(login_url='login')
def destination_reviews_view(request, dest_id):
    destination = get_object_or_404(Destination, id=dest_id)
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.destination = destination
            review.user = request.user
            review.save()
            messages.success(request, "Thank you! Your feedback has been submitted.")
            return redirect('destination_reviews', dest_id=destination.id)

    context = {
        'destination': destination, 'reviews': destination.reviews.all().order_by('-created_at'),
        'review_form': ReviewForm(), 'show_booking_dot': check_for_updates(request) 
    }
    return render(request, 'core/reviews.html', context)


# ==========================================
# 5. BOOKING, PAYMENT & WALLET VIEWS
# ==========================================
@login_required(login_url='login')
def my_wallet_view(request):
    wallet = getattr(request.user, 'wallet', None)
    return render(request, 'core/my_wallet.html', {'wallet': wallet, 'show_booking_dot': check_for_updates(request)})

@login_required(login_url='login')
def create_wallet_view(request):
    wallet, created = Wallet.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method')
        success_methods = []
        has_error = False

        if payment_method in ['upi', 'both']:
            upi_account = FakeBank.objects.filter(upi_id=request.POST.get('upi_id', '').strip()).first()
            if upi_account:
                wallet.upi_account = upi_account
                success_methods.append("UPI")
            else:
                messages.error(request, "Invalid UPI ID. No matching account found.")
                has_error = True

        if payment_method in ['card', 'both']:
            card_account = FakeBank.objects.filter(
                card_number=request.POST.get('card_number', '').replace(' ', ''),
                account_holder__iexact=request.POST.get('card_name', '').strip(),
                expiry_date=request.POST.get('card_expiry', '').strip(),
                cvv=request.POST.get('card_cvv', '').strip()
            ).first()
            if card_account:
                wallet.card_account = card_account
                success_methods.append("Card")
            else:
                messages.error(request, "Invalid Card Details. No matching account found.")
                has_error = True

        if success_methods:
            wallet.save()
            messages.success(request, f"{' & '.join(success_methods)} linked successfully!")
            
            if 'return_to_booking' in request.session and not has_error:
                dest_id = request.session.pop('return_to_booking')
                return redirect('book_destination', dest_id=dest_id)
            
            if not has_error:
                return redirect('my_wallet')

    return render(request, 'core/create_wallet.html', {'show_booking_dot': check_for_updates(request), 'wallet': wallet})


@login_required(login_url='login')
def unlink_wallet_view(request, method_type):
    if request.method == 'POST':
        wallet = getattr(request.user, 'wallet', None)
        if wallet:
            if method_type == 'upi':
                wallet.upi_account = None
                messages.success(request, "UPI account unlinked successfully.")
            elif method_type == 'card':
                wallet.card_account = None
                messages.success(request, "Card unlinked successfully.")
            wallet.save()
    return redirect('my_wallet')

@login_required(login_url='login')
def book_destination_view(request, dest_id):
    destination = get_object_or_404(Destination, id=dest_id)
    
    if not destination.is_available:
        messages.error(request, f"Sorry, {destination.name} is currently sold out and cannot be booked.")
        return redirect('home')

    wallet = getattr(request.user, 'wallet', None)
    if not wallet or (not wallet.upi_account and not wallet.card_account):
        messages.warning(request, "You must link a Payment Method to your Wallet before you can book a trip.")
        request.session['return_to_booking'] = destination.id
        return redirect('create_wallet')

    if request.method == 'POST':
        people = int(request.POST.get('people', 1))
        Booking.objects.create(
            user=request.user, destination=destination, booking_date=request.POST.get('booking_date'),
            number_of_people=people, total_cost=(destination.price_per_person * people), status='PENDING'
        )
        request.session['last_booking_state'] = get_user_booking_state(request.user) 
        messages.success(request, f"Booking request sent for {destination.name}! Waiting for Admin approval.")
        return redirect('my_bookings')
        
    return render(request, 'core/book.html', {'destination': destination, 'show_booking_dot': check_for_updates(request)})

@login_required(login_url='login')
def my_bookings_view(request):
    bookings = Booking.objects.filter(user=request.user).order_by('-created_at')
    request.session['last_booking_state'] = get_user_booking_state(request.user)
    return render(request, 'core/my_bookings.html', {'bookings': bookings, 'show_booking_dot': False})

@login_required(login_url='login')
def cancel_booking_view(request, booking_id):
    if request.method == 'POST':
        booking = get_object_or_404(Booking, id=booking_id, user=request.user)
        if booking.status in ['PENDING', 'APPROVED']:
            booking.status = 'CANCELLED' 
            booking.save() 
            request.session['last_booking_state'] = get_user_booking_state(request.user) 
            messages.success(request, f"Your booking request for {booking.destination.name} has been successfully cancelled.")
        else:
            messages.error(request, "You can only cancel pending or unpaid booking requests.")
    return redirect('my_bookings')

@login_required(login_url='login')
def payment_view(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)
    wallet = getattr(request.user, 'wallet', None)
    
    if not wallet or (not wallet.upi_account and not wallet.card_account):
        messages.error(request, "You must link a payment method to your wallet first.")
        return redirect('create_wallet')

    if hasattr(booking, 'payment') or booking.status == 'CONFIRMED':
        messages.error(request, "This booking has already been paid for and confirmed.")
        return redirect('my_bookings')
    if booking.status != 'APPROVED':
        messages.error(request, "This booking is not ready for payment.")
        return redirect('my_bookings')
        
    if request.method == 'POST':
        payment_method = request.POST.get('payment_method')
        bank_account_to_charge = None
        
        if payment_method == 'upi':
            if not wallet.upi_account or request.POST.get('upi_id', '').strip() != wallet.upi_account.upi_id:
                messages.error(request, "Invalid Payment Details: UPI ID does not match your linked Wallet.")
                return redirect('payment', booking_id=booking.id)
            bank_account_to_charge = wallet.upi_account
                
        elif payment_method == 'card':
            if not wallet.card_account or (
                request.POST.get('card_number', '').replace(' ', '') != wallet.card_account.card_number or
                request.POST.get('card_name', '').strip().lower() != wallet.card_account.account_holder.lower() or
                request.POST.get('card_cvv', '').strip() != wallet.card_account.cvv):
                messages.error(request, "Invalid Payment Details: Card details do not match your linked Wallet.")
                return redirect('payment', booking_id=booking.id)
            bank_account_to_charge = wallet.card_account
        else:
            return redirect('payment', booking_id=booking.id)

        if payment_method == 'upi':
            if bank_account_to_charge.upi_balance < booking.total_cost:
                messages.error(request, f"Insufficient Balance! Your UPI balance is ₹{bank_account_to_charge.upi_balance}.")
                return redirect('payment', booking_id=booking.id)
            bank_account_to_charge.upi_balance -= booking.total_cost
            
        elif payment_method == 'card':
            if bank_account_to_charge.card_balance < booking.total_cost:
                messages.error(request, f"Insufficient Balance! Your Card balance is ₹{bank_account_to_charge.card_balance}.")
                return redirect('payment', booking_id=booking.id)
            bank_account_to_charge.card_balance -= booking.total_cost

        bank_account_to_charge.save()
        
        transaction_id = f"TXN_{uuid.uuid4().hex[:8].upper()}"
        Payment.objects.create(booking=booking, transaction_id=transaction_id, amount_paid=booking.total_cost, status='SUCCESS')
        booking.status = 'CONFIRMED'
        booking.save()
        
        request.session['last_booking_state'] = get_user_booking_state(request.user)
        messages.success(request, f"Payment successful! ₹{booking.total_cost} deducted. Your trip is Confirmed.")
        return redirect('my_bookings')
        
    return render(request, 'core/payment.html', {'booking': booking, 'show_booking_dot': check_for_updates(request)})


# ==========================================
# 6. ADMIN SEARCH & CHAT SYSTEMS 
# ==========================================
@staff_member_required(login_url='login')
def admin_global_search(request):
    query = request.GET.get('q', '')
    context = {'query': query, 'title': 'Search Results'}
    if query:
        context['users'] = User.objects.filter(Q(username__icontains=query) | Q(email__icontains=query))
        context['destinations'] = Destination.objects.filter(Q(name__icontains=query) | Q(location__icontains=query))
        context['bookings'] = Booking.objects.filter(id=query[1:]) if query.startswith('#') and query[1:].isdigit() else Booking.objects.filter(id=query) if query.isdigit() else Booking.objects.filter(Q(destination__name__icontains=query) | Q(user__username__icontains=query))
        context['payments'] = Payment.objects.filter(transaction_id__icontains=query)
    return render(request, 'admin/search_results.html', context)

@login_required(login_url='login')
def chat_view(request, user_id=None):
    admin_user = User.objects.filter(is_superuser=True).first()
    if not admin_user: return redirect('home')

    if request.user.is_superuser:
        
        latest_message = ChatMessage.objects.filter(
            Q(sender=OuterRef('pk'), receiver=request.user) | 
            Q(sender=request.user, receiver=OuterRef('pk'))
        ).order_by('-timestamp')
        
        all_regular_users = User.objects.filter(is_superuser=False).annotate(
            last_msg_time=Subquery(latest_message.values('timestamp')[:1])
        ).order_by('-last_msg_time', 'username')
        
        target_user = get_object_or_404(User, id=user_id) if user_id else None
        messages_history = []
        if target_user:
            ChatMessage.objects.filter(sender=target_user, receiver=request.user, is_read=False).update(is_read=True)
            messages_history = ChatMessage.objects.filter((Q(sender=request.user) & Q(receiver=target_user)) | (Q(sender=target_user) & Q(receiver=request.user))).order_by('timestamp')
        if request.method == "POST" and request.POST.get('message') and target_user:
            ChatMessage.objects.create(sender=request.user, receiver=target_user, message=request.POST.get('message'))
            return redirect('chat_with_user', user_id=target_user.id)
            
        return render(request, 'core/admin_chat_list.html', {'users': all_regular_users, 'target_user': target_user, 'chat_messages': messages_history})

    ChatMessage.objects.filter(sender=admin_user, receiver=request.user, is_read=False).update(is_read=True)
    if request.method == "POST" and request.POST.get('message'):
        ChatMessage.objects.create(sender=request.user, receiver=admin_user, message=request.POST.get('message'))
        return redirect('chat_admin')
    messages_history = ChatMessage.objects.filter((Q(sender=request.user) & Q(receiver=admin_user)) | (Q(sender=admin_user) & Q(receiver=request.user))).order_by('timestamp')
    return render(request, 'core/chatbox.html', {'target_user': admin_user, 'chat_messages': messages_history})

@login_required(login_url='login')
def chatbot_ajax_view(request):
    admin_user = User.objects.filter(is_superuser=True).first()
    if not admin_user: return JsonResponse({'error': 'Admin offline.'}, status=503)
    if request.method == "POST":
        try:
            msg_content = json.loads(request.body).get('message')
            if not msg_content: return JsonResponse({'error': 'Empty message.'}, status=400)

            msg_lower = msg_content.lower()
            bot_reply = ""
            handled = True 
            
            if any(w in msg_lower for w in ['hi', 'hello', 'hey', 'help']): bot_reply = "Hello! 👋 Welcome to Yathra's AI Support. How can I assist you today?"
            elif any(w in msg_lower for w in ['book', 'destination', 'place', 'trip']): bot_reply = "To book a trip, browse the destinations on our Home page and click 'Book Now'!"
            elif any(w in msg_lower for w in ['price', 'cost', 'budget', 'cheap']): bot_reply = "Head over to the 'Preferences' tab. You can set your exact budget and our AI will find the perfect match."
            elif any(w in msg_lower for w in ['payment', 'pay', 'upi', 'card', 'bank']): bot_reply = "We accept 100% secure payments via UPI and Credit Card. Once the Admin approves your request, you can pay directly from 'My Bookings'."
            else:
                handled = False
                bot_reply = "Thank you for reaching out! I've saved your message, and our Admin will read it and reply shortly."
                
            if not handled:
                ChatMessage.objects.create(sender=request.user, receiver=admin_user, message=msg_content)
                ChatMessage.objects.create(sender=admin_user, receiver=request.user, message=bot_reply)
            return JsonResponse({'bot_reply': bot_reply})
        except: return JsonResponse({'error': 'Invalid data.'}, status=400)
    return JsonResponse({'error': 'Invalid request.'}, status=405)

# ==========================================
# 7. ABOUT PAGE VIEW
# ==========================================
def about_view(request):
    # Check for the notification dot if the user is logged in
    show_dot = check_for_updates(request) if request.user.is_authenticated else False
    return render(request, 'core/about.html', {'show_booking_dot': show_dot})

# ==========================================
# 8. CONTACT PAGE VIEW
# ==========================================
def contact_view(request):
    # Fetch the contact info, or create a default one if it doesn't exist yet
    info = ContactInfo.objects.first()
    if not info:
        info = ContactInfo.objects.create()
        
    show_dot = check_for_updates(request) if request.user.is_authenticated else False
    return render(request, 'core/contact.html', {'contact_info': info, 'show_booking_dot': show_dot})