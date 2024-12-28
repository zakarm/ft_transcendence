"""What happens between finding an opponent and the match: both accept, then choose a character."""

import asyncio

from .arsenal import CHARACTERS

CHECKS_PER_SECOND = 5
# A moment to see that both have chosen.
SECONDS_AFTER_CHOICE = 1


class Lobby:
    def __init__(self, match):
        self.match = match
        self.stage = None  # "found" while they accept, "select" while they choose.
        self.ends_at = 0
        self.accepted = set()
        self.declined = set()
        self.locked = set()

    def control(self, seat, message):
        """Apply a player's message. Returns False if it can't be done now."""
        action = message.get("action")
        if self.stage == "found" and action in ("accept", "decline"):
            if seat.number not in self.accepted:
                (self.accepted if action == "accept" else self.declined).add(seat.number)
            return True
        if self.stage != "select" or seat.number in self.locked:
            return False
        if action == "choose" and message.get("character") in CHARACTERS:
            seat.character = message["character"]
            return True
        if action == "lock" and seat.character:
            self.locked.add(seat.number)
            return True
        return False

    async def accept(self, seconds):
        """Returns the seats whose players accepted in time."""
        await self._wait("found", seconds, self.accepted)
        absent = self.match.absent_seats()
        return [
            seat
            for seat in self.match.seats
            if seat.number in self.accepted and seat not in absent
        ]

    async def select(self, seconds):
        await self._wait("select", seconds, self.locked)
        await asyncio.sleep(SECONDS_AFTER_CHOICE)

    async def show(self, seat):
        """Tell one player where the lobby is. Used again when they reload the page."""
        if self.stage:
            await self.match.send_to(seat, self._message(seat))

    def _message(self, viewer):
        message = {
            "action": self.stage,
            "seconds": max(0, round(self.ends_at - self.match.now(), 1)),
        }
        if self.stage == "found":
            return {**message, "accepted": sorted(self.accepted)}
        # What the opponent chose stays a secret until the match is introduced.
        picks = {
            seat.number: {
                "character": seat.character if seat is viewer else None,
                "locked": seat.number in self.locked,
            }
            for seat in self.match.seats
        }
        return {**message, "picks": picks}

    async def _wait(self, stage, seconds, ready):
        """Wait until every seat is ready, somebody is gone or the time is over."""
        self.stage = stage
        self.ends_at = self.match.now() + seconds
        shown = None
        for _ in range(seconds * CHECKS_PER_SECOND):
            for seat in self.match.seats:
                # A program that plays through the API has no screen to answer on.
                if not seat.connection and not seat.is_away(self.match.now()):
                    ready.add(seat.number)
            if shown != (now_ready := set(ready)):
                shown = now_ready
                for seat in self.match.seats:
                    await self.show(seat)
            if len(ready) == len(self.match.seats):
                break
            if stage == "found" and (self.declined or self.match.absent_seats()):
                break
            if self.match.is_stopped or self.match.everyone_is_away():
                break
            await asyncio.sleep(1 / CHECKS_PER_SECOND)
        self.stage = None
