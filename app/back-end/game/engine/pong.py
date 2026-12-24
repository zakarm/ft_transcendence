"""The rules of Pong, one step at a time.

Seat 1 plays the right paddle and seat 2 the left one. `table` moves the ball and the paddles, and
`arsenal` lists what the arcade style adds: arenas with a rule, attacks and orbs.
"""

import math
import random

from .arsenal import (
    ARENAS,
    ATTACKS,
    BOOSTS,
    CHARACTERS,
    EFFECTS,
    FULL_ENERGY,
    ORBS,
)
from .table import (
    BALL_RADIUS,
    CONTACT_X,
    GOAL_X,
    MAX_PADDLE_SPEED,
    PADDLE_DEPTH,
    PADDLE_WIDTH,
    PADDLE_X,
    STEPS_PER_SECOND,
    TABLE_LENGTH,
    TABLE_WIDTH,
    gate_z,
    move_ball,
    move_paddle,
    speed_up,
)

TARGET_SCORE = 7
SERVE_STEPS = STEPS_PER_SECOND
ZONES = 5

# Orbs come one at a time, in turns for each side, and drift from the middle to the paddle.
STEPS_BETWEEN_ORBS = 6 * STEPS_PER_SECOND
ORB_SPEED = 0.035
ORB_RADIUS = 0.2
ORB_REACH_Z = 1.8

# How strongly a Sunspin return bends, and where a Blind Spot return can't be seen, from the middle
# line towards the rival.
CURVE = 0.0028
HIDDEN_FROM, HIDDEN_TO = -1, 2.2

RIGHT, LEFT = 1, -1
SIDES = {1: RIGHT, 2: LEFT}
SEATS = {side: seat for seat, side in SIDES.items()}


def zone_of(z, side, reach):
    """Which fifth of a paddle or a goal z is in, from the player's left hand to their right."""
    part = (reach - z * side) / (2 * reach)
    return max(0, min(ZONES - 1, int(part * ZONES)))


class Seat:
    """What the match remembers about one player."""

    full_length = PADDLE_DEPTH

    def __init__(self):
        self.hits = 0
        self.top_speed = 0  # Of the balls they sent back.
        self.distance = 0  # That their paddle moved.
        self.hit_zones = [0] * ZONES
        self.conceded_zones = [0] * ZONES
        self.character = None
        self.energy = 0
        self.effects = {}  # The steps each one has left.
        self.armed = []  # What the ball will do after their next hit.
        self.length = self.full_length
        self.pace = 1
        self.attacks = 0
        self.orbs = 0

    def refresh(self):
        """Work out the paddle after its effects changed."""
        effects = [EFFECTS[name] for name in self.effects]
        self.length = self.full_length * math.prod(effect.length for effect in effects)
        self.pace = math.prod(effect.pace for effect in effects)


