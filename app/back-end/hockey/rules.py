"""The rules of air hockey, one step at a time.

Seat 1 has the right half of the rink and seat 2 the left one, as in Pong. What a hit is worth, the
attacks and the orbs are Pong's too. A goal gives the puck to the player who let it in.
"""

import math
import random

from game.engine.arsenal import BOOSTS
from game.engine.pong import (
    CURVE,
    LEFT,
    ORB_RADIUS,
    RIGHT,
    SEATS,
    SERVE_STEPS,
    SIDES,
    Pong,
    Seat,
    zone_of,
)
from game.engine.table import STEPS_PER_SECOND, TABLE_LENGTH, TABLE_WIDTH

from .rink import (
    GOAL_REACH,
    GOAL_X,
    MALLET_RADIUS,
    MAX_BOOSTED_SPEED,
    PARTS,
    PUCK_RADIUS,
    Mallet,
    bounce,
    move_puck,
    slow_down,
    strike,
)

# Where the puck lies before a player's first touch.
SERVE_X = 1.6
# A player who keeps the puck in their half for longer loses it to the other one. If they never
# touched it, they lose the point too.
HOLD_STEPS = 7 * STEPS_PER_SECOND
# Softer touches than this make no sound and use no attack.
SOFT = 0.03
STEPS_BETWEEN_HITS = 8


class HockeySeat(Seat):
    full_length = 2 * MALLET_RADIUS


def _number(value, limit):
    value = float(value)
    return max(-limit, min(limit, value)) if math.isfinite(value) else 0


