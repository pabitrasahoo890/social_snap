import json
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import User
from .models import Conversation, Message, UserPresence
from channels.db import database_sync_to_async
from django.utils import timezone
from datetime import timedelta
from django.db.models import Count, Q

class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return

        self.user_group_name = f'user_{self.user.id}'

        await self.channel_layer.group_add(
            self.user_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.user_group_name,
            self.channel_name
        )

    async def unread_count_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'unread_count_update',
            'total_unread_count': event['total_unread_count'],
            'unread_counts_per_conversation': event['unread_counts_per_conversation']
        }))

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return

        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'
        self.user_group_name = f'user_{self.user.id}'

        is_participant = await self.is_user_participant(self.user, self.conversation_id)
        if not is_participant:
            await self.close()
            return

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.channel_layer.group_add(
            self.user_group_name,
            self.channel_name
        )

        await self.accept()
        await self.send_unread_count_update(self.user)
        await self.update_user_presence(True)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        await self.channel_layer.group_discard(
            self.user_group_name,
            self.channel_name
        )
        await self.update_user_presence(False)

    async def send_unread_count_update(self, user):
        unread_count_data = await self.get_unread_count_data(user)
        user_group_name = f'user_{user.id}'
        await self.channel_layer.group_send(
            user_group_name,
            {
                'type': 'unread_count_update',
                'total_unread_count': unread_count_data['total_unread_count'],
                'unread_counts_per_conversation': unread_count_data['unread_counts_per_conversation']
            }
        )

    async def unread_count_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'unread_count_update',
            'total_unread_count': event['total_unread_count'],
            'unread_counts_per_conversation': event['unread_counts_per_conversation']
        }))

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')

        if message_type == 'typing':
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'typing',
                    'sender': self.user.username
                }
            )
        elif message_type == 'stop_typing':
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'stop_typing',
                    'sender': self.user.username
                }
            )
        elif message_type == 'chat_message':
            message_text = data.get('message')
            file_url = data.get('file_url')
            file_type = data.get('file_type')
            temp_id = data.get('temp_id')
            original_message_id = data.get('original_message_id')

            message = await self.save_message(
                sender=self.user,
                conversation_id=self.conversation_id,
                text=message_text,
                file_url=file_url,
                file_type=file_type,
                original_message_id=original_message_id
            )

            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'conversation_id': self.conversation_id,
                    'message': message.text,
                    'sender': self.user.username,
                    'created_at': message.created_at.strftime('%b %d, %I:%M %p'),
                    'message_id': message.id,
                    'temp_id': temp_id,
                    'file_url': message.file.url if message.file else None,
                    'file_type': message.file_type,
                    'is_edited': message.is_edited,
                    'is_deleted': message.is_deleted,
                    'is_read': message.is_read,
                    'original_message_id': message.original_message.id if message.original_message else None,
                    'original_message_text': message.original_message.text if message.original_message else None,
                }
            )
            other_participant = await self.get_other_participant(self.user, self.conversation_id)
            if other_participant:
                await self.send_unread_count_update(other_participant)

            await self.send_unread_count_update(self.user)

            participants = await self.get_participants(self.conversation_id)
            for participant in participants:
                await self.channel_layer.group_send(
                    f'user_{participant.id}',
                    {
                        'type': 'last_message_update',
                        'conversation_id': self.conversation_id,
                        'message': message.text if message.text else 'File',
                        'sender': self.user.username,
                        'created_at': message.created_at.strftime('%b %d, %I:%M %p')
                    }
                )
        elif message_type == 'read_messages':
            await self.mark_messages_as_read()
        elif message_type == 'edit_message':
            message_id = data['message_id']
            new_text = data['new_text']
            edited_at = await self.edit_message(message_id, new_text)
            if edited_at:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'message_edited',
                        'message_id': message_id,
                        'new_text': new_text,
                        'edited_at': edited_at,
                        'sender': self.user.username
                    }
                )
        elif message_type == 'delete_message':
            message_id = data['message_id']
            await self.delete_message(message_id)
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'message_deleted',
                    'message_id': message_id,
                    'sender': self.user.username
                }
            )
        elif message_type == 'forward_message':
            message_id = data['message_id']
            target_conversation_id = data['target_conversation_id']
            await self.forward_message(message_id, target_conversation_id)

    async def typing(self, event):
        if event['sender'] != self.user.username:
            await self.send(text_data=json.dumps({
                'type': 'typing',
                'sender': event['sender']
            }))

    async def stop_typing(self, event):
        if event['sender'] != self.user.username:
            await self.send(text_data=json.dumps({
                'type': 'stop_typing',
                'sender': event['sender']
            }))

    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event))

    async def message_edited(self, event):
        await self.send(text_data=json.dumps(event))

    async def message_deleted(self, event):
        await self.send(text_data=json.dumps(event))

    async def last_message_update(self, event):
        await self.send(text_data=json.dumps(event))

    async def user_presence_update(self, event):
        await self.send(text_data=json.dumps(event))

    async def messages_read(self, event):
        await self.send(text_data=json.dumps(event))

    @database_sync_to_async
    def is_user_participant(self, user, conversation_id):
        try:
            conversation = Conversation.objects.get(id=conversation_id)
            return user in conversation.participants.all()
        except Conversation.DoesNotExist:
            return False

    @database_sync_to_async
    def save_message(self, sender, conversation_id, text, file_url, file_type, original_message_id):
        conversation = Conversation.objects.get(id=conversation_id)
        original_message = None
        if original_message_id:
            original_message = Message.objects.get(id=original_message_id)

        message = Message.objects.create(
            conversation=conversation,
            sender=sender,
            text=text,
            file=file_url,
            file_type=file_type,
            original_message=original_message
        )
        return message

    @database_sync_to_async
    def _mark_messages_as_read_in_db(self, conversation_id, user):
        messages_to_update = Message.objects.filter(conversation_id=conversation_id, is_read=False).exclude(sender=user)
        updated_ids = list(messages_to_update.values_list('id', flat=True))
        messages_to_update.update(is_read=True)
        return updated_ids

    async def mark_messages_as_read(self):
        updated_message_ids = await self._mark_messages_as_read_in_db(self.conversation_id, self.user)
        if updated_message_ids:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'messages_read',
                    'message_ids': updated_message_ids,
                    'sender_id': self.user.id
                }
            )
        other_participant = await self.get_other_participant(self.user, self.conversation_id)
        if other_participant:
            await self.send_unread_count_update(other_participant)
        await self.send_unread_count_update(self.user)

    @database_sync_to_async
    def edit_message(self, message_id, new_text):
        try:
            message = Message.objects.get(id=message_id, sender=self.user, is_deleted=False)
            time_limit = timezone.now() - timedelta(minutes=10)
            if message.created_at < time_limit:
                return None

            message.text = new_text
            message.is_edited = True
            message.edited_at = timezone.now()
            message.save()
            return message.edited_at.strftime('%b %d, %I:%M %p')
        except Message.DoesNotExist:
            return None

    @database_sync_to_async
    def delete_message(self, message_id):
        try:
            message = Message.objects.get(id=message_id, sender=self.user)
            message.is_deleted = True
            message.text = "This message was deleted."
            message.file = None
            message.file_type = None
            message.deleted_by = self.user
            message.save()
            return True
        except Message.DoesNotExist:
            return False

    @database_sync_to_async
    def forward_message(self, message_id, target_conversation_id):
        try:
            original_message = Message.objects.get(id=message_id)
            target_conversation = Conversation.objects.get(id=target_conversation_id)

            new_message = Message.objects.create(
                conversation=target_conversation,
                sender=self.user,
                text=original_message.text,
                file=original_message.file,
                file_type=original_message.file_type,
                original_message=original_message
            )
            return new_message
        except (Message.DoesNotExist, Conversation.DoesNotExist):
            return None

    @database_sync_to_async
    def get_unread_count_data(self, user):
        unread_counts = Message.objects.filter(
            conversation__participants=user, is_read=False
        ).exclude(sender=user).values('conversation').annotate(count=Count('id'))
        
        unread_counts_per_conversation = {
            item['conversation']: item['count'] for item in unread_counts
        }
        
        total_unread_count = sum(unread_counts_per_conversation.values())
        
        return {
            'total_unread_count': total_unread_count,
            'unread_counts_per_conversation': unread_counts_per_conversation
        }

    @database_sync_to_async
    def get_other_participant(self, current_user, conversation_id):
        conversation = Conversation.objects.get(id=conversation_id)
        return conversation.participants.exclude(id=current_user.id).first()

    @database_sync_to_async
    def get_participants(self, conversation_id):
        conversation = Conversation.objects.get(id=conversation_id)
        return list(conversation.participants.all())

    @database_sync_to_async
    def update_user_presence(self, is_online):
        user_presence, created = UserPresence.objects.get_or_create(user=self.user)
        user_presence.is_online = is_online
        user_presence.last_seen = timezone.now()
        user_presence.save()

        # Notify all subscribed clients about presence change
        self.channel_layer.group_send(
            "presence_group",
            {
                'type': 'user_presence_update',
                'user_id': self.user.id,
                'is_online': is_online,
                'last_seen': user_presence.last_seen.isoformat() if not is_online else None,
            }
        )

class PresenceConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return

        self.user_presence_group = f"presence_{self.user.id}"
        await self.channel_layer.group_add(
            "presence_group",
            self.channel_name
        )
        await self.channel_layer.group_add(
            self.user_presence_group,
            self.channel_name
        )

        await self.accept()
        await self.update_user_presence(True)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            "presence_group",
            self.channel_name
        )
        await self.channel_layer.group_discard(
            self.user_presence_group,
            self.channel_name
        )
        await self.update_user_presence(False)

    async def receive(self, text_data):
        data = json.loads(text_data)
        if data['type'] == 'subscribe_presence':
            user_ids = data['user_ids']
            for user_id in user_ids:
                await self.channel_layer.group_add(
                    f"presence_{user_id}",
                    self.channel_name
                )
        elif data['type'] == 'unsubscribe_presence':
            user_ids = data['user_ids']
            for user_id in user_ids:
                await self.channel_layer.group_discard(
                    f"presence_{user_id}",
                    self.channel_name
                )

    @database_sync_to_async
    def update_user_presence(self, is_online):
        user_presence, created = UserPresence.objects.get_or_create(user=self.user)
        user_presence.is_online = is_online
        user_presence.last_seen = timezone.now()
        user_presence.save()

        self.channel_layer.group_send(
            "presence_group",
            {
                'type': 'user_presence_update',
                'user_id': self.user.id,
                'is_online': is_online,
                'last_seen': user_presence.last_seen.isoformat() if not is_online else None,
            }
        )

    async def user_presence_update(self, event):
        await self.send(text_data=json.dumps(event))
