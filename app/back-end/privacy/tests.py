import json
from unittest import mock

import pyotp
from channels.testing import WebsocketCommunicator
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from authentication.models import User
from authentication.serializer import get_or_create_social_user
from authentication.tests import PASSWORD, create_user
from chat.models import Messages
from dashboards.models import Friendship, Notification
from dashboards.tests import CHANNEL_LAYERS
from dashboards.utils import update_ranks
from ft_transcendence.asgi import application
from game.achievements import award
from game.engine import registry
from game.models import GameTable, Match, MatchPlayer, Tournaments
from game.Tournament import tournaments
from stats.tests import play

from .erase import HANDLED_TABLES

PICTURE = "https://res.cloudinary.com/demo/image/upload/v1/profile/alice.png"
COVER = "https://res.cloudinary.com/demo/image/upload/v1/profile/cover.png"


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class PrivacyTestCase(APITestCase):
    def setUp(self):
        for live in (registry.matches, registry.results, tournaments, cache):
            live.clear()
            self.addCleanup(live.clear)
        self.alice = create_user(
            "alice", first_name="Alicia", last_name="Smith", image_url=PICTURE,
            location="Morocco/Rabat", quote="My words", intro="All about me",
        )
        self.bob, self.eve = create_user("bob"), create_user("eve")
        self.shared = [
            play(self.alice, self.bob, [1] * 7 + [2] * 3),
            play(self.bob, self.alice, [1] * 7 + [2] * 5),
            play(self.bob, self.eve, [1] * 7),
        ]
        self.practice = play(self.alice, None, [1] * 7, mode="computer")
        update_ranks()
        Friendship.objects.create(user_from=self.alice, user_to=self.bob, is_accepted=True)
        for sender, receiver, text in (
            (self.alice, self.bob, "hello there"),
            (self.bob, self.alice, "hello back"),
            (self.bob, self.eve, "not about her"),
        ):
            Messages.objects.create(
                user_one=sender, user_two=receiver, message_content=text,
                message_date=timezone.now(),
            )
        for user, action_by, message in (
            (self.bob, "alice", "A new message from alice: hello there"),
            (self.bob, "eve", "eve sent you a friend request."),
            (self.alice, "bob", "A new message from bob: hello back"),
        ):
            Notification.objects.create(
                user=user, title="New", message=message, link="/", action_by=action_by
            )
        GameTable.objects.create(user=self.alice, game_difficulty=1)
        award(self.alice, "first_win")
        self.cup = Tournaments.objects.create(
            tournament_name="Cup", tournament_start=timezone.now(), image_url=COVER,
            created_by=self.alice,
        )
        self.client.force_authenticate(self.alice)

    def send(self, action, **data):
        data = {"current_password": PASSWORD, **data}
        if action == "delete":
            data = {"username": self.alice.username, **data}
        return self.client.post(f"/api/account/{action}", data, format="json")

    def pages_of(self, user):
        """What other players read that could mention somebody."""
        client = APIClient()
        client.force_authenticate(user)
        return {
            path: client.get(f"/api/{path}")
            for path in (
                "dashboard", "profile", "friends", "blocked-friends", "messages", "notifications",
                "leaderboard", "statistics", "statistics/me", "statistics/me/highlights",
                "statistics/platform", "tournaments", "career/me", "career/me/matches",
                *(f"statistics/matches/{match.pk}" for match in self.shared),
                *(f"matches/records/{match.pk}" for match in self.shared),
            )
        }

    def assert_forgotten(self):
        for path, response in self.pages_of(self.bob).items():
            self.assertEqual(response.status_code, 200, path)
            text = json.dumps(response.json())
            for word in ("alice", "Alicia", "Smith", "Rabat", "My words", "All about me"):
                self.assertNotIn(word, text, path)

    def assert_nothing_changed(self):
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.username, "alice")
        self.assertTrue(self.alice.is_active)


