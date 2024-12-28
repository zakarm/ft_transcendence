"""One live match: who plays, what they are told, pauses, absences and the game loop.

Everything here runs on the server's event loop, so nothing needs a lock. Views, which run in
threads, get here through `registry.on_event_loop`.
"""

import asyncio
import json
import logging
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

from django.utils import timezone

from .. import records
from .arsenal import CHARACTERS
from .computer import Computer
from .lobby import Lobby

logger = logging.getLogger(__name__)

# The game moves 60 steps a second, but tells the players' screens less often: 30 times a second, or
# fewer when many matches run at once. The screens draw the movement in between. Sending is most of
# the work, and tools/scripts/load_test.py measures it.
UPDATES_PER_SECOND = ((8, 30), (14, 20))
UPDATES_WHEN_BUSY = 15

SECONDS_TO_RETURN = 20
PAUSE_SECONDS = 20
PAUSES_PER_PLAYER = 2
# A player without a WebSocket is present while they keep calling the API.
API_PRESENCE_SECONDS = 20


@dataclass
class Mode:
    """How a match begins and what it counts for."""

    # How long players have to accept the match, and to choose a character. 0 leaves the step out.
    accept_seconds: int = 0
    select_seconds: int = 20
    # Before the players see the table, while it is shown, and before the first ball.
    intro: tuple = (5, 3, 2)
    # Seconds between the end of an interruption and the next ball.
    resume_seconds: int = 5
    # A practice match waits for its player this long.
    practice_pause_seconds: int = 600
    ranked: bool = True
    saved: bool = True


MODES = {
    "online": Mode(accept_seconds=10),
    "private": Mode(),
    "tournament": Mode(),
    "computer": Mode(select_seconds=0, intro=(0, 0, 3), resume_seconds=0, ranked=False),
    # The names of guests are typed by the player, so they are not kept.
    "local": Mode(
        select_seconds=0, intro=(0, 0, 3), resume_seconds=0, ranked=False, saved=False
    ),
}


@dataclass
class Seat:
    number: int
    name: str
    image: str | None = None
    user: Any = None
    computer: Computer | None = None
    character: str | None = None  # Only in the arcade style.
    connection: Any = None
    present_until: float = 0
    pauses: int = 0
    disconnects: int = 0
    has_left: bool = False
    stats: dict = field(default_factory=lambda: dict(records.NO_STATS))

    @property
    def user_id(self):
        return self.user.id if self.user else None

    def is_away(self, now):
        if self.computer:
            return False
        return self.has_left or (not self.connection and self.present_until < now)


class Pace:
    """Keeps a loop on time. When the server falls behind, the game slows down instead of jumping."""

    def __init__(self):
        self.restart()

    def restart(self):
        self.next = asyncio.get_running_loop().time()

    async def wait(self, seconds):
        """Wait until this long after the previous turn."""
        now = asyncio.get_running_loop().time()
        self.next += seconds
        if now - self.next > 0.15:
            self.next = now
        await asyncio.sleep(max(0, self.next - now))


def updates_per_second(matches):
    for limit, rate in UPDATES_PER_SECOND:
        if matches <= limit:
            return rate
    return UPDATES_WHEN_BUSY


def encode(message):
    time = timezone.localtime().strftime("%H:%M:%S")
    return json.dumps({"message": message, "time": time})


async def deliver(connection, text):
    try:
        await connection.deliver(text)
    except Exception:
        # Its own disconnect event follows, and frees the seat.
        logger.debug("A message could not be delivered", exc_info=True)


