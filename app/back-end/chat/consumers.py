import json
from asgiref.sync import async_to_sync
from channels.generic.websocket import WebsocketConsumer
from authentication.models import User
from dashboards.models import Friendship
from dashboards.notify import notify
from django.db.models import Q
from .models import Messages
from django.conf import settings
from django.utils import timezone

class ChatConsumer(WebsocketConsumer):
    """Delivers private messages. Each user only ever joins their own group."""

    def connect(self):
        self.user = self.scope["user"]
        self.group_name = None
        if not self.user.is_authenticated:
            self.close()
            return
        self.group_name = f"chat_user_{self.user.id}"
        async_to_sync(self.channel_layer.group_add)(self.group_name, self.channel_name)
        self.accept()

    def disconnect(self, close_code):
        if self.group_name:
            async_to_sync(self.channel_layer.group_discard)(
                self.group_name, self.channel_name
            )

    def send_error(self, error):
        self.send(text_data=json.dumps({"error": error}))

    def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message = data["message"].strip()
            receiver_name = data["receiver"]
        except (ValueError, KeyError, TypeError, AttributeError):
            self.send_error("Invalid message.")
            return

        if not message:
            return
        if len(message) > 512:
            self.send_error("Message is too long.")
            return

        # The sender is always the signed-in user, never what the client claims.
        sender = User.objects.get(id=self.user.id)
        receiver = User.objects.filter(username=receiver_name).first()
        friendship = Friendship.objects.filter(
            Q(user_from=sender, user_to=receiver)
            | Q(user_from=receiver, user_to=sender),
            is_accepted=True,
        ).first() if receiver else None
        if not friendship:
            self.send_error("You are not friends with this user.")
            return
        if friendship.u_one_is_blocked_u_two or friendship.u_two_is_blocked_u_one:
            self.send_error("This conversation is blocked.")
            return

        saved = Messages.objects.create(
            user_one=sender,
            user_two=receiver,
            message_content=message,
            message_date=timezone.now(),
        )
        preview = message[:20] + "..." if len(message) > 20 else message
        notify(
            receiver,
            title="New message",
            message=f"A new message from {sender.username}: {preview}",
            image_url=sender.image_url or User.dft_img,
            link=f"{settings.FRONTEND_HOST}/friends?username={sender.username}",
            is_chat_notif=True,
            action_by=sender.username,
            # The message itself shows up on the chat page.
            shown={},
        )

        event = {
            "type": "chat.message",
            "message_id": saved.messages_id,
            "chat_id": friendship.freindship_id,
            "message": message,
            "sender": sender.username,
            "receiver": receiver.username,
            "timestamp": saved.message_date.isoformat(),
        }
        for user in (sender, receiver):
            async_to_sync(self.channel_layer.group_send)(f"chat_user_{user.id}", event)

    def chat_message(self, event):
        payload = {key: value for key, value in event.items() if key != "type"}
        self.send(text_data=json.dumps(payload))