class ConfirmationTest(PrivacyTestCase):
    def test_every_request_needs_the_password(self):
        self.assertEqual(self.client.get("/api/account/privacy").data["proof"], "password")
        for action in ("export", "anonymize", "delete"):
            for password in ("", "wrong"):
                with self.subTest(action=action, password=password):
                    response = self.send(action, current_password=password)
                    self.assertEqual(response.status_code, 400)
        self.assert_nothing_changed()

    def test_a_code_replaces_the_password_when_2fa_is_on(self):
        secret = pyotp.random_base32()
        self.alice.two_fa_secret_key, self.alice.is_2fa_enabled = secret, True
        self.alice.save()
        self.assertEqual(self.client.get("/api/account/privacy").data["proof"], "code")
        self.assertEqual(self.send("delete").status_code, 400)
        self.assert_nothing_changed()
        response = self.send("delete", otp=pyotp.TOTP(secret).now())
        self.assertEqual(response.status_code, 200)

    def test_an_account_without_a_password_types_its_username(self):
        user = get_or_create_social_user("zoe@example.com", "zoe")
        self.client.force_authenticate(user)
        self.assertIsNone(self.client.get("/api/account/privacy").data["proof"])
        self.assertEqual(self.client.post("/api/account/export").status_code, 200)
        for data in ({}, {"username": "someone else"}):
            response = self.client.post("/api/account/delete", data)
            self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/account/delete", {"username": "zoe"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(id=user.id).exists())

    def test_strangers_are_refused(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/account/privacy").status_code, 401)
        for action in ("export", "anonymize", "delete"):
            self.assertEqual(self.send(action).status_code, 401)


class ExportTest(PrivacyTestCase):
    def test_the_file_holds_everything_about_the_player(self):
        response = self.send("export")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["account"]["email"], "alice@example.com")
        self.assertEqual(data["account"]["first_name"], "Alicia")
        self.assertEqual(len(data["matches"]), 3)
        opponents = [match["opponents"][0]["name"] for match in data["matches"]]
        self.assertCountEqual(opponents, ["bob", "bob", "Computer"])
        self.assertEqual([m["text"] for m in data["messages"]], ["hello there", "hello back"])
        self.assertEqual([friend["username"] for friend in data["friends"]], ["bob"])
        for key in (
            "table_settings", "rank_history", "achievements", "tournaments_created",
            "notifications",
        ):
            self.assertTrue(data[key], key)

    def test_secrets_and_other_peoples_details_are_left_out(self):
        self.alice.two_fa_secret_key = "SECRETKEY"
        self.alice.save()
        Friendship.objects.update(u_two_is_blocked_u_one=True)
        text = json.dumps(self.send("export").json())
        for word in (self.alice.password, "SECRETKEY", "bob@example.com", "not about her"):
            self.assertNotIn(word, text)
        self.assertNotIn('"blocked_by_you": true', text)


