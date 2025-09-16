# profiles/admin.py

from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Profile, Follow, FollowRequest, Notification


class ProfileInline(admin.StackedInline):
    """
    Inline admin for Profile model
    This allows editing Profile directly from User admin page
    """
    model = Profile
    can_delete = False
    verbose_name_plural = 'Profile'
    fields = ('bio', 'website', 'location', 'date_of_birth', 'avatar', 'is_private')


class UserAdmin(BaseUserAdmin):
    """
    Extended User admin with Profile inline
    """
    inlines = (ProfileInline,)
    
    # Add custom fields to the user list view
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_followers_count')
    
    def get_followers_count(self, obj):
        """Display followers count in admin"""
        return obj.followers.count()
    get_followers_count.short_description = 'Followers'


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    """
    Admin configuration for Profile model
    """
    list_display = ('user', 'location', 'is_private', 'created_at', 'followers_count', 'following_count')
    list_filter = ('is_private', 'created_at', 'location')
    search_fields = ('user__username', 'user__email', 'bio', 'location')
    readonly_fields = ('created_at', 'updated_at', 'followers_count', 'following_count', 'posts_count')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user',)
        }),
        ('Profile Information', {
            'fields': ('bio', 'website', 'location', 'date_of_birth', 'avatar')
        }),
        ('Privacy Settings', {
            'fields': ('is_private',)
        }),
        ('Statistics', {
            'fields': ('followers_count', 'following_count', 'posts_count'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    """
    Admin configuration for Follow model
    """
    list_display = ('follower', 'following', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('follower__username', 'following__username')
    raw_id_fields = ('follower', 'following')  # For better performance with many users

@admin.register(FollowRequest)
class FollowRequestAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'to_user', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('from_user__username', 'to_user__username')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'sender', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('recipient__username', 'sender__username', 'message')


# Unregister the default User admin and register our custom one
admin.site.unregister(User)
admin.site.register(User, UserAdmin)