class LiveMatch:
    computer_class = Computer  # Plays the seats of the computer.
    playing = 0  # Matches whose ball is moving, on the whole server.

    def __init__(self, game, mode, on_end=None, on_refusal=None):
        self.id = uuid.uuid4().hex
        self.game = game
        self.mode = mode
        self.rules = MODES[mode]
        self.seats = []
        self.guests = ()  # The only users who may join a private match.
        self.status = "waiting"
        self.is_paused = False
        self.is_stopped = False
        self.started_at = None
        self.created_at = self.now()
        self.record_id = None
        self.tournament = None  # The id, round and difficulty, for a tournament match.
        self.task = None
        self.on_end = on_end
        self.on_refusal = on_refusal
        self.lobby = Lobby(self)
        self.is_agreed = False  # Everyone said yes already, so nobody has to accept.
        self.rematch_seats = set()  # Whose players want to play again.
        self.tick = 0

    # ---- Players ----

    @staticmethod
    def now():
        return asyncio.get_running_loop().time()

    @property
    def style(self):
        return self.game.style

    @property
    def arena(self):
        return self.game.arena

    @property
    def is_full(self):
        return len(self.seats) == self.game.seats

    @property
    def is_practice(self):
        """Only one person takes part."""
        return self.mode in ("computer", "local")

    def add_seat(self, name, image=None, user=None, computer=None, connection=None):
        number = len(self.seats) + 1
        player = self.computer_class(number, computer) if computer else None
        seat = Seat(number, name, image, user, player, connection=connection)
        self.seats.append(seat)
        return seat

    def add_user(self, user, connection=None):
        return self.add_seat(user.username, user.image_url, user, connection=connection)

    def choose(self, seat, character):
        """A player picks their character. Returns False if they can't."""
        if self.status != "waiting" or self.style == "classic" or character not in CHARACTERS:
            return False
        seat.character = character
        return True

    def settle_characters(self):
        """Give everyone who didn't pick a character one that nobody has yet."""
        if self.style == "classic":
            return
        for seat in self.seats:
            if not seat.character:
                taken = {other.character for other in self.seats}
                seat.character = random.choice([name for name in CHARACTERS if name not in taken])

    def seats_of(self, user_id):
        """The seats a user plays: one, or all of them when friends share a keyboard."""
        if self.mode == "local":
            return self.seats if self.seats[0].user_id == user_id else []
        return [seat for seat in self.seats if user_id and seat.user_id == user_id]

    def touch(self, user_id):
        """The player used the API, so they are here."""
        for seat in self.seats_of(user_id):
            seat.present_until = self.now() + API_PRESENCE_SECONDS

    def holds(self, user_id):
        """Whether the user has to come back to this match before they play another one."""
        return bool(self.seats_of(user_id))

    def admit(self, user, connection=None):
        """Let a player in by the address of the match. Returns how they came, or None."""
        return "joined" if self.seats_of(user.id) else None

    def rematch_voters(self):
        """The seats that have to agree to play again. Nobody can when a player is gone."""
        return [] if self.absent_seats() else self.seats

    def connect(self, connection, user_id):
        """The newest page of a player replaces the one before."""
        for seat in self.seats_of(user_id):
            seat.connection = connection

    def disconnect(self, connection):
        for seat in self.seats:
            if seat.connection is connection:
                seat.connection = None
                seat.present_until = 0
                if self.status == "playing":
                    seat.disconnects += 1

    def everyone_is_away(self):
        now = self.now()
        return all(seat.is_away(now) for seat in self.seats if not seat.computer)

    def absent_seats(self):
        now = self.now()
        return [seat for seat in self.seats if seat.is_away(now)]

    # ---- Messages ----

    def connections(self):
        # Two seats share one connection when friends share a keyboard.
        return list(dict.fromkeys(seat.connection for seat in self.seats if seat.connection))

    async def send(self, message):
        """Tell every player."""
        text = encode(message)
        for connection in self.connections():
            await deliver(connection, text)

    async def send_to(self, seat, message):
        if seat.connection:
            await deliver(seat.connection, encode(message))

    async def load_stats(self):
        await records.load_stats(self.seats)

    async def save(self):
        """Keep the match. Returns what `reward` needs to know about it."""
        self.record_id = await records.save_match(self)

    async def reward(self, saved):
        """Returns what a ranked match changed, by seat."""
        return await records.reward_players(self)

    async def details_of(self, seat):
        """The table and the statistics of a player."""
        return await records.get_player_details(seat.user)

    async def welcome(self, user_id):
        """Tell a player which seat is theirs and how their table looks."""
        seat = self.seats_of(user_id)[0]
        details = await self.details_of(seat)
        if seat.connection:
            message = {
                "action": "connection_ack",
                "index": seat.number,
                "User": seat.user_id,
                "image_url": seat.image,
                "username": seat.name,
                "Room_name": self.id,
                "mode": self.mode,
                **details,
            }
            await deliver(seat.connection, encode(message))

    def opponents(self):
        first, second = self.seats[:2]
        return {
            "action": "opponents",
            "user1": first.user_id,
            "user1_image_url": first.image,
            "user1_username": first.name,
            "user2": second.user_id,
            "user2_image_url": second.image,
            "user2_username": second.name,
            "arena": self.arena,
            "style": self.style,
            "characters": [first.character, second.character],
            "score": first.stats["scores"],
            "score2": second.stats["scores"],
            **{key: first.stats[key] for key in first.stats if key != "scores"},
            **{f"{key}2": second.stats[key] for key in second.stats if key != "scores"},
        }

    def score(self):
        scores = self.game.scores
        return {"action": "score", "user1score": scores[1], "user2score": scores[2]}

    def update(self, events=()):
        return {
            "action": "update",
            "tick": self.tick,
            **self.game.update(),
            "events": list(events),
        }

    async def catch_up(self, user_id):
        """Bring a player who reloaded the page back into the running match."""
        seat = self.seats_of(user_id)[0]
        if self.status == "waiting" or not seat.connection:
            return
        if self.lobby.stage:
            await self.lobby.show(seat)
            return
        connection = seat.connection
        await deliver(connection, encode(self.opponents()))
        if self.status != "playing":
            return
        await deliver(connection, encode({"action": "start_game"}))
        # Give the page time to draw the table before it receives the score.
        await asyncio.sleep(1)
        await deliver(connection, encode(self.score()))

    def describe(self):
        """The match as the API shows it."""
        now = self.now()
        return {
            "id": self.id,
            "game": self.game.name,
            "mode": self.mode,
            "arena": self.arena,
            "style": self.style,
            "status": "paused" if self.is_paused else self.status,
            "players": [
                {
                    "seat": seat.number,
                    "user_id": seat.user_id,
                    "name": seat.name,
                    "image_url": seat.image,
                    "is_computer": seat.computer is not None,
                    "character": seat.character,
                    "is_connected": not seat.is_away(now),
                    "score": self.game.scores[seat.number],
                }
                for seat in self.seats
            ],
            "winner": self.game.winner,
            "tick": self.tick,
            "state": self.game.state(),
            "summary": self.game.summary() if self.status == "finished" else None,
            "record_id": self.record_id,
        }

    # ---- What players can do ----

    def control(self, user_id, message):
        """Apply a message of a player. Returns False when it can't be done now."""
        seats = self.seats_of(user_id)
        if not seats:
            return False
        action = message.get("action")
        if action == "pause":
            return self.pause(seats[0])
        if action == "resume":
            return self.resume()
        if self.lobby.stage:
            return self.lobby.control(seats[0], message)
        seat = next((seat for seat in seats if seat.number == message.get("seat")), seats[0])
        if action == "choose":
            return self.choose(seat, message.get("character"))
        if action == "attack" and (self.status != "playing" or self.is_paused):
            return False
        return self.game.control(seat.number, message)

    def pause(self, seat):
        if self.status != "playing" or self.is_paused:
            return False
        if not self.is_practice and seat.pauses == PAUSES_PER_PLAYER:
            return False
        seat.pauses += 1
        self.is_paused = True
        return True

    def resume(self):
        """Practice goes on when its player says so. Other pauses end by themselves."""
        if not self.is_paused or not self.is_practice:
            return False
        self.is_paused = False
        return True

    def leave(self, user_id):
        """Give up for good. In a match against a person, they win."""
        if self.is_practice or self.status == "waiting":
            self.stop()
            return
        for seat in self.seats_of(user_id):
            seat.has_left = True

    def stop(self):
        """End without a result."""
        self.is_stopped = True
        if self.status == "waiting":
            self._end()

    # ---- The game loop ----

    def launch(self):
        """Start once every seat is taken. Only the first call does something."""
        if self.status == "waiting" and self.is_full and not self.is_stopped:
            self.status = "starting"
            self.task = asyncio.ensure_future(self._start())

    async def _start(self):
        seconds = self.rules.accept_seconds
        if seconds and not self.is_agreed:
            accepted = await self.lobby.accept(seconds)
            if len(accepted) < len(self.seats):
                self._end()
                if self.on_refusal:
                    await self.on_refusal(self, accepted)
                return
        await self.run()

    async def run(self):
        """Play the match. Returns the winner's seat, or None if it ended without a result."""
        try:
            await self._introduce()
            LiveMatch.playing += 1
            try:
                await self._play()
            finally:
                LiveMatch.playing -= 1
            if self.game.winner:
                await self._finish()
        except Exception:
            logger.exception("Match %s stopped", self.id)
        finally:
            self._end()
        return self.game.winner

    def _end(self):
        self.status = "finished"
        if self.on_end:
            self.on_end(self)

    async def _introduce(self):
        await self.load_stats()
        if self.rules.select_seconds and self.style == "arcade":
            await self.lobby.select(self.rules.select_seconds)
        self.settle_characters()
        await self.send(self.opponents())
        meet, get_ready, first_ball = self.rules.intro
        await asyncio.sleep(meet)
        await self.send({"action": "load_game"})
        await asyncio.sleep(get_ready)
        await self.send({"action": "start_game"})
        await asyncio.sleep(first_ball)
        self.started_at = timezone.now()
        self.status = "playing"
        for seat in self.seats:
            self.game.set_character(seat.number, seat.character)
        self.game.start()

    async def _play(self):
        computers = [seat.computer for seat in self.seats if seat.computer]
        pace = Pace()
        while not self.game.winner:
            if self.is_stopped:
                return
            if self.absent_seats():
                if not await self._wait_for_players():
                    return
                pace.restart()
            if self.is_paused:
                await self._wait_for_pause()
                pace.restart()
                # Somebody may have left in the meantime.
                continue
            steps = self.game.steps_per_second // updates_per_second(LiveMatch.playing)
            for _ in range(steps):
                for computer in computers:
                    computer.play(self.game)
                self.game.step()
                self.tick += 1
            events = self.game.take_events()
            await self.send(self.update(events))
            if any(event["type"] == "score" for event in events):
                await self.send(self.score())
            await pace.wait(steps / self.game.steps_per_second)

    async def _wait_for_players(self):
        """Returns False if the match is over because nobody is there to win it."""
        waited = 0
        while absent := self.absent_seats():
            if self.everyone_is_away() or self.is_stopped:
                return False
            if waited > SECONDS_TO_RETURN or any(seat.has_left for seat in absent):
                for seat in absent:
                    self.game.forfeit(seat.number)
                self.game.take_events()
                await self.send(self.score())
                return True
            await self.send({"action": "reconnecting"})
            await self.send({"action": "countdown", "count": SECONDS_TO_RETURN - waited})
            await asyncio.sleep(1)
            waited += 1
        await self.send(self.opponents())
        await self._continue()
        return True

    async def _wait_for_pause(self):
        if self.is_practice:
            await self.send({"action": "pause"})
            checks_per_second = 5
            for _ in range(self.rules.practice_pause_seconds * checks_per_second):
                if not self.is_paused or self.is_stopped or self.everyone_is_away():
                    break
                await asyncio.sleep(1 / checks_per_second)
            else:
                self.stop()
        else:
            await self.send({"action": "pause"})
            for count in range(PAUSE_SECONDS, 0, -1):
                await self.send({"action": "countdown", "count": count})
                await asyncio.sleep(1)
        self.is_paused = False
        await self._continue()

    async def _continue(self):
        """Show the table again, and give everyone a moment before the ball moves."""
        await self.send({"action": "start_game"})
        if self.rules.resume_seconds:
            await asyncio.sleep(1)
        await self.send(self.score())
        await self.send(self.update())
        await asyncio.sleep(self.rules.resume_seconds)

    async def _finish(self):
        saved = await self.save()
        winner = self.seats[self.game.winner - 1]
        result = {
            "action": "end_game",
            "winner": winner.user_id,
            "winner_seat": winner.number,
            "record_id": self.record_id,
            "summary": self.game.summary(),
        }
        for connection in self.connections():
            status = "winner" if winner.connection is connection else "loser"
            await deliver(connection, encode({**result, "status": status}))
        if self.rules.ranked:
            rewards = await self.reward(saved)
            for seat in self.seats:
                if seat.number in rewards:
                    await self.send_to(seat, {"action": "reward", **rewards[seat.number]})
