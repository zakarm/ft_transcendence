"""The rink, and how the puck and the mallets move on it.

It takes the place of Pong's table: 10 long and 5 wide on the x and z axes, with its center at 0. The
goals are in the short sides, and the corners are round.
"""

import math

from game.engine.table import GATE_REACH, TABLE_LENGTH, TABLE_WIDTH, gate_z

GOAL_X = TABLE_LENGTH / 2
SIDE_Z = TABLE_WIDTH / 2
GOAL_REACH = 0.95  # From the middle of the goal to a post.
CORNER = 0.8

PUCK_RADIUS = 0.2
MALLET_RADIUS = 0.35
MAX_MALLET_SPEED = 0.14
# What a wall and a mallet give back, and what the air leaves of the speed after each step.
WALL_BOUNCE = 0.92
MALLET_BOUNCE = 0.75
GLIDE = 0.9965
MAX_BOOSTED_SPEED = 0.34
# On ice, a mallet picks up speed this much faster than a paddle, because it turns more often.
ICE_GRIP = 2
# The puck and the mallets meet at several moments of a step, so that they can't jump over each other.
PARTS = 3


def move_puck(puck, arena, step, share=1):
    """A part of a step. Returns "wall" or "gate" if the puck bounced there."""
    puck.x += puck.velocity_x * share
    puck.z += puck.velocity_z * share
    glide = GLIDE**share
    puck.velocity_x *= glide
    puck.velocity_z = puck.velocity_z * glide + (puck.wind + puck.curve) * share
    return bounce(puck, arena, step)


def bounce(puck, arena, step):
    """Keep the puck inside the walls. Behind a goal line there are only the posts."""
    if arena.has_gate and _is_in_gate(puck, step):
        puck.x = math.copysign(0.1 + PUCK_RADIUS, puck.x)
        puck.velocity_x *= -WALL_BOUNCE
        return "gate"
    if abs(puck.z) < GOAL_REACH:
        return _touch_posts(puck, arena)
    normal = _wall(puck, PUCK_RADIUS)
    return _reflect(puck, *normal, arena) if normal else None


def _is_in_gate(puck, step):
    return (
        abs(puck.x) < 0.1 + PUCK_RADIUS
        and puck.x * puck.velocity_x < 0
        and abs(puck.z - gate_z(step)) < GATE_REACH + PUCK_RADIUS
    )


def _touch_posts(puck, arena):
    """In front of a goal, only its two posts can stop the puck."""
    post_x = math.copysign(GOAL_X, puck.x)
    if abs(puck.x) > GOAL_X:
        puck.z = max(PUCK_RADIUS - GOAL_REACH, min(GOAL_REACH - PUCK_RADIUS, puck.z))
        return None
    post_z = math.copysign(GOAL_REACH, puck.z)
    away_x, away_z = puck.x - post_x, puck.z - post_z
    distance = math.hypot(away_x, away_z)
    if not 0 < distance < PUCK_RADIUS:
        return None
    away_x, away_z = away_x / distance, away_z / distance
    puck.x, puck.z = post_x + away_x * PUCK_RADIUS, post_z + away_z * PUCK_RADIUS
    return _reflect(puck, away_x, away_z, arena)


def _wall(thing, radius):
    """Push something round back inside. Returns the way the wall faces, or None if it is free."""
    corner_x, corner_z = GOAL_X - CORNER, SIDE_Z - CORNER
    if abs(thing.x) > corner_x and abs(thing.z) > corner_z:
        center_x, center_z = math.copysign(corner_x, thing.x), math.copysign(corner_z, thing.z)
        out_x, out_z = thing.x - center_x, thing.z - center_z
        distance = math.hypot(out_x, out_z)
        room = CORNER - radius
        if distance <= room:
            return None
        out_x, out_z = out_x / distance, out_z / distance
        thing.x, thing.z = center_x + out_x * room, center_z + out_z * room
        return -out_x, -out_z
    if abs(thing.z) > SIDE_Z - radius:
        thing.z = math.copysign(SIDE_Z - radius, thing.z)
        return 0, -math.copysign(1, thing.z)
    if abs(thing.x) > GOAL_X - radius:
        thing.x = math.copysign(GOAL_X - radius, thing.x)
        return -math.copysign(1, thing.x), 0
    return None


