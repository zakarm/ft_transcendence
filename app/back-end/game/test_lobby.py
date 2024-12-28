from unittest import mock

from authentication.tests import create_user

from .engine import registry
from .engine.arsenal import CHARACTERS
from .engine.live import MODES
from .models import MatchPlayer
from .tests import GameTestCase, real_sleep

# A countdown second lasts two milliseconds in tests, so this is ten seconds.
LONG = 5000


class LobbyTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.users = [create_user(name) for name in ("alice", "bob", "eve")]
        patcher = mock.patch.object(MODES["online"], "accept_seconds", LONG)
        patcher.start()
        self.addCleanup(patcher.stop)

    async def meet(self, query=""):
        """Two players who were just told that they found each other."""
        sockets = [await self.open(user, "", query) for user in self.users[:2]]
        for socket in sockets:
            await self.wait_for(socket, "found")
        return sockets

    async def say(self, sockets, action, **details):
        for socket in sockets:
            await socket.send_json_to({"action": action, **details})

    async def close(self, *sockets):
        for socket in sockets:
            await socket.disconnect()

    async def test_the_match_starts_when_both_accept(self):
        alice, bob = await self.meet()
        await self.say([alice], "accept")
        while (await self.wait_for(bob, "found"))["accepted"] != [1]:
            pass
        await self.say([bob], "accept")
        for socket in (alice, bob):
            await self.wait_for(socket, "opponents")
        await self.close(alice, bob)

    async def test_whoever_accepted_goes_on_looking(self):
        alice, bob = await self.meet()
        await self.say([alice], "accept")
        await self.say([bob], "decline")
        await self.wait_for(alice, "requeued")
        self.assertEqual((await self.wait_for(alice, "connection_ack"))["index"], 1)
        eve = await self.open(self.users[2], "")
        for socket in (alice, eve):
            await self.wait_for(socket, "found")
            await self.say([socket], "accept")
        opponents = await self.wait_for(alice, "opponents")
        self.assertEqual(
            (opponents["user1_username"], opponents["user2_username"]), ("alice", "eve")
        )
        await self.close(alice, bob, eve)

    async def test_whoever_does_not_answer_leaves_the_queue(self):
        with mock.patch.object(MODES["online"], "accept_seconds", 50):
            alice, bob = await self.meet()
            await self.say([alice], "accept")
            await self.wait_for(bob, "missed")
            await self.wait_for(alice, "requeued")
        self.assertEqual(
            [match.seats[0].name for match in registry.matches.values()], ["alice"]
        )
        await self.close(alice, bob)

    async def test_closing_the_page_is_a_refusal(self):
        alice, bob = await self.meet()
        await self.say([alice], "accept")
        await bob.disconnect()
        await self.wait_for(alice, "requeued")
        await alice.disconnect()
        self.assertEqual(registry.matches, {})

    async def test_choices_are_secret_until_the_match_is_introduced(self):
        with mock.patch.object(MODES["online"], "select_seconds", LONG):
            alice, bob = await self.meet()
            await self.say([alice, bob], "accept")
            await self.wait_for(alice, "select")
            await self.say([alice], "lock")  # Nothing is chosen yet.
            await self.say([alice], "choose", character="nobody")
            await self.say([alice], "choose", character="brakk")
            await self.say([alice], "lock")
            while not (picks := (await self.wait_for(bob, "select"))["picks"])["1"]["locked"]:
                pass
            self.assertIsNone(picks["1"]["character"])
            await self.say([alice], "choose", character="rusk")  # Too late.
            await self.say([bob], "choose", character="oriel")
            await self.say([bob], "lock")
            opponents = await self.wait_for(alice, "opponents")
            self.assertEqual(opponents["characters"], ["brakk", "oriel"])
            self.assertEqual((opponents["level"], opponents["rank2"]), (1, 0))
        await self.close(alice, bob)

    async def test_time_chooses_for_players_who_do_not(self):
        alice, bob = await self.meet()
        await self.say([alice, bob], "accept")
        opponents = await self.wait_for(alice, "opponents")
        self.assertLessEqual(set(opponents["characters"]), set(CHARACTERS))
        await self.close(alice, bob)

    async def test_a_classic_match_has_no_characters(self):
        alice, bob = await self.meet("&style=classic")
        await self.say([alice, bob], "accept")
        opponents = await self.wait_for(alice, "opponents")
        self.assertEqual(opponents["characters"], [None, None])
        await self.close(alice, bob)

    async def test_a_reload_comes_back_to_the_character_select(self):
        with mock.patch.object(MODES["online"], "select_seconds", LONG):
            alice, bob = await self.meet()
            await self.say([alice, bob], "accept")
            await self.wait_for(alice, "select")
            await self.say([alice], "choose", character="vireo")
            await real_sleep(0.05)
            await alice.disconnect()
            alice = await self.open(self.users[0], "")
            picks = (await self.wait_for(alice, "select"))["picks"]
            self.assertEqual(picks["1"], {"character": "vireo", "locked": False})
        await self.close(alice, bob)

    async def test_players_see_what_the_match_was_worth(self):
        alice, bob = await self.meet()
        await self.say([alice, bob], "accept")
        for socket, seat in ((alice, 1), (bob, 2)):
            reward = await self.wait_for(socket, "reward")
            player = await MatchPlayer.objects.aget(seat=seat)
            self.assertEqual(reward["experience"], player.experience_gained)
            self.assertEqual(reward["level_after"], player.level_after)
            self.assertEqual((reward["level_before"], reward["rank_before"]), (1, 0))
            self.assertIn(reward["rank_after"], (1, 2))
            self.assertIsNone(reward["crest_before"])
            self.assertEqual(reward["crest_after"]["tier"], "bronze")
        await self.close(alice, bob)

    async def test_a_rematch_needs_both_players(self):
        alice, bob = await self.meet()
        await self.say([alice, bob], "accept")
        for socket in (alice, bob):
            await self.wait_for(socket, "reward")
        await self.say([alice], "rematch")
        self.assertEqual(
            await self.wait_for(bob, "rematch"),
            {"action": "rematch", "seats": [1], "is_possible": True},
        )
        await self.say([bob], "rematch")
        # They already know each other, so nobody has to accept.
        await self.wait_for(alice, "select")
        await self.wait_for(bob, "opponents")
        await self.wait_for(alice, "reward")
        await self.close(bob)
        while (await self.wait_for(alice, "rematch"))["is_possible"]:
            pass
        await self.close(alice)
        self.assertEqual(registry.matches, {})
