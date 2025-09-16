# posts/urls.py

from django.urls import path
from posts import views

app_name = 'posts'  # Namespace for URL names

urlpatterns = [
    # Main feed (homepage)
    path('feed/', views.feed, name='feed'),
    
    # Post detail page
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    
    # Create new post
    path('post/create/', views.post_create, name='post_create'),
    
    # Edit post
    path('post/<int:pk>/edit/', views.post_edit, name='edit'),
    
    # Delete post
    path('post/<int:pk>/delete/', views.post_delete, name='delete'),
    
    # Like/Unlike post (AJAX)
    path('post/<int:pk>/like/', views.post_like, name='like'),
    
    # Add comment (AJAX)
    path('post/<int:pk>/comment/', views.add_comment, name='add_comment'),
    
    # Delete comment (AJAX)
    path('comment/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
    
    # Share post
    path('post/<int:pk>/share/', views.post_share, name='share'),
    
    # Explore page
    path('explore/', views.explore, name='explore'),
    
    # Search
    path('search/', views.search, name='search'),

    # Hashtag posts
    path('hashtag/<str:hashtag_name>/', views.hashtag_posts, name='hashtag_posts'),

    # Saved posts
    path('saved/', views.saved_posts, name='saved_posts'),
    path('api/post/<int:post_id>/collections/', views.get_user_collections_for_post, name='get_user_collections_for_post'),
    path('api/post/<int:post_id>/save/', views.save_post_to_collections, name='save_post_to_collections'),
    path('api/post/<int:post_id>/unsave/', views.unsave_post, name='unsave_post'),
    path('api/post/<int:post_id>/unsave_from_collection/<int:collection_id>/', views.unsave_post_from_collection, name='unsave_post_from_collection'),
    path('api/collections/create/', views.create_collection_and_save, name='create_collection_and_save'),
    path('api/collection/<int:collection_id>/rename/', views.rename_collection, name='rename_collection'),
    path('api/collection/<int:collection_id>/delete/', views.delete_collection, name='delete_collection'),
    path('api/collection/create/', views.create_collection, name='create_collection'),

    # Stories
    path('story/create/', views.story_create, name='story_create'),
    path('story/<int:user_id>/', views.story_view, name='story_view'),
    path('story/record_view/<int:story_id>/', views.record_story_view, name='record_story_view'),
    path('story/<int:pk>/delete/', views.story_delete, name='story_delete'),
    path('story/<int:story_id>/viewers/', views.story_viewers, name='story_viewers'),
]
