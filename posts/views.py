# posts/views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count
from .models import Post, Like, Comment, Share, Hashtag, Collection, SavedPost, Story, StoryView
from profiles.models import Notification, Follow
from .forms import PostForm, CommentForm, StoryForm
from .utils import parse_mentions
from django.utils import timezone
from datetime import timedelta


from django.template.loader import render_to_string

@login_required
def feed(request):
    following_users = list(request.user.following.values_list('following_id', flat=True))
    # 1. Get the primary list of post IDs
    post_ids = Post.objects.filter(user__in=following_users).values_list('id', flat=True).order_by('-created_at')
    
    # 2. Get the posts themselves, preserving the order from the previous query
    posts = Post.objects.filter(id__in=list(post_ids)).select_related('user', 'user__profile')
    
    # Create a dictionary to hold posts by their ID for easy lookup
    posts_by_id = {post.id: post for post in posts}
    
    # 3. Fetch related data in separate queries
    post_images = PostImage.objects.filter(post_id__in=post_ids).select_related('post')
    likes = Like.objects.filter(post_id__in=post_ids).values('post_id').annotate(likes_count=Count('id'))
    comments = Comment.objects.filter(post_id__in=post_ids).values('post_id').annotate(comments_count=Count('id'))
    
    # 4. Process related data into dictionaries for efficient lookup
    images_by_post = {}
    for image in post_images:
        images_by_post.setdefault(image.post_id, []).append(image)
        
    likes_by_post = {item['post_id']: item['likes_count'] for item in likes}
    comments_by_post = {item['post_id']: item['comments_count'] for item in comments}

    # 5. Attach the related data to each post object
    for post_id, post in posts_by_id.items():
        post.images_list = images_by_post.get(post_id, [])
        post.num_likes = likes_by_post.get(post_id, 0)
        post.num_comments = comments_by_post.get(post_id, 0)

    # Use the processed list of posts
    post_list = list(posts_by_id.values())
    # Sort the list of posts based on the original order of IDs
    post_list.sort(key=lambda p: list(post_ids).index(p.id))
    
    # Get post images
    post_images = PostImage.objects.filter(post__in=post_list).select_related('post')
    images_by_post = {}
    for image in post_images:
        if image.post_id not in images_by_post:
            images_by_post[image.post_id] = []
        images_by_post[image.post_id].append(image)

    # Get likes and comments
    likes = Like.objects.filter(post__in=post_list).values('post_id').annotate(likes_count=Count('id'))
    comments = Comment.objects.filter(post__in=post_list).values('post_id').annotate(comments_count=Count('id'))

    likes_by_post = {item['post_id']: item['likes_count'] for item in likes}
    comments_by_post = {item['post_id']: item['comments_count'] for item in comments}

    for post in post_list:
        post.images_list = images_by_post.get(post.id, [])
        post.num_likes = likes_by_post.get(post.id, 0)
        post.num_comments = comments_by_post.get(post.id, 0)

    if request.user.is_authenticated:
        saved_post_ids = set(SavedPost.objects.filter(user=request.user).values_list('post_id', flat=True))
        for post in post_list:
            post.is_liked_by_user = post.is_liked_by(request.user)
            post.is_saved_by_user = post.id in saved_post_ids

    paginator = Paginator(post_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    

    twenty_four_hours_ago = timezone.now() - timedelta(hours=24)
    following_stories = Story.objects.filter(
        user_id__in=following_users,
        created_at__gte=twenty_four_hours_ago
    ).select_related('user', 'user__profile').order_by('user', '-created_at')
    user_stories = Story.objects.filter(
        user=request.user,
        created_at__gte=twenty_four_hours_ago
    ).order_by('-created_at')
    seen_story_ids = set(StoryView.objects.filter(user=request.user).values_list('story_id', flat=True))
    has_user_stories = user_stories.exists()
    user_story_data = {
        'user': request.user,
        'stories': user_stories,
        'all_seen': all(story.id in seen_story_ids for story in user_stories) if has_user_stories else True,
        'has_stories': has_user_stories
    }
    following_story_groups = {}
    for story in following_stories:
        if story.user not in following_story_groups:
            following_story_groups[story.user] = []
        following_story_groups[story.user].append(story)
    following_story_data = []
    for user, stories_list in following_story_groups.items():
        seen_stories_count = sum(1 for story in stories_list if story.id in seen_story_ids)
        all_seen = seen_stories_count == len(stories_list)
        partially_seen = not all_seen and seen_stories_count > 0
        following_story_data.append({
            'user': user,
            'stories': stories_list,
            'all_seen': all_seen,
            'partially_seen': partially_seen
        })

    context = {
        'posts': post_list,
        'user_story_data': user_story_data,
        'following_story_data': following_story_data,
    }
    return render(request, 'posts/feed.html', context)


def post_detail(request, pk):
    """
    Single post detail view
    """
    post = get_object_or_404(Post.objects.prefetch_related('images'), pk=pk)
    
    # Privacy check
    if post.user.profile.is_private:
        is_own_post = request.user == post.user
        is_following = Follow.objects.filter(follower=request.user, following=post.user).exists() if request.user.is_authenticated else False
        if not is_own_post and not is_following:
            messages.error(request, "This account is private. Follow to see their posts.")
            return redirect('profiles:detail', username=post.user.username)

    if request.user.is_authenticated:
        post.is_liked_by_user = post.is_liked_by(request.user)
        post.is_saved_by_user = post.is_saved_by(request.user)
    
    comments = post.comments.filter(parent=None).select_related('user__profile').prefetch_related('replies__user__profile', 'replies__parent__user__profile').order_by('created_at')
    
    # Comment form
    comment_form = CommentForm()
    
    context = {
        'post': post,
        'comments': comments,
        'comment_form': comment_form,
    }
    return render(request, 'posts/post_detail.html', context)


from .models import Post, Like, Comment, Share, Hashtag, Collection, SavedPost, Story, StoryView, PostImage

@login_required
def post_create(request):
    """
    Create new post
    """
    if request.method == 'POST':
        form = PostForm(request.POST)
        images = request.FILES.getlist('images')
        if form.is_valid() and len(images) > 0:
            if len(images) > 10:
                messages.error(request, 'You can upload a maximum of 10 images.')
                return redirect('posts:create')

            post = form.save(commit=False)
            post.user = request.user
            post.save()

            for image in images:
                PostImage.objects.create(post=post, image=image)

            parse_mentions(post.caption, request.user, post)
            messages.success(request, 'Post created successfully!')
            return redirect('posts:post_detail', pk=post.pk)
        else:
            if not images:
                messages.error(request, 'Please select at least one image.')
            else:
                for field, errors in form.errors.items():
                    for error in errors:
                        messages.error(request, f"{field.capitalize()}: {error}")

    else:
        form = PostForm()
    
    return render(request, 'posts/create.html', {'form': form})


@login_required
def post_edit(request, pk):
    """ 
    Edit existing post
    """
    post = get_object_or_404(Post, pk=pk, user=request.user)
    
    if request.method == 'POST':
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, 'Post updated successfully!')
            return redirect('posts:post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    
    context = {
        'form': form, 
        'post': post,
        'first_image': post.first_image
    }
    return render(request, 'posts/post_edit.html', context)


@login_required
def post_delete(request, pk):
    """
    Delete post
    """
    post = get_object_or_404(Post, pk=pk, user=request.user)
    
    if request.method == 'POST':
        post.delete()
        messages.success(request, 'Post deleted successfully!')
        return redirect('profiles:detail', username=request.user.username)
    
    context = {
        'post': post,
        'first_image': post.first_image
    }
    return render(request, 'posts/post_delete.html', context)


@login_required
def post_like(request, pk):
    """
    Like/Unlike post (AJAX)
    """
    if request.method == 'POST':
        post = get_object_or_404(Post, pk=pk)
        like, created = Like.objects.get_or_create(user=request.user, post=post)
        
        if not created:
            # Unlike if already liked
            like.delete()
            liked = False
        else:
            liked = True
            # Create a notification for the post owner
            if request.user != post.user:
                Notification.objects.create(
                    recipient=post.user,
                    sender=request.user,
                    post=post,
                    message=f'{request.user.username} liked your post',
                    notification_type='like'
                )
        
        return JsonResponse({
            'liked': liked,
            'likes_count': post.likes_count
        })
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def add_comment(request, pk):
    """
    Add comment to post (AJAX)
    """
    if request.method == 'POST':
        post = get_object_or_404(Post, pk=pk)
        form = CommentForm(request.POST)
        
        if form.is_valid():
            comment = form.save(commit=False)
            comment.user = request.user
            comment.post = post
            
            parent_id = request.POST.get('parent_id')
            if parent_id:
                parent_comment = get_object_or_404(Comment, pk=parent_id)
                comment.parent = parent_comment
                
                # Notify parent comment author
                if request.user != parent_comment.user:
                    Notification.objects.create(
                        recipient=parent_comment.user,
                        sender=request.user,
                        post=post,
                        message=f'{request.user.username} replied to your comment: "{parent_comment.text}"',
                        notification_type='reply'
                    )
            
            comment.save()
            mentioned_users = parse_mentions(comment.text, request.user, post, comment=comment)

            # Re-fetch the comment with related user and profile data for rendering
            comment = Comment.objects.select_related('user__profile').get(pk=comment.pk)

            # Create a notification for the post owner (only if it's a top-level comment)
            if not parent_id and request.user != post.user and post.user not in mentioned_users:
                Notification.objects.create(
                    recipient=post.user,
                    sender=request.user,
                    post=post,
                    message=f'{request.user.username} commented on your post: "{comment.text}"',
                    notification_type='comment'
                )
            
            # Render the new comment using the comment_item.html template
            rendered_comment = render(request, 'posts/comment_item.html', {'comment': comment, 'post': post, 'user': comment.user}).content.decode('utf-8')

            return JsonResponse({
                'success': True,
                'comment_html': rendered_comment,
                'comments_count': post.comments_count,
                'parent_id': parent_id # Send parent_id back to JS for appending
            })
        else:
            return JsonResponse({'success': False, 'errors': form.errors})
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def delete_comment(request, pk):
    """
    Delete comment (AJAX)
    """
    comment = get_object_or_404(Comment, pk=pk)
    
    # Check if the user is the comment owner or the post owner
    if request.user == comment.user or request.user == comment.post.user:
        if request.method == 'POST':
            post = comment.post
            comment.delete()
            return JsonResponse({'success': True, 'comments_count': post.comments_count})
        return JsonResponse({'error': 'Invalid request method'}, status=405)
    else:
        return JsonResponse({'error': 'You do not have permission to delete this comment'}, status=403)


@login_required
def post_share(request, pk):
    """
    Share post
    """
    post = get_object_or_404(Post, pk=pk)
    share, created = Share.objects.get_or_create(user=request.user, post=post)
    
    if created:
        messages.success(request, 'Post shared successfully!')
    else:
        messages.info(request, 'You have already shared this post.')
    
    return redirect('posts:post_detail', pk=post.pk)


def explore(request):
    """
    Explore page - shows popular posts from public accounts not followed by the user
    """
    if request.user.is_authenticated:
        following_users = request.user.following.values_list('following', flat=True)
        post_list = Post.objects.filter(
            user__profile__is_private=False
        ).exclude(
            user=request.user
        ).exclude(
            user__in=following_users
        ).annotate(
            popularity=Count('likes')
        ).prefetch_related('images').order_by('-popularity', '-created_at')
    else:
        post_list = Post.objects.filter(
            user__profile__is_private=False
        ).annotate(
            popularity=Count('likes')
        ).prefetch_related('images').order_by('-popularity', '-created_at')

    # Pagination
    paginator = Paginator(post_list, 12)  # Show 12 posts per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'posts': page_obj,
        'page_obj': page_obj,
    }
    return render(request, 'posts/explore.html', context)


