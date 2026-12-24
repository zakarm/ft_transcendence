import asyncio
import random
from unittest import mock

from asgiref.sync import sync_to_async
from django.test import AsyncClient, SimpleTestCase
from rest_framework_simplejwt.tokens import AccessToken

from authentication.models import User
from authentication.tests import create_user
from dashboards.models import Friendship, Notification
from dashboards.utils import get_total_games

from .engine import registry
from .engine.arsenal import ARENAS, ATTACKS, CHARACTERS, FULL_ENERGY
from .engine.computer import LEVELS, STEPS_BETWEEN_LOOKS, Computer
from .engine.pong import LEFT, RIGHT, STEPS_BETWEEN_ORBS, STEPS_PER_SECOND, Pong
from .engine.table import MAX_PADDLE_SPEED, gate_z
from .models import Match, MatchPlayer
from .records import WIN_BONUS, add_experience
from .tests import GameTestCase, real_sleep


class PongTest(SimpleTestCase):
    def setUp(self):
        self.game = Pong(0.1)
        self.game.start()
        self.game.take_events()

    def put_ball(self, x, z, velocity_x, velocity_z):
        self.game.x, self.game.z = x, z
        self.game.velocity_x, self.game.velocity_z = velocity_x, velocity_z

    def events(self):
        return [event["type"] for event in self.game.take_events()]

    def test_paddles_move_at_a_legal_speed_and_stay_on_the_table(self):
        self.put_ball(0, 0, 0, 0)
        self.game.control(1, {"action": "paddle_move", "speed": 50})
        self.game.control(2, {"action": "paddle_move", "speed": -50})
        self.game.step()
        self.assertEqual(self.game.paddles, {RIGHT: 0.1, LEFT: -0.1})
        for _ in range(100):
            self.game.step()
        self.assertEqual(self.game.paddles, {RIGHT: 2, LEFT: -2})

    def test_both_paddles_send_the_ball_back(self):
        for side, seat in ((RIGHT, 1), (LEFT, 2)):
            self.put_ball(side * 4.55, 0, side * 0.1, 0)
            self.game.step()
            self.assertLess(self.game.velocity_x * side, 0)
            self.assertEqual(self.game.players[seat].hits, 1)
            self.assertEqual(self.events(), ["hit"])

    def test_a_late_paddle_does_not_save_the_point(self):
        self.put_ball(4.75, 0.55, 0.1, 0)
        for _ in range(5):
            self.game.step()
        self.assertEqual(self.game.scores, {1: 0, 2: 1})

    def test_the_ball_stays_between_the_walls(self):
        self.put_ball(0, 0, 0, 0.15)
        for _ in range(500):
            self.game.step()
            self.assertLess(abs(self.game.z), 2.8)
        self.assertEqual(set(self.events()), {"wall"})

    def test_a_point_is_followed_by_a_serve_after_a_moment(self):
        self.put_ball(4.95, 2, 0.1, 0)
        self.game.step()
        self.assertEqual(self.events(), ["score", "serve"])
        for _ in range(STEPS_PER_SECOND):
            self.game.step()
            self.assertEqual(self.game.x, 0)
        self.game.step()
        self.assertNotEqual(self.game.x, 0)

    def test_seven_points_win_and_are_summed_up(self):
        for _ in range(7):
            self.game.steps_to_serve = 0
            self.put_ball(-4.95, 2, -0.1, 0)
            self.game.step()
        self.assertEqual(self.game.winner, 1)
        summary = self.game.summary()
        self.assertEqual([point["seat"] for point in summary["points"]], [1] * 7)
        self.assertEqual(summary["top_ball_speed"], 6)

    def test_each_point_and_player_is_described(self):
        self.game.steps_to_serve = 0
        # Seat 1 hits with the left end of the paddle, then the ball passes seat 2 on their right.
        self.put_ball(4.55, 0.45, 0.1, 0)
        for _ in range(3):
            self.game.step()
        self.put_ball(-4.95, 2.2, -0.1, 0)
        self.game.step()
        point = self.game.summary()["points"][0]
        self.assertEqual((point["seat"], point["hits"], point["last_hit"]), (1, 1, 1))
        self.assertEqual(point["z"], 2.2)
        self.assertEqual(self.game.player_summary(1)["hit_zones"], [1, 0, 0, 0, 0])
        self.assertEqual(self.game.player_summary(2)["conceded_zones"], [0, 0, 0, 0, 1])

    def test_giving_up_makes_the_other_player_win(self):
        for seat, winner in ((1, 2), (2, 1)):
            game = Pong()
            game.forfeit(seat)
            self.assertEqual((game.winner, game.scores[winner]), (winner, 7))


