"""Drives the real paddle of the server's engine, over a connection with a delay."""

import unittest

from . import helpers  # noqa: F401  Makes the import below possible.
from game.engine.pong import LEFT, Pong

from pong_terminal.steering import DOWN, UP, Steering

STEP = 1 / 60


class Table:
    """A match whose messages take some time in both directions. The player has seat 2."""

    def __init__(self, one_way=0.02, arena="court", style="classic"):
        self.game = Pong(arena=arena, style=style)
        self.game.steps_to_serve = 10**9  # The ball stays out of the way.
        self.one_way = one_way
        self.now = 100.0
        self.steps = 0
        self.to_server, self.to_player = [], []
        self.messages = 0
        self.steering = Steering(self._send)
        self.steering.round_trip = 2 * one_way

    def _send(self, speed):
        self.messages += 1
        self.to_server.append((self.now + self.one_way, speed))

    @property
    def paddle(self):
        return self.game.paddles[LEFT]

    def run(self, seconds):
        for _ in range(round(seconds / STEP)):
            self.now += STEP
            self.steps += 1
            if self.steps % 2 == 0:
                while self.to_server and self.to_server[0][0] <= self.now:
                    self.game.move(2, self.to_server.pop(0)[1])
                self.game.step()
                self.game.step()
                player = self.game.players[2]
                shown = (self.paddle, player.length, player.pace)
                self.to_player.append((self.now + self.one_way, shown))
            while self.to_player and self.to_player[0][0] <= self.now:
                self.steering.see(*self.to_player.pop(0)[1], self.now)
            self.steering.tick(self.now)


class SteeringTests(unittest.TestCase):
    def test_a_press_moves_a_step(self):
        for one_way in (0.001, 0.02, 0.08):
            with self.subTest(one_way=one_way):
                table = Table(one_way)
                table.run(0.3)
                table.steering.press(DOWN, table.now)
                table.run(1)
                self.assertAlmostEqual(table.paddle, 0.75, delta=0.12)

    def test_quick_presses_add_up(self):
        table = Table()
        table.run(0.3)
        for _ in range(2):
            table.steering.press(UP, table.now)
            table.run(0.18)
        table.run(1)
        self.assertAlmostEqual(table.paddle, -1.5, delta=0.12)

    def test_a_held_key_that_repeats_goes_on_and_then_stops(self):
        table = Table()
        table.steering.press(DOWN, table.now)
        table.run(0.4)
        for _ in range(6):
            table.steering.press(DOWN, table.now)
            table.run(2 * STEP)
        table.run(0.5)
        stopped_at = table.paddle
        self.assertGreater(stopped_at, 1.5)
        table.run(0.5)
        self.assertEqual(table.paddle, stopped_at)

    def test_a_key_moves_until_its_release_when_the_terminal_tells(self):
        table = Table(0.001)
        table.steering.reports_releases = True
        table.steering.press(UP, table.now)
        table.run(0.2)
        table.steering.release(UP)
        table.run(0.3)
        self.assertAlmostEqual(table.paddle, -1.2, delta=0.25)

    def test_the_last_of_two_held_keys_wins(self):
        table = Table()
        table.steering.reports_releases = True
        table.steering.press(UP, table.now)
        table.steering.press(DOWN, table.now)
        table.run(0.3)
        self.assertGreater(table.paddle, 0.8)
        table.steering.release(DOWN)
        table.run(1)
        self.assertEqual(table.paddle, -2)

    def test_the_mouse_leads_the_paddle_and_it_stays(self):
        for one_way in (0.001, 0.03, 0.1):
            with self.subTest(one_way=one_way):
                table = Table(one_way)
                table.run(0.3)
                table.steering.point_at(-1.3)
                table.run(1.2)
                self.assertAlmostEqual(table.paddle, -1.3, delta=0.12)
                table.run(0.5)
                sent = table.messages
                table.run(2)
                self.assertEqual(table.messages, sent)

    def test_the_paddle_stops_at_the_wall(self):
        table = Table()
        table.steering.point_at(9)
        table.run(1.5)
        self.assertAlmostEqual(table.paddle, 2, delta=0.05)

    def test_swapped_controls_are_swapped(self):
        table = Table(style="arcade")
        table.game.players[2].effects["crossed"] = 10**6
        table.game.players[2].refresh()
        table.run(0.3)
        table.steering.press(DOWN, table.now)
        table.run(1)
        self.assertAlmostEqual(table.paddle, -0.75, delta=0.12)

    def test_a_slowed_paddle_still_arrives(self):
        table = Table(style="arcade")
        table.game.players[2].effects["slow"] = 10**6
        table.game.players[2].refresh()
        table.run(0.3)
        table.steering.point_at(1.5)
        table.run(1.5)
        self.assertAlmostEqual(table.paddle, 1.5, delta=0.12)

    def test_letting_go_stops_the_paddle(self):
        table = Table()
        table.steering.reports_releases = True
        table.steering.press(DOWN, table.now)
        table.run(0.1)
        table.steering.stop()
        table.run(0.2)
        self.assertEqual(table.game.wanted_speeds[LEFT], 0)
