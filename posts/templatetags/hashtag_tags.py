from django import template
from django.urls import reverse
import re

register = template.Library()

@register.filter(name='render_hashtags')
def render_hashtags(text):
    hashtags = re.findall(r'#(\w+)', text)
    for tag in hashtags:
        url = reverse('posts:hashtag_posts', args=[tag])
        text = text.replace(f'#{tag}', f'<a href="{url}">#{tag}</a>')
    return text
