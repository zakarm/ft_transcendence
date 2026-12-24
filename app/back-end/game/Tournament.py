"""A live tournament: eight players, four quarter-finals, two semi-finals and a final."""

import asyncio
import copy
import logging
from dataclasses import dataclass
from typing import Any

from channels.db import database_sync_to_async
from django.utils import timezone

from blockchain import publisher

from .engine import registry
from .engine.live import deliver, encode
from .invitations import announce_tournament_match
from .models import Match, Tournaments
from .records import BALL_SPEEDS

logger = logging.getLogger(__name__)

PLAYERS = 8
ROUNDS = {"quarter_final": 4, "semi_final": 2, "final": 1}
EMPTY_SEAT = {"name": "", "photoUrl": "", "score": 0, "status": True}

tournaments = {}


class Abandoned(Exception):
    """Both players of a match left, so nobody can go on to the next round."""


@dataclass
class Player:
    user: Any
    connection: Any
    match: Any = None


@database_sync_to_async
def set_participants(tournament_id, count):
    Tournaments.objects.filter(tournament_id=tournament_id).update(participantsJoined=count)


@database_sync_to_async
def set_end(tournament_id):
    Tournaments.objects.filter(tournament_id=tournament_id).update(tournament_end=timezone.now())


@database_sync_to_async
def delete_tournament(tournament_id):
    """Remove a tournament that nobody can win, with its matches."""
    cup = Tournaments.objects.filter(tournament_id=tournament_id).first()
    if cup:
        links = cup.tournamentsmatches_set.all()
        match_ids = list(links.values_list("match_id", flat=True))
        links.delete()
        Match.objects.filter(match_id__in=match_ids).delete()
        cup.delete()


class Tournament:
    def __init__(self, details):
        self.id = details.tournament_id
        self.name = details.tournament_name
        self.difficulty = details.game_difficulty
        self.style = details.style
        self.players = {}
        self.spectators = set()
        self.has_started = False
        self.task = None
        self.bracket = {
            round_name: {
                f"match{number}": {
                    "user1": dict(EMPTY_SEAT),
                    "user2": dict(EMPTY_SEAT),
                }
                for number in range(1, count + 1)
            }
            for round_name, count in ROUNDS.items()
        }
        self.live = {}

    @property
    def is_full(self):
        return len(self.players) == PLAYERS

    async def join(self, user, connection):
        """Take a seat, or return to it. Returns False if there is none left."""
        player = self.players.get(user.id)
        if player:
            player.connection = connection
            if player.match:
                player.match.connect(connection, user.id)
                await player.match.welcome(user.id)
                await player.match.catch_up(user.id)
            return True
        if self.is_full or self.has_started:
            return False
        self.players[user.id] = Player(user, connection)
        if self.is_full:
            self.has_started = True
        await set_participants(self.id, len(self.players))
        if self.has_started and not self.task:
            self.task = asyncio.ensure_future(self.run())
        return True

    async def leave(self, user, connection):
        player = self.players.get(user.id)
        if player is None or player.connection is not connection:
            return
        player.connection = None
        if not self.has_started:
            # Free the seat for somebody else.
            del self.players[user.id]
            await set_participants(self.id, len(self.players))
        elif player.match:
            player.match.disconnect(connection)

    def control(self, user, message):
        player = self.players.get(user.id)
        if player and player.match:
            player.match.control(user.id, message)

    async def run(self):
        updates = asyncio.ensure_future(self._show_bracket())
        semi_finals = []
        try:
            await self._send_bracket()
            await asyncio.sleep(1)
            entrants = list(self.players.values())
            semi_finals = [
                asyncio.ensure_future(self._play_half(1, entrants[:4])),
                asyncio.ensure_future(self._play_half(2, entrants[4:])),
            ]
            champion = await self._play("final", 1, await asyncio.gather(*semi_finals))
            await set_end(self.id)
            publisher.wake()
            updates.cancel()
            await self._send(
                self._everyone(),
                {
                    "action": "winner",
                    "winner": {
                        "name": champion.user.display_name,
                        "imageUrl": champion.user.image_url,
                    },
                },
            )
        except Abandoned:
            for match in self.live.values():
                match.stop()
            await delete_tournament(self.id)
            await self._send(self._everyone(), {"action": "remake"})
        except Exception:
            logger.exception("Tournament %s stopped", self.id)
        finally:
            for task in (updates, *semi_finals):
                task.cancel()
            tournaments.pop(self.id, None)

    async def _play_half(self, half, entrants):
        """Two quarter-finals and their semi-final. Returns the finalist."""
        first = 2 * half - 1
        winners = await asyncio.gather(
            self._play("quarter_final", first, entrants[:2]),
            self._play("quarter_final", first + 1, entrants[2:]),
        )
        return await self._play("semi_final", half, winners)

    async def _play(self, round_name, number, players):
        """One match. Returns the player who goes on."""
        places = self.bracket[round_name][f"match{number}"]
        for place, player in zip(places.values(), players):
            place.update(name=player.user.display_name, photoUrl=player.user.image_url)

        match = registry.add("tournament", BALL_SPEEDS[self.difficulty], style=self.style)
        match.tournament = {
            "id": self.id,
            "round": round_name,
            "difficulty": self.difficulty,
        }
        self.live[(round_name, f"match{number}")] = match
        for player in players:
            match.add_user(player.user, player.connection)
            player.match = match
        for player in players:
            await match.welcome(player.user.id)
            await database_sync_to_async(announce_tournament_match)(player.user, self.id)
        match.status = "starting"
        winner = await match.run()
        # The last point is shown again, then the result and what the match was worth.
        await asyncio.sleep(9)
        for player in players:
            player.match = None
        if winner is None:
            raise Abandoned
        self._update_scores()
        places[f"user{3 - winner}"]["status"] = False
        await self._send_bracket()
        await asyncio.sleep(1)
        return players[winner - 1]

    def _update_scores(self):
        for (round_name, key), match in self.live.items():
            for seat, score in match.game.scores.items():
                self.bracket[round_name][key][f"user{seat}"]["score"] = score

    def data(self):
        self._update_scores()
        return {
            "tournament_name": self.name,
            "difficulty": self.difficulty,
            **copy.deepcopy(self.bracket),
        }

    def _everyone(self):
        return [player.connection for player in self.players.values() if player.connection]

    async def _send(self, connections, message):
        text = encode(message)
        for connection in list(connections):
            await deliver(connection, text)

    async def _send_bracket(self):
        """To the spectators, and to the players who are not in a match now."""
        waiting = [
            player.connection
            for player in self.players.values()
            if player.connection and not player.match
        ]
        message = {"action": "TournamentData", "tournamentdata": self.data()}
        await self._send([*waiting, *self.spectators], message)

    async def _show_bracket(self):
        while True:
            await asyncio.sleep(1)
            await self._send_bracket()


def find(details):
    if details.tournament_id not in tournaments:
        tournaments[details.tournament_id] = Tournament(details)
    return tournaments[details.tournament_id]
