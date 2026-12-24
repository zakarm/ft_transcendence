import asyncio
import json
from datetime import timedelta
from unittest import mock

import pyotp
from channels.db import database_sync_to_async
from channels.layers import channel_layers, get_channel_layer
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from authentication.confirmation import LOCKED_MESSAGE, MAX_FAILURES
from authentication.models import User
from authentication.tests import PASSWORD, create_user
from dashboards.models import Friendship, Notification
from dashboards.tests import CHANNEL_LAYERS, add_match
from ft_transcendence.asgi import application

from . import Tournament
from .achievements import award_match, get_win_streak
from .engine import registry
from .engine.live import MODES
from .invitations import announce_tournament_match, invite
from .models import (
    Achievements,
    GameTable,
    Match,
    Tournaments,
    Tournamentsmatches,
    UserAchievements,
)

real_sleep = asyncio.sleep


async def fast_sleep(delay, *args):
    """Play at high speed: a countdown second lasts two milliseconds."""
    await real_sleep(delay / 500, *args)


class SettingsTest(APITestCase):
    def setUp(self):
        self.user = create_user("player")
        self.client.force_authenticate(self.user)

    def save(self, expected=200, **data):
        response = self.client.put("/api/game-settings", data, format="json")
        self.assertEqual(response.status_code, expected, response.data)
        self.user.refresh_from_db()
        return response.data

    def test_changes_are_saved(self):
        self.save(quote="Hi", country="Morocco", city="Rabat", ball_color="#00ff00")
        data = self.client.get("/api/game-settings").data
        self.assertEqual(
            (data["quote"], data["country"], data["city"], data["ball_color"]),
            ("Hi", "Morocco", "Rabat", "#00ff00"),
        )
        self.save(country="France")
        self.assertEqual(self.user.location, "France")
        self.assertEqual(GameTable.objects.count(), 1)

    def test_new_password_is_saved(self):
        self.save(new_password="Another-passw0rd", current_password=PASSWORD)
        self.assertTrue(self.user.check_password("Another-passw0rd"))
        self.save(400, new_password="12345678", current_password="Another-passw0rd")
        self.assertTrue(self.user.check_password("Another-passw0rd"))

    def test_changes_to_the_sign_in_need_the_password(self):
        for change in ({"new_password": "Another-passw0rd"}, {"email": "new@example.com"}):
            with self.subTest(change=change):
                self.assertIn("current_password", self.save(400, **change))
                self.save(400, **change, current_password="wrong")
        self.assertTrue(self.user.check_password(PASSWORD))
        self.assertEqual(self.user.email, "player@example.com")
        # The settings page also sends values that did not change.
        self.save(email="player@example.com", quote="Hi")
        self.save(email="new@example.com", current_password=PASSWORD)

    def test_with_2fa_changes_to_the_sign_in_need_a_code(self):
        self.user.two_fa_secret_key = pyotp.random_base32()
        self.user.is_2fa_enabled = True
        self.user.save()
        code = pyotp.TOTP(self.user.two_fa_secret_key).now()
        self.assertIn("otp", self.save(400, is_2fa_enabled=False))
        self.save(400, is_2fa_enabled=False, current_password=PASSWORD)
        self.save(400, new_password="Another-passw0rd", current_password=PASSWORD)
        self.assertTrue(self.user.is_2fa_enabled)
        self.save(is_2fa_enabled=False, otp=code)
        self.assertFalse(self.user.is_2fa_enabled)

    def test_turning_2fa_on_does_not_replace_the_password(self):
        self.client.post("/api/control-2fa")
        self.user.refresh_from_db()
        self.assertIn("current_password", self.save(400, is_2fa_enabled=True))
        self.assertFalse(self.user.is_2fa_enabled)
        self.save(is_2fa_enabled=True, current_password=PASSWORD)
        self.assertTrue(self.user.is_2fa_enabled)

    def test_an_account_without_a_password_can_change_its_email(self):
        self.user.set_unusable_password()
        self.user.save()
        self.save(email="new@example.com")
        self.user.password = None
        self.user.save()
        self.save(email="newer@example.com")

    def test_an_account_without_a_password_can_use_2fa(self):
        self.user.set_unusable_password()
        self.user.is_local = False
        self.user.save()
        self.client.post("/api/control-2fa")
        self.user.refresh_from_db()
        self.save(is_2fa_enabled=True)
        self.assertTrue(self.user.is_2fa_enabled)
        self.assertIn("otp", self.save(400, is_2fa_enabled=False))
        self.save(is_2fa_enabled=False, otp=pyotp.TOTP(self.user.two_fa_secret_key).now())
        self.assertFalse(self.user.is_2fa_enabled)

    def test_guessing_the_password_in_settings_is_limited(self):
        for _ in range(MAX_FAILURES):
            self.save(400, email="new@example.com", current_password="wrong")
        data = self.save(400, email="new@example.com", current_password=PASSWORD)
        self.assertEqual(data["error"], [LOCKED_MESSAGE])

    def test_other_changes_keep_the_password(self):
        self.save(quote="Hi")
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_wrong_values_are_refused(self):
        create_user("taken")
        for field, value in {
            "username": "taken",
            "display_name": "taken",
            "email": "taken@example.com",
            "ball_color": "green",
            "game_difficulty": 9,
            "current_table_view": "1,2",
            "city": "<b>",
            "is_2fa_enabled": True,
        }.items():
            with self.subTest(field=field):
                self.assertIn(field, self.save(400, **{field: value}))

    def test_tournaments_belong_to_their_creator(self):
        data = {"tournament_name": "cup", "game_difficulty": 1, "tournament_image": ""}
        url = "/api/create-tournament"
        self.assertEqual(self.client.post(url, data).status_code, 201)
        self.assertEqual(self.client.post(url, data).status_code, 400)
        mine = self.client.get("/api/tournaments").data["my_tournaments"]
        self.assertEqual([cup["style"] for cup in mine], ["arcade"])
        classic = {**data, "tournament_name": "old school", "style": "classic"}
        self.assertEqual(self.client.post(url, classic).status_code, 201)
        mine = self.client.get("/api/tournaments").data["my_tournaments"]
        self.assertEqual({cup["style"] for cup in mine}, {"arcade", "classic"})
        self.client.force_authenticate(create_user("other"))
        data = self.client.get("/api/tournaments").data
        self.assertEqual(data["my_tournaments"], [])
        self.assertEqual(len(data["all_tournaments"]), 2)

    def test_a_new_user_has_no_achievements(self):
        data = self.client.get("/api/achievements").data
        self.assertEqual(set(data["match"].values()), {False})
        self.assertEqual({item["unlocked"] for item in data["achievements"]}, {False})


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class AchievementsTest(APITestCase):
    def setUp(self):
        self.alice, self.bob = create_user("alice"), create_user("bob")

    def names(self, user):
        return set(
            UserAchievements.objects.filter(user=user).values_list(
                "achievement__achievement_name", flat=True
            )
        )

    def test_the_winner_is_told_once(self):
        for _ in range(2):
            award_match(add_match(self.bob, self.alice, 3, 7))
        self.assertEqual(self.names(self.alice), {"first_win"})
        self.assertEqual(self.names(self.bob), set())
        notification = Notification.objects.get()
        self.assertEqual(notification.user, self.alice)
        self.assertEqual(notification.message, "First blood")

    def test_a_clean_and_fast_win(self):
        award_match(add_match(self.alice, self.bob, 7, 0, minutes=4))
        self.assertNotIn("speedy", self.names(self.alice))
        award_match(add_match(self.alice, self.bob, 7, 0, minutes=2))
        self.assertIn("speedy", self.names(self.alice))

    def test_tournament_rounds(self):
        award_match(add_match(self.alice, self.bob, 7, 5, minutes=2), "quarter_final", 2)
        self.assertEqual(self.names(self.alice), {"first_win", "early"})
        award_match(add_match(self.alice, self.bob, 7, 5, minutes=6), "final", 2)
        self.assertEqual(
            self.names(self.alice), {"first_win", "early", "champion", "unstoppable"}
        )

    def test_a_loss_ends_the_streak(self):
        now = timezone.now()
        for day in range(12):
            match = add_match(
                self.alice, self.bob, 7, 1, start=now + timedelta(days=day)
            )
        self.assertEqual(get_win_streak(self.alice), 10)
        award_match(match)
        self.assertIn("king", self.names(self.alice))
        add_match(self.bob, self.alice, 7, 1, start=now + timedelta(days=20))
        self.assertEqual(get_win_streak(self.alice), 0)

    def test_progress_is_shown_and_stops_at_the_target(self):
        for _ in range(3):
            add_match(self.alice, self.bob, 7, 1)
        self.client.force_authenticate(self.alice)
        items = {
            item["name"]: item
            for item in self.client.get("/api/achievements").data["achievements"]
        }
        self.assertEqual((items["win20"]["value"], items["win20"]["target"]), (3, 20))
        self.assertEqual((items["rally"]["value"], items["rally"]["target"]), (3, 500))
        self.assertIsNone(items["speedy"]["target"])

    def test_older_players_get_what_they_already_reached(self):
        for _ in range(20):
            add_match(self.alice, self.bob, 7, 1)
        self.client.force_authenticate(self.alice)
        self.client.get("/api/achievements")
        self.assertEqual(self.names(self.alice), {"first_win", "win20", "king"})


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class GameTestCase(TransactionTestCase):
    def setUp(self):
        for name in ("early", "unstoppable", "front", "speedy", "win20", "king"):
            Achievements.objects.create(achievement_name=name, achievement_type="match")
        for live in (registry.matches, registry.results, Tournament.tournaments):
            live.clear()
            self.addCleanup(live.clear)
        for patcher in (
            mock.patch("asyncio.sleep", fast_sleep),
            # The game itself runs as fast as the computer can.
            mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0)),
            # Most tests start at the match. LobbyTest is about the steps before it.
            mock.patch.object(MODES["online"], "accept_seconds", 0),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    async def open(self, user, path, query=""):
        token = AccessToken.for_user(user)
        socket = WebsocketCommunicator(
            application, f"/ws/pingpong/{path}?token={token}{query}"
        )
        connected, _ = await socket.connect(timeout=5)
        self.assertTrue(connected)
        return socket

    async def wait_for(self, socket, action):
        while True:
            message = (await socket.receive_json_from(timeout=20))["message"]
            if message["action"] == action:
                return message


class MatchTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob, self.eve = map(create_user, ("alice", "bob", "eve"))

    async def test_a_full_match(self):
        alice = await self.open(self.alice, "")
        bob = await self.open(self.bob, "")
        self.assertEqual((await self.wait_for(alice, "connection_ack"))["index"], 1)
        self.assertEqual((await self.wait_for(bob, "connection_ack"))["index"], 2)
        await self.wait_for(alice, "start_game")
        await alice.send_json_to({"action": "paddle_move", "speed": 0.1})
        while not (update := await self.wait_for(bob, "update"))["paddles"][1]:
            pass
        self.assertEqual(update["paddles"][0], 0)
        ends = [await self.wait_for(player, "end_game") for player in (alice, bob)]
        self.assertEqual({end["status"] for end in ends}, {"winner", "loser"})
        await real_sleep(0.3)
        match = await Match.objects.select_related("user_one", "user_two").aget()
        self.assertEqual(max(match.score_user_one, match.score_user_two), 7)
        self.assertEqual(match.get_winner().id, ends[0]["winner"])
        self.assertEqual(await User.objects.filter(rank__in=(1, 2)).acount(), 2)
        self.assertEqual(registry.matches, {})
        winner = await UserAchievements.objects.select_related("user").aget(
            achievement__achievement_name="first_win"
        )
        self.assertEqual(winner.user.id, ends[0]["winner"])
        await alice.disconnect()
        await bob.disconnect()

    async def test_players_never_receive_an_email_address(self):
        alice, bob = await self.open(self.alice, ""), await self.open(self.bob, "")
        received = []
        while not received or received[-1]["message"]["action"] != "end_game":
            received.append(await alice.receive_json_from(timeout=20))
        self.assertNotIn("@example.com", json.dumps(received))
        await alice.disconnect()
        await bob.disconnect()

    # A slower game, so that it is still running when the player comes back.
    @mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0.002))
    @mock.patch("game.engine.live.SECONDS_TO_RETURN", 200)
    async def test_leaving_loses_and_coming_back_resumes(self):
        alice = await self.open(self.alice, "")
        bob = await self.open(self.bob, "")
        await self.wait_for(bob, "score")
        await alice.disconnect()
        await self.wait_for(bob, "reconnecting")
        alice = await self.open(self.alice, "")
        await self.wait_for(alice, "reconnected")
        await self.wait_for(alice, "start_game")
        await self.wait_for(alice, "update")
        await alice.disconnect()
        end = await self.wait_for(bob, "end_game")
        self.assertEqual(end["status"], "winner")
        await bob.disconnect()

    async def test_players_who_arrive_together_meet(self):
        sockets = await asyncio.gather(self.open(self.alice, ""), self.open(self.bob, ""))
        await asyncio.gather(*(self.wait_for(socket, "start_game") for socket in sockets))
        for socket in sockets:
            await socket.disconnect()

    async def test_leaving_the_queue_frees_the_room(self):
        alice = await self.open(self.alice, "")
        await self.wait_for(alice, "connection_ack")
        await alice.disconnect()
        self.assertEqual(registry.matches, {})

    async def test_private_match(self):
        await Friendship.objects.acreate(
            user_from=self.alice, user_to=self.bob, is_accepted=True
        )
        invite = await self.open(
            self.alice, "private/", f"&private={self.alice.id}_{self.bob.id}"
        )
        room = (await self.wait_for(invite, "generated"))["room_name"]
        self.assertIn(room, (await Notification.objects.aget(user=self.bob)).link)
        query = f"&private=true&room={room}"
        # A player looking for a random match must not land in the private room.
        stranger = await self.open(self.eve, "")
        await self.wait_for(stranger, "created")
        intruder = await self.open(self.eve, "", query)
        await self.wait_for(intruder, "error")
        alice = await self.open(self.alice, "", f"{query}&character=rusk")
        bob = await self.open(self.bob, "", f"{query}&character=lumen")
        opponents = await self.wait_for(alice, "opponents")
        self.assertEqual(opponents["characters"], ["rusk", "lumen"])
        await self.wait_for(alice, "end_game")
        await self.wait_for(bob, "end_game")
        for socket in (invite, stranger, intruder, alice, bob):
            await socket.disconnect()

    async def test_strangers_cannot_be_invited(self):
        query = f"&private={self.alice.id}_{self.eve.id}"
        invite = await self.open(self.alice, "private/", query)
        await self.wait_for(invite, "error")
        self.assertEqual(await Notification.objects.acount(), 0)
        await invite.disconnect()


    async def test_an_opponent_of_today_can_be_invited(self):
        match = await database_sync_to_async(add_match)(
            self.alice, self.bob, 7, 3, start=timezone.now()
        )
        query = f"&private={self.alice.id}_{self.bob.id}"
        invite = await self.open(self.alice, "private/", query)
        await self.wait_for(invite, "generated")
        await invite.disconnect()
        # Not after one of them blocked the other, or a day later.
        blocked = await Friendship.objects.acreate(
            user_from=self.bob, user_to=self.alice, u_one_is_blocked_u_two=True
        )
        invite = await self.open(self.alice, "private/", query)
        await self.wait_for(invite, "error")
        await invite.disconnect()
        await blocked.adelete()
        await Match.objects.filter(match_id=match.match_id).aupdate(
            match_end=timezone.now() - timedelta(days=2)
        )
        invite = await self.open(self.alice, "private/", query)
        await self.wait_for(invite, "error")
        await invite.disconnect()


class NotificationTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.users = [create_user(name) for name in ("one", "two")]

    async def test_game_notifications_reach_the_default_layer(self):
        """The sockets that show notifications do not listen on the game layer."""
        user, friend = self.users
        layer = get_channel_layer()
        await layer.group_add(f"user_{friend.id}", "notifications")

        await database_sync_to_async(invite)(user, friend, "room")
        await database_sync_to_async(announce_tournament_match)(friend, 1)

        for kind in ("is_match_notif", "is_tourn_notif"):
            message = await asyncio.wait_for(layer.receive("notifications"), 1)
            notification = await Notification.objects.aget(
                notification_id=message["notification_id"]
            )
            self.assertTrue(getattr(notification, kind))


class TournamentTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.players = [create_user(f"player{index}") for index in range(9)]
        self.cup = Tournaments.objects.create(
            tournament_name="cup",
            tournament_start="2024-01-01T00:00Z",
            image_url="https://example.com/cup.png",
            game_difficulty=2,
        )
        self.path = f"tournament/{self.cup.tournament_id}/"

    async def seats(self):
        await self.cup.arefresh_from_db()
        return self.cup.participantsJoined

    async def test_leaving_the_lobby_frees_the_seat(self):
        first = await self.open(self.players[0], self.path)
        second = await self.open(self.players[1], self.path)
        await real_sleep(0.3)
        self.assertEqual(await self.seats(), 2)
        await second.disconnect()
        self.assertEqual(await self.seats(), 1)
        await first.disconnect()

    async def test_eight_players_play_to_a_winner(self):
        sockets = [await self.open(user, self.path) for user in self.players[:8]]
        for socket in sockets:
            await self.wait_for(socket, "connection_ack")
        late = await self.open(self.players[8], self.path)
        self.assertEqual((await self.wait_for(late, "info"))["info"], "Tournament is full")
        winners = await asyncio.gather(
            *(self.wait_for(socket, "winner") for socket in sockets)
        )
        self.assertEqual(len({winner["winner"]["name"] for winner in winners}), 1)
        rounds = Tournamentsmatches.objects.filter(tournament=self.cup)
        self.assertEqual(await rounds.acount(), 7)
        final = await rounds.select_related("match__user_one", "match__user_two").aget(
            tournament_round="final"
        )
        champion = final.match.get_winner()
        self.assertEqual(champion.display_name, winners[0]["winner"]["name"])
        self.assertEqual(await Notification.objects.filter(
            user=champion, is_tourn_notif=True
        ).acount(), 3)
        await self.cup.arefresh_from_db()
        self.assertIsNotNone(self.cup.tournament_end)
        self.assertEqual(Tournament.tournaments, {})
        for socket in [*sockets, late]:
            await socket.disconnect()
