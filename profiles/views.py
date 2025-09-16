from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Profile, Follow, FollowRequest, Notification
from posts.models import Post
from .forms import ProfileEditForm
import logging

logger = logging.getLogger(__name__)

def profile_detail(request, username):
    profile = get_object_or_404(Profile, user__username=username)
    
    # Privacy check
    is_own_profile = request.user == profile.user
    is_following = Follow.objects.filter(follower=request.user, following=profile.user).exists() if request.user.is_authenticated else False
    
    if profile.is_private and not is_following and not is_own_profile:
        # For private profiles, only show posts to followers
        posts = []
        can_view_posts = False
    else:
        posts = Post.objects.filter(user=profile.user).prefetch_related('images').order_by('-created_at')
        can_view_posts = True

    try:
        follower_count = profile.followers_count
        following_count = profile.following_count
        post_count = profile.posts_count
    except AttributeError:
        follower_count = Follow.objects.filter(following=profile.user).count()
        following_count = Follow.objects.filter(follower=profile.user).count()
        post_count = 0
    
    has_pending_request = False
    if request.user.is_authenticated and not is_own_profile and not is_following:
        has_pending_request = FollowRequest.objects.filter(from_user=request.user, to_user=profile.user, status='pending').exists()
    
    received_requests = []
    if is_own_profile:
        received_requests = FollowRequest.objects.filter(to_user=request.user, status='pending').select_related('from_user')

    context = {
        'profile': profile,
        'posts': posts,
        'can_view_posts': can_view_posts,
        'post_count': post_count,
        'follower_count': follower_count,
        'following_count': following_count,
        'is_following': is_following,
        'has_pending_request': has_pending_request,
        'received_requests': received_requests,
    }
    return render(request, 'profiles/detail.html', context)


@login_required
def profile_edit(request, username):
    # Get the user's profile and validate the username
    profile = get_object_or_404(Profile, user__username=username)
    if request.user.username != username:
        messages.error(request, "You can only edit your own profile.")
        return redirect('profiles:detail', username=request.user.username)
    
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('profiles:detail', username=username)
    else:
        form = ProfileEditForm(instance=profile)
    
    context = {'form': form}
    return render(request, 'profiles/edit.html', context)

@login_required
def delete_avatar(request):
    profile = get_object_or_404(Profile, user=request.user)
    if profile.avatar and profile.avatar.url != '/media/profile_pics/default.jpg':
        profile.avatar.delete()
        profile.avatar = 'profile_pics/default.jpg'
        profile.save()
        messages.success(request, 'Profile picture deleted successfully!')
    return redirect('profiles:edit', username=request.user.username)


@login_required
def follow_user(request, username):
    user_to_follow = get_object_or_404(User, username=username)
    if request.user == user_to_follow:
        messages.error(request, "You cannot follow yourself.")
        return redirect('profiles:detail', username=username)

    # Check if already following
    if Follow.objects.filter(follower=request.user, following=user_to_follow).exists():
        messages.info(request, f'You are already following {username}.')
        return redirect('profiles:detail', username=username)

    if user_to_follow.profile.is_private:
        # Get or create the request. If it exists, its status will be updated.
        follow_request, created = FollowRequest.objects.get_or_create(
            from_user=request.user, 
            to_user=user_to_follow
        )
        
        # Set status to pending regardless of previous state, to allow re-requesting
        follow_request.status = 'pending'
        follow_request.save()
        if created:
            Notification.objects.create(
                recipient=user_to_follow,
                sender=request.user,
                message=f'{request.user.username} has requested to follow you',
                notification_type='follow_request'
            )
        messages.success(request, f"Follow request sent to {username}.")

    else:
        # For public profiles, directly create the follow relationship
        Follow.objects.create(follower=request.user, following=user_to_follow)
        Notification.objects.create(
            recipient=user_to_follow,
            sender=request.user,
            message=f'{request.user.username} started following you',
            notification_type='follow'
        )
        messages.success(request, f'You are now following {username}.')

    return redirect('profiles:detail', username=username)

@login_required
def unfollow_user(request, username):
    user_to_unfollow = get_object_or_404(User, username=username)
    if request.user != user_to_unfollow:
        # Delete the follow relationship
        Follow.objects.filter(follower=request.user, following=user_to_unfollow).delete()
        
        # Also delete any corresponding follow request to allow for a clean re-follow
        FollowRequest.objects.filter(from_user=request.user, to_user=user_to_unfollow).delete()
        
        # Create a notification for the unfollowed user
        Notification.objects.create(
            recipient=user_to_unfollow,
            sender=request.user,
            message=f'{request.user.username} unfollowed you',
            notification_type='unfollow'
        )

        messages.success(request, f'You have unfollowed {username}.')
    return redirect('profiles:detail', username=username)

