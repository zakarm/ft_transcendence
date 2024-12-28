"""The computer in a match for four. It plays by the rules of `computer`: one look a second at what a
player's screen shows, the same keys and the same paddle speed.
"""

import random
from types import SimpleNamespace

from .computer import (
    FORESIGHT,
    LEVELS,
    LONGEST_MEMORY,
    STEPS_BETWEEN_LOOKS,
    Computer,
    Plan,
)
from .four import CONTACT, GOAL_WIDTH, PADDLE_LENGTH, move_ball, to_player
from .pong import ORB_SPEED

# Three rivals send balls from everywhere, so it aims a little better than in Pong.
AIM = 0.9
# How long it takes to see where somebody sent the ball.
AFTER_A_RETURN = 4


class FourComputer(Computer):
    width = GOAL_WIDTH

    def __init__(self, seat, level):
        self.seat = seat
        self.name = level
        self.level = LEVELS[level]
        self.length = PADDLE_LENGTH
        self.start()

    def _look(self, game):
        """The only place that reads the table."""
        self.looks += 1
        me = game.players[self.seat]
        self.place, self.speed = me.along, me.speed
        self.length, self.pace = me.length, me.pace
        waited, self.steps = self.steps, 0
        if game.is_hidden():
            self._remember(waited)
        elif game.steps_to_serve:
            self.plan = Plan()
        else:
            ball = SimpleNamespace(
                x=game.x,
                z=game.z,
                velocity_x=game.velocity_x,
                velocity_z=game.velocity_z,
                wind=game.wind,
                curve=0,
            )
            self.plan = self._foresee_among(ball, game)
        orb = game.orb if game.orb and game.orb["side"] == self.seat else None
        self._plan_orb(orb and {**orb, "z": orb["along"]})
        self._plan_attack(me)
        self.next_look = self._choose_next_look(game.steps_to_serve)

    def _foresee_among(self, ball, game):
        """Follow the ball in its head until somebody has to return it."""
        plan = Plan()
        # The list of the match changes when somebody is out.
        walls, guarded = list(game.placing), game.active
        for ahead in range(1, FORESIGHT):
            move_ball(ball, game.rule, game.steps_played + ahead, walls)
            for seat in guarded:
                out, along = to_player(seat, ball.x, ball.z)
                if out < CONTACT or to_player(seat, ball.velocity_x, ball.velocity_z)[0] <= 0:
                    continue
                if seat == self.seat:
                    plan.own_turns.append((ahead, along))
                    error = self.level["error"] * AIM
                    plan.targets.append((ahead, along + random.uniform(-error, error)))
                else:
                    plan.their_turns.append((ahead, along))
                return plan
        return plan

    def _orb_arrival(self, orb):
        return round((CONTACT - orb["out"]) / ORB_SPEED) + 2

    def _choose_next_look(self, steps_to_serve):
        """It looks up again once somebody has returned the ball."""
        if steps_to_serve:
            return max(STEPS_BETWEEN_LOOKS, steps_to_serve + 1)
        for when, _ in [*self.plan.their_turns, *self.plan.own_turns]:
            if STEPS_BETWEEN_LOOKS <= when + AFTER_A_RETURN <= LONGEST_MEMORY:
                return when + AFTER_A_RETURN
        return STEPS_BETWEEN_LOOKS
