# posts/admin.py

from django.contrib import admin
from django.utils.html import format_html
from .models import Post, Like, Comment, Share, Hashtag, Collection, SavedPost


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """
    Admin configuration for Post model
    """
    list_display = ('user', 'caption_preview', 'image_preview', 'likes_count', 'comments_count', 'created_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('user__username', 'caption')
    readonly_fields = ('created_at', 'updated_at', 'likes_count', 'comments_count', 'image_preview')
    raw_id_fields = ('user',)
    
    fieldsets = (
        ('Post Information', {
            'fields': ('user', 'caption')
        }),
        ('Media', {
            'fields': ('image', 'image_preview')
        }),
        ('Statistics', {
            'fields': ('likes_count', 'comments_count'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def caption_preview(self, obj):
        """Show first 50 characters of caption"""
        if obj.caption:
            return obj.caption[:50] + '...' if len(obj.caption) > 50 else obj.caption
        return 'No caption'
    caption_preview.short_description = 'Caption'
    
    def image_preview(self, obj):
        """Show small preview of the image"""
        if obj.image:
            return format_html(
                '<img src="{}" width="100" height="100" style="object-fit: cover;" />',
                obj.image.url
            )
        return 'No image'
    image_preview.short_description = 'Image Preview'


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    """
    Admin configuration for Like model
    """
    list_display = ('user', 'post_owner', 'post_caption_preview', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'post__user__username', 'post__caption')
    raw_id_fields = ('user', 'post')
    
    def post_owner(self, obj):
        """Show who owns the liked post"""
        return obj.post.user.username
    post_owner.short_description = 'Post Owner'
    
    def post_caption_preview(self, obj):
        """Show preview of the liked post's caption"""
        if obj.post.caption:
            return obj.post.caption[:30] + '...' if len(obj.post.caption) > 30 else obj.post.caption
        return 'No caption'
    post_caption_preview.short_description = 'Post Caption'


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """
    Admin configuration for Comment model
    """
    list_display = ('user', 'post_owner', 'text_preview', 'is_reply', 'created_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('user__username', 'post__user__username', 'text')
    raw_id_fields = ('user', 'post', 'parent')
    
    fieldsets = (
        ('Comment Information', {
            'fields': ('user', 'post', 'text')
        }),
        ('Reply Information', {
            'fields': ('parent',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def post_owner(self, obj):
        """Show who owns the commented post"""
        return obj.post.user.username
    post_owner.short_description = 'Post Owner'
    
    def text_preview(self, obj):
        """Show first 50 characters of comment"""
        return obj.text[:50] + '...' if len(obj.text) > 50 else obj.text
    text_preview.short_description = 'Comment'


@admin.register(Share)
class ShareAdmin(admin.ModelAdmin):
    """
    Admin configuration for Share model
    """
    list_display = ('user', 'post_owner', 'post_caption_preview', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'post__user__username', 'post__caption')
    raw_id_fields = ('user', 'post')
    
    def post_owner(self, obj):
        """Show who owns the shared post"""
        return obj.post.user.username
    post_owner.short_description = 'Post Owner'
    
    def post_caption_preview(self, obj):
        """Show preview of the shared post's caption"""
        if obj.post.caption:
            return obj.post.caption[:30] + '...' if len(obj.post.caption) > 30 else obj.post.caption
        return 'No caption'
    post_caption_preview.short_description = 'Post Caption'

admin.site.register(Hashtag)
admin.site.register(Collection)
admin.site.register(SavedPost)
