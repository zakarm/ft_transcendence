"""What all players have done together, and who holds the records."""

from django.core.cache import cache
from django.db.models import Count, F, Q, Sum

from game.models import Match, MatchPlayer

from .player import RANKED
from .records import fill_match_stats

CACHE_KEY = "stats:platform"
KEPT_FOR = 60

# Each record, with the field that holds it and what else must be true.
RECORDS = {
    "longest_rally_won": ("stats__longest_rally_won", {}),
    "top_ball_speed": ("top_ball_speed", {}),
    "most_hits": ("hits", {}),
    "most_distance": ("paddle_distance", {}),
    "biggest_comeback": ("stats__biggest_deficit", {"is_winner": True}),
    "best_run": ("stats__best_run", {}),
    "fastest_win": ("match__seconds_played", {"is_winner": True, "match__ended_by": "score"}),
}
LOWEST = {"fastest_win"}


def get_record(name):
    field, conditions = RECORDS[name]
    order = F(field).asc() if name in LOWEST else F(field).desc()
    return (
        MatchPlayer.objects.filter(
            match__game="pong",
            match__mode__in=RANKED,
            user__isnull=False,
            **{f"{field}__gt": 0},
            **conditions,
        )
        .order_by(order, "match__match_end")
        .values(
            "match_id",
            value=F(field),
            username=F("user__username"),
            image_url=F("user__image_url"),
            date=F("match__match_start"),
        )
        .first()
    )


def get_platform_statistics():
    statistics = cache.get(CACHE_KEY)
    if statistics is None:
        fill_match_stats()
        ranked = Q(match__mode__in=RANKED, match__game="pong")
        played = MatchPlayer.objects.filter(ranked).aggregate(
            players=Count("user", distinct=True), points=Sum("score"), hits=Sum("hits")
        )
        matches = Match.objects.filter(game="pong").aggregate(
            ranked=Count("match_id", filter=Q(mode__in=RANKED)),
            practice=Count("match_id", filter=Q(mode="computer")),
        )
        statistics = {
            "matches": matches["ranked"],
            "practice_matches": matches["practice"],
            "players": played["players"],
            "points": played["points"] or 0,
            "hits": played["hits"] or 0,
            "records": {name: get_record(name) for name in RECORDS},
        }
        cache.set(CACHE_KEY, statistics, KEPT_FOR)
    return statistics
