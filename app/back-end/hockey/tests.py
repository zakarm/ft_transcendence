import math
import random
from unittest import mock

from django.test import SimpleTestCase
from rest_framework.test import APIClient, APITestCase

from authentication.tests import create_user
from career.history import filter_seats, get_page
from dashboards.models import Friendship, Notification
from game.engine import registry
from game.engine.arsenal import ARENAS, CHARACTERS
from game.engine.pong import LEFT, RIGHT, SERVE_STEPS
from game.engine.table import TABLE_WIDTH
from game.models import Match, MatchPlayer
from game.tests import GameTestCase, real_sleep

from .computer import LEVELS, HockeyComputer
from .models import HockeyRating
from .rink import CORNER, GOAL_REACH, GOAL_X, MAX_MALLET_SPEED, PUCK_RADIUS
from .rules import HOLD_STEPS, Hockey


def place(game, x, z, velocity_x=0, velocity_z=0):
    game.steps_to_serve = 0
    game.x, game.z = x, z
    game.velocity_x, game.velocity_z = velocity_x, velocity_z


def run(game, steps):
    """The events of these steps."""
    for _ in range(steps):
        game.step()
    return [event["type"] for event in game.take_events()]


class RulesTest(SimpleTestCase):
    def setUp(self):
        random.seed(1)
        self.game = Hockey()
        self.game.start()
        self.game.take_events()

    def test_a_puck_in_the_goal_scores_and_goes_to_whoever_let_it_in(self):
        self.game.control(1, {"action": "mallet_to", "x": 4.6, "z": 2})
        run(self.game, 60)
        place(self.game, 3, 0, 0.2)
        self.assertIn("score", run(self.game, 15))
        self.assertEqual(self.game.scores, {1: 0, 2: 1})
        self.assertGreater(self.game.x, 0)
        self.assertEqual(self.game.players[1].conceded_zones, [0, 0, 1, 0, 0])
        run(self.game, SERVE_STEPS)
        self.assertEqual((self.game.velocity_x, self.game.velocity_z), (0, 0))

    def test_beside_the_goal_the_puck_comes_back(self):
        place(self.game, 4, 1.4, 0.2)
        self.assertIn("wall", run(self.game, 8))
        self.assertLess(self.game.velocity_x, 0)

    def test_a_post_stops_the_puck(self):
        self.game.mallets[RIGHT].target = 1, -2
        run(self.game, 40)
        place(self.game, 4, GOAL_REACH - 0.02, 0.2)
        self.assertIn("wall", run(self.game, 10))
        self.assertLess(self.game.velocity_x, 0)

    def test_seven_goals_win(self):
        self.game.scores = {1: 0, 2: 6}
        self.game.control(1, {"action": "mallet_to", "x": 1, "z": 2})
        run(self.game, 40)
        place(self.game, 4, 0, 0.2)
        run(self.game, 10)
        self.assertEqual(self.game.winner, 2)

    def test_nothing_leaves_the_rink(self):
        for arena in ARENAS:
            game = Hockey(0.15, arena, "arcade")
            for seat, character in zip((1, 2), random.sample(list(CHARACTERS), 2)):
                game.set_character(seat, character)
            game.start()
            for step in range(6000):
                if step % 10 == 0:
                    for seat in (1, 2):
                        x, z = random.uniform(-5, 5), random.uniform(-3, 3)
                        game.control(seat, {"action": "mallet_to", "x": x, "z": z})
                        game.control(seat, {"action": "attack"})
                game.scores = {1: 0, 2: 0}
                game.step()
                self.assertLessEqual(abs(game.z), TABLE_WIDTH / 2 - PUCK_RADIUS + 1e-6, arena)
                if abs(game.z) > GOAL_REACH:
                    self.assertLessEqual(abs(game.x), GOAL_X - PUCK_RADIUS + 1e-6, arena)
                for side, mallet in game.mallets.items():
                    self.assertGreaterEqual(mallet.x * side, mallet.radius - 1e-6, arena)
                    self.assertLessEqual(abs(mallet.z), TABLE_WIDTH / 2 - mallet.radius + 1e-6)

    def test_corners_are_round(self):
        place(self.game, GOAL_X - 0.6, TABLE_WIDTH / 2 - 0.6, 0.2, 0.2)
        run(self.game, 1)
        from_center = math.hypot(
            self.game.x - (GOAL_X - CORNER), self.game.z - (TABLE_WIDTH / 2 - CORNER)
        )
        self.assertLessEqual(from_center, CORNER - PUCK_RADIUS + 0.2)
        run(self.game, 3)
        self.assertLess(self.game.velocity_x + self.game.velocity_z, 0)

    def test_a_mallet_has_a_fastest_speed_and_stays_in_its_half(self):
        mallet = self.game.mallets[RIGHT]
        self.game.control(1, {"action": "mallet_to", "x": -5, "z": 0})
        before = mallet.x
        self.game.step()
        self.assertAlmostEqual(before - mallet.x, MAX_MALLET_SPEED)
        run(self.game, 120)
        self.assertAlmostEqual(mallet.x, mallet.radius)

    def test_two_keys_are_not_faster_than_one(self):
        mallet = self.game.mallets[LEFT]
        self.game.control(2, {"action": "mallet_move", "x": 1, "z": 1})
        self.game.step()
        self.assertAlmostEqual(math.hypot(mallet.velocity_x, mallet.velocity_z), MAX_MALLET_SPEED)
        self.game.control(2, {"action": "mallet_move"})
        self.game.step()
        self.assertEqual((mallet.velocity_x, mallet.velocity_z), (0, 0))

    def test_nonsense_is_no_move(self):
        self.assertFalse(self.game.control(1, {"action": "paddle_move", "speed": 1}))
        self.game.control(1, {"action": "mallet_to", "x": "nan", "z": "inf"})
        run(self.game, 60)
        self.assertTrue(math.isfinite(self.game.mallets[RIGHT].x))
        with self.assertRaises(TypeError):
            self.game.control(1, {"action": "mallet_to"})

    def test_a_mallet_sends_the_puck_away(self):
        place(self.game, 3, 0)
        self.game.control(1, {"action": "mallet_to", "x": 2, "z": 0})
        self.assertIn("hit", run(self.game, 10))
        self.assertLess(self.game.velocity_x, -0.1)
        self.assertEqual((self.game.rally, self.game.last_hit), (1, 1))

    def test_pushing_the_puck_around_is_one_hit(self):
        place(self.game, 3, 0)
        for step in range(300):
            x = self.game.x + (0.5 if step % 20 < 12 else 1)
            self.game.control(1, {"action": "mallet_to", "x": x, "z": self.game.z})
            self.game.step()
            if self.game.x < 0:
                break
        self.assertEqual(self.game.players[1].hits, 1)

    def test_keeping_the_puck_gives_it_to_the_rival(self):
        self.game.mallets[RIGHT].target = 4.5, 2
        place(self.game, 2, 0)
        self.game.rally = 1
        self.assertIn("held", run(self.game, HOLD_STEPS + 1))
        self.assertLess(self.game.x, 0)
        self.assertEqual(self.game.scores, {1: 0, 2: 0})

    def test_a_match_that_nobody_plays_ends(self):
        run(self.game, 14 * (HOLD_STEPS + SERVE_STEPS + 2))
        self.assertTrue(self.game.winner)

    def test_attacks_and_orbs_work_on_the_rink(self):
        game = Hockey(0.1, "court", "arcade")
        for character, check in (
            ("brakk", lambda: game.strikes == ["hammerfall"] and game._ball_speed_now() > 0.2),
            ("tamsin", lambda: game.curve != 0),
        ):
            game.start()
            game.set_character(1, character)
            game.players[1].energy = 4
            game.mallets[RIGHT].x, game.mallets[RIGHT].z = 4, 0
            place(game, 3, 0)
            self.assertTrue(game.attack(1))
            game.control(1, {"action": "mallet_to", "x": 2.4, "z": 0})
            for _ in range(20):
                game.step()
                if game.last_hit:
                    break
            self.assertTrue(check(), character)
        game.set_character(1, "oriel")
        game.players[1].energy = 4
        game.attack(1)
        game.step()
        self.assertAlmostEqual(game.mallets[RIGHT].radius, 0.63)
        game.orb = {"kind": "shield", "x": 0, "z": game.mallets[RIGHT].z, "side": RIGHT}
        place(game, -3, 2)
        run(game, 60)
        self.assertEqual(game.players[1].orbs, 1)

    def test_a_shield_stops_one_goal(self):
        game = Hockey(0.1, "court", "arcade")
        game.start()
        game.mallets[RIGHT].target = 1, 2
        run(game, 40)
        game.players[1].effects = {"shield": 500}
        place(game, 4, 0, 0.2)
        self.assertIn("block", run(game, 8))
        self.assertLess(game.velocity_x, 0)
        self.assertEqual(game.scores, {1: 0, 2: 0})

    def test_the_computer_finishes_a_match_at_every_level(self):
        for level in LEVELS:
            game = Hockey(0.1, "tidegate", "arcade")
            game.set_character(1, "lumen")
            game.set_character(2, "nulla")
            computers = [HockeyComputer(1, level), HockeyComputer(2, "easy")]
            game.start()
            while not game.winner and game.steps_played < 60 * 60 * 30:
                for computer in computers:
                    computer.play(game)
                game.step()
            self.assertTrue(game.winner, level)
            self.assertEqual(len(game.points), sum(game.scores.values()))


class LiveTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob = map(create_user, ("alice", "bob"))

    async def test_an_online_match_changes_the_ratings(self):
        alice = await self.open(self.alice, "", "&game=hockey")
        bob = await self.open(self.bob, "", "&game=hockey")
        opponents = await self.wait_for(alice, "opponents")
        self.assertEqual(opponents["level"], None)
        await alice.send_json_to({"action": "mallet_to", "x": 2, "z": 1})
        while (update := await self.wait_for(bob, "update"))["mallets"][1][0] > 3.5:
            pass
        self.assertEqual(update["mallets"][0], [-4, 0])
        end = await self.wait_for(alice, "end_game")
        rewards = [await self.wait_for(player, "reward") for player in (alice, bob)]
        loser, winner = sorted(rewards, key=lambda reward: reward["rating_after"])
        self.assertEqual((winner["rating_before"], winner["rating_after"]), (1000, 1016))
        self.assertEqual((loser["rating_after"], loser["rank_after"]), (984, 2))
        self.assertIsNone(winner["crest_before"])
        self.assertEqual(winner["rank_after"], 1)
        await real_sleep(0.1)
        match = await Match.objects.aget(match_id=end["record_id"])
        self.assertEqual((match.game, match.user_one_id, match.ball_speed), ("hockey", None, None))
        self.assertEqual(
            match.summary["ratings"],
            {"1": match.summary["ratings"]["1"], "2": match.summary["ratings"]["2"]},
        )
        # Experience and levels belong to Pong.
        await self.alice.arefresh_from_db()
        self.assertFalse(self.alice.score)
        await alice.disconnect()
        await bob.disconnect()

    async def test_players_of_two_games_do_not_meet(self):
        alice = await self.open(self.alice, "", "&game=hockey")
        bob = await self.open(self.bob, "")
        await self.wait_for(alice, "connection_ack")
        await self.wait_for(bob, "connection_ack")
        self.assertEqual(
            sorted(match.game.name for match in registry.matches.values()), ["hockey", "pong"]
        )
        await alice.disconnect()
        await bob.disconnect()

    async def test_a_match_with_a_friend_is_not_ranked(self):
        await Friendship.objects.acreate(user_from=self.alice, user_to=self.bob, is_accepted=True)
        query = f"&private={self.alice.id}_{self.bob.id}&game=hockey"
        invitation = await self.open(self.alice, "private/", query)
        room = (await self.wait_for(invitation, "generated"))["room_name"]
        link = (await Notification.objects.aget(user=self.bob)).link
        self.assertTrue(link.endswith(f"/game/hockey?room={room}"))
        alice = await self.open(self.alice, "", f"&private=true&room={room}")
        bob = await self.open(self.bob, "", f"&private=true&room={room}")
        self.assertEqual(registry.matches[room].game.name, "hockey")
        await self.wait_for(alice, "end_game")
        await self.wait_for(bob, "end_game")
        await real_sleep(0.1)
        self.assertEqual(await HockeyRating.objects.acount(), 0)
        self.assertEqual((await Match.objects.aget()).mode, "private")
        for socket in (invitation, alice, bob):
            await socket.disconnect()


