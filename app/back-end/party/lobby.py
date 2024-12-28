"""The parties of this server: who is in them, what they want to play, and how they start.

Like the matches, parties live in memory and are only touched from the event loop. A player is in one
party at a time, and alone in it until a friend joins.
"""

import asyncio
import uuid
from dataclasses import dataclass
from typing import Any

from game.engine.arsenal import ARENAS, CHARACTERS, STYLES
from game.engine.live import deliver, encode

from . import games

MAX_MEMBERS = 4
MAX_INVITATIONS = 12
# A friend can be reminded, but not every second.
SECONDS_BETWEEN_INVITATIONS = 30
# Reloading the page takes a moment, and so does looking at another one.
SECONDS_AWAY = 60
# The party stays together while its match is played, so that everybody comes back to it.
SECONDS_IN_MATCH = 45 * 60

parties = {}


def now():
    return asyncio.get_running_loop().time()


@dataclass
class Member:
    user: Any
    crests: dict
    character: str | None = None  # Whose portrait stands for them.
    connection: Any = None
    # When their place is given up. Only while they are away.
    leaves_at: float = 0

    @property
    def is_away(self):
        return self.connection is None


class Party:
    def __init__(self):
        self.id = uuid.uuid4().hex
        self.members = {}  # By user id. The first one is the host.
        self.invited = {}  # Names and the time of the invitation, by user id.
        self.choice = {"mode": "duel", "style": "arcade", "arena": None}
        self.is_starting = False
        self.is_playing = False

    @property
    def host_id(self):
        return next(iter(self.members), None)

    # ---- Who is here ----

    def add(self, member):
        user = member.user
        self.members[user.id] = member
        self.invited.pop(user.id, None)

    def remove(self, user_id):
        self.members.pop(user_id, None)
        if not self.members:
            parties.pop(self.id, None)

    def connect(self, user_id, connection):
        """The newest page of a player replaces the one before, which is returned."""
        member = self.members[user_id]
        before, member.connection = member.connection, connection
        if not any(member.is_away for member in self.members.values()):
            self.is_playing = False
        return before

    def disconnect(self, user_id, connection):
        member = self.members.get(user_id)
        if member and member.connection is connection:
            seconds = SECONDS_IN_MATCH if self.is_playing else SECONDS_AWAY
            member.connection = None
            member.leaves_at = now() + seconds
            asyncio.get_running_loop().call_later(seconds + 0.1, self._forget_absent)

    def _forget_absent(self):
        absent = [
            user_id
            for user_id, member in self.members.items()
            if member.is_away and member.leaves_at <= now()
        ]
        for user_id in absent:
            self.remove(user_id)
        if absent and self.members:
            asyncio.ensure_future(self.tell())

    # ---- Invitations ----

    def can_invite(self, friend_id):
        if friend_id in self.members or len(self.members) >= MAX_MEMBERS:
            return False
        known = self.invited.get(friend_id)
        if known:
            return now() - known["at"] >= SECONDS_BETWEEN_INVITATIONS
        return len(self.invited) < MAX_INVITATIONS

    def invite(self, friend):
        self.invited[friend.id] = {"name": friend.username, "at": now()}

    # ---- The match ----

    def show_as(self, user_id, character):
        if character in CHARACTERS:
            self.members[user_id].character = character

    def choose(self, message):
        """The host changes what the party plays. Anything unknown is left as it was."""
        if message.get("mode") in games.MODES:
            self.choice["mode"] = message["mode"]
        if message.get("style") in STYLES:
            self.choice["style"] = message["style"]
        if "arena" in message and (message["arena"] is None or message["arena"] in ARENAS):
            self.choice["arena"] = message["arena"]

    def find_problem(self):
        """Why the party can't start, or None."""
        if len(self.members) < 2:
            # Somebody alone doesn't need the party: their page opens the game by itself.
            return "alone"
        if len(self.members) > games.MODES[self.choice["mode"]]:
            return "too_many"
        if any(member.is_away for member in self.members.values()):
            return "away"
        return None

    async def start(self):
        """Take everybody into the match. Returns the problem, or None."""
        if self.is_starting:
            return None
        if problem := self.find_problem():
            return problem
        users = [member.user for member in self.members.values()]
        self.is_starting = True
        try:
            link = await games.open_match(users, **self.choice)
        finally:
            self.is_starting = False
        if link is None:
            return "busy"
        self.is_playing = True
        await self.send({"action": "launch", "link": link})
        return None

    # ---- Messages ----

    async def send(self, message):
        text = encode(message)
        for member in list(self.members.values()):
            if member.connection:
                await deliver(member.connection, text)

    async def tell(self):
        """Show the party to everybody in it."""
        party = {
            "action": "party",
            "id": self.id,
            "host": self.host_id,
            "size": MAX_MEMBERS,
            "choice": self.choice,
            "modes": list(games.MODES),
            "members": [
                {
                    "id": member.user.id,
                    "name": member.user.username,
                    "image_url": member.user.image_url,
                    "level": int(member.user.level or 1),
                    "crests": member.crests,
                    "character": member.character,
                    "state": self._state_of(member),
                }
                for member in self.members.values()
            ],
            "invited": [
                {"id": user_id, "name": invitation["name"]}
                for user_id, invitation in self.invited.items()
            ],
        }
        for user_id, member in list(self.members.items()):
            if member.connection:
                await deliver(member.connection, encode({**party, "you": user_id}))

    def _state_of(self, member):
        if not member.is_away:
            return "here"
        return "playing" if self.is_playing else "away"


# ---- Coming and going ----


def find_party(user_id):
    return next((party for party in parties.values() if user_id in party.members), None)


def enter(user, crests, connection, character=None):
    """Return to the player's party, or open one. Also returns the page this one replaces."""
    party = find_party(user.id)
    if party:
        # Their name, picture and level may have changed since.
        member = party.members[user.id]
        member.user, member.crests = user, crests
        party.show_as(user.id, character)
        return party, party.connect(user.id, connection)
    party = Party()
    parties[party.id] = party
    party.add(Member(user, crests, connection=connection))
    party.show_as(user.id, character)
    return party, None


def find_refusal(party_id, user_id):
    """Why a player can't join a party, or None."""
    party = parties.get(party_id)
    if party is None:
        return "closed"
    if user_id in party.members:
        return None
    if user_id not in party.invited:
        return "uninvited"
    return "full" if len(party.members) >= MAX_MEMBERS else None


def move(user, crests, connection, party_id, character=None):
    """Join another party. Returns the one left behind, and the page this one replaces."""
    left, before = find_party(user.id), None
    party = parties[party_id]
    if left is party:
        return None, party.connect(user.id, connection)
    if left:
        before = left.members[user.id].connection
        left.remove(user.id)
    party.add(Member(user, crests, connection=connection))
    party.show_as(user.id, character)
    return left, before


def withdraw(user_id):
    """Take a player whose account is closed out of every party."""
    for party in list(parties.values()):
        party.invited.pop(user_id, None)
        if user_id in party.members:
            party.remove(user_id)
            asyncio.ensure_future(party.tell())


async def decline(party_id, user_id):
    party = parties.get(party_id)
    if party and party.invited.pop(user_id, None):
        await party.tell()
