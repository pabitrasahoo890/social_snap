# profiles/urls.py
from django.urls import path
from . import views

app_name = 'profiles'

urlpatterns = [
    path('search/', views.search_profiles, name='search'),
    path('notifications/', views.notifications, name='notifications'),
    path('request/<int:request_id>/approve/', views.approve_follow_request, name='approve_follow_request'),
    path('request/<int:request_id>/deny/', views.deny_follow_request, name='deny_follow_request'),
    path('delete_avatar/', views.delete_avatar, name='delete_avatar'),
    path('<str:username>/', views.profile_detail, name='detail'),
    path('<str:username>/edit/', views.profile_edit, name='edit'),
    path('<str:username>/follow/', views.follow_user, name='follow'),
    path('<str:username>/unfollow/', views.unfollow_user, name='unfollow'),
    path('<str:username>/<str:list_type>/', views.follow_list, name='follow_list'),
    path('<str:username>/send-request/', views.send_follow_request, name='send_follow_request'),
]