class ArcadeTest(SimpleTestCase):
    def play(self, arena="court", first="brakk", second="nulla", style="arcade"):
        self.game = Pong(0.1, arena=arena, style=style)
        self.game.set_character(1, first)
        self.game.set_character(2, second)
        self.game.start()
        self.game.wind = 0
        self.game.take_events()
        return self.game

    def put_ball(self, x, z, velocity_x, velocity_z):
        self.game.x, self.game.z = x, z
        self.game.velocity_x, self.game.velocity_z = velocity_x, velocity_z

    def steps(self, count):
        for _ in range(count):
            self.game.step()

    def attack(self, seat):
        self.game.players[seat].energy = FULL_ENERGY
        self.assertTrue(self.game.control(seat, {"action": "attack"}))

    def return_ball(self, side, **attributes):
        """The paddle on this side hits the ball in the middle."""
        self.put_ball(side * 4.55, 0, side * 0.1, attributes.get("velocity_z", 0))
        self.game.step()

    def test_an_attack_needs_four_returns(self):
        game = self.play()
        for _ in range(FULL_ENERGY):
            self.assertFalse(game.control(1, {"action": "attack"}))
            self.return_ball(RIGHT)
        self.assertTrue(game.control(1, {"action": "attack"}))
        self.assertFalse(game.control(1, {"action": "attack"}))
        self.assertEqual(game.player_summary(1)["attacks"], 1)

    def test_a_faster_return_lasts_until_the_rival_sends_it_back(self):
        game = self.play()
        self.attack(1)
        self.return_ball(RIGHT)
        self.assertAlmostEqual(game.velocity_x, -0.16, 2)
        self.return_ball(LEFT)
        self.put_ball(-4.55, 0, -0.16, 0)
        self.assertEqual((game.strikes, game.boost), ([], 1))

    def test_attacks_on_the_rivals_paddle(self):
        game = self.play(first="nulla", second="vireo")
        self.attack(1)
        game.control(2, {"action": "paddle_move", "speed": 0.1})
        game.step()
        self.assertAlmostEqual(game.paddles[LEFT], 0.035)
        self.attack(2)
        game.control(1, {"action": "paddle_move", "speed": 0.1})
        game.step()
        self.assertAlmostEqual(game.paddles[RIGHT], -0.1)
        for _ in range(3 * STEPS_PER_SECOND):
            self.put_ball(0, 0, 0.001, 0)
            game.step()
        self.assertEqual((game.players[1].pace, game.players[2].pace), (1, 1))

    def test_a_barrier_stops_every_goal_and_a_shield_one(self):
        game = self.play(first="aldric", second="oriel")
        self.attack(1)
        self.attack(2)
        self.assertEqual(game.players[2].length, 1.8)
        game.players[2].effects["shield"] = 1000
        for side, saves in ((RIGHT, 2), (LEFT, 1)):
            for _ in range(saves):
                self.put_ball(side * 4.95, 2.3, side * 0.1, 0)
                game.step()
                self.assertLess(game.velocity_x * side, 0)
        self.assertEqual(game.scores, {1: 0, 2: 0})
        self.put_ball(-4.95, 2.3, -0.1, 0)
        game.step()
        self.assertEqual(game.scores, {1: 1, 2: 0})

    def test_a_curve_and_a_feint_change_where_the_ball_goes(self):
        for character in ("tamsin", "rusk"):
            with self.subTest(character=character):
                game = self.play(first=character)
                self.attack(1)
                self.return_ball(RIGHT, velocity_z=0.03)
                before = game.velocity_z
                self.steps(60)
                self.assertGreater(abs(game.velocity_z - before), 0.05)

    def test_a_hidden_ball_gives_nothing_away(self):
        game = self.play(first="lumen")
        self.attack(1)
        self.return_ball(RIGHT)
        self.assertNotEqual(game.update()["ball_position_x"], 0)
        self.put_ball(-1, 1, -0.1, 0.1)
        self.assertTrue(game.update()["arcade"]["is_hidden"])
        self.assertEqual(game.update()["ball_position_z"], 0)
        self.assertEqual(game.state()["ball"]["velocity_z"], 0)
        self.put_ball(-3, 1, -0.1, 0.1)
        self.assertFalse(game.is_hidden())

    def test_orbs_come_to_each_side_in_turn_and_help_who_catches_them(self):
        game = self.play()
        sides = []
        for _ in range(2):
            for _ in range(STEPS_BETWEEN_ORBS):
                self.put_ball(0, 0, 0.001, 0)
                game.step()
            sides.append(game.orb["side"])
            game.orb.update(kind="grow", z=0)
            while game.orb:
                self.put_ball(0, 0, 0.001, 0)
                game.step()
        self.assertEqual(set(sides), {LEFT, RIGHT})
        self.assertEqual([game.players[seat].orbs for seat in (1, 2)], [1, 1])
        self.assertIn("orb", [event["type"] for event in game.take_events()])

    def test_each_arena_has_its_rule(self):
        game = self.play("emberforge")
        self.put_ball(0, 2.35, 0, 0.1)
        game.step()
        self.assertAlmostEqual(game.velocity_z, -0.103, 3)

        game = self.play("frosthollow")
        self.put_ball(0, 0, 0, 0)
        game.control(1, {"action": "paddle_move", "speed": 0.1})
        self.steps(20)
        game.control(1, {"action": "paddle_stop"})
        place = game.paddles[RIGHT]
        self.steps(20)
        self.assertGreater(game.paddles[RIGHT], place + 0.3)

        game = self.play("tidegate")
        self.put_ball(1, gate_z(8), -0.1, 0)
        self.steps(12)
        self.assertGreater(game.velocity_x, 0)

        game = self.game = Pong(0.1, arena="skyline", style="arcade")
        game.start()
        self.put_ball(0, 0, 0.1, 0)
        self.steps(30)
        self.assertGreater(abs(game.z), 0.1)

    def test_the_classic_style_is_plain_pong_in_every_arena(self):
        for arena in ARENAS:
            game = self.play(arena, style="classic")
            self.assertEqual(game.rule, ARENAS["court"])
            for _ in range(FULL_ENERGY):
                self.return_ball(RIGHT)
            self.assertFalse(game.control(1, {"action": "attack"}))
            self.assertNotIn("arcade", game.update())
            for _ in range(STEPS_BETWEEN_ORBS + 1):
                self.put_ball(0, 0, 0.001, 0)
                game.step()
            self.assertIsNone(game.orb)

    def test_every_character_has_an_attack_of_its_own(self):
        self.assertEqual(len(CHARACTERS), 8)
        self.assertEqual(set(CHARACTERS.values()), set(ATTACKS))
        self.assertEqual(len(set(CHARACTERS.values())), 8)


