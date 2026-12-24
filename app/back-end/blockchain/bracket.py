"""Puts the seven matches of a finished tournament back in the order of the bracket."""

from dataclasses import dataclass
from typing import Any

from game.models import Tournamentsmatches

ROUNDS = ("quarter_final",) * 4 + ("semi_final",) * 2 + ("final",)


@dataclass
class Bracket:
    matches: list  # Quarter-finals, semi-finals, final.

    @property
    def players(self):
        """The eight seats, in order. Seats of the same quarter-final are next to each other."""
        return [seat for match in self.matches[:4] for seat in match.seats]

    @property
    def scores(self):
        return [seat.score for match in self.matches for seat in match.seats]


@dataclass
class BracketMatch:
    match_id: int
    seats: list

    @property
    def winner(self) -> Any:
        return max(self.seats, key=lambda seat: seat.score)


def read_bracket(tournament):
    """Returns None if a match is missing or makes no sense, which can only be in old data."""
    links = (
        Tournamentsmatches.objects.filter(tournament=tournament)
        .select_related("match")
        .prefetch_related("match__players__user")
    )
    won = {}
    for link in links:
        match = BracketMatch(link.match_id, list(link.match.players.all()))
        scores = {seat.score for seat in match.seats}
        if len(match.seats) != 2 or len(scores) != 2 or not all(s.user_id for s in match.seats):
            return None
        won[link.tournament_round, match.winner.user_id] = match

    # The matches of a round are saved in the order they end. Who plays the final tells which
    # semi-final comes first, and so on.
    finals = [match for (name, _), match in won.items() if name == "final"]
    if len(finals) != 1:
        return None
    try:
        semis = [won["semi_final", seat.user_id] for seat in finals[0].seats]
        quarters = [won["quarter_final", seat.user_id] for semi in semis for seat in semi.seats]
    except KeyError:
        return None
    return Bracket([*quarters, *semis, *finals])