class Pong:
    name = "pong"
    seats = 2
    seat_class = Seat
    goal_reach = TABLE_WIDTH / 2  # From the middle of what a player defends to its end.
    steps_per_second = STEPS_PER_SECOND

    def __init__(self, ball_speed=0.1, arena="court", style="classic"):
        self.ball_speed = ball_speed
        self.arena = arena
        self.style = style
        self.is_arcade = style == "arcade"
        self.rule = ARENAS[arena if self.is_arcade else "court"]
        self.x = self.z = self.velocity_x = self.velocity_z = 0
        self.paddles = {RIGHT: 0, LEFT: 0}
        self.wanted_speeds = {RIGHT: 0, LEFT: 0}
        self.paddle_speeds = {RIGHT: 0, LEFT: 0}
        self.scores = {1: 0, 2: 0}
        self.players = {1: self.seat_class(), 2: self.seat_class()}
        self.winner = None
        self.is_forfeit = False
        self.events = []
        self.steps_played = 0
        self.steps_to_serve = 0
        self.rally = 0
        self.rally_steps = 0
        self.rally_speed = 0
        self.last_hit = None
        self.points = []
        self.wind = 0
        self.curve = 0
        self.strikes = []  # What the ball does until somebody returns it.
        self.boost = 1
        self.orb = None
        self.orb_side = random.choice((RIGHT, LEFT))
        self.steps_to_orb = STEPS_BETWEEN_ORBS

    def start(self):
        self._serve(random.choice((RIGHT, LEFT)), wait=0)

    def control(self, seat, message):
        """Apply a player's message. Returns False if it is not a move of this game."""
        action = message.get("action")
        if action == "paddle_move":
            self.move(seat, float(message.get("speed", 0)))
        elif action == "paddle_stop":
            self.move(seat, 0)
        elif action == "attack":
            return self.attack(seat)
        else:
            return False
        return True

    def move(self, seat, speed):
        """Move the paddle at a legal speed until the next call."""
        self.wanted_speeds[SIDES[seat]] = max(
            -MAX_PADDLE_SPEED, min(MAX_PADDLE_SPEED, speed)
        )

    def set_character(self, seat, character):
        if self.is_arcade:
            self.players[seat].character = character

    def attack(self, seat):
        """Use the attack of the player's character. Returns False if it isn't ready."""
        player = self.players[seat]
        if self.winner or not player.character or player.energy < FULL_ENERGY:
            return False
        player.energy = 0
        player.attacks += 1
        kind = CHARACTERS[player.character]
        self._use(seat, ATTACKS[kind])
        self._happened("attack", seat=seat, kind=kind)
        return True

    def step(self):
        if self.winner:
            return
        self.steps_played += 1
        self._move_paddles()
        if self.steps_to_serve:
            self.steps_to_serve -= 1
            return
        self._move_ball()
        for side in (LEFT, RIGHT):
            self._hit_paddle(side)
        if self.is_arcade:
            self._move_orb()
            self._wear_off()
        if abs(self.x) > GOAL_X and not self._block():
            self._score(LEFT if self.x > 0 else RIGHT)

    def forfeit(self, seat):
        """A player gave up, so the other one wins."""
        winner = 3 - seat
        self.scores[winner] = TARGET_SCORE
        self.winner = winner
        self.is_forfeit = True

    def take_events(self):
        events, self.events = self.events, []
        return events

    def velocity(self):
        """What the ball does now. It lies still until it is served."""
        if self.steps_to_serve:
            return 0, 0
        return round(self.velocity_x, 5), round(self.velocity_z, 5)

    def is_hidden(self):
        """Whether a Blind Spot return is where nobody can see it."""
        if "blind_spot" not in self.strikes:
            return False
        return HIDDEN_FROM < math.copysign(self.x, self.x * self.velocity_x) < HIDDEN_TO

    def ball(self):
        """The ball as everyone sees it: its place and velocity. A hidden one gives nothing away."""
        if self.is_hidden():
            return 0, 0, 0, 0
        return round(self.x, 4), round(self.z, 4), *self.velocity()

    def arcade(self):
        """What the arcade style adds to the table. Lists hold the left player, then the right."""
        players = [self.players[SEATS[side]] for side in (LEFT, RIGHT)]
        orb = self.orb
        return {
            "is_hidden": self.is_hidden(),
            "lengths": [round(player.length, 3) for player in players],
            "energy": [player.energy for player in players],
            "effects": [list(player.effects) for player in players],
            "armed": [player.armed for player in players],
            "orb": orb and {**orb, "x": round(orb["x"], 3)},
            "gate": round(gate_z(self.steps_played), 3) if self.rule.has_gate else None,
            "wind": (self.wind > 0) - (self.wind < 0),
        }

    def update(self):
        """What changes all the time, for the players' screens."""
        x, z, velocity_x, velocity_z = self.ball()
        update = {
            "ball_position_x": x,
            "ball_position_z": z,
            "ball_velocity_x": velocity_x,
            "ball_velocity_z": velocity_z,
            "paddles": [round(self.paddles[LEFT], 4), round(self.paddles[RIGHT], 4)],
        }
        if self.is_arcade:
            update["arcade"] = self.arcade()
        return update

    def state(self):
        """Everything a program needs to draw or play the match."""
        x, z, velocity_x, velocity_z = self.ball()
        return {
            "table": {"length": TABLE_LENGTH, "width": TABLE_WIDTH},
            "arena": self.arena,
            "style": self.style,
            "arcade": self.arcade() if self.is_arcade else None,
            "ball": {
                "x": x,
                "z": z,
                "velocity_x": velocity_x,
                "velocity_z": velocity_z,
                "radius": BALL_RADIUS,
            },
            "paddles": [
                {
                    "seat": SEATS[side],
                    "x": side * PADDLE_X,
                    "z": round(self.paddles[side], 4),
                    "length": round(self.players[SEATS[side]].length, 3),
                }
                for side in (LEFT, RIGHT)
            ],
        }

    def summary(self):
        """What is kept about a finished match, next to the scores."""
        return {
            "seconds": self._seconds(self.steps_played),
            # In hits. A match that was given up can end during its longest one.
            "longest_rally": max([self.rally, *(point["hits"] for point in self.points)]),
            "top_ball_speed": self._speed(
                max([self.rally_speed, *(point["top_speed"] for point in self.points)])
            ),
            "points": [
                {**point, "top_speed": self._speed(point["top_speed"])}
                for point in self.points
            ],
        }

    def player_summary(self, seat):
        """What is kept about one player. Zones go from their left hand to their right."""
        player = self.players[seat]
        return {
            "hits": player.hits,
            "top_ball_speed": self._speed(player.top_speed),
            "paddle_distance": round(player.distance, 1),
            "hit_zones": player.hit_zones,
            "conceded_zones": player.conceded_zones,
            "character": player.character,
            "attacks": player.attacks if self.is_arcade else None,
            "orbs": player.orbs if self.is_arcade else None,
        }

    def serve_speed(self):
        # It moves this much along both axes.
        return self._speed(math.hypot(self.ball_speed, self.ball_speed))

    @staticmethod
    def _seconds(steps):
        return round(steps / STEPS_PER_SECOND, 1)

    @staticmethod
    def _speed(speed):
        """In table units a second. The table is 10 long and 5 wide."""
        return round(speed * STEPS_PER_SECOND, 2)

    def _serve(self, side, wait=SERVE_STEPS):
        self.x, self.z = 0, random.uniform(-2.2, 2.2)
        self.velocity_x = side * self.ball_speed
        self.velocity_z = random.choice((-1, 1)) * self.ball_speed
        self.paddles = {RIGHT: 0, LEFT: 0}
        self.paddle_speeds = {RIGHT: 0, LEFT: 0}
        self.strikes, self.boost, self.curve = [], 1, 0
        # Faster balls feel the wind for less time.
        strength = self.rule.wind * (self.ball_speed / 0.1) ** 2
        self.wind = random.choice((-1, 1)) * strength
        self.orb = None
        self.rally = 0
        self.rally_steps = 0
        self.rally_speed = 0
        self.last_hit = None
        self.steps_to_serve = wait
        self.events.append({"type": "serve"})

    def _move_ball(self):
        before = self.x
        bounce = move_ball(self, self.rule, self.steps_played)
        if bounce:
            self._happened(bounce)
        elif "feint" in self.strikes and before * self.x <= 0:
            # A Feint return turns at the middle line, once.
            self.strikes.remove("feint")
            self.velocity_z = -self.velocity_z
            self._happened("strike", seat=self.last_hit, kind="feint")
        self.rally_steps += 1
        self.rally_speed = max(self.rally_speed, self._ball_speed_now())

    def _ball_speed_now(self):
        return math.hypot(self.velocity_x, self.velocity_z)

    def _hit_paddle(self, side):
        if self.x * side < CONTACT_X or self.velocity_x * side < 0:
            return
        face = PADDLE_X - PADDLE_WIDTH / 2
        seat = SEATS[side]
        player = self.players[seat]
        half = player.length / 2
        distance = self.z - self.paddles[side]
        if abs(distance) > half + BALL_RADIUS:
            return
        if self.x * side > face and abs(distance) > half:
            # Too late: it only touches the end of the paddle, and goes on to the goal.
            direction = math.copysign(1, distance)
            self.z = self.paddles[side] + direction * (
                half + BALL_RADIUS + self.ball_speed
            )
            self.velocity_z = direction * abs(self.velocity_z)
        else:
            self.x = side * CONTACT_X
            self._calm_ball()
            self.velocity_x = -side * abs(self.velocity_x)
            self._strike(seat)
        player.hits += 1
        player.top_speed = max(player.top_speed, self._ball_speed_now())
        player.hit_zones[zone_of(distance, side, half + BALL_RADIUS)] += 1
        self.last_hit = seat
        self.rally += 1
        self._charge(player)
        self._happened("hit", seat=seat, rally=self.rally)
        for kind in self.strikes:
            if kind != "feint":  # It strikes at the middle line.
                self._happened("strike", seat=seat, kind=kind)

    def _calm_ball(self):
        """End what the last strike did to the ball."""
        self.velocity_x /= self.boost
        self.velocity_z /= self.boost
        if self.curve:
            # A curve builds up speed sideways. Without this, every one would add more.
            self.velocity_z = math.copysign(self.velocity_x, self.velocity_z)
        self.strikes, self.boost, self.curve = [], 1, 0

    def _strike(self, seat):
        """Give the ball what this player had ready for it."""
        player = self.players[seat]
        self.strikes, player.armed = player.armed, []
        for kind in self.strikes:
            if kind in BOOSTS:
                self.boost *= speed_up(self, BOOSTS[kind])
            elif kind == "sunspin":
                # Bends away from the rival's paddle.
                away = -self.paddles[-SIDES[seat]] or random.choice((-1, 1))
                self.curve = math.copysign(CURVE, away) * (self.ball_speed / 0.1) ** 2

    def _charge(self, player):
        if player.character:
            player.energy = min(FULL_ENERGY, player.energy + 1)

    def _use(self, seat, power):
        """Apply an attack or an orb of this player."""
        if power.strike:
            armed = self.players[seat].armed
            if power.strike not in armed:
                self.players[seat].armed = [*armed, power.strike]
            return
        player = self.players[seat if power.own else 3 - seat]
        player.effects[power.own or power.rival] = round(power.seconds * STEPS_PER_SECOND)
        player.refresh()

    def _wear_off(self):
        for player in self.players.values():
            if not player.effects:
                continue
            left = {name: steps - 1 for name, steps in player.effects.items() if steps > 1}
            has_changed = len(left) < len(player.effects)
            player.effects = left
            if has_changed:
                player.refresh()

    def _move_orb(self):
        if self.orb is None:
            self.steps_to_orb -= 1
            if self.steps_to_orb <= 0:
                self.orb = {
                    "kind": random.choice(list(ORBS)),
                    "x": 0,
                    "z": round(random.uniform(-ORB_REACH_Z, ORB_REACH_Z), 2),
                    "side": self.orb_side,
                }
            return
        orb, side = self.orb, self.orb["side"]
        orb["x"] += side * ORB_SPEED
        seat = SEATS[side]
        player = self.players[seat]
        if self._catches(orb, side, player):
            player.orbs += 1
            self._use(seat, ORBS[orb["kind"]])
            place = {"x": round(orb["x"], 3), "z": orb["z"]}
            self._happened("orb", seat=seat, kind=orb["kind"], **place)
        elif orb["x"] * side <= GOAL_X:
            return
        self.orb = None
        self.orb_side = -side
        self.steps_to_orb = STEPS_BETWEEN_ORBS

    def _catches(self, orb, side, player):
        is_there = CONTACT_X <= orb["x"] * side <= PADDLE_X + PADDLE_WIDTH / 2
        return is_there and (
            abs(orb["z"] - self.paddles[side]) <= player.length / 2 + ORB_RADIUS
        )

    def _block(self):
        """Whether a barrier or a shield behind the paddle sends the ball back."""
        side = RIGHT if self.x > 0 else LEFT
        seat = SEATS[side]
        player = self.players[seat]
        if "barrier" not in player.effects:
            if "shield" not in player.effects:
                return False
            del player.effects["shield"]
        self.x = side * GOAL_X
        self._calm_ball()
        self.velocity_x = -side * abs(self.velocity_x)
        self._happened("block", seat=seat)
        return True

    def _move_paddles(self):
        for side, wanted in self.wanted_speeds.items():
            player = self.players[SEATS[side]]
            before = self.paddles[side]
            self.paddles[side], self.paddle_speeds[side] = move_paddle(
                before, self.paddle_speeds[side], wanted * player.pace, self.rule, player.length
            )
            player.distance += abs(self.paddles[side] - before)

    def _score(self, side):
        seat = SEATS[side]
        self.scores[seat] += 1
        self.players[3 - seat].conceded_zones[zone_of(self.z, -side, self.goal_reach)] += 1
        self.points.append(
            {
                "seat": seat,
                "seconds": self._seconds(self.steps_played),
                "rally_seconds": self._seconds(self.rally_steps),
                "hits": self.rally,
                "top_speed": self.rally_speed,
                "z": round(self.z, 2),
                "last_hit": self.last_hit,
            }
        )
        self._charge(self.players[3 - seat])
        self._happened("score", seat=seat)
        if self.scores[seat] == TARGET_SCORE:
            self.winner = seat
        else:
            self._serve(side)

    def _happened(self, event, **details):
        self.events.append(
            {"type": event, "x": round(self.x, 3), "z": round(self.z, 3), **details}
        )