class AnonymizeTest(PrivacyTestCase):
    def test_others_no_longer_see_who_the_player_is(self):
        response = self.send("anonymize")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pictures"], [PICTURE, COVER])
        self.assert_forgotten()
        self.assertTrue(Notification.objects.filter(action_by="eve").exists())

    def test_the_player_keeps_the_account(self):
        self.send("anonymize")
        user = User.objects.get(id=self.alice.id)
        self.assertTrue(user.is_active)
        self.assertEqual(user.email, "alice@example.com")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.rank_history.count(), 1)
        self.assertEqual(Messages.objects.count(), 3)
        self.assertEqual(Friendship.objects.count(), 1)
        self.assertEqual(Match.objects.count(), 4)
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get("/api/profile").data["total_games"], 2)
        response = self.client.put("/api/game-settings", {"username": "alice"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_notifications_from_before_a_new_username_are_found(self):
        self.client.put("/api/game-settings", {"username": "alicia_new"}, format="json")
        self.alice.refresh_from_db()
        self.send("anonymize")
        self.assert_forgotten()


class DeleteTest(PrivacyTestCase):
    def test_others_no_longer_see_who_the_player_was(self):
        registry.results["old"] = {
            "players": [{"user_id": self.alice.id, "name": "alice", "image_url": PICTURE}]
        }
        response = self.send("delete")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pictures"], [PICTURE, COVER])
        self.assert_forgotten()
        self.assertNotIn("alice", str(registry.results))

    def test_the_history_of_opponents_stays_the_same(self):
        def numbers(user):
            client = APIClient()
            client.force_authenticate(user)
            profile = client.get(f"/api/profile/{user.username}").data
            statistics = client.get("/api/statistics/me").json()
            matches = client.get("/api/dashboard").json()["recent_matches"]
            return (
                [profile[key] for key in ("total_games", "win_games", "lose_games", "score")],
                statistics["results"],
                statistics["play"],
                [(row["played"], row["wins"]) for row in statistics["opponents"]],
                [(m["match_id"], m["score"], m["opponent_score"], m["result"]) for m in matches],
            )

        before = numbers(self.bob), numbers(self.eve)
        self.send("delete")
        self.assertEqual((numbers(self.bob), numbers(self.eve)), before)
        match = self.shared[0]
        match.refresh_from_db()
        self.assertEqual(match.user_one.username, f"Deleted player {self.alice.id}")
        # Two deleted players who met still are two players.
        self.client.force_authenticate(self.bob)
        self.client.post(
            "/api/account/delete", {"username": "bob", "current_password": PASSWORD}
        )
        match = Match.objects.get(pk=match.pk)
        self.assertNotEqual(match.user_one_id, match.user_two_id)
        self.assertEqual(match.get_winner(), match.user_one)

    def test_nothing_personal_stays_in_the_database(self):
        RefreshToken.for_user(self.alice)
        LogEntry.objects.create(
            user=self.bob, content_type=ContentType.objects.get_for_model(User),
            object_id=str(self.alice.id), object_repr="alice@example.com", action_flag=CHANGE,
        )
        self.alice.failed_checks = 1
        self.alice.save()
        self.send("delete")
        user = User.objects.get(id=self.alice.id)
        self.assertTrue(user.is_deleted)
        self.assertFalse(user.is_staff or user.is_superuser or user.has_usable_password())
        self.assertIsNone(user.two_fa_secret_key)
        text = str(list(User.objects.filter(id=user.id).values()))
        for word in ("alice", "Alicia", "Smith", "Rabat", "My words", "All about me", PICTURE):
            self.assertNotIn(word, text)
        kept = {Match, MatchPlayer}
        for relation in User._meta.related_objects:
            if relation.related_model not in kept:
                rows = relation.related_model.objects.filter(**{relation.field.name: user})
                self.assertFalse(rows.exists(), relation)
        self.assertEqual(LogEntry.objects.count(), 0)
        self.assertFalse(Match.objects.filter(pk=self.practice.pk).exists())
        self.assertEqual(Messages.objects.get().message_content, "not about her")
        self.cup.refresh_from_db()
        self.assertEqual((self.cup.created_by, self.cup.image_url), (None, ""))

    def test_every_table_about_players_is_handled(self):
        """A new table that points at players has to be added to erase.py and export.py."""
        tables = {relation.related_model for relation in User._meta.related_objects}
        self.assertEqual(tables, HANDLED_TABLES)

    def test_an_account_without_shared_matches_leaves_nothing(self):
        zoe = create_user("zoe")
        play(zoe, None, [1] * 7, mode="computer")
        self.client.force_authenticate(zoe)
        response = self.client.post(
            "/api/account/delete", {"username": "zoe", "current_password": PASSWORD}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(id=zoe.id).exists())
        self.assertFalse(MatchPlayer.objects.filter(name="zoe").exists())

    def test_the_account_is_closed(self):
        tokens = RefreshToken.for_user(self.alice)
        zoe = create_user("zoe")
        gone = RefreshToken.for_user(zoe)
        zoe.delete()
        self.send("delete")
        client = APIClient()
        for token in (tokens, gone):
            access = str(token.access_token)
            response = client.get("/api/profile", HTTP_AUTHORIZATION=f"Bearer {access}")
            self.assertEqual(response.status_code, 401)
            self.assertEqual(client.post("/api/verify", {"token": access}).status_code, 401)
            self.assertEqual(client.post("/api/refresh", {"refresh": str(token)}).status_code, 401)
        response = client.post(
            "/api/sign-in", {"email": "alice@example.com", "password": PASSWORD}
        )
        self.assertEqual(response.status_code, 401)

    def test_the_name_and_address_are_free_again(self):
        self.send("delete")
        again = create_user("alice")
        self.assertNotEqual(again.id, self.alice.id)
        self.assertEqual(again.rank_history.count(), 0)

    def test_the_player_leaves_the_lists(self):
        self.send("delete")
        name = User.objects.get(id=self.alice.id).username
        self.client.force_authenticate(self.bob)
        players = self.client.get("/api/leaderboard").data["players"]
        self.assertEqual([row["username"] for row in players], ["bob", "eve"])
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.rank, 1)
        found = self.client.post("/api/user-search", {"username_search": "Deleted"})
        self.assertEqual(found.data, [])
        self.assertEqual(self.client.get(f"/api/profile/{name}").status_code, 410)
        self.assertEqual(self.client.get(f"/api/statistics/players/{name}").status_code, 404)
        self.assertEqual(
            self.client.post("/api/friends-add", {"username": name}).status_code, 400
        )

    def test_the_new_names_cannot_be_taken_beforehand(self):
        create_user("squatter", first_name="x")
        User.objects.filter(username="squatter").update(
            username=f"Deleted player {self.alice.id}"
        )
        self.assertEqual(self.send("delete").status_code, 200)

    def test_pictures_that_others_use_are_kept(self):
        User.objects.filter(id=self.bob.id).update(image_url=PICTURE)
        self.assertEqual(self.send("delete").data["pictures"], [COVER])


class LiveGamesTest(PrivacyTestCase):
    """The answers while the player has a match open. A stopped event loop stands in for the server."""

    def add(self, mode, status, *users):
        match = mock.Mock(mode=mode, status=status, is_practice=mode == "computer")
        match.seats_of = lambda user_id: [user for user in users if user.id == user_id]
        registry.matches[mode] = match
        return match

    def test_a_match_against_a_person_comes_first(self):
        self.add("online", "playing", self.alice, self.bob)
        for action in ("anonymize", "delete"):
            self.assertEqual(self.send(action).status_code, 409)
        self.assert_nothing_changed()

    def test_a_tournament_comes_first(self):
        tournaments[1] = mock.Mock(players={self.alice.id: None})
        self.assertEqual(self.send("delete").status_code, 409)
        self.assert_nothing_changed()

    def test_practice_and_waiting_end(self):
        practice = self.add("computer", "playing", self.alice)
        waiting = self.add("online", "waiting", self.alice)
        others = self.add("private", "playing", self.bob, self.eve)
        self.assertEqual(self.send("delete").status_code, 200)
        practice.leave.assert_called_once_with(self.alice.id)
        waiting.leave.assert_called_once_with(self.alice.id)
        others.leave.assert_not_called()


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class ClosedSocketTest(TransactionTestCase):
    async def test_a_deleted_player_cannot_open_a_websocket(self):
        user = await User.objects.acreate(
            email="x@example.com", username="gone", display_name="gone", is_active=False
        )
        for path in ("user_data", "chat/chat", "pingpong/"):
            token = AccessToken.for_user(user)
            socket = WebsocketCommunicator(application, f"/ws/{path}?token={token}")
            connected, _ = await socket.connect()
            self.assertFalse(connected, path)
