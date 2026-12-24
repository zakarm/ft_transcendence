"""The crest of a player in each game: a tier, with three divisions in all but the highest.

Pong goes by the level, which only rises. Air hockey goes by a rating, which also falls.
"""

from bisect import bisect_right

from game.rating import TIERS
from hockey.models import HockeyRating

DIVISIONS = 3

# The level on which each tier starts.
PONG_LADDER = (
    (1, "bronze"),
    (5, "silver"),
    (10, "gold"),
    (16, "platinum"),
    (23, "diamond"),
    (30, "master"),
)

# Everybody starts with a rating near the end of bronze, so its divisions are as wide as the others.
BRONZE_WIDTH = 150


def _rating_ladder():
    ladder = sorted(TIERS)
    return ((ladder[1][0] - BRONZE_WIDTH, ladder[0][1]), *ladder[1:])


RATING_LADDER = _rating_ladder()


def _steps(ladder):
    """Where every division starts, from the lowest: (value, tier, division)."""
    steps = []
    for (start, tier), (end, _) in zip(ladder, ladder[1:]):
        width = (end - start) / DIVISIONS
        steps += [(start + width * step, tier, DIVISIONS - step) for step in range(DIVISIONS)]
    start, tier = ladder[-1]
    return [*steps, (start, tier, None)]


STEPS = {
    "pong": _steps(PONG_LADDER),
    "hockey": _steps(RATING_LADDER),
}


def get_crest(game, value):
    """The tier and division, and how far the next one is."""
    steps = STEPS[game]
    # Rounded, because a third of a tier isn't always a round number.
    index = max(0, bisect_right([round(start, 2) for start, _, _ in steps], value) - 1)
    start, tier, division = steps[index]
    crest = {"tier": tier, "division": division, "progress": None, "next": None}
    if index + 1 < len(steps):
        end, next_tier, next_division = steps[index + 1]
        progress = 100 * (value - start) / (end - start)
        crest["progress"] = int(min(max(progress, 0), 99))
        crest["next"] = {"tier": next_tier, "division": next_division}
    return crest


def get_crests(user):
    """In each game, or None where the player has no rank yet. A first match gives them one."""
    crests = {"pong": get_crest("pong", user.level) if user.rank else None}
    rating = HockeyRating.objects.filter(user=user).first()
    crests["hockey"] = get_crest("hockey", rating.rating) if rating else None
    return crests
