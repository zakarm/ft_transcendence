"""Matches of visitors without an account.

A guest only exists as long as their WebSocket. Nothing about them or their match is saved, so it
can't change anybody's level, rank or statistics.
"""

import os
import uuid
from dataclasses import dataclass, field, replace

from game.engine import registry
from game.engine.computer import LEVELS
from game.engine.live import LiveMatch
from game.engine.pong import Pong
from game.records import DEFAULT_TABLE, NO_STATS

# Guests get a part of the server that players with an account can do without: this many matches at
# once, and none at all while half of the server's places are taken. 0 turns guests away.
GUEST_LIMIT = int(os.environ.get("GUEST_LIMIT") or 3)
# Somebody else may be waiting for the place.
PAUSE_SECONDS = 120


@dataclass
class Guest:
    # Never the id of a user, which is a number.
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


class GuestMatch(LiveMatch):
    """A practice match whose player is known by their connection only."""

    def __init__(self, game, guest):
        super().__init__(game, "computer", on_end=_forget)
        self.rules = replace(self.rules, saved=False, practice_pause_seconds=PAUSE_SECONDS)
        self.guest = guest

    def seats_of(self, user_id):
        return self.seats[:1] if user_id == self.guest.id else []

    async def details_of(self, seat):
        return {**DEFAULT_TABLE, **NO_STATS}


def _forget(match):
    registry.matches.pop(match.id, None)


def _is_busy():
    guests = sum(isinstance(match, GuestMatch) for match in registry.matches.values())
    running = registry.count_running()
    return guests >= GUEST_LIMIT or running >= registry.MATCH_LIMIT / 2


def open_match(guest, connection, *, level, style, arena=None, characters=()):
    """Returns None when there is no place for a guest now."""
    if _is_busy():
        return None
    rules = Pong(LEVELS[level]["ball_speed"], arena=arena or registry.pick_arena(style), style=style)
    match = GuestMatch(rules, guest)
    match.add_seat("Guest", connection=connection)
    match.add_seat("Computer", computer=level)
    for seat, character in zip(match.seats, characters):
        match.choose(seat, character)
    registry.matches[match.id] = match
    return match
