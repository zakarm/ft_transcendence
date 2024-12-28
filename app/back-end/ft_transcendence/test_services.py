"""The split into services: who owns what, how they talk, and what PostgreSQL lets them do."""

import json
import os
import re
import subprocess
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest import SkipTest, mock

import requests
from django.apps import apps
from django.contrib import admin
from django.db import ProgrammingError, connection, transaction
from django.test import RequestFactory, SimpleTestCase, TransactionTestCase, override_settings
from django.urls import get_resolver
from rest_framework.test import APIClient

from authentication.tests import PASSWORD, create_user
from dashboards.models import Friendship, Notification
from dashboards.tests import CHANNEL_LAYERS
from game.models import Achievements, GameTable, Match, MatchPlayer, UserAchievements
from stats.models import PlayerMatchStats, RankHistory
from stats.records import fill_match_stats
from stats.tests import play

from . import calls
from .rights import get_owned_models, set_rights
from .services import PRIVATE_TABLES, SERVICES, SHARED_TABLES

ROOT = Path(__file__).resolve().parents[1]
NGINX = ROOT.parents[1] / "services" / "nginx" / "services.conf"


class OwnershipTest(SimpleTestCase):
    def test_every_table_belongs_to_one_service(self):
        """A new application has to be added to a service in services.py."""
        owned = [model for service in SERVICES.values() for model in get_owned_models(service)]
        owned += [apps.get_model(label) for label in SHARED_TABLES]
        self.assertCountEqual(owned, apps.get_models(include_auto_created=True))

    def test_every_address_is_in_a_service(self):
        """urls.py only reads services.py, so an address that nobody added would not exist."""
        listed = {module for service in SERVICES.values() for module in service.urls}
        found = {f"{path.parent.name}.{path.stem}" for path in ROOT.glob("*/*urls.py")}
        self.assertEqual(listed, found - {"ft_transcendence.urls"})
        sockets = {module for service in SERVICES.values() for module in service.sockets}
        self.assertEqual(sockets, {f"{path.parent.name}.routing" for path in ROOT.glob("*/routing.py")})


