"""The computer opponent, which plays like a person at the keyboard.

- It looks at the table at most once a second, and sees what a player's screen shows.
- Between two looks it plays from memory. It works out where the ball it saw will go, bounces
  included, and expects the other player to return it.
- It holds and releases keys through the same `control` as everyone, so its paddle is as fast as a
  person's. What makes a level easier is a worse aim and slower ball, not a slower paddle.
- It catches orbs when there is time, and uses its character's attack.
"""

import random
from dataclasses import dataclass, field
from types import SimpleNamespace

from .arsenal import CHARACTERS, FULL_ENERGY
from .pong import ORB_SPEED, SIDES
from .table import (
    CONTACT_X,
    MAX_PADDLE_SPEED,
    STEPS_PER_SECOND,
    TABLE_WIDTH,
    move_ball,
    move_paddle,
)

# `error` is how far from the ball the computer may aim. A paddle reaches 0.6 to each side, so
# anything above that is a chance to miss. `eagerness` is how often it goes for an orb, or uses its
# attack once it is ready.
LEVELS = {
    "easy": {"ball_speed": 0.07, "error": 1.1, "eagerness": 0.3},
    "medium": {"ball_speed": 0.1, "error": 0.85, "eagerness": 0.7},
    "hard": {"ball_speed": 0.13, "error": 0.7, "eagerness": 1},
}

STEPS_BETWEEN_LOOKS = STEPS_PER_SECOND
# How far ahead it thinks, and the longest it plays from memory.
FORESIGHT = 5 * STEPS_PER_SECOND
LONGEST_MEMORY = 2 * STEPS_PER_SECOND + 10
# A moment after the other player's turn shows if they returned the ball.
AFTER_THEIR_TURN = 6
# Attacks are used this long before the hit they should help or disturb.
ATTACK_LEAD = 40
# Attacks that disturb the other player's return. The rest help its own.
DISTURBING = {"stasis", "crosswire"}


@dataclass
class Plan:
    """What the computer expects after a look. Times are in steps after it."""

    own_turns: list = field(default_factory=list)  # When and where the ball reaches its side.
    their_turns: list = field(default_factory=list)
    targets: list = field(default_factory=list)  # When and where its paddle should be.
    attack_at: int | None = None


