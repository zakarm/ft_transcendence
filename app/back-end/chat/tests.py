from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from authentication.tests import create_user
from dashboards.models import Friendship, Notification
from dashboards.tests import CHANNEL_LAYERS
from ft_transcendence.asgi import application

from .models import Messages


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class ChatTest(TransactionTestCase):
    def setUp(self):
        self.alice, self.bob, self.eve = map(create_user, ("alice", "bob", "eve"))
        self.friendship = Friendship.objects.create(
            user_from=self.alice, user_to=self.bob, is_accepted=True
        )

    async def open_chat(self, user, room="chat"):
        token = AccessToken.for_user(user)
        socket = WebsocketCommunicator(application, f"/ws/chat/{room}?token={token}")
        connected, _ = await socket.connect()
        self.assertTrue(connected)
        return socket

    async def test_message_reaches_only_the_two_friends(self):
        alice = await self.open_chat(self.alice)
        bob = await self.open_chat(self.bob)
        eve = await self.open_chat(self.eve, room="alice")
        await alice.send_json_to(
            {"message": " hello ", "sender": "eve", "receiver": "bob"}
        )
        for socket in (alice, bob):
            message = await socket.receive_json_from(timeout=5)
            self.assertEqual(message["message"], "hello")
            self.assertEqual(message["sender"], "alice")
            self.assertEqual(message["chat_id"], self.friendship.freindship_id)
        self.assertTrue(await eve.receive_nothing())
        self.assertEqual(await Notification.objects.filter(user=self.bob).acount(), 1)
        for socket in (alice, bob, eve):
            await socket.disconnect()

    async def test_strangers_and_blocked_friends_are_refused(self):
        eve = await self.open_chat(self.eve)
        for receiver in ("bob", "nobody"):
            await eve.send_json_to({"message": "hi", "receiver": receiver})
            self.assertIn("error", await eve.receive_json_from(timeout=5))
        await eve.disconnect()
        await Friendship.objects.aupdate(u_two_is_blocked_u_one=True)
        alice = await self.open_chat(self.alice)
        await alice.send_json_to({"message": "hi", "receiver": "bob"})
        self.assertIn("error", await alice.receive_json_from(timeout=5))
        await alice.disconnect()
        self.assertEqual(await Messages.objects.acount(), 0)

    async def test_bad_data_does_not_close_the_chat(self):
        alice = await self.open_chat(self.alice)
        await alice.send_to(text_data="not json")
        self.assertIn("error", await alice.receive_json_from(timeout=5))
        await alice.send_json_to({"message": "still here", "receiver": "bob"})
        self.assertEqual(
            (await alice.receive_json_from(timeout=5))["message"], "still here"
        )
        await alice.disconnect()

    async def test_sign_in_is_required(self):
        socket = WebsocketCommunicator(application, "/ws/chat/chat")
        connected, _ = await socket.connect()
        self.assertFalse(connected)

    def test_history_survives_the_end_of_a_friendship(self):
        client = APIClient()
        client.force_authenticate(self.alice)
        Messages.objects.create(
            user_one=self.alice,
            user_two=self.bob,
            message_content="hello",
            message_date=timezone.now(),
        )
        messages = client.get("/api/messages").data["messages"]
        self.assertEqual(messages[0]["chat_id"], self.friendship.freindship_id)
        self.friendship.delete()
        self.assertIsNone(client.get("/api/messages").data["messages"][0]["chat_id"])