def _reflect(puck, normal_x, normal_z, arena):
    towards = puck.velocity_x * normal_x + puck.velocity_z * normal_z
    if towards >= 0:
        return None
    # A hot wall gives back more than it got.
    back = WALL_BOUNCE if arena.wall_heat <= 1 else 1 + (arena.wall_heat - 1) * 2
    puck.velocity_x -= (1 + back) * towards * normal_x
    puck.velocity_z -= (1 + back) * towards * normal_z
    slow_down(puck, MAX_BOOSTED_SPEED)
    return "wall"


def slow_down(puck, limit):
    speed = math.hypot(puck.velocity_x, puck.velocity_z)
    if speed > limit:
        puck.velocity_x *= limit / speed
        puck.velocity_z *= limit / speed


class Mallet:
    """It moves towards the place its player wants, but never faster than the others can."""

    def __init__(self, side):
        self.side = side
        self.x, self.z = side * 4, 0
        self.velocity_x = self.velocity_z = 0
        self.radius = MALLET_RADIUS
        self.target = None  # A place to go to.
        self.wanted = (0, 0)  # Or a way to go, as with keys: the parts of its fastest speed.
        self.effort = 1

    def move(self, arena, pace):
        """One step. "pace" is below 0 while the player's directions are swapped."""
        fastest = MAX_MALLET_SPEED * abs(pace) * self.effort
        if self.target:
            x, z = self.target
            wanted_x, wanted_z = x - self.x, (z if pace > 0 else -z) - self.z
        else:
            wanted_x, wanted_z = (math.copysign(fastest, pace) * part for part in self.wanted)
        distance = math.hypot(wanted_x, wanted_z)
        if distance > fastest:
            wanted_x, wanted_z = wanted_x * fastest / distance, wanted_z * fastest / distance
        if arena.grip:
            grip = arena.grip * ICE_GRIP
            change_x, change_z = wanted_x - self.velocity_x, wanted_z - self.velocity_z
            change = math.hypot(change_x, change_z)
            if change > grip:
                change_x, change_z = change_x * grip / change, change_z * grip / change
            wanted_x, wanted_z = self.velocity_x + change_x, self.velocity_z + change_z
        before = self.x, self.z
        self.x += wanted_x
        self.z += wanted_z
        self.stay_home()
        self.velocity_x, self.velocity_z = self.x - before[0], self.z - before[1]
        return before

    def stay_home(self):
        """It can't leave its own half."""
        self.x = self.side * max(self.radius, self.x * self.side)
        _wall(self, self.radius)


def strike(puck, mallet, x, z, limit):
    """Let the puck bounce off a mallet that is at x, z. Returns how hard they met, or None."""
    away_x, away_z = puck.x - x, puck.z - z
    distance = math.hypot(away_x, away_z)
    reach = mallet.radius + PUCK_RADIUS
    if distance >= reach:
        return None
    if distance:
        away_x, away_z = away_x / distance, away_z / distance
    else:
        away_x, away_z = -mallet.side, 0
    puck.x, puck.z = x + away_x * reach, z + away_z * reach
    towards = (puck.velocity_x - mallet.velocity_x) * away_x + (
        puck.velocity_z - mallet.velocity_z
    ) * away_z
    if towards >= 0:
        return 0
    puck.velocity_x -= (1 + MALLET_BOUNCE) * towards * away_x
    puck.velocity_z -= (1 + MALLET_BOUNCE) * towards * away_z
    slow_down(puck, limit)
    return -towards