class NginxTest(SimpleTestCase):
    """Nginx has to send each address to the service that answers it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not NGINX.exists():
            raise SkipTest("The settings of Nginx are not in the image of the back end")
        lines = re.findall(r"^\s+~(\S+) (\w+);", NGINX.read_text(), re.MULTILINE)
        cls.rules = [(re.compile(rule), service) for rule, service in lines]

    def find(self, address):
        return next((name for rule, name in self.rules if rule.search(address)), "accounts")

    def test_the_api(self):
        for name, service in SERVICES.items():
            for module in service.urls:
                for pattern in __import__(module, fromlist=["urlpatterns"]).urlpatterns:
                    route = str(pattern.pattern).lstrip("^").replace("(?P<platform>(github|42|google))", "42")
                    address = "/api/" + re.sub(r"<\w+:\w+>", "1", route).rstrip("$")
                    with self.subTest(address=address):
                        self.assertEqual(self.find(address), name)

    def test_the_websockets(self):
        addresses = {
            "social": ["user_data", "chat/lobby"],
            "games": [
                "pingpong/", "pingpong/private/", "pingpong/guest/", "pingpong/tournament/1/",
                f"pingpong/match/{'a' * 32}/", "party/",
            ],
        }
        checked = 0
        for name, paths in addresses.items():
            patterns = [
                pattern
                for module in SERVICES[name].sockets
                for pattern in __import__(module, fromlist=["x"]).websocket_urlpatterns
            ]
            for path in paths:
                self.assertEqual(self.find(f"/ws/{path}"), name)
                self.assertTrue(any(p.pattern.match(f"ws/{path}") for p in patterns), path)
            self.assertEqual(len(patterns), len(paths))
            checked += len(patterns)
        self.assertEqual(checked, 8)

    def test_the_admin_site(self):
        for model in admin.site._registry:
            label = model._meta.app_label
            owner = next(name for name, service in SERVICES.items() if label in service.apps)
            self.assertEqual(self.find(f"/admin/{label}/{model._meta.model_name}/"), owner)
        self.assertEqual(self.find("/admin/login/"), "accounts")


class CallTest(SimpleTestCase):
    """What differs once the other service is in another process."""

    def setUp(self):
        self.enterContext(mock.patch.object(calls, "CURRENT", "social"))
        self.enterContext(mock.patch.object(calls, "runs", lambda name: name == "social"))
        self.enterContext(override_settings(INTERNAL_TOKEN="secret"))

    def test_a_call_is_a_request_to_the_other_service(self):
        with mock.patch.object(calls.requests, "post") as post:
            post.return_value.json.return_value = {"result": [1]}
            self.assertEqual(calls.call("games.award_reached", user_id=1, names=["squad"]), [1])
        self.assertEqual(post.call_args.args, ("http://games:8000/internal/award_reached",))
        self.assertEqual(post.call_args.kwargs["json"], {"user_id": 1, "names": ["squad"]})
        self.assertEqual(post.call_args.kwargs["headers"], {"Authorization": "Bearer secret"})

    def test_a_service_that_is_down(self):
        with (
            mock.patch.object(calls.requests, "post", side_effect=requests.ConnectionError),
            self.assertLogs(calls.logger, "WARNING"),
        ):
            with self.assertRaises(calls.ServiceDown):
                calls.call("games.leave_games", user_id=1)
            calls.tell("games.award_reached", user_id=1, names=[])

    def test_changes_that_take_several_services_look_first(self):
        with mock.patch.object(calls.requests, "get") as get:
            calls.check_running("social", "games")
            get.assert_called_once()
            self.assertEqual(get.call_args.args, ("http://games:8000/api/health",))
            get.side_effect = requests.ConnectionError
            with self.assertLogs(calls.logger, "WARNING"), self.assertRaises(calls.ServiceDown):
                calls.check_running("social", "games")

    async def test_it_never_waits_on_the_event_loop(self):
        with self.assertRaises(Exception) as caught:
            calls.call("games.leave_games", user_id=1)
        self.assertEqual(type(caught.exception).__name__, "SynchronousOnlyOperation")

    def ask(self, name, token="secret", **arguments):
        headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
        request = RequestFactory().post(
            f"/internal/{name}", json.dumps(arguments), "application/json", headers=headers
        )
        return calls.answer(request, name).status_code

    def test_only_services_get_an_answer(self):
        with mock.patch("dashboards.operations.Notification"):
            arguments = {"old": "a", "new": "b"}
            self.assertEqual(self.ask("rename_player", **arguments), 200)
            for token in (None, "", "wrong"):
                self.assertEqual(self.ask("rename_player", token, **arguments), 401)
            with override_settings(INTERNAL_TOKEN=None):
                self.assertEqual(self.ask("rename_player", "None", **arguments), 401)
        # Only what is marked as an operation, not everything in the module.
        for name in ("push", "Notification", "nothing"):
            self.assertEqual(self.ask(name), 404)


class ProcessTest(SimpleTestCase):
    def test_one_process_has_everything_and_no_internal_address(self):
        names = set(get_resolver().reverse_dict)
        self.assertLessEqual({"sign-in", "friends", "matches", "my-career", "schema"}, names)
        self.assertNotIn("internal", names)

    def test_a_service_only_answers_its_own_addresses(self):
        code = (
            "import django; django.setup()\n"
            "from django.urls import get_resolver\n"
            "import ft_transcendence.asgi\n"
            "names = set(get_resolver().reverse_dict)\n"
            "print(*sorted(names & {'sign-in', 'friends', 'matches', 'my-career', 'internal'}))\n"
        )
        expected = {
            "accounts": "internal sign-in", "social": "friends internal",
            "games": "internal matches", "statistics": "internal my-career",
        }
        processes = {
            name: subprocess.Popen(
                [sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE, text=True,
                env={
                    **os.environ, "BACKEND_SERVICE": name, "BLOCKCHAIN_RPC_URL": "",
                    "DJANGO_SETTINGS_MODULE": "ft_transcendence.settings",
                },
            )
            for name in SERVICES
        }
        for name, process in processes.items():
            self.assertEqual(process.communicate()[0].strip(), expected[name])


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class RightsTest(TransactionTestCase):
    """Runs as the database user of a service, to see what PostgreSQL allows and refuses."""

    def setUp(self):
        # Database users are shared by all databases of the server, and tests run side by side.
        self.prefix = f"test_{uuid.uuid4().hex[:8]}"
        set_rights(dict.fromkeys(SERVICES, "password"), self.get_user)
        self.addCleanup(self.remove_users)
        self.alice, self.bob = create_user("alice"), create_user("bob")

    def get_user(self, name):
        return f"{self.prefix}_{name}"

    def remove_users(self):
        with connection.cursor() as cursor:
            for name in SERVICES:
                cursor.execute(f"DROP OWNED BY {self.get_user(name)}")
                cursor.execute(f"DROP ROLE {self.get_user(name)}")

    @contextmanager
    def acting_as(self, name):
        """All services share this process, so what they ask each other for is done by the owner."""

        def ask(address, **arguments):
            service, operation = address.split(".")
            with self.role(service):
                return calls.find_operation(service, operation)(**arguments)

        modules = [
            "dashboards.notify.tell", "dashboards.utils.tell", "dashboards.views.tell",
            "party.invitations.tell", "game.views.call", "game.serializer.call",
            "privacy.erase.tell", "privacy.erase.call",
        ]
        with self.role(name):
            patches = [mock.patch(module, ask) for module in modules]
            for patch in patches:
                patch.start()
            try:
                yield
            finally:
                for patch in patches:
                    patch.stop()

    @contextmanager
    def role(self, name):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_user")
            before = cursor.fetchone()[0]
            cursor.execute(f"SET ROLE {self.get_user(name)}")
        try:
            yield
        finally:
            if not connection.needs_rollback:
                with connection.cursor() as cursor:
                    cursor.execute(f"SET ROLE {connection.ops.quote_name(before)}")

    def test_a_service_only_writes_to_its_own_tables(self):
        owners = {
            model: name for name, service in SERVICES.items() for model in get_owned_models(service)
        }
        shared = {apps.get_model(label) for label in SHARED_TABLES}
        private = {apps.get_model(label) for label in PRIVATE_TABLES}
        with connection.cursor() as cursor:

            def may(name, right, model):
                table = connection.ops.quote_name(model._meta.db_table)
                cursor.execute(
                    "SELECT has_table_privilege(%s, %s, %s)", [self.get_user(name), table, right]
                )
                return cursor.fetchone()[0]

            for model in apps.get_models(include_auto_created=True):
                for name, service in SERVICES.items():
                    with self.subTest(model=model._meta.label, service=name):
                        is_owner = model in shared or owners[model] == name
                        for right in ("INSERT", "UPDATE"):
                            self.assertEqual(may(name, right, model), is_owner)
                        self.assertEqual(
                            may(name, "DELETE", model),
                            is_owner or model._meta.label in service.deletes,
                        )
                        self.assertEqual(
                            may(name, "SELECT", model),
                            is_owner or name == "accounts" or model not in private,
                        )

    def test_columns_of_the_account(self):
        def save(**fields):
            with transaction.atomic():
                type(self.alice).objects.filter(pk=self.alice.pk).update(**fields)

        allowed = {
            "accounts": {"password": "x", "level": 2},
            "social": {"is_online": 1},
            "games": {"score": 1, "xp": 2, "level": 3, "rank": 4},
        }
        refused = {
            "social": {"level": 9}, "games": {"is_online": 1}, "statistics": {"rank": 1},
        }
        for name, fields in allowed.items():
            with self.role(name):
                save(**fields)
        for name, fields in refused.items():
            with self.subTest(service=name), self.role(name):
                for field in ({"password": "x"}, {"is_superuser": True}, fields):
                    with self.assertRaisesMessage(ProgrammingError, "permission denied"):
                        save(**field)

    def test_a_ranked_match(self):
        """It is saved, moves the ranks and gives an achievement, which the winner is told about."""
        from game.records import add_experience
        from game.achievements import award_match
        from dashboards.utils import update_ranks

        with self.acting_as("games"):
            match = play(self.alice, self.bob, [1] * 7)
            add_experience(self.alice.id, 7, 10, won=True)
            update_ranks()
            award_match(match)
        self.assertTrue(UserAchievements.objects.filter(user=self.alice).exists())
        self.assertTrue(Notification.objects.filter(user=self.alice).exists())
        self.assertEqual(RankHistory.objects.count(), 2)
        with self.acting_as("statistics"):
            fill_match_stats()
        self.assertEqual(PlayerMatchStats.objects.count(), 2)

    def test_friends(self):
        client = APIClient()
        Achievements.objects.all().delete()
        for sender, address, other in (
            (self.alice, "friends-add", "bob"), (self.bob, "friends-accept", "alice"),
            (self.bob, "friends-remove", "alice"),
        ):
            client.force_authenticate(sender)
            with self.acting_as("social"):
                response = client.post(f"/api/{address}", {"username": other})
            self.assertEqual(response.status_code, 200, address)

    def test_settings(self):
        client = APIClient()
        client.force_authenticate(self.alice)
        with self.acting_as("accounts"):
            self.assertEqual(client.get("/api/game-settings").data["ball_color"], "#ffffff")
            response = client.put(
                "/api/game-settings", {"username": "alicia", "ball_color": "#00ff00"}, format="json"
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(GameTable.objects.get().ball_color, "#00ff00")

    def test_an_account_is_deleted_by_all_services_together(self):
        carol = create_user("carol")
        play(self.alice, self.bob, [1] * 7)
        play(carol, None, [1] * 7, mode="computer")
        fill_match_stats()
        Friendship.objects.create(user_from=self.alice, user_to=carol, is_accepted=True)
        GameTable.objects.create(user=carol, game_difficulty=1)
        client = APIClient()
        for user, is_kept in ((self.alice, True), (carol, False)):
            client.force_authenticate(user)
            with self.acting_as("accounts"):
                data = {"username": user.username, "current_password": PASSWORD}
                self.assertEqual(client.post("/api/account/export", data).status_code, 200)
                self.assertEqual(client.post("/api/account/delete", data).status_code, 200)
            self.assertEqual(type(user).objects.filter(pk=user.pk).exists(), is_kept)
        self.assertEqual(Match.objects.count(), 1)
        self.assertEqual(MatchPlayer.objects.get(user=self.alice).name, f"Deleted player {self.alice.pk}")

    def test_nothing_is_deleted_while_a_service_is_down(self):
        Friendship.objects.create(user_from=self.alice, user_to=self.bob, is_accepted=True)
        client = APIClient()
        client.force_authenticate(self.alice)
        data = {"username": "alice", "current_password": PASSWORD}
        with mock.patch("privacy.erase.check_running", side_effect=calls.ServiceDown):
            self.assertEqual(client.post("/api/account/delete", data).status_code, 503)
        self.assertEqual(Friendship.objects.count(), 1)

    def test_the_account_stays_when_a_service_stops_halfway(self):
        client = APIClient()
        client.force_authenticate(self.alice)
        data = {"username": "alice", "current_password": PASSWORD}
        for step in ("games.leave_games", "social.forget_player", "statistics.forget_player"):

            def ask(address, step=step, **arguments):
                if address == step:
                    raise calls.ServiceDown
                service, operation = address.split(".")
                return calls.find_operation(service, operation)(**arguments)

            with mock.patch("privacy.erase.call", ask):
                self.assertEqual(client.post("/api/account/delete", data).status_code, 503)
            self.alice.refresh_from_db()
            self.assertEqual(self.alice.username, "alice")