def search(request):
    """
    Search posts and users
    """
    query = request.GET.get('q')
    results = []
    
    if query:
        # Search in post captions and usernames
        results = Post.objects.filter(
            Q(caption__icontains=query) | 
            Q(user__username__icontains=query)
        ).select_related('user', 'user__profile').prefetch_related('likes', 'comments')
    
    # Pagination
    paginator = Paginator(results, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'posts': page_obj,
        'page_obj': page_obj,
        'query': query,
    }
    return render(request, 'posts/search.html', context)


def hashtag_posts(request, hashtag_name):
    hashtag = get_object_or_404(Hashtag, name=hashtag_name)
    posts = hashtag.posts.filter(user__profile__is_private=False)
    context = {
        'hashtag': hashtag,
        'posts': posts
    }
    return render(request, 'posts/hashtag_posts.html', context)


@login_required
def get_user_collections_for_post(request, post_id):
    collections = Collection.objects.filter(owner=request.user)
    post = get_object_or_404(Post, id=post_id)
    collections_data = []
    for c in collections:
        is_saved = SavedPost.objects.filter(user=request.user, post=post, collection=c).exists()
        collections_data.append({'id': c.id, 'name': c.name, 'is_saved': is_saved})
    return JsonResponse({'collections': collections_data})


@login_required
def save_post_to_collections(request, post_id):
    if request.method == 'POST':
        collection_ids = request.POST.getlist('collection_ids[]')
        post = get_object_or_404(Post, id=post_id)
        # First, remove the post from all collections to handle deselections
        SavedPost.objects.filter(user=request.user, post=post).delete()
        # Then, add the post to the selected collections
        for collection_id in collection_ids:
            collection = get_object_or_404(Collection, id=collection_id, owner=request.user)
            SavedPost.objects.get_or_create(user=request.user, post=post, collection=collection)
        return JsonResponse({'status': 'success'})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def unsave_post(request, post_id):
    if request.method == 'POST':
        post = get_object_or_404(Post, id=post_id)
        SavedPost.objects.filter(user=request.user, post=post).delete()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def create_collection_and_save(request):
    if request.method == 'POST':
        collection_name = request.POST.get('collection_name')
        post_id = request.POST.get('post_id')
        if collection_name and post_id:
            post = get_object_or_404(Post, id=post_id)
            collection = Collection.objects.create(name=collection_name, owner=request.user)
            SavedPost.objects.create(user=request.user, post=post, collection=collection)
            return JsonResponse({'status': 'success', 'collection_id': collection.id, 'collection_name': collection.name})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def saved_posts(request):
    collections = Collection.objects.filter(owner=request.user).prefetch_related('posts__images')
    context = {
        'collections': collections
    }
    return render(request, 'posts/saved_posts.html', context)

