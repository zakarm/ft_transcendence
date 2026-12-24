import asyncio
from unittest import mock

from channels.testing import WebsocketCommunicator

from authentication.models import User
from authentication.tests import create_user
from ft_transcendence.asgi import application
from game.engine import registry
from game.models import GameTable, Match
from game.tests import GameTestCase, real_sleep

slowly = mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0.002))


class GuestTest(GameTestCase):
    async def play(self, query=""):
        socket = WebsocketCommunicator(application, f"/ws/pingpong/guest/?{query}")
        connected, _ = await socket.connect(timeout=5)
        self.assertTrue(connected)
        return socket

    async def wait_until_empty(self):
        for _ in range(200):
            if not registry.matches:
                return
            await real_sleep(0.01)
        self.fail("The match of a guest is still running")

    async def test_a_guest_plays_a_full_match_and_leaves_no_trace(self):
        guest = await self.play("level=hard&style=arcade&arena=skyline&characters=brakk,nulla")
        ack = await self.wait_for(guest, "connection_ack")
        self.assertEqual((ack["index"], ack["mode"], ack["User"]), (1, "computer", None))
        self.assertEqual(ack["table_color"], "#161625")
        opponents = await self.wait_for(guest, "opponents")
        self.assertEqual(opponents["characters"], ["brakk", "nulla"])
        self.assertEqual(opponents["user2_username"], "Computer")
        await guest.send_json_to({"action": "paddle_move", "speed": 0.1})
        while not (await self.wait_for(guest, "update"))["paddles"][1]:
            pass
        end = await self.wait_for(guest, "end_game")
        self.assertIn(end["winner_seat"], (1, 2))
        self.assertIsNone(end["record_id"])
        await guest.disconnect()
        await self.wait_until_empty()
        self.assertEqual(registry.results, {})
        for model in (Match, GameTable, User):
            self.assertEqual(await model.objects.acount(), 0)

    async def test_wrong_wishes_are_ignored(self):
        guest = await self.play("level=godlike&style=x&arena=moon&characters=nobody")
        opponents = await self.wait_for(guest, "opponents")
        self.assertEqual(opponents["style"], "arcade")
        self.assertNotIn(None, opponents["characters"])
        await guest.disconnect()

    @slowly
    async def test_leaving_ends_the_match_also_while_it_is_paused(self):
        guest = await self.play()
        await self.wait_for(guest, "update")
        await guest.disconnect()
        await self.wait_until_empty()

        guest = await self.play()
        await self.wait_for(guest, "update")
        await guest.send_json_to({"action": "pause"})
        await self.wait_for(guest, "pause")
        await guest.disconnect()
        await self.wait_until_empty()

    @slowly
    async def test_nobody_else_can_enter_the_match(self):
        user = await asyncio.to_thread(create_user, "eve")
        guest = await self.play()
        match_id = (await self.wait_for(guest, "connection_ack"))["Room_name"]
        eve = await self.open(user, f"match/{match_id}/")
        await self.wait_for(eve, "error")
        await guest.disconnect()

    @slowly
    async def test_guests_leave_room_for_players(self):
        with mock.patch("guests.matches.GUEST_LIMIT", 2):
            guests = [await self.play() for _ in range(3)]
            for guest in guests[:2]:
                await self.wait_for(guest, "connection_ack")
            await self.wait_for(guests[2], "full")
            await guests[0].disconnect()
            for _ in range(200):
                if len(registry.matches) == 1:
                    break
                await real_sleep(0.01)
            again = await self.play()
            await self.wait_for(again, "connection_ack")
            for guest in (guests[1], again):
                await guest.disconnect()
        await self.wait_until_empty()

    @slowly
    async def test_guests_wait_while_half_of_the_server_is_taken(self):
        with (
            mock.patch.object(registry, "MATCH_LIMIT", 4),
            mock.patch.object(registry, "count_running", return_value=2),
        ):
            guest = await self.play()
            await self.wait_for(guest, "full")
        self.assertEqual(registry.matches, {})
