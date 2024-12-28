"""What the server said about one match, seen from the player's seat."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .arsenal import CHARACTERS, FULL_ENERGY, PACES, name_of
from .screen import clean

CONTACT_X = 4.6  # Where the ball touches a paddle.
WALL_Z = 2.4
STEPS_PER_SECOND = 60
# How long the ball rolls on by itself while the next update is on its way.
LONGEST_GUESS = 0.08
SECONDS_OF_NEWS = 2.5


@dataclass
class Player:
    name: str = ""
    level: float | None = None
    character: str | None = None
    score: int = 0
    z: float = 0
    length: float = 1
    energy: int = 0
    effects: list = field(default_factory=list)
    armed: list = field(default_factory=list)

    @property
    def attack(self):
        return CHARACTERS[self.character][2] if self.character in CHARACTERS else None

    @property
    def is_charged(self):
        return self.energy >= FULL_ENERGY and self.attack is not None

    @property
    def pace(self):
        pace = 1
        for effect in self.effects:
            pace *= PACES.get(effect, 1)
        return pace


class Match:
    """Stages, in order: searching, found, select, versus, playing and finished.

    "paused", "waiting" and "lost" come in between. "missed" and "refused" are ends without a result.
    """

    def __init__(self, mode):
        self.mode = mode
        self.problem = None
        self.is_requeued = False
        self.restart()

    def restart(self):
        self.id = None
        self.stage = "searching"
        self.seat = 1
        self.me = Player()
        self.rival = Player()
        self.arena, self.style = "court", "arcade"
        self.ends_at = None  # Of the time to accept, to choose, or of a pause.
        self.has_accepted = self.has_locked = self.rival_locked = False
        self.ball = (0, 0, 0, 0)
        self.ball_at = 0
        self.is_hidden = False
        self.orb = self.gate = None
        self.wind = 0
        self.news, self.news_until = None, 0
        self.is_served = False  # A new point started since somebody last looked.
        self.updates = 0
        self.result = self.reward = None
        self.rematch = {"seats": [], "is_possible": True}

    @property
    def is_ranked(self):
        return self.mode != "computer"

    @property
    def has_ended(self):
        return self.stage in ("finished", "missed", "refused")

    @property
    def is_running(self):
        """Leaving now would give the match away."""
        return self.stage in ("select", "versus", "playing", "paused", "waiting", "lost")

    def seconds_left(self, now):
        return None if self.ends_at is None else max(0, self.ends_at - now)

    def take(self, text, now):
        """Read one message. Messages this program doesn't know are for the website."""
        try:
            message = json.loads(text)["message"]
            action = message["action"]
        except (ValueError, KeyError, TypeError):
            return
        read = getattr(self, f"_on_{action}", None)
        if read:
            read(message, now)

    def refuse(self, problem):
        self.stage, self.problem = "refused", problem

    def tell(self, text, now):
        """Show a line under the table for a moment."""
        self.news, self.news_until = text, now + SECONDS_OF_NEWS

    # ---- Before the match ----

    def _on_connection_ack(self, message, now):
        if self.id and self.id != message["Room_name"]:
            self.restart()
        self.id = message["Room_name"]
        self.seat = message["index"]
        self.mode = message.get("mode", self.mode)
        self.me.name = clean(message["username"])
        self.me.level = message.get("level")

    def _on_requeued(self, message, now):
        self.restart()
        self.is_requeued = True

    def _on_found(self, message, now):
        self.stage = "found"
        self.ends_at = now + message["seconds"]
        self.has_accepted = self.seat in message["accepted"]

    def _on_select(self, message, now):
        self.stage = "select"
        self.ends_at = now + message["seconds"]
        mine, theirs = message["picks"][str(self.seat)], message["picks"][str(3 - self.seat)]
        self.me.character = mine["character"]
        self.has_locked, self.rival_locked = mine["locked"], theirs["locked"]

    def _on_opponents(self, message, now):
        for player, seat in ((self.me, self.seat), (self.rival, 3 - self.seat)):
            player.name = clean(message[f"user{seat}_username"])
            player.character = message["characters"][seat - 1]
            level = message.get("level" if seat == 1 else "level2")
            # Only people have an id. The computer has no level.
            player.level = level if message[f"user{seat}"] else None
        self.arena, self.style = message["arena"], message["style"]
        self.ends_at = None
        if not self.updates:
            self.stage = "versus"

    def _on_missed(self, message, now):
        self.stage = "missed"

    def _on_error(self, message, now):
        self.refuse(clean(message["error"]))

    # ---- The match ----

    def _on_start_game(self, message, now):
        self.stage, self.ends_at = "playing", None

    def _on_pause(self, message, now):
        self.stage, self.ends_at = "paused", None

    def _on_reconnecting(self, message, now):
        self.stage = "waiting"

    def _on_countdown(self, message, now):
        self.ends_at = now + message["count"]

    def _on_score(self, message, now):
        self.me.score = message[f"user{self.seat}score"]
        self.rival.score = message[f"user{3 - self.seat}score"]

    def _on_update(self, message, now):
        self.updates += 1
        if self.stage == "lost":
            # The match went on without noticing.
            self.stage, self.ends_at = "playing", None
        self.ball = tuple(
            message[key]
            for key in ("ball_position_x", "ball_position_z", "ball_velocity_x", "ball_velocity_z")
        )
        self.ball_at = now
        # Lists hold the left player, who has seat 2, then the right one.
        for player, place in ((self.me, 2 - self.seat), (self.rival, self.seat - 1)):
            player.z = message["paddles"][place]
            arcade = message.get("arcade")
            if arcade:
                player.length = arcade["lengths"][place]
                player.energy = arcade["energy"][place]
                player.effects = arcade["effects"][place]
                player.armed = arcade["armed"][place]
        if message.get("arcade"):
            self.is_hidden = arcade["is_hidden"]
            self.orb, self.gate, self.wind = arcade["orb"], arcade["gate"], arcade["wind"]
        for event in message["events"]:
            self._happened(event, now)

    def _happened(self, event, now):
        kind, player = event["type"], self.me if event.get("seat") == self.seat else self.rival
        who = "You" if player is self.me else player.name
        if kind == "serve":
            self.is_served = True
        elif kind == "score":
            self.tell(f"Point for {'you' if player is self.me else player.name}", now)
        elif kind == "attack":
            self.tell(f"{who} used {name_of(event['kind'])}", now)
        elif kind == "orb":
            self.tell(f"{who} caught {name_of(event['kind'])}", now)

    def ball_place(self, now):
        """Where the ball is by now, or None if nobody can see it."""
        if self.is_hidden:
            return None
        x, z, velocity_x, velocity_z = self.ball
        steps = 0
        if self.stage == "playing":
            steps = min(now - self.ball_at, LONGEST_GUESS) * STEPS_PER_SECOND
        guess_x, guess_z = x + velocity_x * steps, z + velocity_z * steps
        # Don't guess past a paddle or a wall.
        if abs(guess_x) > CONTACT_X:
            guess_x = x if abs(x) > CONTACT_X else max(-CONTACT_X, min(CONTACT_X, guess_x))
        return guess_x, max(-WALL_Z, min(WALL_Z, guess_z))

    # ---- After the match ----

    def _on_end_game(self, message, now):
        self.stage, self.ends_at = "finished", None
        self.result = {**message, "has_won": message["winner_seat"] == self.seat}

    def _on_reward(self, message, now):
        self.reward = message

    def _on_rematch(self, message, now):
        self.rematch = message

    @property
    def wants_rematch(self):
        return self.seat in self.rematch["seats"]

    @property
    def rival_wants_rematch(self):
        return 3 - self.seat in self.rematch["seats"]
