"""Reads what the server's engine writes, and draws it."""

import json
import re
import unittest
from pathlib import Path

from . import helpers
from game.engine import arsenal as server
from game.engine.pong import Pong

from pong_terminal import arsenal, views
from pong_terminal.match import Match
from pong_terminal.steering import Steering


def tell(state, now=10.0, **message):
    state.take(json.dumps({"message": message, "time": "10:00:00"}), now)


def opponents(**more):
    return {
        "action": "opponents",
        "user1": 1, "user1_username": "amal", "level": 3.4,
        "user2": 2, "user2_username": "bo\x1b[2J", "level2": 1,
        "arena": "tidegate", "style": "arcade", "characters": ["lumen", "vireo"], **more,
    }  # fmt: skip


def start(seat):
    state = Match("online")
    tell(state, action="connection_ack", index=seat, Room_name="a" * 32, username="me", mode="online")
    tell(state, **opponents())
    tell(state, action="start_game")
    return state


def screen_of(state, size=(80, 24), now=10.0, is_leaving=False):
    canvas = views.match(size, state, now, Steering(lambda speed: None), False, is_leaving, 3)
    return ["".join(cell[0] for cell in row) for row in canvas.rows]


class MatchTests(unittest.TestCase):
    def test_a_match_from_the_queue_to_the_rematch(self):
        state = Match("online")
        tell(state, action="created")
        tell(state, action="connection_ack", index=2, Room_name="a", username="bo", mode="online")
        self.assertEqual(state.stage, "searching")
        tell(state, action="found", seconds=10, accepted=[1])
        self.assertEqual((state.stage, state.has_accepted), ("found", False))
        picks = {
            "1": {"character": None, "locked": True},
            "2": {"character": "rusk", "locked": False},
        }
        tell(state, action="select", seconds=20, picks=picks)
        self.assertEqual((state.me.character, state.rival_locked), ("rusk", True))
        tell(state, **opponents())
        self.assertEqual((state.stage, state.rival.name, state.rival.level), ("versus", "amal", 3.4))
        tell(state, action="start_game")
        tell(state, action="score", user1score=2, user2score=5)
        self.assertEqual((state.me.score, state.rival.score), (5, 2))
        tell(state, action="end_game", winner_seat=2, summary={"longest_rally": 1, "seconds": 61})
        tell(state, action="reward", experience=60, level_before=1.9, level_after=2.1, rank_after=4)
        tell(state, action="rematch", seats=[1], is_possible=True)
        shown = "\n".join(screen_of(state))
        for text in ("VICTORY", "1 hit ", "1:01", "+60 XP", "Level up!", "amal wants a rematch"):
            self.assertIn(text, shown)
        tell(state, action="connection_ack", index=2, Room_name="b", username="bo", mode="online")
        self.assertEqual((state.stage, state.me.score), ("searching", 0))

    def test_names_are_cleaned(self):
        self.assertEqual(start(1).rival.name, "bo[2J")

    def test_updates_of_the_engine(self):
        for seat in (1, 2):
            with self.subTest(seat=seat):
                game = Pong(arena="tidegate", style="arcade")
                game.set_character(1, "lumen")
                game.set_character(2, "vireo")
                game.start()
                game.move(1, -0.1)
                state = start(seat)
                for tick in range(1200):
                    game.step()
                    if tick == 100:
                        game.players[1].energy = game.players[2].energy = 4
                        game.attack(2)
                    tell(state, action="update", tick=tick, **game.update(), events=game.take_events())
                    if tick == 110:
                        first = state.me if seat == 1 else state.rival
                        self.assertEqual((first.pace, first.effects), (-1, ["crossed"]))
                        self.assertTrue(first.is_charged)
                        self.assertLess(first.z, 0)
                    screen_of(state)

    def test_everyone_sees_themselves_on_the_left(self):
        for seat in (1, 2):
            state = start(seat)
            update = Pong().update()
            # Seat 1 has the right paddle, and its ball comes from the left.
            update["ball_position_x"] = 4 if seat == 1 else -4
            tell(state, action="update", tick=1, **update, events=[])
            canvas = views.match((80, 24), state, 10.0, Steering(lambda _: None), False, False, 0)
            columns = [
                column
                for row in canvas.rows[4:21]
                for column, cell in enumerate(row)
                if "#ffffff" in cell[1:3]
            ]
            self.assertTrue(columns)
            self.assertLess(max(columns), 40)

    def test_a_ball_that_nobody_sees(self):
        state = start(1)
        state.is_hidden = True
        self.assertIsNone(state.ball_place(10))

    def test_the_ball_is_not_guessed_past_a_paddle(self):
        state = start(1)
        state.ball, state.ball_at = (4.5, 2.35, 0.1, 0.1), 10
        self.assertEqual(state.ball_place(11), (4.6, 2.4))

    def test_strange_messages_are_ignored(self):
        state = start(1)
        for text in ("", "[]", "{}", '{"message": 3}', '{"message": {"action": "wave"}}'):
            state.take(text, 1)
        self.assertEqual(state.stage, "playing")

    def test_a_lost_connection_that_nobody_noticed(self):
        state = start(1)
        tell(state, action="update", tick=1, **Pong().update(), events=[])
        state.stage = "lost"
        self.assertTrue(state.is_running)
        tell(state, action="update", tick=2, **Pong().update(), events=[])
        self.assertEqual(state.stage, "playing")

    def test_every_screen_fits_every_size(self):
        state = start(1)
        tell(state, action="update", tick=1, **Pong(style="arcade").update(), events=[])
        tell(state, action="end_game", winner_seat=2, summary={})
        for stage in ("searching", "found", "select", "versus", "playing", "paused", "waiting",
                      "lost", "finished"):  # fmt: skip
            for size in (views.SMALLEST, (80, 24), (211, 60), (60, 90), (300, 18)):
                with self.subTest(stage=stage, size=size):
                    state.stage, state.ends_at = stage, 15
                    rows = screen_of(state, size, is_leaving=True)
                    self.assertEqual(len(rows), size[1])
        views.menu(views.SMALLEST, "t", "n", [("a", "b", "c", True)] * 40, 39, "x", [("k", "m")])
        views.message((5, 2), "title", ["line"] * 9)
        views.too_small((3, 1))

    def test_the_mouse_points_at_the_whole_table(self):
        _, top, scale = views.table_place((80, 24))
        self.assertAlmostEqual(views.pointed_z((80, 24), top), -2.5, delta=0.2)
        self.assertAlmostEqual(views.pointed_z((80, 24), top + 16), 2.5, delta=0.2)


