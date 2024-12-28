"""The computer opponent, which moves its mallet through the same `control` as everyone.

It looks at the rink a few times a second and plays from what it saw. What makes a level easier is a
slower look, a slower hand and a worse aim.
"""

import math
import random

from game.engine.arsenal import FULL_ENERGY
from game.engine.pong import SIDES

from .rink import GOAL_REACH, GOAL_X, MALLET_RADIUS, PUCK_RADIUS, SIDE_Z

# `steps` pass between two looks. `effort` is the part of the fastest speed it uses, `error` how far
# from its aim a shot may go or how badly it guesses one, and `eagerness` how often it uses an attack
# that is ready.
LEVELS = {
    "easy": {"steps": 26, "effort": 0.35, "error": 1.3, "eagerness": 0.02},
    "medium": {"steps": 17, "effort": 0.5, "error": 0.9, "eagerness": 0.05},
    "hard": {"steps": 10, "effort": 0.75, "error": 0.6, "eagerness": 0.1},
}

# Where it waits, counted from the middle line.
HOME_X = 3.9
REACH = MALLET_RADIUS + PUCK_RADIUS
SIDE_ROOM = SIDE_Z - PUCK_RADIUS


class HockeyComputer:
    def __init__(self, seat, level):
        self.seat = seat
        self.side = SIDES[seat]
        self.name = level
        self.level = LEVELS[level]
        self.next_look = 0
        self.aim = 0

    def _choose_aim(self):
        """One end of the goal, or off a wall to the other one."""
        corner = random.choice((-1, 1)) * GOAL_REACH * 0.7
        if random.random() < 0.3:
            corner = math.copysign(2 * SIDE_ROOM, corner) - corner
        self.aim = corner + random.uniform(-0.5, 0.5) * self.level["error"]

    def play(self, game):
        self.next_look -= 1
        if self.next_look > 0:
            return
        self.next_look = self.level["steps"]
        x, z, effort = self._decide(game)
        game.control(
            self.seat, {"action": "mallet_to", "x": x * self.side, "z": z, "effort": effort}
        )
        ready = game.players[self.seat].energy == FULL_ENERGY and not game.steps_to_serve
        if ready and random.random() < self.level["eagerness"]:
            game.control(self.seat, {"action": "attack"})

    def _decide(self, game):
        """Where to go, with its own goal at a high x. The side is taken care of in `play`."""
        effort = self.level["effort"]
        if game.steps_to_serve:
            self._choose_aim()
            return HOME_X, 0, effort
        x, z, velocity_x, velocity_z = game.ball()
        x, velocity_x = x * self.side, velocity_x * self.side
        if x < 0 or velocity_x < -0.05 or game.is_hidden():
            # The rival has it, so it stands between the puck and its goal.
            return HOME_X, max(-GOAL_REACH, min(GOAL_REACH, z * 0.45)), effort
        mallet = game.mallets[self.side]
        if velocity_x > 0.07:
            return self._defend(x, z, velocity_x, velocity_z)
        return self._shoot(x, z, velocity_x, velocity_z, mallet)

    def _defend(self, x, z, velocity_x, velocity_z):
        """Go where a fast puck will cross its line."""
        steps = (HOME_X - x) / velocity_x
        if steps < 0:
            return (
                GOAL_X - MALLET_RADIUS,
                max(-GOAL_REACH, min(GOAL_REACH, z)),
                self.level["effort"],
            )
        z += velocity_z * steps
        # Off the walls, as in a mirror.
        z = abs((z - SIDE_ROOM) % (4 * SIDE_ROOM) - 2 * SIDE_ROOM) - SIDE_ROOM
        z += random.uniform(-1, 1) * self.level["error"]
        return HOME_X, max(-1.6, min(1.6, z)), self.level["effort"]

    def _shoot(self, x, z, velocity_x, velocity_z, mallet):
        """Get behind a slow puck, then push it towards the rival's goal."""
        ahead = self.level["steps"] / 2
        x, z = x + velocity_x * ahead, z + velocity_z * ahead
        to_x, to_z = -GOAL_X - x, self.aim - z
        distance = math.hypot(to_x, to_z)
        to_x, to_z = to_x / distance, to_z / distance
        mine_x, mine_z = mallet.x * self.side - x, mallet.z - z
        behind = -(mine_x * to_x + mine_z * to_z)
        beside = abs(mine_x * to_z - mine_z * to_x)
        if behind > REACH * 0.8 and beside < 0.25:
            self._choose_aim()
            return x + to_x, z + to_z, min(1, self.level["effort"] * 1.3)
        back = REACH + 0.25
        if behind < 0 and beside < REACH:
            # The puck is between it and its own goal, so it goes around instead of through it.
            around = math.copysign(REACH + 0.2, mine_z or -z or 1)
            if abs(z + around) > SIDE_Z - MALLET_RADIUS:
                around = -around
            return x + back, z + around, 1
        return x - to_x * back, z - to_z * back, self.level["effort"]
