"""A live match for four: gathering its players, and going on when some of them are out."""

import asyncio

from .. import records
from .four_computer import FourComputer
from .live import MODES, LiveMatch, deliver, encode

COMPUTER_NAMES = ("Vex", "Orin", "Kaia")
# How long a party's match waits for members whose page has not opened yet.
SECONDS_FOR_GUESTS = 15
# With four players, two pauses each would be a long time.
PAUSES_PER_PLAYER = 1


class FourMatch(LiveMatch):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.level = "medium"  # Of the computers.
        self.fill_votes = set()  # Users who want computers in the empty seats.

    # ---- Players ----

    @property
    def people(self):
        return [seat for seat in self.seats if not seat.computer]

    @property
    def is_full(self):
        return len(self.seats) >= self.game.seats

    def holds(self, user_id):
        """Players who are out may already look for their next match."""
        return any(
            not seat.has_left and not self.game.is_out(seat.number)
            for seat in self.seats_of(user_id)
        )

    def admit(self, user, connection=None):
        """Let a player in by the address of the match. Returns how they came, or None."""
        if self.seats_of(user.id):
            return "joined" if self.status == "waiting" else "reconnected"
        if self.status == "waiting" and user.id in self.guests and not self.is_full:
            self.add_user(user, connection)
            return "joined"
        return None

    def add_computers(self):
        for name in COMPUTER_NAMES[: self.game.seats - len(self.seats)]:
            seat = self.add_seat(name)
            seat.computer = FourComputer(seat.number, self.level)

    def disconnect(self, connection):
        super().disconnect(connection)
        if self.status == "waiting":
            self.drop_absent()

    def drop_absent(self):
        """Whoever leaves before the match starts makes room for somebody else."""
        absent = self.absent_seats()
        if self.status != "waiting" or not absent:
            return
        self.seats = [seat for seat in self.seats if seat not in absent]
        for number, seat in enumerate(self.seats, 1):
            seat.number = number
        self.fill_votes &= {seat.user_id for seat in self.seats}
        asyncio.ensure_future(self.tell_table())

    def absent_seats(self):
        return [seat for seat in super().absent_seats() if not self.game.is_out(seat.number)]

    def everyone_is_away(self):
        if self.status == "playing" and not self.is_practice and self.game.placing:
            # The match counts for those who are out already, so it is played to its end.
            return False
        return super().everyone_is_away()

    def rematch_voters(self):
        """Those who stayed can play again without the others. Computers take their seats."""
        here = [seat for seat in self.people if seat.connection and not seat.has_left]
        return here if len(here) > 1 else []

    # ---- Before the match ----

    async def _wait_for_players(self):
        """The match goes on without those who gave up or stayed away too long."""
        for seat in self.absent_seats():
            if seat.has_left:
                self.game.forfeit(seat.number)
                await self.send(self.score())
        if self.game.winner or not self.absent_seats():
            return True
        players = len(self.game.placing)
        is_going_on = await super()._wait_for_players()
        if is_going_on and not self.game.winner and len(self.game.placing) > players:
            await self._continue()
        return is_going_on

    async def wait_for_guests(self):
        """Start a party's match when everyone is there, or after a while without the others."""
        step = 0.2
        for _ in range(round(SECONDS_FOR_GUESTS / step)):
            if self.status != "waiting" or len(self.seats) == len(self.guests):
                break
            await asyncio.sleep(step)
        self.drop_absent()
        if self.status != "waiting" or self.is_stopped:
            return
        if not self.seats:
            self.stop()
            return
        self.guests = ()
        self.start_with_computers()

    def start_with_computers(self):
        if len(self.seats) == 1:
            self.mode = "computer"
            self.rules = MODES["computer"]
        self.add_computers()
        self.launch()

    def launch(self):
        if self.status == "waiting" and self.is_full:
            self.drop_absent()
        super().launch()

    async def welcome(self, user_id):
        await super().welcome(user_id)
        await self.tell_table()

    async def tell_table(self):
        """Who is waiting for the match to start."""
        if self.status == "waiting":
            await self.send(
                {
                    "action": "table",
                    "players": self.describe_seats(),
                    "votes": sorted(self.fill_votes),
                    "is_party": bool(self.guests),
                }
            )

    # ---- Messages ----

    def describe_seats(self):
        return [
            {
                "seat": seat.number,
                "user_id": seat.user_id,
                "name": seat.name,
                "image_url": seat.image,
                "is_computer": seat.computer is not None,
                "character": seat.character if self.status != "waiting" else None,
                "level": seat.stats["level"],
                "rank": seat.stats["rank"],
            }
            for seat in self.seats
        ]

    def opponents(self):
        return {
            "action": "players",
            "mode": self.mode,
            "arena": self.arena,
            "style": self.style,
            "players": self.describe_seats(),
            "is_running": self.status == "playing",
        }

    def score(self):
        return {"action": "score", "lives": self.game.scores, "placing": self.game.placing}

    # ---- What players can do ----

    def control(self, user_id, message):
        action = message.get("action")
        if action == "leave" and self.seats_of(user_id):
            self.leave(user_id)
            return True
        if action == "fill":
            return self.vote_to_fill(user_id)
        return super().control(user_id, message)

    def vote_to_fill(self, user_id):
        """Start with computers in the empty seats, once everyone who waits agrees."""
        if self.status != "waiting" or self.guests or not self.seats_of(user_id):
            return False
        self.fill_votes.add(user_id)
        if self.fill_votes >= {seat.user_id for seat in self.people}:
            self.is_agreed = True
            self.start_with_computers()
        else:
            asyncio.ensure_future(self.tell_table())
        return True

    def pause(self, seat):
        if self.game.is_out(seat.number):
            return False
        if not self.is_practice and seat.pauses == PAUSES_PER_PLAYER:
            return False
        return super().pause(seat)

    def leave(self, user_id):
        if self.status == "waiting":
            for seat in self.seats_of(user_id):
                seat.has_left = True
            self.drop_absent()
            if not self.seats and not self.guests:
                self.stop()
        else:
            super().leave(user_id)

    # ---- The end ----

    async def _introduce(self):
        for seat in self.seats:
            self.game.players[seat.number].is_computer = seat.computer is not None
        await super()._introduce()

    async def _finish(self):
        self.record_id = await records.save_match(self)
        await self.send(
            {
                "action": "end_game",
                "winner_seat": self.game.winner,
                "placing": self.game.placing,
                "lives": self.game.scores,
                "record_id": self.record_id,
                "summary": self.game.summary(),
            }
        )
        if self.rules.ranked:
            rewards = await records.reward_four(self)
            for seat in self.people:
                if seat.number in rewards:
                    await self.send_to(seat, {"action": "reward", **rewards[seat.number]})
