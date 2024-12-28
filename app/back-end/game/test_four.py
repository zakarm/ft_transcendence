import math
from unittest import mock

from channels.db import database_sync_to_async
from django.test import AsyncClient, SimpleTestCase
from rest_framework_simplejwt.tokens import AccessToken

from authentication.models import User
from authentication.tests import create_user

from .engine import four_live, registry
from .engine.computer import LEVELS, STEPS_BETWEEN_LOOKS
from .engine.four import (
    CONTACT,
    GOAL_WIDTH,
    HALF,
    LIVES,
    PADDLE_LENGTH,
    SEATS,
    Four,
    to_player,
    to_table,
)
from .engine.four_computer import FourComputer
from .engine.live import MODES
from .models import Match, MatchPlayer
from .records import WIN_BONUS
from .tests import GameTestCase, real_sleep


class FourTest(SimpleTestCase):
    def setUp(self):
        self.start()

    def start(self, arena="court", style="classic"):
        self.game = Four(0.1, arena, style)
        self.game.start()
        self.game.take_events()

    def throw(self, seat, along=0.0, out=CONTACT - 0.05, slide=0.0):
        """Send the ball straight at a player."""
        self.game.steps_to_serve = 0
        self.game.x, self.game.z = to_table(seat, out, along)
        self.game.velocity_x, self.game.velocity_z = to_table(seat, 0.1, slide)

    def lose_life(self, seat):
        self.throw(seat, along=2.5)
        for _ in range(20):
            self.game.step()
            if any(event["type"] == "score" for event in self.game.take_events()):
                return
        self.fail("The ball did not get past the paddle")

    def test_everyone_sees_the_table_from_their_own_side(self):
        for seat in SEATS:
            out, along = to_player(seat, *to_table(seat, 3, 1))
            self.assertAlmostEqual(out, 3)
            self.assertAlmostEqual(along, 1)
        self.assertEqual(to_table(1, HALF, 0), (HALF, 0))
        self.assertEqual(to_table(2, HALF, 0), (-HALF, 0))

    def test_each_of_the_four_has_live_control_of_a_paddle(self):
        for seat in SEATS:
            self.game.control(seat, {"action": "paddle_move", "speed": 0.02 * seat})
        self.game.step()
        for seat in SEATS:
            self.assertAlmostEqual(self.game.players[seat].along, 0.02 * seat)

    def test_paddles_move_at_a_legal_speed_and_stay_between_the_corners(self):
        self.game.control(3, {"action": "paddle_move", "speed": 50})
        self.game.steps_to_serve = 1000
        self.game.step()
        self.assertEqual(self.game.players[3].along, 0.1)
        for _ in range(100):
            self.game.step()
        self.assertAlmostEqual(
            self.game.players[3].along, (GOAL_WIDTH - PADDLE_LENGTH) / 2
        )

    def test_every_paddle_sends_the_ball_back(self):
        for seat in SEATS:
            self.throw(seat)
            self.game.step()
            out, _ = to_player(seat, self.game.velocity_x, self.game.velocity_z)
            self.assertLess(out, 0)
            self.assertEqual(self.game.players[seat].hits, 1)
            self.assertEqual(self.game.last_hit, seat)

    def test_the_end_of_the_paddle_aims_the_ball(self):
        for along in (-0.5, 0.5):
            self.throw(2, along=along)
            self.game.step()
            _, slide = to_player(2, self.game.velocity_x, self.game.velocity_z)
            self.assertGreater(slide * along, 0)

    def test_a_goal_costs_a_life_and_the_others_keep_theirs(self):
        self.lose_life(3)
        self.assertEqual(self.game.scores, {1: LIVES, 2: LIVES, 3: LIVES - 1, 4: LIVES})
        self.assertEqual(self.game.goals[0]["seat"], 3)

    def test_the_side_of_a_player_without_lives_becomes_a_wall(self):
        for _ in range(LIVES):
            self.lose_life(4)
        self.assertEqual(self.game.placing, [4])
        self.assertFalse(self.game.control(4, {"action": "paddle_move", "speed": 0.1}))
        self.throw(4, along=2.5)
        self.game.step()
        out, _ = to_player(4, self.game.velocity_x, self.game.velocity_z)
        self.assertLess(out, 0)
        self.assertIsNone(self.game.winner)

    def test_the_last_one_standing_wins(self):
        for seat in (4, 1, 3):
            for _ in range(LIVES):
                self.lose_life(seat)
        self.assertEqual(self.game.winner, 2)
        summary = self.game.summary()
        self.assertEqual(summary["placing"], [2, 3, 1, 4])
        self.assertEqual(len(summary["goals"]), 3 * LIVES)
        self.assertFalse(self.game.is_forfeit)

    def test_giving_up_does_not_end_the_match_for_the_others(self):
        self.game.forfeit(1)
        self.assertIsNone(self.game.winner)
        self.assertFalse(self.game.is_forfeit)
        self.game.forfeit(2)
        self.game.forfeit(3)
        self.assertEqual(self.game.winner, 4)
        self.assertTrue(self.game.is_forfeit)
        self.assertEqual(self.game.placing, [4, 3, 2, 1])
        self.assertEqual(set(self.game.summary()["gave_up"]), {1, 2, 3})

    def test_a_match_among_computers_is_decided_at_once(self):
        for seat in (2, 3, 4):
            self.game.players[seat].is_computer = True
        self.lose_life(2)
        self.lose_life(3)
        self.lose_life(3)
        self.game.forfeit(1)
        self.assertEqual(self.game.placing, [4, 2, 3, 1])

    def test_the_ball_never_gets_stuck_between_walls(self):
        for arena in ("court", "emberforge", "tidegate", "skyline"):
            for guarded in ((1, 2), (1, 3), (2, 4)):
                self.start(arena, "arcade")
                for seat in set(SEATS) - set(guarded):
                    self.game.forfeit(seat)
                self.game.steps_to_serve = 0
                wall = next(seat for seat in SEATS if seat not in guarded)
                self.throw(wall, out=1.5)
                goals = len(self.game.goals)
                for _ in range(60 * 20):
                    self.game.step()
                    if len(self.game.goals) > goals or self.game.rally:
                        break
                else:
                    self.fail(f"Nobody could reach the ball in {arena}")

    def test_the_ball_stays_on_the_table(self):
        for arena in ("skyline", "emberforge", "tidegate"):
            self.start(arena, "arcade")
            while not self.game.winner:
                self.game.step()
                self.assertLess(max(abs(self.game.x), abs(self.game.z)), HALF + 0.5)

    def test_an_attack_that_disturbs_hits_every_rival(self):
        self.start(style="arcade")
        for seat, character in zip(SEATS, ("nulla", "brakk", "rusk", "lumen")):
            self.game.set_character(seat, character)
        self.assertFalse(self.game.attack(1))
        self.game.forfeit(4)
        self.game.players[1].energy = 4
        self.assertTrue(self.game.attack(1))
        slowed = [seat for seat in SEATS if "stasis" in self.game.players[seat].effects]
        self.assertEqual(slowed, [2, 3])

    def test_a_strike_works_until_somebody_returns_the_ball(self):
        self.start(style="arcade")
        self.game.set_character(1, "brakk")
        self.game.players[1].energy = 4
        self.game.attack(1)
        self.throw(1)
        self.game.step()
        fast = self.game._ball_speed_now()
        self.throw(2)
        self.game.velocity_x, self.game.velocity_z = -fast, 0
        self.game.step()
        self.assertGreater(fast, 0.14)
        self.assertLess(self.game._ball_speed_now(), 0.12)

    def test_a_feint_turns_in_the_middle(self):
        self.start(style="arcade")
        self.game.last_hit, self.game.strikes = 3, ["feint"]
        self.throw(4, out=-0.05)
        self.game.step()
        _, slide = to_player(3, self.game.velocity_x, self.game.velocity_z)
        self.assertGreater(abs(slide), 0.03)
        self.assertEqual(self.game.strikes, [])

    def test_a_hidden_ball_gives_nothing_away(self):
        self.start(style="arcade")
        self.game.last_hit, self.game.strikes = 1, ["blind_spot"]
        self.game.x, self.game.z = 0, 1
        self.assertEqual(self.game.ball(), (0, 0, 0, 0))
        self.assertTrue(self.game.update()["arcade"]["is_hidden"])

    def test_wind_and_curves_do_not_speed_up_the_ball(self):
        self.start("skyline", "arcade")
        self.game.wind, self.game.curve = math.pi / 2, 0.012
        self.throw(1, out=0)
        for _ in range(20):
            self.game.step()
        self.assertAlmostEqual(self.game._ball_speed_now(), 0.1 * 1.0005**20, places=4)
        self.assertGreater(self.game.velocity_z, 0.02)

    def test_a_shield_saves_a_life_once(self):
        self.start(style="arcade")
        self.game.players[3].effects = {"shield": 1000}
        self.throw(3, along=2.5)
        for _ in range(10):
            self.game.step()
        self.assertEqual(self.game.players[3].lives, LIVES)
        self.assertNotIn("shield", self.game.players[3].effects)

    def test_the_computer_looks_once_a_second_and_uses_the_keys(self):
        for level in LEVELS:
            self.start(style="arcade")
            # By chance, the ball might otherwise not come to this side at all.
            self.throw(3, along=2.5)
            computer = FourComputer(3, level)
            looks, sent = [], []
            control = self.game.control
            self.game.control = lambda seat, message: (
                sent.append((seat, message["action"])), control(seat, message)
            )
            for step in range(60 * 15):
                before = computer.looks
                computer.play(self.game)
                if computer.looks > before:
                    looks.append(step)
                self.game.step()
                if self.game.is_out(3) or self.game.winner:
                    break
            gaps = [later - earlier for earlier, later in zip(looks, looks[1:])]
            self.assertGreaterEqual(min(gaps), STEPS_BETWEEN_LOOKS)
            self.assertEqual({seat for seat, _ in sent}, {3})
            self.assertLessEqual(
                {action for _, action in sent}, {"paddle_move", "paddle_stop", "attack"}
            )


class FourMatchTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.users = [create_user(name) for name in ("alice", "bob", "carol", "dave", "eve")]

    async def join(self, user, query=""):
        return await self.open(user, "", f"&game=four{query}")

    async def close(self, *sockets):
        for socket in sockets:
            await socket.disconnect()

    async def names_at(self, socket, count):
        while len(players := (await self.wait_for(socket, "table"))["players"]) != count:
            pass
        return [player["name"] for player in players]

    async def test_four_people_play_a_match_to_its_end(self):
        sockets = [await self.join(user) for user in self.users[:4]]
        players = (await self.wait_for(sockets[0], "players"))["players"]
        self.assertEqual([player["name"] for player in players], ["alice", "bob", "carol", "dave"])
        self.assertEqual([player["seat"] for player in players], [1, 2, 3, 4])
        await self.wait_for(sockets[2], "start_game")
        await sockets[2].send_json_to({"action": "paddle_move", "speed": 0.1})
        while not (update := await self.wait_for(sockets[0], "update"))["paddles"][2]:
            pass
        self.assertEqual(update["paddles"][3], 0)
        ends = [await self.wait_for(socket, "end_game") for socket in sockets]
        self.assertEqual({end["winner_seat"] for end in ends}, {ends[0]["placing"][0]})
        rewards = [await self.wait_for(socket, "reward") for socket in sockets]
        match = await Match.objects.aget()
        self.assertEqual((match.game, match.mode, match.user_one_id), ("four", "online", None))
        self.assertEqual(match.summary["placing"], ends[0]["placing"])
        seats = [seat async for seat in MatchPlayer.objects.select_related("user")]
        self.assertEqual(len(seats), 4)
        for seat, reward in zip(seats, rewards):
            rivals_beaten = 3 - match.summary["placing"].index(seat.seat)
            self.assertEqual(
                seat.experience_gained,
                rivals_beaten * 16 + seat.hits * 5 + (WIN_BONUS if rivals_beaten == 3 else 0),
            )
            self.assertEqual(reward["experience"], seat.experience_gained)
            self.assertEqual(seat.is_winner, rivals_beaten == 3)
        self.assertEqual(registry.matches, {})
        await self.close(*sockets)

    async def test_a_match_for_two_and_one_for_four_do_not_mix(self):
        alice = await self.join(self.users[0])
        bob = await self.open(self.users[1], "")
        await self.wait_for(alice, "created")
        await self.wait_for(bob, "created")
        self.assertEqual(len(registry.matches), 2)
        await self.close(alice, bob)

    async def test_leaving_the_queue_frees_only_that_seat(self):
        alice, bob, carol = [await self.join(user) for user in self.users[:3]]
        await self.names_at(carol, 3)
        await self.close(alice)
        self.assertEqual(await self.names_at(carol, 2), ["bob", "carol"])
        dave = await self.join(self.users[3])
        self.assertEqual(await self.names_at(carol, 3), ["bob", "carol", "dave"])
        self.assertEqual(len(registry.matches), 1)
        await self.close(bob, carol, dave)
        self.assertEqual(registry.matches, {})

    async def test_everyone_accepts_an_online_match(self):
        with mock.patch.object(MODES["online"], "accept_seconds", 5000):
            sockets = [await self.join(user) for user in self.users[:4]]
            for socket in sockets:
                await self.wait_for(socket, "found")
            for socket in sockets[:3]:
                await socket.send_json_to({"action": "accept"})
            await sockets[3].send_json_to({"action": "decline"})
            for socket in sockets[:3]:
                await self.wait_for(socket, "requeued")
            eve = await self.join(self.users[4])
            for socket in (*sockets[:3], eve):
                await self.wait_for(socket, "found")
                await socket.send_json_to({"action": "accept"})
            await self.wait_for(eve, "start_game")
            await self.close(*sockets, eve)

    async def test_computers_come_when_everyone_who_waits_agrees(self):
        alice, bob = [await self.join(user) for user in self.users[:2]]
        await self.names_at(alice, 2)
        await alice.send_json_to({"action": "fill"})
        while not (await self.wait_for(bob, "table"))["votes"]:
            pass
        await bob.send_json_to({"action": "fill"})
        players = (await self.wait_for(alice, "players"))["players"]
        self.assertEqual([player["is_computer"] for player in players], [False, False, True, True])
        self.assertEqual(len({player["character"] for player in players}), 4)
        await self.wait_for(alice, "end_game")
        await self.wait_for(alice, "reward")
        self.assertEqual((await Match.objects.aget()).level, "medium")
        await self.close(alice, bob)

    async def test_one_person_with_computers_is_practice(self):
        alice = await self.join(self.users[0])
        await alice.send_json_to({"action": "fill"})
        self.assertEqual((await self.wait_for(alice, "players"))["mode"], "computer")
        end = await self.wait_for(alice, "end_game")
        await real_sleep(0.1)
        player = await MatchPlayer.objects.aget(match=end["record_id"], user=self.users[0])
        self.assertIsNone(player.experience_gained)
        await self.close(alice)

    @mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0.002))
    @mock.patch("game.engine.live.SECONDS_TO_RETURN", 100)
    async def test_the_match_goes_on_without_somebody_who_left(self):
        sockets = [await self.join(user) for user in self.users[:4]]
        await self.wait_for(sockets[1], "update")
        await sockets[0].disconnect()
        await self.wait_for(sockets[1], "reconnecting")
        while 1 not in (await self.wait_for(sockets[1], "score"))["placing"]:
            pass
        await self.wait_for(sockets[1], "start_game")
        await self.wait_for(sockets[1], "update")
        # Giving up doesn't make the others wait.
        await sockets[1].send_json_to({"action": "leave"})
        while 2 not in (score := await self.wait_for(sockets[2], "score"))["placing"]:
            pass
        self.assertEqual(score["placing"][-2:], [2, 1])
        await self.wait_for(sockets[2], "end_game")
        await self.close(*sockets[1:])

    @mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0.002))
    async def test_a_player_who_is_out_can_look_for_the_next_match(self):
        sockets = [await self.join(user) for user in self.users[:4]]
        await self.wait_for(sockets[0], "update")
        match = next(iter(registry.matches.values()))
        again = await self.join(self.users[0])
        await self.wait_for(again, "reconnected")
        match.game.forfeit(1)
        next_match = await self.join(self.users[0])
        await self.wait_for(next_match, "created")
        await self.wait_for(sockets[1], "end_game")
        await self.close(*sockets, again, next_match)

    # On a busy computer, the short seconds of the tests can pass before all of them are there.
    @mock.patch.object(four_live, "SECONDS_FOR_GUESTS", 5000)
    async def test_a_party_plays_together_with_computers(self):
        party = self.users[:3]
        match = await self.open_party(party)
        path = f"match/{match.id}/"
        stranger = await self.open(self.users[4], path)
        await self.wait_for(stranger, "error")
        sockets = [await self.open(user, path) for user in party]
        players = (await self.wait_for(sockets[2], "players"))["players"]
        self.assertEqual({player["name"] for player in players[:3]}, {"alice", "bob", "carol"})
        self.assertTrue(players[3]["is_computer"])
        await self.wait_for(sockets[0], "end_game")
        self.assertEqual((await Match.objects.aget()).mode, "private")
        await self.close(*sockets, stranger)

    async def open_party(self, users):
        return registry.add_party(users, ball_speed=0.1)

    async def test_a_party_does_not_wait_for_ever(self):
        match = await self.open_party(self.users[:2])
        alice = await self.open(self.users[0], f"match/{match.id}/")
        with mock.patch.object(four_live, "SECONDS_FOR_GUESTS", 1):
            players = (await self.wait_for(alice, "players"))["players"]
        self.assertEqual([player["is_computer"] for player in players], [False, True, True, True])
        await self.close(alice)

    async def test_a_party_that_never_comes_is_forgotten(self):
        await self.open_party(self.users[:2])
        await real_sleep(1)
        self.assertEqual(registry.matches, {})

    async def test_a_full_server_opens_no_party(self):
        with mock.patch.object(registry, "MATCH_LIMIT", 0):
            self.assertIsNone(await self.open_party(self.users[:2]))

    async def test_whoever_stayed_can_play_again(self):
        sockets = [await self.join(user) for user in self.users[:4]]
        for socket in sockets:
            await self.wait_for(socket, "end_game")
        await sockets[3].disconnect()
        for socket in sockets[:3]:
            await socket.send_json_to({"action": "rematch"})
        players = (await self.wait_for(sockets[0], "players"))["players"]
        self.assertEqual([player["is_computer"] for player in players], [False, False, False, True])
        await self.close(*sockets[:3])

    async def test_the_api_plays_a_match_for_four(self):
        token = await database_sync_to_async(AccessToken.for_user)(self.users[0])
        client = AsyncClient(authorization=f"Bearer {token}")
        response = await client.post(
            "/api/matches", {"game": "four", "mode": "computer"}, content_type="application/json"
        )
        match = response.json()
        self.assertEqual((response.status_code, match["game"]), (201, "four"))
        self.assertEqual(len(match["state"]["paddles"]), 4)
        response = await client.post(
            f"/api/matches/{match['id']}/control",
            {"action": "move", "direction": "up"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        refused = await client.post(
            "/api/matches", {"game": "four", "mode": "local"}, content_type="application/json"
        )
        self.assertEqual(refused.status_code, 400)
        await client.delete(f"/api/matches/{match['id']}")
        await real_sleep(0.1)

    async def test_the_level_of_players_is_known(self):
        await User.objects.filter(id=self.users[0].id).aupdate(level=4.5)
        alice = await self.join(self.users[0])
        await alice.send_json_to({"action": "fill"})
        self.assertEqual((await self.wait_for(alice, "players"))["players"][0]["level"], 4.5)
        await self.close(alice)
