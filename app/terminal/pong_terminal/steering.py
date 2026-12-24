"""Moves the player's paddle.

A key that is held moves the paddle until it is released. Where the terminal can't tell when that
is, a press moves the paddle a step, and holding the key keeps it going. With the mouse, the paddle
goes to the pointer. In every case the server moves it, never faster than any other paddle.

What the server shows is a moment old, so this works out where the paddle is by now from what was
sent since. That makes it stop in the right place, and feel quick.
"""

from __future__ import annotations

from collections import deque

STEPS_PER_SECOND = 60
MAX_SPEED = 0.1  # In a step.
TABLE_WIDTH = 5
UP, DOWN = -1, 1

# How far one press goes.
NUDGE = 0.75
# A key that comes again this fast is held.
HELD_INTERVAL = 0.11
# The server takes messages when it moves the ball, 30 times a second or less.
SERVER_DELAY = 0.02
# Close enough to stop, and too far to stay. Between them, the paddle rests.
NEAR, FAR = 0.04, 0.1


def clamp(value, limit):
    return max(-limit, min(limit, value))


class Steering:
    def __init__(self, send):
        """`send` is called with a new speed whenever it changes."""
        self.send = send
        self.reports_releases = False
        self.round_trip = 0.05
        self.pace = 1
        self.limit = (TABLE_WIDTH - 1) / 2
        self.speed = 0
        self.stop()

    def stop(self):
        """Let go of everything, for example when the match is paused."""
        if self.speed:
            self.speed = 0
            self.send(0)
        self.held = []
        self.goal = None
        self.last_press = (None, 0)
        self.glides_until = 0
        self.seen, self.seen_at = 0, 0
        self.sent = deque([(0, 0)])  # Times and the speeds from then on.

    # ---- What the player does ----

    def press(self, direction, now):
        if self.reports_releases:
            if direction not in self.held:
                self.held.append(direction)
            self.goal = None
            return
        last, at = self.last_press
        self.last_press = (direction, now)
        if direction == last and now - at < HELD_INTERVAL:
            self.held, self.goal = [direction], None
            self.glides_until = now + max(0.06, 1.7 * (now - at))
            return
        place = self.place(now)
        going_there = self.goal is not None and (self.goal - place) * direction * self._turn > 0
        start = self.goal if going_there else place
        self.held = []
        self.goal = clamp(start + direction * self._turn * NUDGE, self.limit)

    def release(self, direction):
        if direction in self.held:
            self.held.remove(direction)

    def point_at(self, z):
        """Go to where the mouse is."""
        self.held = []
        self.goal = clamp(z * self._turn, self.limit)

    @property
    def _turn(self):
        # An attack of the rival can swap the controls.
        return -1 if self.pace < 0 else 1

    # ---- Where the paddle is ----

    def see(self, z, length, pace, now):
        """The server showed the paddle."""
        self.limit = (TABLE_WIDTH - length) / 2
        if (pace < 0) != (self.pace < 0):
            self.goal = None
        self.pace = pace
        self.seen, self.seen_at = z, now
        start = now - self._delay
        while len(self.sent) > 1 and self.sent[1][0] <= start:
            self.sent.popleft()

    @property
    def _delay(self):
        """How long until a message shows in what the server sends."""
        return min(0.4, self.round_trip + SERVER_DELAY)

    def place(self, now):
        """Where the paddle will be once the server has done what was sent so far."""
        z, start = self.seen, self.seen_at - self._delay
        changes = [*self.sent, (now, 0)]
        for (at, speed), (until, _) in zip(changes, changes[1:]):
            seconds = until - max(at, start)
            if seconds > 0:
                moved = speed * self.pace * seconds * STEPS_PER_SECOND
                z = clamp(z + moved, self.limit)
        return z

    # ---- What the server is told ----

    def tick(self, now):
        """Call this often. It sends a message when the speed has to change."""
        if self.held and not self.reports_releases and now > self.glides_until:
            self.held = []
        if self.held:
            speed = self.held[-1] * MAX_SPEED
        elif self.goal is not None:
            distance = self.goal - self.place(now)
            if abs(distance) < (NEAR if self.speed else FAR):
                speed = 0
            else:
                # Slow down for the last bit, to not go too far.
                speed = clamp(distance / 3 / self.pace, MAX_SPEED)
        else:
            speed = 0
        if abs(speed - self.speed) > 0.005 or (speed == 0) != (self.speed == 0):
            self.speed = speed
            self.sent.append((now, speed))
            self.send(speed)
