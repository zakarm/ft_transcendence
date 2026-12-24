from urllib.parse import parse_qsl

from game.consumers import MatchConsumer
from game.engine.computer import LEVELS

from .matches import Guest, open_match


class GuestConsumer(MatchConsumer):
    """Opens a match against the computer for anybody, and plays it. It ends with the connection."""

    async def connect(self):
        await self.accept()
        self.params = dict(parse_qsl(self.scope["query_string"].decode()))
        self.user = Guest()
        await self.open()

    async def open(self):
        level = self.params.get("level")
        match = open_match(
            self.user,
            self,
            level=level if level in LEVELS else "easy",
            # The guest's, then the computer's. The match ignores names it doesn't know.
            characters=self.params.get("characters", "").split(","),
            **self.wishes(),
        )
        if match is None:
            await self.tell(action="full")
            await self.close()
            return
        await self.enter(match, "joined")
