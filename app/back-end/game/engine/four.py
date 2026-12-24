"""Pong for four on a square table. The last player with a life left wins.

Every player guards one side and starts with a few lives. A ball that gets past them costs one, and
the side of a player without lives becomes a wall.

Seats 1 and 2 sit opposite each other, like in Pong, with 3 and 4 between them. Each player has a
view of the table that is the same for everyone: `out` is how far something is from the middle
towards them, and `along` is where it is on their side. `along` grows towards their left hand, as it
does for seat 1 of Pong. So all four send the same messages for the same keys.
"""

import math
import random

from . import pong
from .arsenal import ARENAS, ATTACKS, BOOSTS, CHARACTERS, EFFECTS, FULL_ENERGY, ORBS
from .pong import ORB_RADIUS, ORB_SPEED, SERVE_STEPS, STEPS_BETWEEN_ORBS, zone_of
from .table import (
    BALL_ACCELERATION,
    BALL_RADIUS,
    MAX_PADDLE_SPEED,
    PADDLE_WIDTH,
    STEPS_PER_SECOND,
    move_paddle,
)

SEATS = (1, 2, 3, 4)
LIVES = 5

# From the middle of the table to a side.
HALF = 4
# A block in each corner keeps the paddles apart.
CORNER = 0.6
GOAL_WIDTH = 2 * (HALF - CORNER)
PADDLE_LENGTH = 1.3
PADDLE_OUT = HALF - 0.2
# Where the middle of the ball is when it touches a paddle or the wall of an empty side.
CONTACT = PADDLE_OUT - PADDLE_WIDTH / 2 - BALL_RADIUS

# The ball speed of a match is given along one axis, as for Pong. These are for the whole ball.
SERVE_PACE = 1.05
HIT_PACE = 1.03
MAX_SPEED = 0.2
MAX_BOOSTED_SPEED = 0.28
# A paddle sends the ball away at up to this angle from its ends. Part of the angle at which the
# ball came is added.
END_ANGLE = math.radians(48)
KEPT_ANGLE = 0.35
MAX_ANGLE = math.radians(65)
# Serves go this far to either side of a player.
SERVE_ANGLE = math.radians(20)
# After a wall, at least this part of the speed goes along it. Otherwise the ball could go back and
# forth between two walls for ever.
LEAST_SLIDE = 0.3

# How a Sunspin return turns, at each step.
CURVE = 0.012
# Where a Blind Spot return can't be seen, on its way from the player who sent it.
HIDDEN_FROM, HIDDEN_TO = 2.4, 6.2

# The gate of Tidegate turns around the middle.
GATE_REACH = 0.8
GATE_THICKNESS = 0.1
GATE_STEPS = 6 * STEPS_PER_SECOND
SERVE_DISTANCE_WITH_GATE = GATE_REACH + 0.3

# Which way each player's side is from the middle.
OUT = {1: (1, 0), 3: (0, 1), 2: (-1, 0), 4: (0, -1)}


def to_player(seat, x, z):
    """A place or a velocity as this player sees it: out, then along."""
    out_x, out_z = OUT[seat]
    return x * out_x + z * out_z, z * out_x - x * out_z


def to_table(seat, out, along):
    out_x, out_z = OUT[seat]
    return out * out_x - along * out_z, out * out_z + along * out_x


def gate_angle(step):
    return 2 * math.pi * step / GATE_STEPS


def bend(ball, wind):
    """Wind and curves turn the ball. They don't make it faster."""
    speed = math.hypot(ball.velocity_x, ball.velocity_z)
    if ball.curve:
        cos, sin = math.cos(ball.curve), math.sin(ball.curve)
        ball.velocity_x, ball.velocity_z = (
            ball.velocity_x * cos - ball.velocity_z * sin,
            ball.velocity_x * sin + ball.velocity_z * cos,
        )
    if ball.wind is not None and wind:
        # Faster balls feel the wind for less time.
        push = wind * (speed / 0.13) ** 2
        ball.velocity_x += push * math.cos(ball.wind)
        ball.velocity_z += push * math.sin(ball.wind)
    set_speed(ball, speed)