class ComputerTest(SimpleTestCase):
    """The subject's rules for the computer opponent."""

    def setUp(self):
        random.seed(42)
        self.addCleanup(random.seed)

    def play(self, level, seat=2, arena="court", style="arcade", seconds=60):
        game = Pong(LEVELS[level]["ball_speed"], arena=arena, style=style)
        for number, character in ((1, "brakk"), (2, "vireo")):
            game.set_character(number, character)
        computer = Computer(seat, level)
        game.start()
        for _ in range(seconds * STEPS_PER_SECOND):
            computer.play(game)
            game.step()
            if game.winner:
                break
        return game, computer

    def test_it_looks_at_most_once_a_second(self):
        for level in LEVELS:
            game = Pong(LEVELS[level]["ball_speed"])
            computer = Computer(2, level)
            looked_at = []
            look = computer._look

            def note_look(game):
                looked_at.append(game.steps_played)
                look(game)

            computer._look = note_look
            game.start()
            for _ in range(60 * STEPS_PER_SECOND):
                computer.play(game)
                game.step()
                if game.winner:
                    break
            waits = [after - before for before, after in zip(looked_at, looked_at[1:])]
            self.assertGreaterEqual(min(waits), STEPS_BETWEEN_LOOKS)

    def test_between_looks_it_does_not_see_the_ball(self):
        """Where the ball really is changes nothing until the next look."""
        keys = []
        for shift in (0, 1.5):
            random.seed(7)
            game = Pong(0.1)
            computer = Computer(2, "hard")
            game.start()
            computer.play(game)
            game.z += shift
            game.velocity_z = -game.velocity_z if shift else game.velocity_z
            pressed = []
            for _ in range(STEPS_BETWEEN_LOOKS - 1):
                computer.play(game)
                pressed.append(computer.key)
            keys.append(pressed)
        self.assertEqual(*keys)

    def test_it_plays_with_keys_at_the_speed_of_a_person(self):
        for level in LEVELS:
            game = Pong(LEVELS[level]["ball_speed"])
            computer = Computer(2, level)
            game.start()
            with mock.patch.object(game, "control", wraps=game.control) as control:
                for _ in range(20 * STEPS_PER_SECOND):
                    before = game.paddles[LEFT]
                    computer.play(game)
                    game.step()
                    if not game.steps_to_serve:
                        self.assertLessEqual(abs(game.paddles[LEFT] - before), 0.1001)
            sent = [call.args[1] for call in control.call_args_list]
            self.assertEqual(
                {message["action"] for message in sent}, {"paddle_move", "paddle_stop"}
            )
            speeds = {message["speed"] for message in sent if "speed" in message}
            self.assertEqual(speeds, {MAX_PADDLE_SPEED, -MAX_PADDLE_SPEED})

    def test_it_can_win_from_both_sides_and_in_every_arena(self):
        for seat, arena in [(1, "court"), *((2, arena) for arena in ARENAS)]:
            with self.subTest(seat=seat, arena=arena):
                points = {1: 0, 2: 0}
                for _ in range(6):
                    game, _ = self.play("hard", seat, arena)
                    points = {key: points[key] + game.scores[key] for key in points}
                # The other paddle never moves.
                self.assertGreater(points[seat], 1.5 * points[3 - seat])

    def test_it_uses_orbs_and_its_attack(self):
        games = [self.play("hard")[0] for _ in range(12)]
        self.assertGreater(sum(game.players[2].orbs for game in games), 2)
        self.assertGreater(sum(game.players[2].attacks for game in games), 2)


