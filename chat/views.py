from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Max, Count, Q, Subquery, OuterRef
from django.http import JsonResponse, HttpResponseForbidden
from django.core.files.base import ContentFile
from django.conf import settings
import logging

import os
from PIL import Image # Import Pillow
import io

from .models import Conversation, Message, UserPresence

import logging

# Get an instance of a logger
logger = logging.getLogger(__name__)

@login_required
def chat_messages(request, conversation_id):
    logger.info(f"Entering chat_messages view for conversation_id: {conversation_id}")
    try:
        conversation = get_object_or_404(Conversation, id=conversation_id)
        logger.info(f"Successfully fetched conversation: {conversation.id}")

        if request.user not in conversation.participants.all():
            logger.warning(f"User {request.user.username} is not a participant in conversation {conversation.id}")
            return HttpResponseForbidden()

        # Mark messages as read
        unread_messages = conversation.messages.filter(is_read=False).exclude(sender=request.user)
        logger.info(f"Found {unread_messages.count()} unread messages to mark as read.")
        unread_messages.update(is_read=True)

        messages_qs = conversation.messages.filter(is_deleted=False).order_by('-created_at')
        paginator = Paginator(messages_qs, 20) # Show 20 messages per page
        page_number = request.GET.get('page')
        messages_page = paginator.get_page(page_number)

        logger.info(f"Fetched {len(messages_page)} messages for the conversation.")

        other_participant = conversation.participants.exclude(id=request.user.id).first()
        logger.info(f"Other participant: {other_participant.username if other_participant else 'None'}")

        other_participant_presence = None
        if other_participant:
            try:
                other_participant_presence = UserPresence.objects.get(user=other_participant)
                logger.info(f"Successfully fetched presence for {other_participant.username}: {'Online' if other_participant_presence.is_online else 'Offline'}")
            except UserPresence.DoesNotExist:
                logger.warning(f"UserPresence not found for {other_participant.username}")
                pass # UserPresence will be created on first connection

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return render(request, 'chat/message_list.html', {'messages': messages_page})

        context = {
            'conversation': conversation,
            'messages': messages_page,
            'other_participant': other_participant,
            'other_participant_presence': other_participant_presence,
            'request_user': request.user
        }
        logger.info("Rendering chat_messages.html")
        return render(request, 'chat/chat_messages.html', context)
    except Exception as e:
        logger.error(f"An error occurred in chat_messages view: {e}", exc_info=True)
        # Optionally, return a specific error response
        return JsonResponse({'error': 'An internal server error occurred.'}, status=500)


from django.core.paginator import Paginator

@login_required
def conversation_list(request):
    if request.GET.get('for_forwarding'):
        conversations = request.user.conversations.all().prefetch_related('participants')
        conversation_list = []
        for conv in conversations:
            other_participant = conv.participants.exclude(id=request.user.id).first()
            conversation_list.append({
                'id': conv.id,
                'other_participant': {
                    'username': other_participant.username,
                    'avatar': other_participant.profile.avatar.url
                }
            })
        return JsonResponse({'conversations': conversation_list})

    conversations_qs = request.user.conversations.all().annotate(
        unread_count=Count('messages', filter=Q(messages__is_read=False) & ~Q(messages__sender=request.user))
    ).select_related('last_message__sender').prefetch_related('participants').order_by('-last_message__created_at')

    paginator = Paginator(conversations_qs, 15)
    page_number = request.GET.get('page')
    conversations_page = paginator.get_page(page_number)

    for conv in conversations_page:
        conv.other_participant = conv.participants.exclude(id=request.user.id).first()
        if conv.other_participant:
            try:
                conv.other_participant_presence = UserPresence.objects.get(user=conv.other_participant)
            except UserPresence.DoesNotExist:
                conv.other_participant_presence = None

    users_in_conversations = User.objects.filter(conversations__in=conversations_qs).distinct()
    other_users = User.objects.exclude(Q(id__in=users_in_conversations) | Q(id=request.user.id))

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(request, 'chat/conversation_list_partial.html', {'conversations': conversations_page})

    context = {
        'conversations': conversations_page,
        'other_users': other_users
    }
    return render(request, 'chat/chat.html', context)

@login_required
def start_chat(request, username):
    other_user = get_object_or_404(User, username=username)
    if request.user == other_user:
        return redirect(reverse('chat:conversation_list'))

    with transaction.atomic():
        conversation = Conversation.objects.filter(
            participants=request.user
        ).filter(
            participants=other_user
        ).annotate(
            p_count=Count('participants')
        ).filter(
            p_count=2
        ).first()

        if not conversation:
            conversation = Conversation.objects.create()
            conversation.participants.add(request.user, other_user)

    return redirect(reverse('chat:chat_messages', kwargs={'conversation_id': conversation.id}))

@login_required
def search_messages(request, conversation_id=None):
    query = request.GET.get('q', '')
    media_type = request.GET.get('media_type', '')
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')

    messages = Message.objects.filter(conversation__participants=request.user, is_deleted=False)

    if conversation_id:
        messages = messages.filter(conversation__id=conversation_id)

    if query:
        messages = messages.filter(text__icontains=query)

    if media_type:
        messages = messages.filter(file_type=media_type)

    if start_date_str:
        messages = messages.filter(created_at__gte=start_date_str)

    if end_date_str:
        messages = messages.filter(created_at__lte=end_date_str)

    messages = messages.order_by('-created_at')

    results = []
    for message in messages:
        text = message.text
        if query:
            text = text.replace(query, f'<span class="highlight">{query}</span>')

        results.append({
            'id': message.id,
            'sender': message.sender.username,
            'text': text,
            'created_at': message.created_at.strftime('%b %d, %I:%M %p'),
            'file_url': message.file.url if message.file else None,
            'file_type': message.file_type,
            'conversation_id': message.conversation.id,
            'conversation_name': message.conversation.get_room_name(),
        })
    
    return JsonResponse({'messages': results})

from .tasks import optimize_image

@login_required
def upload_file(request):
    if request.method == 'POST' and request.FILES.get('file'):
        uploaded_file = request.FILES['file']
        file_type = 'document'

        # Save the original file first
        from django.core.files.storage import FileSystemStorage
        fs = FileSystemStorage()
        filename = fs.save(uploaded_file.name, uploaded_file)
        file_path = fs.path(filename)

        # Determine file type and handle images
        if uploaded_file.content_type.startswith('image'):
            file_type = 'image'
            optimize_image.delay(file_path, uploaded_file.name)
        elif uploaded_file.content_type.startswith('video'):
            file_type = 'video'
        elif uploaded_file.name.lower().endswith(('.gif')):
            file_type = 'gif'

        file_url = fs.url(filename)

        return JsonResponse({'file_url': file_url, 'file_type': file_type})
    return JsonResponse({'error': 'No file uploaded or invalid request.'}, status=400)