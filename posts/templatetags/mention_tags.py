from django import template
from django.contrib.auth.models import User
from django.urls import reverse
import re

register = template.Library()

@register.filter(name='render_mentions')
def render_mentions(text):
    mentions = re.findall(r'@(\w+)', text)
    for username in mentions:
        try:
            user = User.objects.get(username=username)
            profile_url = reverse('profiles:detail', kwargs={'username': user.username})
            text = text.replace(f'@{username}', f'<a href="{profile_url}">@{username}</a>')
        except User.DoesNotExist:
            pass
    return text