@login_required
def unsave_post_from_collection(request, post_id, collection_id):
    if request.method == 'POST':
        post = get_object_or_404(Post, id=post_id)
        collection = get_object_or_404(Collection, id=collection_id, owner=request.user)
        SavedPost.objects.filter(user=request.user, post=post, collection=collection).delete()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def rename_collection(request, collection_id):
    if request.method == 'POST':
        new_name = request.POST.get('new_name')
        if new_name:
            collection = get_object_or_404(Collection, id=collection_id, owner=request.user)
            collection.name = new_name
            collection.save()
            return JsonResponse({'status': 'success', 'new_name': new_name})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def delete_collection(request, collection_id):
    if request.method == 'POST':
        collection = get_object_or_404(Collection, id=collection_id, owner=request.user)
        collection.delete()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def create_collection(request):
    if request.method == 'POST':
        collection_name = request.POST.get('collection_name')
        if collection_name:
            collection = Collection.objects.create(name=collection_name, owner=request.user)
            return JsonResponse({'status': 'success', 'collection_id': collection.id, 'collection_name': collection.name})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def story_create(request):
    if request.method == 'POST':
        uploaded_files = request.FILES.getlist('files')
        if not uploaded_files:
            messages.error(request, 'Please select at least one image file.')
            return render(request, 'posts/story_create.html')
        
        if len(uploaded_files) > 10:
            messages.error(request, 'You can upload a maximum of 10 images per story.')
            return render(request, 'posts/story_create.html')
        
        all_valid = True
        for file in uploaded_files:
            if not file.content_type.startswith('image/'):
                messages.error(request, f'Unsupported file type: {file.name}. Only image files are allowed.')
                all_valid = False
                break

        if all_valid:
            for file in uploaded_files:
                story = Story(user=request.user, file=file, file_type=file.content_type.split('/')[0])
                story.save()
            messages.success(request, 'Stories created successfully!')
            return redirect('posts:feed')
        else:
            return render(request, 'posts/story_create.html')
    else:
        return render(request, 'posts/story_create.html')