class ArsenalTests(unittest.TestCase):
    """The program has its own copy of the names, so that it works without the rest of the site."""

    def test_the_same_things_as_the_server(self):
        self.assertEqual(set(arsenal.STYLES), set(server.STYLES))
        self.assertEqual(set(arsenal.ARENAS), set(server.ARENAS))
        self.assertEqual(set(arsenal.ARENA_COLORS), set(server.ARENAS))
        self.assertEqual({name: known[2] for name, known in arsenal.CHARACTERS.items()}, server.CHARACTERS)
        self.assertEqual(set(arsenal.ATTACKS), set(server.ATTACKS))
        self.assertEqual(set(arsenal.ORBS), set(server.ORBS))
        self.assertEqual(arsenal.FULL_ENERGY, server.FULL_ENERGY)
        paces = {name: effect.pace for name, effect in server.EFFECTS.items() if effect.pace != 1}
        self.assertEqual(arsenal.PACES, paces)

    def test_the_same_words_and_colors_as_the_website(self):
        source = helpers.APP / "front-end" / "src"
        texts = json.loads((source / "text/en.json").read_text(encoding="utf-8"))["arsenal"]
        for ours, theirs in ((arsenal.STYLES, "style"), (arsenal.ATTACKS, "attack")):
            self.assertEqual({key: {"name": name, "text": text} for key, (name, text) in ours.items()}, texts[theirs])
        self.assertEqual(
            {key: {"name": name, "rule": rule} for key, (name, rule) in arsenal.ARENAS.items()}, texts["arena"]
        )
        self.assertEqual(
            {key: {"name": known[0], "role": known[1]} for key, known in arsenal.CHARACTERS.items()},
            texts["character"],
        )
        self.assertEqual(
            {key: name for key, (name, _) in arsenal.ORBS.items()},
            {key: orb["name"] for key, orb in texts["orb"].items()},
        )
        looks = Path(source / "lib/game/arsenal.ts").read_text(encoding="utf-8")
        colors = dict(re.findall(r"(\w+): \{ (?:attack|color)[^}]*?color: '(#\w+)'", looks))
        colors.update(re.findall(r"(\w+): \{ color: '(#\w+)'", looks))
        ours = {key: known[3] for key, known in arsenal.CHARACTERS.items()}
        ours.update({key: color for key, (_, color) in arsenal.ORBS.items()})
        self.assertEqual(ours, colors)
