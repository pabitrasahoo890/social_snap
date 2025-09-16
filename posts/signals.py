from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Post, Hashtag
from .utils import parse_hashtags

@receiver(post_save, sender=Post)
def link_hashtags(sender, instance, created, **kwargs):
    if instance.caption:
        hashtags = parse_hashtags(instance.caption)
        instance.hashtags.clear()
        for tag_name in hashtags:
            tag, _ = Hashtag.objects.get_or_create(name=tag_name.lower())
            instance.hashtags.add(tag)
