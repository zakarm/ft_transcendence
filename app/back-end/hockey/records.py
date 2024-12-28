"""What air hockey reads from the database and leaves in it."""

import logging

from channels.db import database_sync_to_async
from django.db import transaction
from django.db.models import Q, Sum

from career.ranks import get_crest
from game.models import MatchPlayer
from game.rating import new_ratings, tier_of
from game.records import NO_STATS, create_record

from .models import HockeyRating

logger = logging.getLogger(__name__)

LEADERBOARD_LENGTH = 50


def get_stats(user):
    """What the introduction of a match says about a player."""
    rating = HockeyRating.objects.filter(user=user).first()
    totals = MatchPlayer.objects.filter(user=user, match__game="hockey").aggregate(
        goals=Sum("score", default=0), seconds=Sum("match__seconds_played", default=0)
    )
    stats = {**NO_STATS, "scores": totals["goals"], "total_minutes": round(totals["seconds"] / 60)}
    if rating:
        stats.update(
            win_games=rating.wins,
            lose_games=rating.played - rating.wins,
            total_games=rating.played,
            rank=get_position(rating),
            crest=get_crest("hockey", rating.rating),
        )
    return stats


@database_sync_to_async
def get_player_stats(user):
    return get_stats(user)


@database_sync_to_async
def load_stats(seats):
    for seat in seats:
        if seat.user:
            seat.stats = get_stats(seat.user)


@database_sync_to_async
def save_match(live):
    """Keep a finished match and its new ratings.

    Returns the id of the record, or None if it isn't kept, and each seat's rating before and after.
    """
    if not live.rules.saved:
        return None, {}
    try:
        with transaction.atomic():
            ratings = _update_ratings(live) if live.rules.ranked else {}
            match = create_record(live, summary={"ratings": ratings})
            return match.match_id, ratings
    except Exception:
        logger.exception("Could not save match %s", live.id)
        return None, {}


def _update_ratings(live):
    winner = live.game.winner
    seats = {seat.user_id: seat.number for seat in live.seats}
    HockeyRating.objects.bulk_create(
        [HockeyRating(user_id=user_id) for user_id in seats], ignore_conflicts=True
    )
    # Locked in the same order everywhere, so that two matches can't wait for each other.
    rows = list(
        HockeyRating.objects.select_for_update().filter(user__in=seats).order_by("user_id")
    )
    before = {seats[row.user_id]: row.rating for row in rows}
    after = new_ratings(before, [winner, 3 - winner])
    for row in rows:
        seat = seats[row.user_id]
        row.rating = after[seat]
        row.best = max(row.best, row.rating)
        row.played += 1
        row.wins += seat == winner
        row.save()
    return {seat: [before[seat], after[seat]] for seat in before}


@database_sync_to_async
def get_rewards(live, ratings):
    """How the match moved the rating, crest and place of each seat."""
    rewards = {}
    for seat in live.seats:
        if seat.number not in ratings:
            continue
        before, after = ratings[seat.number]
        row = HockeyRating.objects.get(user=seat.user_id)
        rewards[seat.number] = {
            "rating_before": before,
            "rating_after": after,
            # The first match gives a player their rank.
            "crest_before": get_crest("hockey", before) if row.played > 1 else None,
            "crest_after": get_crest("hockey", after),
            "rank_before": seat.stats["rank"],
            "rank_after": get_position(row),
        }
    return rewards


# ---- What the pages show ----


def get_position(rating):
    """The place on the leaderboard."""
    ahead = Q(rating__gt=rating.rating) | Q(rating=rating.rating, user__lt=rating.user_id)
    return HockeyRating.objects.filter(ahead, user__is_active=True).count() + 1


def describe_rating(rating, position):
    user = rating.user
    return {
        "position": position,
        "username": user.username,
        "image_url": user.image_url,
        "rating": rating.rating,
        "tier": tier_of(rating.rating),
        "crest": get_crest("hockey", rating.rating),
        "best": rating.best,
        "played": rating.played,
        "wins": rating.wins,
    }


def get_leaderboard(user):
    rows = (
        HockeyRating.objects.filter(user__is_active=True)
        .select_related("user")
        .order_by("-rating", "user")
    )
    mine = rows.filter(user=user).first()
    return {
        "players": [
            describe_rating(row, position)
            for position, row in enumerate(rows[:LEADERBOARD_LENGTH], start=1)
        ],
        "me": describe_rating(mine, get_position(mine)) if mine else None,
    }
