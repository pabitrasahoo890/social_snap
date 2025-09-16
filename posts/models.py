# posts/models.py

from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from PIL import Image
import os


class Hashtag(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return f'#{self.name}'


class Post(models.Model):
    """
    Model for user posts (images with captions)
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='posts'
    )
    
    caption = models.TextField(
        max_length=2000,
        blank=True,
        help_text="Write a caption for your post"
    )

    hashtags = models.ManyToManyField(
        'Hashtag',
        blank=True,
        related_name='posts'
    )

    location = models.CharField(
        max_length=100,
        blank=True,
        help_text="Where was this photo taken?"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Post"
        verbose_name_plural = "Posts"
        ordering = ['-created_at']  # Newest first
    
    def __str__(self):
        return f"Post by {self.user.username} on {self.created_at.strftime('%Y-%m-%d')}"
    
    def get_absolute_url(self):
        """Returns the URL for this post"""
        return reverse('posts:detail', kwargs={'pk': self.pk})
    
    @property
    def first_image(self):
        return self.images.first()

    @property
    def likes_count(self):
        """Returns the number of likes for this post"""
        return self.likes.count()
    
    @property
    def comments_count(self):
        """Returns the number of comments for this post"""
        return self.comments.count()
    
    def is_liked_by(self, user):
        """Check if a specific user has liked this post"""
        if user.is_authenticated:
            return self.likes.filter(user=user).exists()
        return False

    def is_saved_by(self, user):
        """Check if a specific user has saved this post in any collection"""
        if user.is_authenticated:
            return SavedPost.objects.filter(user=user, post=self).exists()
        return False


class PostImage(models.Model):
    post = models.ForeignKey(Post, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='posts/')

    def save(self, *args, **kwargs):
        """Override save method to resize images"""
        super().save(*args, **kwargs)
        
        if self.image:
            img = Image.open(self.image.path)
            if img.height > 800 or img.width > 800:
                output_size = (800, 800)
                img.thumbnail(output_size)
                img.save(self.image.path)


class Like(models.Model):
    """
    Model for post likes
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='likes'
    )
    
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='likes'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        # Prevent duplicate likes
        unique_together = ('user', 'post')
        verbose_name = "Like"
        verbose_name_plural = "Likes"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} likes {self.post.user.username}'s post"


class Comment(models.Model):
    """
    Model for post comments
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    
    text = models.TextField(
        max_length=500,
        help_text="Write a comment"
    )
    
    # For nested comments (replies)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='replies'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Comment"
        verbose_name_plural = "Comments"
        ordering = ['created_at']  # Oldest first for comments
    
    def __str__(self):
        return f"Comment by {self.user.username} on {self.post.user.username}'s post"
    
    @property
    def is_reply(self):
        """Check if this comment is a reply to another comment"""
        return self.parent is not None
    
    @property
    def replies_count(self):
        """Returns the number of replies to this comment"""
        return self.replies.count()


class Share(models.Model):
    """
    Model for post shares
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='shares'
    )
    
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='shares'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        # Prevent duplicate shares by same user
        unique_together = ('user', 'post')
        verbose_name = "Share"
        verbose_name_plural = "Shares"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} shared {self.post.user.username}'s post"


class Collection(models.Model):
    name = models.CharField(max_length=100)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='collections')
    posts = models.ManyToManyField(Post, through='SavedPost', related_name='collections')

    def __str__(self):
        return self.name


class SavedPost(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'post', 'collection')

class Story(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='stories')
    file = models.FileField(upload_to='stories/')
    created_at = models.DateTimeField(auto_now_add=True)
    file_type = models.CharField(max_length=10, default='image')

class StoryView(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='story_views')
    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name='views')
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'story')

