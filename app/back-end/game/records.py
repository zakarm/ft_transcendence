"""What matches read from the database and leave in it."""

import logging

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from career.ranks import get_crest
from dashboards.utils import (
    get_lose_games,
    get_scores,
    get_total_games,
    get_total_minutes_played,
    get_win_games,
    update_ranks,
)

from .achievements import award_match, award_reached
from .models import GameTable, Match, MatchPlayer, Tournamentsmatches

logger = logging.getLogger(__name__)
User = get_user_model()

NO_STATS = {
    "win_games": 0,
    "lose_games": 0,
    "total_games": 0,
    "scores": 0,
    "total_minutes": 0,
    "level": None,
    "rank": None,
    "crest": None,
}

BALL_SPEEDS = {0: 0.05, 1: 0.1, 2: 0.15}

# How the table looks until a player changes it.
DEFAULT_TABLE = {
    "table_color": "#161625",
    "ball_color": "#ffffff",
    "paddle_color": "#ff4655",
    "table_position": "6,8,0",
}


def get_table(user):
    table = GameTable.objects.filter(user=user).first()
    return table or GameTable.objects.create(user=user, game_difficulty=1, **DEFAULT_TABLE)


def get_standing(user_id):
    """The user of a live match was loaded before it, so this may have changed."""
    standing = User.objects.values("level", "rank").get(id=user_id)
    crest = get_crest("pong", standing["level"]) if standing["rank"] else None
    return {**standing, "crest": crest}


def get_stats(user):
    return {
        "win_games": get_win_games(user),
        "lose_games": get_lose_games(user),
        "total_games": get_total_games(user),
        "scores": get_scores(user),
        "total_minutes": get_total_minutes_played(user),
        **get_standing(user.id),
    }


@database_sync_to_async
def get_ball_speed(user):
    return BALL_SPEEDS[get_table(user).game_difficulty]


@database_sync_to_async
def get_player_details(user):
    table = get_table(user)
    return {
        "table_color": table.table_color,
        "ball_color": table.ball_color,
        "paddle_color": table.paddle_color,
        "table_position": table.table_position,
        **get_stats(user),
    }


@database_sync_to_async
def load_stats(seats):
    for seat in seats:
        if seat.user:
            seat.stats = get_stats(seat.user)


@database_sync_to_async
def save_match(live):
    """Keep a finished match. Returns the id of the record, or None if it isn't kept."""
    if not live.rules.saved:
        return None
    try:
        return create_record(live).match_id
    except Exception:
        logger.exception("Could not save match %s", live.id)
        return None


def create_record(live, summary=None):
    """"summary" is what to keep next to the game's own."""
    game = live.game
    users = [seat.user for seat in live.seats]
    with transaction.atomic():
        match = Match(
            game=game.name,
            mode=live.mode,
            match_start=live.started_at,
            match_end=timezone.now(),
            summary={**game.summary(), **(summary or {})},
            ended_by="forfeit" if game.is_forfeit else "score",
            arena=live.arena,
            style=live.style,
            level=next((seat.computer.name for seat in live.seats if seat.computer), None),
            ball_speed=game.serve_speed(),
            seconds_played=game.summary()["seconds"],
        )
        # Statistics, ranks and achievements read these columns. They only hold ranked Pong matches
        # between two players, so other games and modes can't change them by accident.
        if game.name == "pong" and live.rules.ranked and len(users) == 2:
            match.user_one, match.user_two = users
            match.score_user_one, match.score_user_two = game.scores[1], game.scores[2]
            match.tackle_user_one, match.tackle_user_two = (
                game.players[1].hits,
                game.players[2].hits,
            )
        match.save()
        MatchPlayer.objects.bulk_create(
            MatchPlayer(
                match=match,
                seat=seat.number,
                user=seat.user,
                name=seat.name,
                is_computer=seat.computer is not None,
                score=game.scores[seat.number],
                is_winner=seat.number == game.winner,
                pauses=seat.pauses,
                disconnects=seat.disconnects,
                **game.player_summary(seat.number),
            )
            for seat in live.seats
        )
        if live.tournament:
            Tournamentsmatches.objects.create(
                tournament_id=live.tournament["id"],
                match=match,
                tournament_round=live.tournament["round"],
            )
    return match


@database_sync_to_async
def reward_players(live):
    """Give the players what a finished ranked match is worth.

    Returns the experience, level and rank of each seat, to show how they moved.
    """
    rewards = {}
    try:
        match = (
            Match.objects.select_related("user_one", "user_two")
            .filter(match_id=live.record_id, user_one__isnull=False)
            .first()
        )
        if match is None:
            return rewards
        for seat in live.seats:
            before = get_standing(seat.user_id)
            gained, level = add_experience(
                seat.user_id,
                live.game.scores[seat.number],
                live.game.players[seat.number].hits,
                won=seat.number == live.game.winner,
            )
            match.players.filter(seat=seat.number).update(
                experience_gained=gained, level_after=level
            )
            rewards[seat.number] = {
                "experience": gained,
                "level_before": before["level"],
                "level_after": level,
                "rank_before": before["rank"],
                "crest_before": before["crest"],
            }
        update_ranks()
        for seat in live.seats:
            after = get_standing(seat.user_id)
            rewards[seat.number].update(rank_after=after["rank"], crest_after=after["crest"])
        cup = live.tournament or {}
        award_match(match, cup.get("round"), cup.get("difficulty"))
    except Exception:
        logger.exception("Could not reward the players of match %s", live.id)
    return {seat: reward for seat, reward in rewards.items() if "rank_after" in reward}


# For every rival who was out first.
EXPERIENCE_POINTS_PER_PLACE = 8


@database_sync_to_async
def reward_four(live):
    """What `reward_players` does, for a match between more than two players.

    Computers don't count as company: with fewer than two people, it was practice.
    """
    rewards = {}
    if len(live.people) < 2 or live.record_id is None:
        return rewards
    try:
        for seat in live.people:
            before = get_standing(seat.user_id)
            place = live.game.placing.index(seat.number)
            gained, level = add_experience(
                seat.user_id,
                (len(live.seats) - 1 - place) * EXPERIENCE_POINTS_PER_PLACE,
                live.game.players[seat.number].hits,
                won=place == 0,
            )
            MatchPlayer.objects.filter(match=live.record_id, seat=seat.number).update(
                experience_gained=gained, level_after=level
            )
            rewards[seat.number] = {
                "experience": gained,
                "level_before": before["level"],
                "level_after": level,
                "rank_before": before["rank"],
                "crest_before": before["crest"],
            }
        update_ranks()
        for seat in live.people:
            after = get_standing(seat.user_id)
            rewards[seat.number].update(rank_after=after["rank"], crest_after=after["crest"])
    except Exception:
        logger.exception("Could not reward the players of match %s", live.id)
    return {seat: reward for seat, reward in rewards.items() if "rank_after" in reward}


# Worth ten hits. A loser can have a few more hits than the winner, and must not earn more for them.
WIN_BONUS = 50


def add_experience(user_id, points, hits, won=False):
    """Returns the experience gained and the new level."""
    with transaction.atomic():
        user = User.objects.select_for_update().get(id=user_id)
        gained = points * 2 + hits * 5 + (WIN_BONUS if won else 0)
        experience = (user.score or 0) + gained
        # The fraction is only progress towards the next level.
        level = int(user.level)
        while experience >= user.xp:
            experience -= user.xp
            level += 1
            user.xp += 50
        user.score = experience
        user.level = round(level + experience / user.xp, 2)
        user.save(update_fields=["level", "score", "xp"])
    award_reached(user, "level5")
    return gained, user.level