@login_required
def story_view(request, user_id):
    twenty_four_hours_ago = timezone.now() - timedelta(hours=24)
    stories = Story.objects.filter(
        user_id=user_id,
        created_at__gte=twenty_four_hours_ago
    ).select_related('user', 'user__profile').order_by('created_at')

    print(f"DEBUG: story_view called for user_id: {user_id}, request.user: {request.user}")
    print(f"DEBUG: Stories found: {stories}")
    
    if not stories:
        return JsonResponse({'error': 'No stories found for this user.'}, status=404)

    seen_story_ids = set(StoryView.objects.filter(user=request.user, story__user_id=user_id).values_list('story_id', flat=True))
    print(f"DEBUG: Seen story IDs for request.user ({request.user.username}) and user_id ({user_id}): {seen_story_ids}")

    story_data = []
    for story in stories:
        viewers = StoryView.objects.filter(story=story).select_related('user__profile')
        is_owner = request.user == story.user
        
        story_data.append({
            'id': story.id,
            'file': story.file.url,
            'user__username': story.user.username,
            'user__profile__avatar': story.user.profile.avatar.url if story.user.profile.avatar else '',
            'is_owner': is_owner,
            'viewers_count': viewers.exclude(user=story.user).count(),
            'is_seen': story.id in seen_story_ids
        })
    print(f"DEBUG: Story data prepared: {story_data}")
        
    return JsonResponse({'stories': story_data, 'seen_story_ids': list(seen_story_ids)})

@login_required
def record_story_view(request, story_id):
    if request.method == 'POST':
        story = get_object_or_404(Story, id=story_id)
        # Only create a StoryView if the user viewing is not the story owner
        if request.user != story.user:
            story_view_obj, created = StoryView.objects.get_or_create(user=request.user, story=story)
            print(f"DEBUG: record_story_view: Story ID {story_id}, User {request.user.username}, Created: {created}, StoryView: {story_view_obj}")
        else:
            print(f"DEBUG: record_story_view: Story ID {story_id}, User {request.user.username} is owner, not recording view.")
        return JsonResponse({'success': True})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def story_delete(request, pk):
    story = get_object_or_404(Story, pk=pk, user=request.user)
    if request.method == 'POST':
        story.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def story_viewers(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    # Ensure only the story owner can see the viewers
    if request.user != story.user:
        return JsonResponse({'error': 'You do not have permission to view this story'}, status=403)

    viewers = StoryView.objects.filter(story=story).exclude(user=story.user).select_related('user__profile')
    viewer_data = []
    for view in viewers:
        viewer_data.append({
            'username': view.user.username,
            'avatar': view.user.profile.avatar.url if view.user.profile.avatar else '',
        })
    return JsonResponse({'viewers': viewer_data})
