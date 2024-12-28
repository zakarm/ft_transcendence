"""The WebSocket of a tournament, for its players and for people who watch the bracket."""

from channels.db import database_sync_to_async

from .consumers import PlayerConsumer
from .models import Tournaments
from .Tournament import find, tournaments


class TournamentConsumer(PlayerConsumer):
    tournament = None

    async def open(self):
        tournament_id = int(self.scope["url_route"]["kwargs"]["tournament_id"])
        details = await database_sync_to_async(
            Tournaments.objects.filter(tournament_id=tournament_id).first
        )()
        if details is None:
            await self.tell(action="info", info="Tournament not found")
        elif details.tournament_end:
            await self.tell(action="info", info="Tournament has ended")
        elif self.params.get("watch") == "true":
            self.tournament = find(details)
            self.tournament.spectators.add(self)
        else:
            tournament = find(details)
            if await tournament.join(self.user, self):
                self.tournament = tournament
            else:
                await self.tell(action="info", info="Tournament is full")

    async def disconnect(self, close_code):
        if self.tournament:
            self.tournament.spectators.discard(self)
            await self.tournament.leave(self.user, self)
            if not self.tournament.players and not self.tournament.spectators:
                tournaments.pop(self.tournament.id, None)

    async def obey(self, message):
        if self.tournament:
            self.tournament.control(self.user, message)
