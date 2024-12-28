"""What differs from a live match of Pong: ranks go by a rating, which only online matches change."""

from dataclasses import replace

from game.engine.live import LiveMatch

from . import records
from .computer import HockeyComputer


class HockeyMatch(LiveMatch):
    computer_class = HockeyComputer

    def __init__(self, game, mode, **callbacks):
        super().__init__(game, mode, **callbacks)
        self.rules = replace(self.rules, ranked=mode == "online")

    async def load_stats(self):
        await records.load_stats(self.seats)

    async def details_of(self, seat):
        return {**await super().details_of(seat), **await records.get_player_stats(seat.user)}

    async def save(self):
        self.record_id, ratings = await records.save_match(self)
        return ratings

    async def reward(self, ratings):
        return await records.get_rewards(self, ratings)
