"""Keeps the calculated tables up to date."""

from game.models import MatchPlayer

from .models import PlayerMatchStats
from .points import summarize


def fill_match_stats(**players):
    """Work out the matches of these players, or of everybody, that have not been worked out yet.

    This happens when statistics are read, so that a finished match is saved without waiting for it.
    """
    missing = MatchPlayer.objects.filter(
        **players,
        stats__isnull=True,
        match__game="pong",
        match__summary__points__0__isnull=False,
    ).select_related("match")
    PlayerMatchStats.objects.bulk_create(
        [
            PlayerMatchStats(
                player=player, **summarize(player.match.summary["points"], player.seat)
            )
            for player in missing.iterator(chunk_size=200)
        ],
        # Two pages may ask for the same match at the same moment.
        ignore_conflicts=True,
        batch_size=200,
    )
