from .models import ChatMessage

def chat_notification(request):
    if request.user.is_authenticated:
        # Check if there are unread messages sent by the admin to the user
        has_unread = ChatMessage.objects.filter(
            receiver=request.user,
            sender__is_superuser=True,
            is_read=False
        ).exists()
        return {'has_unread_admin_msg': has_unread}
    return {'has_unread_admin_msg': False}