"""The WebSockets of matches. They find a match for the player and pass messages both ways."""

import json
import logging
from urllib.parse import parse_qsl

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model

from . import records
from .engine import registry
from .engine.arsenal import ARENAS, CHARACTERS, STYLES
from .engine.live import encode
from .invitations import can_invite, invite

logger = logging.getLogger(__name__)
User = get_user_model()


@database_sync_to_async
def get_user(user_id):
    return User.objects.filter(id=user_id).first()


class PlayerConsumer(AsyncWebsocketConsumer):
    """A signed-in player's connection. Subclasses choose what it leads to."""

    async def connect(self):
        if not self.scope["user"].is_authenticated:
            await self.close()
            return
        await self.accept()
        self.params = dict(parse_qsl(self.scope["query_string"].decode()))
        self.user = await get_user(self.scope["user"].id)
        if self.user is None:
            await self.close()
            return
        await self.open()

    def wishes(self):
        """The arena and style a player asks for in the address of the socket."""
        arena, style = self.params.get("arena"), self.params.get("style")
        return {
            "arena": arena if arena in ARENAS else None,
            "style": style if style in STYLES else "arcade",
        }

    def wanted_game(self):
        game = self.params.get("game")
        return game if game in registry.GAMES else "pong"

    async def deliver(self, text):
        await self.send(text_data=text)

    async def tell(self, **message):
        await self.deliver(encode(message))

    async def refuse(self, error):
        await self.tell(action="error", error=error)
        await self.close()

    async def receive(self, text_data=None, bytes_data=None):
        try:
            message = json.loads(text_data or "")
            if isinstance(message, dict):
                await self.obey(message)
        except (TypeError, ValueError):
            logger.info("Ignored a message that is not valid")

    async def obey(self, message):
        pass


class MatchConsumer(PlayerConsumer):
    """Plays one match, from whatever page or program it was opened."""

    match = None

    async def open(self):
        await self.enter(*await self.find_match())

    async def find_match(self):
        """A practice match, or any other the player already has a seat in."""
        match = registry.matches.get(self.scope["url_route"]["kwargs"]["match_id"])
        how = match.admit(self.user, self) if match else None
        return (match, how) if how else (None, None)

    async def enter(self, match, how):
        if match is None:
            await self.refuse("This match has ended or isn't yours")
            return
        self.match = match
        match.connect(self, self.user.id)
        await self.tell(action=how)
        await match.welcome(self.user.id)
        match.launch()
        if how == "reconnected":
            await match.catch_up(self.user.id)

    async def disconnect(self, close_code):
        if self.match is None:
            return
        self.match.disconnect(self)
        if self.match.game.winner and self.match.mode in ("online", "private"):
            await registry.tell_rematch(self.match)
        if self.match.status == "waiting" and self.match.everyone_is_away():
            self.match.stop()

    async def obey(self, message):
        if self.match and message.get("action") == "rematch":
            await registry.ask_rematch(self.match, self.user.id)
        elif self.match:
            self.match.control(self.user.id, message)


class GameConsumer(MatchConsumer):
    """Online matches: the next opponent who comes along, or a friend with an invitation."""

    async def find_match(self):
        character = self.params.get("character")
        character = character if character in CHARACTERS else None
        if self.params.get("private") == "true":
            return registry.join_private(self.params.get("room"), self.user, self, character)
        # Load this first, so that nothing is awaited while looking for a match.
        ball_speed = await records.get_ball_speed(self.user)
        return registry.find_online(
            self.user,
            ball_speed,
            self,
            game=self.wanted_game(),
            character=character,
            **self.wishes(),
        )


class PrivateGameConsumer(PlayerConsumer):
    """Opens a private match and invites a friend to it."""

    async def open(self):
        me, _, friend_id = self.params.get("private", "").partition("_")
        friend = None
        if me == str(self.user.id) and friend_id.isdecimal():
            if await database_sync_to_async(can_invite)(me, friend_id):
                friend = await get_user(friend_id)
        if friend is None:
            await self.refuse("You can only invite friends and people you played today")
            return
        ball_speed = await records.get_ball_speed(self.user)
        game = self.wanted_game()
        match = registry.add_private(self.user, friend, ball_speed, game, **self.wishes())
        await database_sync_to_async(invite)(self.user, friend, match.id, game)
        # The match exists by now, so the player can join it.
        await self.tell(action="generated", room_name=match.id)