class ApiTest(APITestCase):
    def setUp(self):
        registry.matches.clear()
        self.addCleanup(registry.matches.clear)
        self.alice, self.bob = map(create_user, ("alice", "bob"))
        self.client.force_authenticate(self.alice)

    def test_the_leaderboard(self):
        HockeyRating.objects.create(user=self.alice, rating=1010, best=1040, played=3, wins=2)
        HockeyRating.objects.create(user=self.bob, rating=1250, best=1250, played=4, wins=4)
        board = self.client.get("/api/hockey/leaderboard").data
        self.assertEqual([row["username"] for row in board["players"]], ["bob", "alice"])
        self.assertEqual((board["me"]["position"], board["me"]["tier"]), (2, "silver"))
        self.assertEqual(APIClient().get("/api/hockey/leaderboard").status_code, 401)

    def test_practice_through_the_api(self):
        with mock.patch("game.engine.live.LiveMatch.launch"):
            match = self.client.post(
                "/api/matches",
                {"game": "hockey", "mode": "computer", "level": "easy"},
                format="json",
            )
            self.assertEqual(match.status_code, 201)
            self.assertEqual(match.data["state"]["table"]["goal_width"], 2 * GOAL_REACH)
            path = f"/api/matches/{match.data['id']}/control"
            self.client.post(path, {"action": "move", "direction": "left"}, format="json")
        mallet = registry.matches[match.data["id"]].game.mallets[RIGHT]
        self.assertEqual(mallet.wanted, (-1, 0))
        refused = self.client.post(
            "/api/matches", {"game": "hockey", "mode": "local"}, format="json"
        )
        self.assertEqual(refused.status_code, 400)

    def test_a_match_in_the_career(self):
        match = Match.objects.create(
            game="hockey",
            match_start="2026-01-01T10:00Z",
            match_end="2026-01-01T10:04Z",
            seconds_played=200,
            summary={"ratings": {"1": [1000, 1016], "2": [1000, 984]}},
        )
        for seat, user in enumerate((self.alice, self.bob), start=1):
            MatchPlayer.objects.create(
                match=match, seat=seat, user=user, name=user.username, is_winner=seat == 1
            )
        row = get_page(filter_seats(self.bob, game="hockey"))["matches"][0]
        self.assertIsNone(row["place"])
        self.assertEqual((row["game"], row["won"], row["rating"]), ("hockey", False, [1000, 984]))
        page = self.client.get(f"/api/statistics/matches/{match.match_id}").data
        self.assertEqual(page["head_to_head"], {1: 1, 2: 0})