@login_required
def follow_list(request, username, list_type):
    # Validate and default username
    if not username or not User.objects.filter(username=username).exists():
        if request.user.is_authenticated:
            return redirect('profiles:detail', username=request.user.username)  # Fallback to current user's profile
        return redirect('profiles:detail', username='default')  # Fallback to a default if no user
    profile = get_object_or_404(Profile, user__username=username)
    if not profile.user:  # Safeguard against missing user
        return redirect('profiles:detail', username=username)  # Fallback to profile detail
    if list_type not in ['followers', 'following']:
        return redirect('profiles:detail', username=username)  # Use validated username
    if list_type == 'followers':
        users = User.objects.filter(following__following=profile.user).select_related('profile')  # Users following this profile
        list_title = f"{username}'s Followers"
    else:  # following
        users = User.objects.filter(followers__follower=profile.user).select_related('profile')  # Users this profile is following
        list_title = f"{username} is Following"
    
    context = {
        'profile': profile,
        'users': users,
        'list_title': list_title,
        'profile_username': username,  # Renamed to avoid conflicts
    }
    # print(f"Debug - Profile: {profile}, User: {profile.user.username if profile.user else 'None'}, Username: {username}, Users: {users.query}")
    return render(request, 'profiles/follow_list.html', context)


@login_required
def send_follow_request(request, username):
    if request.method == 'POST':
        logger.info(f"Processing send_follow_request for username: {username}, method: {request.method}")
        user_to_follow = get_object_or_404(User, username=username)
        if request.user == user_to_follow:
            messages.error(request, "You cannot follow yourself.")
            return redirect('profiles:detail', username=username)
        
        if user_to_follow.profile.is_private:
            if not FollowRequest.objects.filter(from_user=request.user, to_user=user_to_follow, status='pending').exists():
                FollowRequest.objects.create(from_user=request.user, to_user=user_to_follow)
                logger.info(f"FollowRequest created: {request.user.username} → {user_to_follow.username}")
                messages.success(request, f"Follow request sent to {username}.")
            else:
                logger.info(f"Pending request already exists: {request.user.username} → {user_to_follow.username}")
                messages.info(request, f"Requested (pending approval).")
        else:
            follow, created = Follow.objects.get_or_create(follower=request.user, following=user_to_follow)
            if created:
                messages.success(request, f'You are now following {username}.')
            else:
                messages.info(request, f'You are already following {username}.')
    else:
        logger.warning(f"Invalid method for send_follow_request: {request.method}")
    return redirect('profiles:detail', username=username)

@login_required
def approve_follow_request(request, request_id):
    follow_request = get_object_or_404(FollowRequest, id=request_id, to_user=request.user, status='pending')
    follow_request.status = 'accepted'
    follow_request.save()
    Follow.objects.get_or_create(follower=follow_request.from_user, following=follow_request.to_user)
    messages.success(request, f"Approved follow request from {follow_request.from_user.username}.")
    return redirect('profiles:notifications')

@login_required
def deny_follow_request(request, request_id):
    follow_request = get_object_or_404(FollowRequest, id=request_id, to_user=request.user, status='pending')
    follow_request.status = 'denied'
    follow_request.save()
    messages.success(request, f"Denied follow request from {follow_request.from_user.username}.")
    return redirect('profiles:notifications')

@login_required
def notifications(request):
    # Mark all notifications as read
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    
    # Fetch notifications and follow requests
    notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:15]
    follow_requests = FollowRequest.objects.filter(to_user=request.user, status='pending')
    
    context = {
        'notifications': notifications,
        'follow_requests': follow_requests,
    }
    return render(request, 'profiles/notifications.html', context)

@login_required
def search_profiles(request):
    query = request.GET.get('q')
    users = User.objects.none()
    if query:
        # Exclude the current user from search results
        users = User.objects.filter(username__icontains=query, is_superuser=False).exclude(username=request.user.username)
        
        # Prepare a list of users with their follow status
        users_with_status = []
        for user_obj in users:
            is_following = Follow.objects.filter(follower=request.user, following=user_obj).exists()
            has_pending_request = False
            if hasattr(user_obj, 'profile') and user_obj.profile.is_private:
                has_pending_request = FollowRequest.objects.filter(from_user=request.user, to_user=user_obj, status='pending').exists()
            users_with_status.append({
                'user': user_obj,
                'is_following': is_following,
                'has_pending_request': has_pending_request,
            })
        users = users_with_status
    return render(request, 'profiles/search_results.html', {'users': users, 'query': query})