class Computer:
    width = TABLE_WIDTH  # The room its paddle has.
    length = 1

    def __init__(self, seat, level):
        self.seat = seat
        self.side = SIDES[seat]
        self.name = level
        self.level = LEVELS[level]
        self.start()

    def start(self):
        self.plan = Plan()
        self.steps = 0  # Since the last look.
        self.next_look = 0
        self.looks = 0
        # What it feels under its fingers: the key it holds, and where that took the paddle.
        self.key = 0
        self.place = self.speed = 0
        self.pace = 1
        self.orb = None
        self.wants_orb = False

    def play(self, game):
        """Look if it is time to, then press or release a key for the next step."""
        if self.steps >= self.next_look:
            self._look(game)
        if self.steps == self.plan.attack_at:
            game.control(self.seat, {"action": "attack"})
        key = self._choose_key(game.rule)
        if key != self.key:
            self.key = key
            self._press(game, key)
        self.place, self.speed = move_paddle(
            self.place,
            self.speed,
            key * self.pace * MAX_PADDLE_SPEED,
            game.rule,
            self.length,
            self.width,
        )
        self.steps += 1

    def _press(self, game, key):
        action = {"action": "paddle_move", "speed": key * MAX_PADDLE_SPEED}
        game.control(self.seat, action if key else {"action": "paddle_stop"})

    # ---- Once a second ----

    def _look(self, game):
        """The only place that reads the table."""
        self.looks += 1
        me = game.players[self.seat]
        self.place, self.speed = game.paddles[self.side], game.paddle_speeds[self.side]
        self.length, self.pace = me.length, me.pace
        waited, self.steps = self.steps, 0
        if game.is_hidden():
            self._remember(waited)
        elif game.steps_to_serve:
            # It knows the rhythm of a serve, but not where the ball will go.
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
            self.plan = self._foresee(ball, game.rule, game.steps_played)
        self._plan_orb(game.orb if game.orb and game.orb["side"] == self.side else None)
        self._plan_attack(me)
        self.next_look = self._choose_next_look(game.steps_to_serve)

    def _remember(self, waited):
        """The ball can't be seen, so what it expected before has to do."""

        def later(moments):
            return [(when - waited, where) for when, where in moments if when > waited]

        old = self.plan
        self.plan = Plan(later(old.own_turns), later(old.their_turns), later(old.targets))

    def _foresee(self, ball, arena, step):
        """Follow the ball in its head until it has been on its own side twice."""
        plan = Plan()
        for ahead in range(1, FORESIGHT):
            move_ball(ball, arena, step + ahead)
            if abs(ball.x) < CONTACT_X:
                continue
            is_mine = ball.x * self.side > 0
            if ball.x * ball.velocity_x > 0:
                ball.x = CONTACT_X if ball.x > 0 else -CONTACT_X
                ball.velocity_x = -ball.velocity_x
                (plan.own_turns if is_mine else plan.their_turns).append((ahead, ball.z))
            if len(plan.own_turns) == 2:
                break
        error = self.level["error"]
        plan.targets = [
            (when, where + random.uniform(-error, error)) for when, where in plan.own_turns
        ]
        return plan

    def _plan_orb(self, orb):
        """Fetch an orb that comes its way, if there is time before and after the ball."""
        if orb is None:
            self.orb = None
            return
        if self.orb != (orb["kind"], orb["z"]):
            self.orb = (orb["kind"], orb["z"])
            self.wants_orb = random.random() < self.level["eagerness"]
        arrival = self._orb_arrival(orb)
        if not self.wants_orb or arrival < 0:
            return
        targets = sorted([*self.plan.targets, (arrival, orb["z"])])
        index = targets.index((arrival, orb["z"]))
        before = targets[index - 1] if index else (0, self.place)
        after = targets[index + 1] if index + 1 < len(targets) else (FORESIGHT, 0)
        fastest = MAX_PADDLE_SPEED * abs(self.pace)
        if all(
            abs(there - here) / fastest < later - earlier - 5
            for (earlier, here), (later, there) in ((before, targets[index]), (targets[index], after))
        ):
            self.plan.targets = targets

    def _orb_arrival(self, orb):
        return round((CONTACT_X - orb["x"] * self.side) / ORB_SPEED) + 2

    def _plan_attack(self, me):
        if not me.character or me.energy < FULL_ENERGY:
            return
        if random.random() > self.level["eagerness"]:
            return
        is_disturbing = CHARACTERS[me.character] in DISTURBING
        turns = self.plan.their_turns if is_disturbing else self.plan.own_turns
        if turns:
            self.plan.attack_at = max(0, turns[0][0] - ATTACK_LEAD)

    def _choose_next_look(self, steps_to_serve):
        """A person looks up when it matters: just after a serve, or after the other's turn."""
        if steps_to_serve:
            return max(STEPS_BETWEEN_LOOKS, steps_to_serve + 1)
        if self.plan.own_turns and self.plan.own_turns[0][0] > STEPS_BETWEEN_LOOKS:
            their_turns = [turn for turn in self.plan.their_turns if turn < self.plan.own_turns[0]]
            if not their_turns:
                return STEPS_BETWEEN_LOOKS
        for when, _ in self.plan.their_turns:
            if STEPS_BETWEEN_LOOKS <= when + AFTER_THEIR_TURN <= LONGEST_MEMORY:
                return when + AFTER_THEIR_TURN
        return STEPS_BETWEEN_LOOKS

    # ---- At every step, from memory ----

    def _choose_key(self, arena):
        """Which way to press: 1, -1, or 0 for no key."""
        target = next((where for when, where in self.plan.targets if when >= self.steps), 0)
        # On ice, the paddle goes on after the key is released.
        glide = abs(self.speed) * self.speed / (2 * arena.grip) if arena.grip else 0
        gap = target - self.place - glide
        if abs(gap) <= MAX_PADDLE_SPEED * max(abs(self.pace), 0.5) * 0.6:
            return 0
        direction = 1 if gap > 0 else -1
        return direction if self.pace > 0 else -direction
