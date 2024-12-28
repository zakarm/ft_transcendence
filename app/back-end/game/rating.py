"""Ratings, by the Elo formula. In a match of more than two, everybody plays everybody."""

# How much one match can move a rating, in all.
STEP = 32
LOWEST = 100

# The name of a rating, from this number on.
TIERS = (
    (1500, "master"),
    (1350, "diamond"),
    (1200, "platinum"),
    (1080, "gold"),
    (960, "silver"),
    (0, "bronze"),
)


def tier_of(rating):
    return next(name for start, name in TIERS if rating >= start)


def new_ratings(ratings, placing):
    """The ratings after a match.

    `ratings` holds the rating of each seat, and `placing` the seats from first to last.
    """
    changed = {}
    for seat, rating in ratings.items():
        gained = 0
        for other, other_rating in ratings.items():
            if other != seat:
                expected = 1 / (1 + 10 ** ((other_rating - rating) / 400))
                gained += (placing.index(seat) < placing.index(other)) - expected
        change = round(STEP * gained / (len(ratings) - 1))
        changed[seat] = max(LOWEST, rating + change)
    return changed