def set_speed(ball, speed):
    now = math.hypot(ball.velocity_x, ball.velocity_z)
    if now:
        ball.velocity_x *= speed / now
        ball.velocity_z *= speed / now


def move_ball(ball, arena, step, walls):
    """One step of a ball: anything with x, z, velocity_x, velocity_z, wind and curve.

    `walls` are the seats whose side nobody guards. Returns "wall" or "gate" if it bounced there.
    """
    bend(ball, arena.wind)
    ball.x += ball.velocity_x
    ball.z += ball.velocity_z
    speed = math.hypot(ball.velocity_x, ball.velocity_z)
    if speed < MAX_SPEED:
        set_speed(ball, speed * BALL_ACCELERATION)
    if arena.has_gate and _hit_gate(ball, step):
        return "gate"
    if _hit_corner(ball) or any([_hit_wall(ball, seat) for seat in walls]):
        ball.curve = 0
        speed = math.hypot(ball.velocity_x, ball.velocity_z)
        if arena.wall_heat > 1 and speed < MAX_BOOSTED_SPEED:
            set_speed(ball, min(MAX_BOOSTED_SPEED, speed * arena.wall_heat))
        return "wall"
    return None


def _hit_wall(ball, seat):
    out, along = to_player(seat, ball.x, ball.z)
    away, slide = to_player(seat, ball.velocity_x, ball.velocity_z)
    if out < CONTACT or away <= 0:
        return False
    ball.x, ball.z = to_table(seat, CONTACT, along)
    ball.velocity_x, ball.velocity_z = to_table(seat, *_bounce(away, slide, along))
    return True


def _bounce(away, slide, along):
    speed = math.hypot(away, slide)
    if abs(slide) < LEAST_SLIDE * speed:
        slide = math.copysign(LEAST_SLIDE * speed, slide or -along or 1)
    return -math.sqrt(speed**2 - slide**2), slide


def _hit_corner(ball):
    """Whether the ball bounced off the block in a corner."""
    inside = HALF - CORNER - BALL_RADIUS
    depth_x, depth_z = abs(ball.x) - inside, abs(ball.z) - inside
    if depth_x <= 0 or depth_z <= 0:
        return False
    # It came through the side that it is closest to.
    if depth_x < depth_z:
        ball.x = math.copysign(inside, ball.x)
        away, slide = _bounce(abs(ball.velocity_x), ball.velocity_z, ball.z)
        ball.velocity_x, ball.velocity_z = math.copysign(away, -ball.x), slide
    else:
        ball.z = math.copysign(inside, ball.z)
        away, slide = _bounce(abs(ball.velocity_z), ball.velocity_x, ball.x)
        ball.velocity_z, ball.velocity_x = math.copysign(away, -ball.z), slide
    return True


def _hit_gate(ball, step):
    """The gate is a bar that turns around the middle."""
    angle = gate_angle(step)
    bar_x, bar_z = math.cos(angle), math.sin(angle)
    part = max(-GATE_REACH, min(GATE_REACH, ball.x * bar_x + ball.z * bar_z))
    away_x, away_z = ball.x - part * bar_x, ball.z - part * bar_z
    distance = math.hypot(away_x, away_z)
    if distance >= GATE_THICKNESS + BALL_RADIUS:
        return False
    if not distance:
        away_x, away_z, distance = -ball.velocity_x, -ball.velocity_z, 1e-9
        length = math.hypot(away_x, away_z)
        away_x, away_z = away_x / length, away_z / length
    else:
        away_x, away_z = away_x / distance, away_z / distance
    towards = ball.velocity_x * away_x + ball.velocity_z * away_z
    # The bar can also catch up with a ball that leaves. Then it only pushes it out of the way.
    gap = GATE_THICKNESS + BALL_RADIUS - distance
    ball.x += away_x * gap
    ball.z += away_z * gap
    if towards >= 0:
        return False
    ball.velocity_x -= 2 * towards * away_x
    ball.velocity_z -= 2 * towards * away_z
    return True


