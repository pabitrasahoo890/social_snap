# profiles/models.py
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from PIL import Image
import os


class Profile(models.Model):
    """
    User Profile model - extends Django's built-in User model
    OneToOneField means each User has exactly one Profile
    """
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE,
        related_name='profile'
    )
    
    # Profile information
    bio = models.TextField(
        max_length=500, 
        blank=True, 
        help_text="Tell us about yourself"
    )
    
    website = models.URLField(
        blank=True, 
        help_text="Your personal website"
    )
    
    location = models.CharField(
        max_length=100, 
        blank=True,
        help_text="Where are you from?"
    )
    
    date_of_birth = models.DateField(
        null=True, 
        blank=True,
        help_text="Your birth date"
    )
    
    # Profile image
    avatar = models.ImageField(
        upload_to='profile_pics/',
        default='profile_pics/default.jpg',
        help_text="Upload your profile picture"
    )
    
    # Privacy settings
    is_private = models.BooleanField(
        default=False,
        help_text="Make your profile private"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Profile"
        verbose_name_plural = "Profiles"
        ordering = ['-created_at']
    
    def __str__(self):
        """String representation of the model"""
        return f"{self.user.username}'s Profile"
    
    def get_absolute_url(self):
        """Returns the URL for this profile"""
        return reverse('profiles:detail', kwargs={'username': self.user.username})
    
    def save(self, *args, **kwargs):
        """Override save method to resize images"""
        super().save(*args, **kwargs)
        
        # Resize image if it's too large
        if self.avatar:
            img = Image.open(self.avatar.path)
            if img.height > 300 or img.width > 300:
                output_size = (300, 300)
                img.thumbnail(output_size)
                img.save(self.avatar.path)
    
    @property
    def followers_count(self):
        """Returns the number of followers"""
        return self.user.followers.count()
    
    @property
    def following_count(self):
        """Returns the number of people this user follows"""
        return self.user.following.count()
    
    @property
    def posts_count(self):
        """Returns the number of posts by this user"""
        return self.user.posts.count()


class Follow(models.Model):
    """
    Model to handle follow relationships between users
    Many-to-Many relationship through this model
    """
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following'
    )
    
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        # Prevent duplicate follows
        unique_together = ('follower', 'following')
        verbose_name = "Follow"
        verbose_name_plural = "Follows"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.follower.username} follows {self.following.username}"
    
    def clean(self):
        """Prevent users from following themselves"""
        from django.core.exceptions import ValidationError
        if self.follower == self.following:
            raise ValidationError("Users cannot follow themselves")

class FollowRequest(models.Model):
    from_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_requests')
    to_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_requests')
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=[('pending', 'Pending'), ('accepted', 'Accepted'), ('denied', 'Denied')], default='pending')

    class Meta:
        unique_together = ('from_user', 'to_user')
        verbose_name = "Follow Request"
        verbose_name_plural = "Follow Requests"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.from_user.username} → {self.to_user.username} ({self.status})"

class Notification(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications')
    post = models.ForeignKey('posts.Post', on_delete=models.CASCADE, null=True, blank=True, related_name='notifications')
    message = models.CharField(max_length=255)
    notification_type = models.CharField(max_length=20, choices=[
        ('follow_request', 'Follow Request'),
        ('follow', 'Follow'),
        ('unfollow', 'Unfollow'),
        ('like', 'Like'),
        ('comment', 'Comment'),
        ('reply', 'Reply'),
        ('mention', 'Mention'),
    ])
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.message

# Signal to create profile when user is created
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Automatically create a Profile when a User is created
    This is called a Django signal
    """
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """
    Save the profile when user is saved
    """
    if hasattr(instance, 'profile'):
        instance.profile.save()