class EventLoopTest(SimpleTestCase):
    def test_a_match_that_a_request_started_can_still_save_after_it(self):
        async def run():
            request_is_over = asyncio.Event()

            async def match():
                await request_is_over.wait()
                return await sync_to_async(lambda: "saved")()

            started = await sync_to_async(registry.on_event_loop)(
                lambda: [asyncio.create_task(match())]
            )
            request_is_over.set()
            return await started[0]

        # Not an async test: Django would keep a thread for the database open around it, and hide
        # the problem.
        self.assertEqual(asyncio.run(run()), "saved")


class MatchApiTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob, self.eve = map(create_user, ("alice", "bob", "eve"))
        self.api = AsyncClient()

    async def call(self, user, method, path="", expected=200, **data):
        response = await getattr(self.api, method)(
            f"/api/matches{path}",
            data or None,
            content_type="application/json",
            headers={"authorization": f"Bearer {AccessToken.for_user(user)}"},
        )
        self.assertEqual(response.status_code, expected, response.content)
        return response.json() if response.content else None

    async def wait_for_status(self, user, match_id, *statuses):
        for _ in range(3000):
            match = await self.call(user, "get", f"/{match_id}")
            if match["status"] in statuses:
                return match
            await real_sleep(0.005)
        self.fail(f"The match is still {match['status']}")

    async def test_a_match_against_the_computer_without_a_websocket(self):
        match = await self.call(self.alice, "post", expected=201, mode="computer", level="hard")
        self.assertEqual(match["status"], "waiting")
        self.assertEqual([p["is_computer"] for p in match["players"]], [False, True])
        path = f"/{match['id']}"
        moved = await self.call(
            self.alice, "post", f"{path}/control", action="move", direction="up"
        )
        self.assertEqual(moved["status"], "starting")
        done = await self.wait_for_status(self.alice, match["id"], "finished")
        self.assertIn(done["winner"], (1, 2))
        record = await self.call(self.bob, "get", f"/records/{done['record_id']}")
        self.assertEqual(record["mode"], "computer")
        self.assertEqual(record["players"][0]["username"], "alice")
        self.assertEqual(max(player["score"] for player in record["players"]), 7)
        self.assertEqual(
            len(record["summary"]["points"]), sum(p["score"] for p in record["players"])
        )
        self.assertEqual((record["level"], record["ended_by"]), ("hard", "score"))
        self.assertEqual(record["ball_speed"], 11.03)
        self.assertEqual((record["style"], record["arena"]), (match["style"], match["arena"]))
        self.assertIn(record["players"][0]["character"], CHARACTERS)
        self.assertIsNone(record["players"][0]["experience_gained"])
        # Practice changes neither the statistics nor the rank.
        await self.alice.arefresh_from_db()
        self.assertEqual((self.alice.score, self.alice.rank), (0, 0))
        self.assertEqual(await asyncio.to_thread(get_total_games, self.alice), 0)

    async def test_players_choose_the_style_arena_and_characters(self):
        match = await self.call(
            self.alice,
            "post",
            expected=201,
            mode="local",
            arena="tidegate",
            characters=["rusk", "oriel"],
        )
        self.assertEqual((match["arena"], match["style"]), ("tidegate", "arcade"))
        self.assertEqual([p["character"] for p in match["players"]], ["rusk", "oriel"])
        await self.call(self.alice, "post", expected=400, mode="local", arena="moon")
        classic = await self.call(
            self.alice, "post", expected=201, mode="computer", style="classic"
        )
        self.assertEqual((classic["arena"], classic["style"]), ("court", "classic"))
        self.assertEqual([p["character"] for p in classic["players"]], [None, None])
        path = f"/{classic['id']}/control"
        await self.call(self.alice, "post", path, 409, action="attack")

    async def test_only_players_who_want_the_same_style_meet(self):
        first = await self.call(self.alice, "post", expected=201, mode="online")
        second = await self.call(
            self.bob, "post", expected=201, mode="online", style="classic"
        )
        third = await self.call(self.eve, "post", expected=201, mode="online")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["id"], third["id"])

    async def test_two_programs_play_each_other(self):
        first = await self.call(self.alice, "post", expected=201, mode="online")
        second = await self.call(self.bob, "post", expected=201, mode="online")
        self.assertEqual(first["id"], second["id"])
        done = await self.wait_for_status(self.bob, first["id"], "finished")
        match = await Match.objects.aget(match_id=done["record_id"])
        self.assertEqual((match.user_one_id, match.user_two_id), (self.alice.id, self.bob.id))
        winner = await MatchPlayer.objects.aget(match=match, is_winner=True)
        self.assertEqual(
            winner.experience_gained, winner.score * 2 + winner.hits * 5 + WIN_BONUS
        )
        self.assertGreater(winner.level_after, 1)

    async def test_only_players_control_a_match(self):
        match = await self.call(self.alice, "post", expected=201, mode="computer")
        path = f"/{match['id']}"
        await self.call(self.eve, "post", f"{path}/control", 404, action="stop")
        await self.call(self.eve, "delete", path, 404)
        await self.call(self.alice, "post", f"{path}/control", 400, action="move")
        await self.call(self.alice, "post", f"{path}/control", 409, action="resume")
        # A new practice match replaces the one before.
        match = await self.call(self.alice, "post", expected=201, mode="computer")
        path = f"/{match['id']}"
        await self.call(self.alice, "delete", path, 204)
        await self.call(self.alice, "get", path, 404)

    async def test_leaving_an_online_match_gives_it_away(self):
        match = await self.call(self.alice, "post", expected=201, mode="online")
        await self.call(self.bob, "post", expected=201, mode="online")
        await self.call(self.alice, "delete", f"/{match['id']}", 204)
        done = await self.wait_for_status(self.bob, match["id"], "finished")
        self.assertEqual(done["winner"], 2)
        record = await Match.objects.aget(match_id=done["record_id"])
        self.assertEqual(record.ended_by, "forfeit")

    async def test_a_private_match_is_for_the_invited_friend(self):
        await self.call(self.alice, "post", expected=403, mode="private", opponent="bob")
        await Friendship.objects.acreate(
            user_from=self.alice, user_to=self.bob, is_accepted=True
        )
        match = await self.call(
            self.alice, "post", expected=201, mode="private", opponent="bob"
        )
        notification = await Notification.objects.aget(user=self.bob)
        self.assertIn(match["id"], notification.link)
        await self.call(self.eve, "post", f"/{match['id']}/join", 404)
        joined = await self.call(self.bob, "post", f"/{match['id']}/join")
        self.assertEqual(joined["status"], "starting")

    async def test_a_full_server_starts_no_more_practice(self):
        with mock.patch.object(registry, "MATCH_LIMIT", 1):
            await self.call(self.alice, "post", expected=201, mode="computer")
            await self.call(self.bob, "post", expected=503, mode="computer")
            await self.call(self.alice, "post", expected=201, mode="computer")
            await self.call(self.bob, "post", expected=201, mode="online")

    # A slower game, so that it is still running when they pause it.
    @mock.patch("game.engine.live.Pace.wait", lambda pace, seconds: real_sleep(0.002))
    async def test_two_friends_share_a_keyboard(self):
        match = await self.call(
            self.alice, "post", expected=201, mode="local", names=["Ann", "Ben"]
        )
        socket = await self.open(self.alice, f"match/{match['id']}/")
        opponents = await self.wait_for(socket, "opponents")
        self.assertEqual(
            (opponents["user1_username"], opponents["user2_username"]), ("Ann", "Ben")
        )
        for seat, speed in ((1, 0.1), (2, -0.1)):
            await socket.send_json_to(
                {"action": "paddle_move", "seat": seat, "speed": speed}
            )
        while not all((update := await self.wait_for(socket, "update"))["paddles"]):
            pass
        self.assertLess(update["paddles"][0], 0)
        self.assertGreater(update["paddles"][1], 0)
        await socket.send_json_to({"action": "pause"})
        await self.wait_for(socket, "pause")
        paused = await self.call(self.alice, "get", f"/{match['id']}")
        self.assertEqual(paused["status"], "paused")
        await socket.send_json_to({"action": "resume"})
        end = await self.wait_for(socket, "end_game")
        self.assertIn(end["winner_seat"], (1, 2))
        self.assertIsNone(end["record_id"])
        self.assertEqual(await Match.objects.acount(), 0)
        await socket.disconnect()

    async def test_leaving_the_page_ends_practice(self):
        match = await self.call(self.alice, "post", expected=201, mode="computer")
        intruder = await self.open(self.eve, f"match/{match['id']}/")
        await self.wait_for(intruder, "error")
        socket = await self.open(self.alice, f"match/{match['id']}/")
        await self.wait_for(socket, "update")
        await socket.disconnect()
        for _ in range(100):
            if not registry.matches:
                break
            await real_sleep(0.01)
        self.assertEqual(registry.matches, {})


class ExperienceTest(GameTestCase):
    def test_level_only_grows_with_experience(self):
        user = create_user("player")
        for level in (1.14, 1.28):
            add_experience(user.id, 7, 0)
            self.assertEqual(User.objects.get(id=user.id).level, level)
