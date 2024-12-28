import asyncio
from unittest import mock

from channels.testing import WebsocketCommunicator
from django.test import override_settings
from rest_framework_simplejwt.tokens import AccessToken

from authentication.tests import create_user
from dashboards.models import Friendship, Notification
from dashboards.tests import CHANNEL_LAYERS
from ft_transcendence.asgi import application
from game.engine import registry
from game.tests import GameTestCase

from . import lobby


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class PartyTest(GameTestCase):
    def setUp(self):
        super().setUp()
        lobby.parties.clear()
        self.addCleanup(lobby.parties.clear)
        names = ("alice", "bob", "carol", "dave", "eve")
        self.users = {name: create_user(name) for name in names}
        for name in names[1:]:
            Friendship.objects.create(
                user_from=self.users["alice"], user_to=self.users[name], is_accepted=True
            )

    async def open_socket(self, path, name, query=""):
        token = AccessToken.for_user(self.users[name])
        socket = WebsocketCommunicator(application, f"{path}?token={token}{query}")
        connected, _ = await socket.connect(timeout=5)
        self.assertTrue(connected)
        return socket

    async def enter(self, name, party=None):
        return await self.open_socket("/ws/party/", name, f"&party={party}" if party else "")

    async def party(self, socket, is_right=lambda party: True):
        while not is_right(party := await self.wait_for(socket, "party")):
            pass
        return party

    async def say(self, socket, action, **details):
        await socket.send_json_to({"action": action, **details})

    async def problem(self, socket):
        return (await self.wait_for(socket, "problem"))["problem"]

    async def invite(self, host, name):
        await self.say(host, "invite", username=name)
        user_id = self.users[name].id
        party = await self.party(
            host, lambda party: user_id in [guest["id"] for guest in party["invited"]]
        )
        return party["id"]

    async def gather(self, *names):
        """The sockets of a party. The first name is the host."""
        host = await self.enter(names[0])
        await self.party(host)
        sockets = [host]
        for name in names[1:]:
            sockets.append(await self.enter(name, await self.invite(host, name)))
        for socket in sockets:
            await self.party(socket, lambda party: len(party["members"]) == len(names))
        return sockets

    async def close(self, *sockets):
        for socket in sockets:
            await socket.disconnect()

    async def test_a_friend_joins_with_an_invitation(self):
        alice = await self.enter("alice")
        party_id = await self.invite(alice, "bob")
        invitations = Notification.objects.filter(user=self.users["bob"])
        self.assertTrue((await invitations.aget()).link.endswith(f"/game?party={party_id}"))
        bob = await self.enter("bob", party_id)
        await self.party(bob, lambda party: len(party["members"]) == 2)
        self.assertFalse(await invitations.aexists())
        await self.say(alice, "choose", mode="four", arena="skyline", style="classic")
        party = await self.party(bob, lambda party: party["choice"]["mode"] == "four")
        self.assertEqual(party["choice"], {"mode": "four", "style": "classic", "arena": "skyline"})
        self.assertEqual([member["name"] for member in party["members"]], ["alice", "bob"])
        self.assertEqual(
            (party["host"], party["you"]), (self.users["alice"].id, self.users["bob"].id)
        )
        self.assertEqual(party["invited"], [])
        self.assertEqual(party["members"][0]["crests"], {"pong": None, "hockey": None})
        await self.say(bob, "show_as", character="nobody")
        await self.say(bob, "show_as", character="rusk")
        await self.party(alice, lambda party: party["members"][1]["character"] == "rusk")
        await self.close(alice, bob)

    async def test_strangers_stay_out(self):
        alice = await self.enter("alice")
        party_id = (await self.party(alice))["id"]
        bob = await self.enter("bob", party_id)
        self.assertEqual(await self.problem(bob), "uninvited")
        # They get a party of their own instead.
        self.assertNotEqual((await self.party(bob))["id"], party_id)
        await self.say(bob, "invite", username="carol")
        self.assertEqual(await self.problem(bob), "not_friends")
        await self.say(alice, "invite", username="nobody")
        self.assertEqual(await self.problem(alice), "not_friends")
        await self.close(alice, bob)
        carol = await self.enter("carol", "0" * 32)
        self.assertEqual(await self.problem(carol), "closed")
        await self.close(carol)

    async def test_an_invitation_is_not_repeated_at_once(self):
        alice = await self.enter("alice")
        await self.invite(alice, "bob")
        await self.say(alice, "invite", username="bob")
        self.assertEqual(await self.problem(alice), "invited")
        self.assertEqual(await Notification.objects.filter(user=self.users["bob"]).acount(), 1)
        await self.close(alice)

    async def test_a_party_holds_four(self):
        sockets = await self.gather("alice", "bob", "carol", "dave")
        await self.say(sockets[0], "invite", username="eve")
        self.assertEqual(await self.problem(sockets[0]), "invited")
        await self.close(*sockets)

    async def test_only_the_host_decides(self):
        alice, bob = await self.gather("alice", "bob")
        for action in ("choose", "start", "remove"):
            await self.say(bob, action, mode="four", id=self.users["alice"].id)
        await self.say(alice, "choose", mode="chess", style="none", arena="moon")
        party = await self.party(alice)
        self.assertEqual(party["choice"], {"mode": "duel", "style": "arcade", "arena": None})
        self.assertEqual(len(party["members"]), 2)
        self.assertEqual(registry.matches, {})
        await self.close(alice, bob)

    async def test_the_next_member_becomes_the_host(self):
        alice, bob = await self.gather("alice", "bob")
        await self.say(alice, "leave")
        party = await self.party(bob, lambda party: len(party["members"]) == 1)
        self.assertEqual(party["host"], self.users["bob"].id)
        party = await self.party(alice, lambda party: len(party["members"]) == 1)
        self.assertEqual(party["host"], self.users["alice"].id)
        await self.close(alice, bob)

    async def test_a_removed_member_needs_a_new_invitation(self):
        alice, bob = await self.gather("alice", "bob")
        party_id = lobby.find_party(self.users["alice"].id).id
        await self.say(alice, "remove", id=self.users["bob"].id)
        self.assertEqual(await self.problem(bob), "removed")
        self.assertNotEqual(
            (await self.party(bob, lambda party: len(party["members"]) == 1))["id"], party_id
        )
        await self.close(bob)
        bob = await self.enter("bob", party_id)
        self.assertEqual(await self.problem(bob), "uninvited")
        await self.close(alice, bob)

    async def test_a_reload_keeps_the_place(self):
        alice, bob = await self.gather("alice", "bob")
        await alice.disconnect()
        party = await self.party(bob, lambda party: party["members"][0]["state"] == "away")
        await self.close(bob)
        alice, bob = await self.enter("alice"), await self.enter("bob")
        for socket in (alice, bob):
            again = await self.party(
                socket, lambda party: {m["state"] for m in party["members"]} == {"here"}
            )
            self.assertEqual((again["id"], again["host"]), (party["id"], party["host"]))
        await self.close(alice, bob)

    async def test_whoever_stays_away_loses_the_place(self):
        with mock.patch.object(lobby, "SECONDS_AWAY", 0.05):
            alice, bob = await self.gather("alice", "bob")
            await alice.disconnect()
            party = await self.party(bob, lambda party: len(party["members"]) == 1)
            self.assertEqual(party["host"], self.users["bob"].id)
            await bob.disconnect()
            for _ in range(100):
                if not lobby.parties:
                    break
                await asyncio.sleep(5)
            self.assertEqual(lobby.parties, {})

    async def test_a_second_page_takes_over(self):
        first = await self.enter("alice")
        party_id = (await self.party(first))["id"]
        second = await self.enter("alice")
        await self.wait_for(first, "moved")
        self.assertEqual((await self.party(second))["id"], party_id)
        await first.disconnect()
        self.assertFalse(lobby.parties[party_id].members[self.users["alice"].id].is_away)
        await second.disconnect()

    async def test_an_invitation_can_be_declined(self):
        alice = await self.enter("alice")
        party_id = await self.invite(alice, "bob")
        await lobby.decline(party_id, self.users["bob"].id)
        self.assertEqual((await self.party(alice))["invited"], [])
        bob = await self.enter("bob", party_id)
        self.assertEqual(await self.problem(bob), "uninvited")
        await self.close(alice, bob)

    async def test_the_party_needs_a_mode_that_fits(self):
        alice, bob, carol = await self.gather("alice", "bob", "carol")
        await self.say(alice, "start")
        self.assertEqual(await self.problem(alice), "too_many")
        await self.say(alice, "choose", mode="four")
        await carol.disconnect()
        await self.party(alice, lambda party: party["members"][2]["state"] == "away")
        await self.say(alice, "start")
        self.assertEqual(await self.problem(alice), "away")
        await self.close(bob)
        await self.say(alice, "remove", id=self.users["bob"].id)
        await self.say(alice, "remove", id=self.users["carol"].id)
        await self.party(alice, lambda party: len(party["members"]) == 1)
        await self.say(alice, "start")
        self.assertEqual(await self.problem(alice), "alone")
        await self.close(alice)

    async def start(self, sockets, mode, **choice):
        await self.say(sockets[0], "choose", mode=mode, **choice)
        await self.say(sockets[0], "start")
        links = {(await self.wait_for(socket, "launch"))["link"] for socket in sockets}
        self.assertEqual(len(links), 1)
        path, _, room = links.pop().partition("?room=")
        return path, room

    async def test_two_friends_play_pong_and_come_back(self):
        sockets = await self.gather("alice", "bob")
        path, room = await self.start(sockets, "duel", arena="tidegate", style="classic")
        self.assertEqual(path, "/game/RemoteMatchGame")
        await self.close(*sockets)
        party = lobby.find_party(self.users["bob"].id)
        self.assertTrue(party.is_playing)
        match = registry.matches[room]
        self.assertEqual((match.arena, match.style), ("tidegate", "classic"))
        players = [
            await self.open_socket("/ws/pingpong/", name, f"&private=true&room={room}")
            for name in ("alice", "bob")
        ]
        for player in players:
            await self.wait_for(player, "end_game")
        await self.close(*players)
        sockets = [await self.enter(name) for name in ("alice", "bob")]
        again = await self.party(sockets[0], lambda party: party["members"][1]["state"] == "here")
        self.assertEqual(again["id"], party.id)
        self.assertFalse(party.is_playing)
        await self.close(*sockets)

    async def test_four_players_go_through_the_registry(self):
        add_party = mock.Mock(return_value=mock.Mock(id="f" * 32))
        with mock.patch.object(registry, "add_party", add_party, create=True):
            sockets = await self.gather("alice", "bob", "carol")
            path, room = await self.start(sockets, "four", arena="skyline")
            self.assertEqual((path, room), ("/game/four", "f" * 32))
            (users,), options = add_party.call_args
            self.assertEqual([user.username for user in users], ["alice", "bob", "carol"])
            self.assertEqual((options["arena"], options["style"]), ("skyline", "arcade"))
            add_party.return_value = None
            await self.say(sockets[0], "start")
            self.assertEqual(await self.problem(sockets[0]), "busy")
            await self.close(*sockets)

    async def test_a_closed_account_leaves_the_party(self):
        alice, bob = await self.gather("alice", "bob")
        lobby.withdraw(self.users["alice"].id)
        party = await self.party(bob, lambda party: len(party["members"]) == 1)
        self.assertEqual(party["host"], self.users["bob"].id)
        await self.close(alice, bob)


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class DeclineTest(GameTestCase):
    def test_declining_also_clears_the_notification(self):
        from rest_framework.test import APIClient

        alice = create_user("alice")
        for party_id in ("a" * 32, "b" * 32):
            Notification.objects.create(
                user=alice, title="Party invite", message="", link=f"http://x/game?party={party_id}"
            )
        client = APIClient()
        self.assertEqual(client.post(f"/api/parties/{'a' * 32}/decline").status_code, 401)
        client.force_authenticate(alice)
        self.assertEqual(client.post(f"/api/parties/{'a' * 32}/decline").status_code, 204)
        self.assertTrue(Notification.objects.get().link.endswith("b" * 32))
