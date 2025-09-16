from .models import Notification, FollowRequest

def notification_count(request):
    if request.user.is_authenticated:
        # Count unread notifications
        notification_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        
        # Count pending follow requests
        follow_request_count = FollowRequest.objects.filter(to_user=request.user, status='pending').count()
        
        # Combine the counts for the total
        total_count = notification_count + follow_request_count
        
        return {'notification_count': total_count}
    
    return {'notification_count': 0}