class Hockey(Pong):
    name = "hockey"
    seat_class = HockeySeat
    goal_reach = GOAL_REACH

    def __init__(self, ball_speed=0.1, arena="court", style="classic"):
        super().__init__(ball_speed, arena, style)
        self.top_speed = 0.18 + 0.8 * ball_speed
        self.mallets = {side: Mallet(side) for side in (RIGHT, LEFT)}
        self.half = None  # The side the puck is on, and for how long.
        self.held_steps = 0
        self.turn = None  # Whose hit counts next. Touching the puck again doesn't make a rally.
        self.last_strike = 0

    # ---- What players can do ----

    def control(self, seat, message):
        action = message.get("action")
        mallet = self.mallets[SIDES[seat]]
        if action == "mallet_to":
            mallet.target = _number(message.get("x"), GOAL_X), _number(message.get("z"), GOAL_X)
            mallet.effort = abs(_number(message.get("effort", 1), 1))
        elif action == "mallet_move":
            x, z = _number(message.get("x", 0), 1), _number(message.get("z", 0), 1)
            # Two keys at once are not faster than one.
            length = max(1, math.hypot(x, z))
            mallet.target, mallet.wanted, mallet.effort = None, (x / length, z / length), 1
        elif action == "attack":
            return self.attack(seat)
        else:
            return False
        return True

    # ---- The game ----

    def step(self):
        if self.winner:
            return
        self.steps_played += 1
        paths = self._move_mallets()
        if self.steps_to_serve:
            self.steps_to_serve -= 1
            return
        for part in range(1, PARTS + 1):
            self._move_ball()
            for side, (x, z) in paths.items():
                mallet = self.mallets[side]
                share = part / PARTS
                self._hit_mallet(
                    side, x + (mallet.x - x) * share, z + (mallet.z - z) * share, part == PARTS
                )
        self.rally_steps += 1
        self.rally_speed = max(self.rally_speed, self._ball_speed_now())
        if self.is_arcade:
            self._move_orb()
            self._wear_off()
        if abs(self.x) > GOAL_X and not self._block():
            self._score(LEFT if self.x > 0 else RIGHT)
        else:
            self._watch_the_clock()

    def _serve(self, side, wait=SERVE_STEPS):
        """The puck lies in front of the player opposite "side", who gets the first touch."""
        self.x, self.z = -side * SERVE_X, 0
        self.velocity_x = self.velocity_z = 0
        self.strikes, self.boost, self.curve = [], 1, 0
        self.wind = random.choice((-1, 1)) * self.rule.wind
        self.orb = None
        self.rally = self.rally_steps = self.rally_speed = 0
        self.last_hit = self.turn = self.half = None
        self.last_strike = -STEPS_BETWEEN_HITS
        self.steps_to_serve = wait
        self.events.append({"type": "serve"})

    def _watch_the_clock(self):
        half = RIGHT if self.x > 0 else LEFT
        if half != self.half:
            self.half, self.held_steps, self.turn = half, 0, None
        self.held_steps += 1
        if self.held_steps > HOLD_STEPS:
            self._happened("held", seat=SEATS[half])
            if self.rally:
                self._serve(half)
            else:
                # Whoever leaves a serve alone isn't playing, and the match has to end some day.
                self._score(-half)

    def _move_mallets(self):
        """Returns where each of them was."""
        paths = {}
        for side, mallet in self.mallets.items():
            player = self.players[SEATS[side]]
            mallet.radius = player.length / 2
            paths[side] = mallet.move(self.rule, player.pace)
            player.distance += math.hypot(mallet.velocity_x, mallet.velocity_z)
            self.paddles[side] = mallet.z
        return paths

    def _move_ball(self):
        before = self.x
        bounced = move_puck(self, self.rule, self.steps_played, 1 / PARTS)
        if bounced:
            self.curve = 0
            if self._ball_speed_now() > SOFT:
                self._happened(bounced)
        elif "feint" in self.strikes and before * self.x <= 0:
            self.strikes.remove("feint")
            self.velocity_z = -self.velocity_z
            self._happened("strike", seat=self.last_hit, kind="feint")

    def _hit_mallet(self, side, x, z, is_last):
        mallet = self.mallets[side]
        force = strike(self, mallet, x, z, self.top_speed)
        if force is None:
            return
        seat = SEATS[side]
        if force > SOFT and self.steps_played - self.last_strike > STEPS_BETWEEN_HITS:
            self.last_strike = self.steps_played
            self._touched(seat)
        bounce(self, self.rule, self.steps_played)
        # Between a wall and a mallet, the mallet gives way.
        if is_last:
            away_x, away_z = self.x - mallet.x, self.z - mallet.z
            distance = math.hypot(away_x, away_z)
            missing = mallet.radius + PUCK_RADIUS - distance
            if missing > 0.001 and distance:
                mallet.x -= away_x / distance * missing
                mallet.z -= away_z / distance * missing
                mallet.stay_home()

    def _touched(self, seat):
        """A real hit, not the puck lying against a mallet."""
        player = self.players[seat]
        self._calm_ball()
        if self.velocity_x * SIDES[seat] < -SOFT:
            self._strike(seat)
        player.top_speed = max(player.top_speed, self._ball_speed_now())
        if self.turn != seat:
            self.turn = seat
            self.last_hit = seat
            self.rally += 1
            player.hits += 1
            player.hit_zones[zone_of(self.z, SIDES[seat], TABLE_WIDTH / 2)] += 1
            self._charge(player)
        self._happened("hit", seat=seat, rally=self.rally)
        for kind in self.strikes:
            if kind != "feint":
                self._happened("strike", seat=seat, kind=kind)

    def _calm_ball(self):
        self.strikes, self.boost, self.curve = [], 1, 0

    def _strike(self, seat):
        player = self.players[seat]
        self.strikes, player.armed = player.armed, []
        for kind in self.strikes:
            if kind in BOOSTS:
                self.velocity_x *= BOOSTS[kind]
                self.velocity_z *= BOOSTS[kind]
                slow_down(self, MAX_BOOSTED_SPEED)
            elif kind == "sunspin":
                away = -self.mallets[-SIDES[seat]].z or random.choice((-1, 1))
                self.curve = math.copysign(CURVE, away)

    def _catches(self, orb, side, player):
        mallet = self.mallets[side]
        return math.hypot(orb["x"] - mallet.x, orb["z"] - mallet.z) <= mallet.radius + ORB_RADIUS

    # ---- What the others see ----

    def update(self):
        mallets = [self.mallets[side] for side in (LEFT, RIGHT)]
        return {
            **super().update(),
            "mallets": [[round(mallet.x, 4), round(mallet.z, 4)] for mallet in mallets],
        }

    def state(self):
        state = super().state()
        return {
            **state,
            "table": {
                "length": TABLE_LENGTH,
                "width": TABLE_WIDTH,
                "goal_width": 2 * GOAL_REACH,
            },
            "ball": {**state["ball"], "radius": PUCK_RADIUS},
            "paddles": [
                {
                    "seat": SEATS[side],
                    "x": round(self.mallets[side].x, 4),
                    "z": round(self.mallets[side].z, 4),
                    "length": round(self.players[SEATS[side]].length, 3),
                }
                for side in (LEFT, RIGHT)
            ],
        }

    def serve_speed(self):
        """The puck lies still at a serve."""
        return None
