from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    path('', views.conversation_list, name='conversation_list'),
    path('<int:conversation_id>/', views.chat_messages, name='chat_messages'),
    path('start/<str:username>/', views.start_chat, name='start_chat'),
    path('search_messages/<int:conversation_id>/', views.search_messages, name='search_messages'),
    path('upload_file/', views.upload_file, name='upload_file'),
]