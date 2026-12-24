"""The top of the career page: the ranks in each game, the badges and the totals."""

from django.core.cache import cache
from django.db.models import Count

from authentication.models import User
from game.achievements import list_achievements
from game.models import UserAchievements
from hockey.models import HockeyRating
from hockey.records import get_position as get_hockey_position

from .history import filter_seats, get_totals
from .ranks import get_crest

SHARES_KEPT_FOR = 10 * 60
SHARES_KEY = "career:badge-shares"


def get_ranks(user):
    """One entry for each game with a ranking. Its crest is None until the first ranked match."""
    return [
        {
            "game": "pong",
            "crest": get_crest("pong", user.level) if user.rank else None,
            "position": user.rank or None,
            "level": int(user.level or 1),
        },
        _describe("hockey", HockeyRating.objects.filter(user=user).first(), get_hockey_position),
    ]


def _describe(game, rating, get_position):
    return {
        "game": game,
        "crest": get_crest(game, rating.rating) if rating else None,
        "position": get_position(rating) if rating else None,
        "rating": rating and rating.rating,
        "best_rating": rating and rating.best,
    }


def get_badge_shares():
    """The part of all players who have each badge, in percent."""
    shares = cache.get(SHARES_KEY)
    if shares is None:
        players = User.objects.filter(is_active=True).count()
        owners = (
            UserAchievements.objects.filter(user__is_active=True)
            .values_list("achievement__achievement_name")
            .annotate(Count("id"))
        )
        shares = {name: round(100 * count / players, 1) for name, count in owners if players}
        cache.set(SHARES_KEY, shares, SHARES_KEPT_FOR)
    return shares


def get_career(user, viewer):
    shares = get_badge_shares()
    badges = list_achievements(user)
    for badge in badges:
        badge["share"] = shares.get(badge["name"], 0)
        # How far somebody is with a badge is their own business.
        if user != viewer and not badge["unlocked"]:
            badge["value"] = None
    return {
        "username": user.username,
        "ranks": get_ranks(user),
        "badges": badges,
        "totals": get_totals(filter_seats(user)),
    }