class Seat(pong.Seat):
    """What the match remembers about one player."""

    full_length = PADDLE_LENGTH

    def __init__(self):
        super().__init__()
        self.lives = LIVES
        self.along = 0
        self.speed = 0  # Of the paddle.
        self.wanted = 0
        self.is_computer = False


class Four:
    name = "four"
    seats = 4
    steps_per_second = STEPS_PER_SECOND

    def __init__(self, ball_speed=0.1, arena="court", style="classic"):
        self.ball_speed = ball_speed
        self.arena = arena
        self.style = style
        self.is_arcade = style == "arcade"
        self.rule = ARENAS[arena if self.is_arcade else "court"]
        self.x = self.z = self.velocity_x = self.velocity_z = 0
        self.players = {seat: Seat() for seat in SEATS}
        self.placing = []  # Who is out, the latest first. The winner comes first in the end.
        self.winner = None
        self.is_forfeit = False
        self.events = []
        self.steps_played = 0
        self.steps_to_serve = 0
        self.rally = 0
        self.rally_steps = 0
        self.rally_speed = 0
        self.last_hit = None
        self.goals = []
        self.gave_up = {}  # When, by seat.
        self.wind = None  # The angle it blows to.
        self.curve = 0
        self.strikes = []  # What the ball does until somebody returns it.
        self.boost = 1
        self.orb = None
        self.steps_to_orb = STEPS_BETWEEN_ORBS
        # Balls and orbs go to everyone in turns.
        self.serve_turns = random.sample(SEATS, len(SEATS))
        self.orb_turns = random.sample(SEATS, len(SEATS))

    # ---- What LiveMatch needs, as in Pong ----

    @property
    def scores(self):
        return {seat: player.lives for seat, player in self.players.items()}

    @property
    def active(self):
        """The seats that are still in the match."""
        return [seat for seat in SEATS if seat not in self.placing]

    def is_out(self, seat):
        return seat in self.placing

    def start(self):
        self._serve(wait=0)

    def control(self, seat, message):
        """Apply a player's message. Returns False if it is not a move of this game."""
        action = message.get("action")
        if self.is_out(seat):
            return False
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
        self.players[seat].wanted = max(-MAX_PADDLE_SPEED, min(MAX_PADDLE_SPEED, speed))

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
        before = self.x, self.z
        self._move_ball()
        for seat in self.active:
            self._hit_paddle(seat, before)
        if self.is_arcade:
            self._move_orb()
            self._wear_off()
        for seat in self.active:
            out, along = to_player(seat, self.x, self.z)
            if out > HALF and not self._block(seat, along):
                self._concede(seat, along)
                break

    def forfeit(self, seat):
        """A player gave up. The others go on."""
        if self.winner or self.is_out(seat):
            return
        self.players[seat].lives = 0
        self.gave_up[seat] = self._seconds(self.steps_played)
        self._leave(seat)
        # It ended by giving up only if that decided it.
        self.is_forfeit = self.winner is not None

    def take_events(self):
        events, self.events = self.events, []
        return events

    # ---- What the players see ----

    def is_hidden(self):
        """Whether a Blind Spot return is where nobody can see it."""
        if "blind_spot" not in self.strikes:
            return False
        out, _ = to_player(self.last_hit, self.x, self.z)
        return HIDDEN_FROM < HALF - out < HIDDEN_TO

    def ball(self):
        """The ball as everyone sees it: its place and velocity. A hidden one gives nothing away."""
        if self.is_hidden():
            return 0, 0, 0, 0
        place = round(self.x, 4), round(self.z, 4)
        if self.steps_to_serve:
            return *place, 0, 0
        return *place, round(self.velocity_x, 5), round(self.velocity_z, 5)

    def arcade(self):
        """What the arcade style adds to the table. Lists go from seat 1 to 4."""
        players = self.players.values()
        orb = None
        if self.orb:
            x, z = to_table(self.orb["side"], self.orb["out"], self.orb["along"])
            orb = {
                "kind": self.orb["kind"],
                "side": self.orb["side"],
                "x": round(x, 3),
                "z": round(z, 3),
            }
        return {
            "is_hidden": self.is_hidden(),
            "lengths": [round(player.length, 3) for player in players],
            "energy": [player.energy for player in players],
            "effects": [list(player.effects) for player in players],
            "armed": [player.armed for player in players],
            "orb": orb,
            "gate": round(gate_angle(self.steps_played), 3) if self.rule.has_gate else None,
            "wind": None if self.wind is None else round(self.wind, 3),
        }

    def update(self):
        """What changes all the time, for the players' screens."""
        x, z, velocity_x, velocity_z = self.ball()
        update = {
            "ball_position_x": x,
            "ball_position_z": z,
            "ball_velocity_x": velocity_x,
            "ball_velocity_z": velocity_z,
            "paddles": [round(player.along, 4) for player in self.players.values()],
        }
        if self.is_arcade:
            update["arcade"] = self.arcade()
        return update

    def state(self):
        """Everything a program needs to draw or play the match."""
        x, z, velocity_x, velocity_z = self.ball()
        paddles = []
        for seat in self.active:
            player = self.players[seat]
            paddle_x, paddle_z = to_table(seat, PADDLE_OUT, player.along)
            paddles.append(
                {
                    "seat": seat,
                    "x": round(paddle_x, 4),
                    "z": round(paddle_z, 4),
                    "length": round(player.length, 3),
                    # Its place on its own side, from the player's right hand to their left.
                    "along": round(player.along, 4),
                }
            )
        return {
            "table": {"length": 2 * HALF, "width": 2 * HALF, "corner": CORNER},
            "arena": self.arena,
            "style": self.style,
            "arcade": self.arcade() if self.is_arcade else None,
            "lives": self.scores,
            "ball": {
                "x": x,
                "z": z,
                "velocity_x": velocity_x,
                "velocity_z": velocity_z,
                "radius": BALL_RADIUS,
            },
            "paddles": paddles,
        }

    # ---- What is kept ----

    def summary(self):
        """What is kept about a finished match, next to the lives left."""
        return {
            "seconds": self._seconds(self.steps_played),
            "longest_rally": max([self.rally, *(goal["hits"] for goal in self.goals)]),
            "top_ball_speed": self._speed(
                max([self.rally_speed, *(goal["top_speed"] for goal in self.goals)])
            ),
            # Seats, from the winner to the first who was out.
            "placing": self.placing,
            "gave_up": self.gave_up,
            "goals": [
                {**goal, "top_speed": self._speed(goal["top_speed"])} for goal in self.goals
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
        return self._speed(self.ball_speed * SERVE_PACE)

    _seconds = staticmethod(pong.Pong._seconds)
    _speed = staticmethod(pong.Pong._speed)

    # ---- The ball ----

    def _next_turn(self, turns):
        """Whose turn it is. Players who are out lose theirs."""
        while True:
            seat = turns.pop(0)
            turns.append(seat)
            if not self.is_out(seat):
                return seat

    def _serve(self, wait=SERVE_STEPS):
        seat = self._next_turn(self.serve_turns)
        angle = random.uniform(-SERVE_ANGLE, SERVE_ANGLE)
        x, z = to_table(seat, math.cos(angle), math.sin(angle))
        distance = SERVE_DISTANCE_WITH_GATE if self.rule.has_gate else 0
        self.x, self.z = x * distance, z * distance
        speed = self.ball_speed * SERVE_PACE
        self.velocity_x, self.velocity_z = x * speed, z * speed
        for player in self.players.values():
            player.along = player.speed = 0
        self.strikes, self.boost, self.curve = [], 1, 0
        self.wind = random.randrange(4) * math.pi / 2 if self.rule.wind else None
        self.orb = None
        self.rally = 0
        self.rally_steps = 0
        self.rally_speed = 0
        self.last_hit = None
        self.steps_to_serve = wait
        self._happened("serve", seat=seat)

    def _move_ball(self):
        is_feint = "feint" in self.strikes
        before = to_player(self.last_hit, self.x, self.z)[0] if is_feint else 0
        bounce = move_ball(self, self.rule, self.steps_played, self.placing)
        if bounce:
            self._happened(bounce)
        elif is_feint and before > 0 >= to_player(self.last_hit, self.x, self.z)[0]:
            self._feint()
        self.rally_steps += 1
        self.rally_speed = max(self.rally_speed, self._ball_speed_now())

    def _feint(self):
        """The ball turns to the other side in the middle of the table, once."""
        self.strikes.remove("feint")
        speed = self._ball_speed_now()
        away, slide = to_player(self.last_hit, self.velocity_x, self.velocity_z)
        slide = -math.copysign(max(abs(slide), 0.45 * speed), slide or random.choice((-1, 1)))
        self.velocity_x, self.velocity_z = to_table(self.last_hit, away, slide)
        set_speed(self, speed)
        self._happened("strike", seat=self.last_hit, kind="feint")

    def _ball_speed_now(self):
        return math.hypot(self.velocity_x, self.velocity_z)

    def _hit_paddle(self, seat, before):
        out, along = to_player(seat, self.x, self.z)
        away, slide = to_player(seat, self.velocity_x, self.velocity_z)
        # Once it is behind the front of the paddle, it is too late.
        if out < CONTACT or away <= 0 or to_player(seat, *before)[0] > CONTACT + BALL_RADIUS:
            return
        player = self.players[seat]
        reach = player.length / 2 + BALL_RADIUS
        distance = along - player.along
        if abs(distance) > reach:
            return
        self._calm_ball()
        speed = self._ball_speed_now()
        if speed < MAX_SPEED:
            speed = min(MAX_SPEED, speed * HIT_PACE)
        angle = KEPT_ANGLE * math.atan2(slide, away) + END_ANGLE * distance / reach
        angle = max(-MAX_ANGLE, min(MAX_ANGLE, angle))
        self.x, self.z = to_table(seat, CONTACT, along)
        self.velocity_x, self.velocity_z = to_table(
            seat, -speed * math.cos(angle), speed * math.sin(angle)
        )
        self._strike(player)
        player.hits += 1
        player.top_speed = max(player.top_speed, self._ball_speed_now())
        player.hit_zones[zone_of(distance, 1, reach)] += 1
        self.last_hit = seat
        self.rally += 1
        self._charge(player)
        self._happened("hit", seat=seat, rally=self.rally)
        for kind in self.strikes:
            if kind != "feint":  # It strikes in the middle.
                self._happened("strike", seat=seat, kind=kind)

    def _calm_ball(self):
        """End what the last strike did to the ball."""
        self.velocity_x /= self.boost
        self.velocity_z /= self.boost
        self.strikes, self.boost, self.curve = [], 1, 0

    def _strike(self, player):
        """Give the ball what this player had ready for it."""
        self.strikes, player.armed = player.armed, []
        for kind in self.strikes:
            if kind in BOOSTS:
                speed = self._ball_speed_now()
                faster = max(speed, min(MAX_BOOSTED_SPEED, speed * BOOSTS[kind]))
                set_speed(self, faster)
                self.boost *= faster / speed
            elif kind == "sunspin":
                self.curve = random.choice((-1, 1)) * CURVE

    def _block(self, seat, along):
        """Whether a barrier or a shield behind the paddle sends the ball back."""
        player = self.players[seat]
        if "barrier" not in player.effects:
            if "shield" not in player.effects:
                return False
            del player.effects["shield"]
        self._calm_ball()
        away, slide = to_player(seat, self.velocity_x, self.velocity_z)
        self.x, self.z = to_table(seat, HALF, along)
        self.velocity_x, self.velocity_z = to_table(seat, -abs(away), slide)
        self._happened("block", seat=seat)
        return True

    def _concede(self, seat, along):
        player = self.players[seat]
        player.lives -= 1
        player.conceded_zones[zone_of(along, 1, GOAL_WIDTH / 2)] += 1
        self.goals.append(
            {
                # Who lost a life, and who had touched the ball last.
                "seat": seat,
                "last_hit": self.last_hit,
                "lives": player.lives,
                "seconds": self._seconds(self.steps_played),
                "rally_seconds": self._seconds(self.rally_steps),
                "hits": self.rally,
                "top_speed": self.rally_speed,
            }
        )
        self._charge(player)
        self._happened("score", seat=seat, lives=player.lives)
        if not player.lives:
            self._leave(seat)
        if not self.winner:
            self._serve()

    def _leave(self, seat):
        """A player is out, and their side is a wall from now on."""
        player = self.players[seat]
        player.effects, player.armed = {}, []
        player.refresh()
        player.along = player.speed = player.wanted = 0
        if self.orb and self.orb["side"] == seat:
            self.orb = None
            self.steps_to_orb = STEPS_BETWEEN_ORBS
        self.placing.insert(0, seat)
        self._happened("out", seat=seat, place=len(self.active) + 1)
        left = self.active
        if all(self.players[other].is_computer for other in left):
            # Nobody wants to watch computers play the match to its end.
            random.shuffle(left)
            left.sort(key=lambda other: self.players[other].lives)
            self.placing = [*reversed(left[:-1]), *self.placing]
            for other in left[:-1]:
                self.players[other].lives = 0
        if len(self.active) == 1:
            self.winner = self.active[0]
            self.placing.insert(0, self.winner)

    # ---- Paddles, attacks and orbs ----

    def _move_paddles(self):
        for seat in self.active:
            player = self.players[seat]
            before = player.along
            player.along, player.speed = move_paddle(
                before,
                player.speed,
                player.wanted * player.pace,
                self.rule,
                player.length,
                GOAL_WIDTH,
            )
            player.distance += abs(player.along - before)

    def _charge(self, player):
        if player.character:
            player.energy = min(FULL_ENERGY, player.energy + 1)

    def _use(self, seat, power):
        """Apply an attack or an orb of this player. What disturbs a rival disturbs all of them."""
        player = self.players[seat]
        if power.strike:
            if power.strike not in player.armed:
                player.armed = [*player.armed, power.strike]
            return
        targets = [seat] if power.own else [other for other in self.active if other != seat]
        for target in targets:
            self.players[target].effects[power.own or power.rival] = round(
                power.seconds * STEPS_PER_SECOND
            )
            self.players[target].refresh()

    def _wear_off(self):
        for player in self.players.values():
            if player.effects:
                player.effects = {
                    name: steps - 1 for name, steps in player.effects.items() if steps > 1
                }
                player.refresh()

    def _move_orb(self):
        if self.orb is None:
            self.steps_to_orb -= 1
            if self.steps_to_orb <= 0:
                reach = GOAL_WIDTH / 2 - 0.6
                self.orb = {
                    "kind": random.choice(list(ORBS)),
                    "side": self._next_turn(self.orb_turns),
                    "out": 0,
                    "along": round(random.uniform(-reach, reach), 2),
                }
            return
        orb = self.orb
        orb["out"] += ORB_SPEED
        player = self.players[orb["side"]]
        is_there = CONTACT <= orb["out"] <= PADDLE_OUT + PADDLE_WIDTH / 2
        if is_there and abs(orb["along"] - player.along) <= player.length / 2 + ORB_RADIUS:
            player.orbs += 1
            self._use(orb["side"], ORBS[orb["kind"]])
            x, z = to_table(orb["side"], orb["out"], orb["along"])
            place = {"x": round(x, 3), "z": round(z, 3)}
            self._happened("orb", seat=orb["side"], kind=orb["kind"], **place)
        elif orb["out"] <= HALF:
            return
        self.orb = None
        self.steps_to_orb = STEPS_BETWEEN_ORBS

    _happened = pong.Pong._happened
