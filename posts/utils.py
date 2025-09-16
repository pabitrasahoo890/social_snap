import re
from django.contrib.auth.models import User
from profiles.models import Notification
from .models import Hashtag

def parse_mentions(text, sender, post, comment=None):
    mentions = re.findall(r'@(\w+)', text)
    mentioned_users = []
    for username in mentions:
        try:
            user = User.objects.get(username=username)
            if user != sender:
                if comment:
                    message = f'{sender.username} mentioned you in a comment'
                else:
                    message = f'{sender.username} mentioned you in a post'
                
                Notification.objects.create(
                    recipient=user,
                    sender=sender,
                    post=post,
                    message=message,
                    notification_type='mention'
                )
                mentioned_users.append(user)
        except User.DoesNotExist:
            pass
    return mentioned_users

def parse_hashtags(text):
    hashtags = re.findall(r'#(\w+)', text)
    return hashtags
