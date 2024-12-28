"""Everything the page of one match shows."""

from game.models import MatchPlayer, Tournamentsmatches

from .player import RANKED
from .points import count_lead_changes, summarize


def get_match_statistics(match):
    """The match must come with its players and their users."""
    summary = match.summary or {}
    points = summary.get("points") or []
    players = list(match.players.all())
    cup = Tournamentsmatches.objects.filter(match=match).select_related("tournament").first()
    seconds = match.seconds_played
    if seconds is None:
        seconds = (match.match_end - match.match_start).total_seconds()
    return {
        "match_id": match.match_id,
        "game": match.game,
        "mode": match.mode,
        "arena": match.arena,
        "style": match.style,
        "level": match.level,
        "ball_speed": match.ball_speed,
        "ended_by": match.ended_by,
        "date": match.match_start,
        "seconds": round(seconds),
        "tournament": cup
        and {"name": cup.tournament.tournament_name, "round": cup.tournament_round},
        "players": [get_seat(player, points) for player in players],
        "points": points,
        # Matches with more than two players have these instead of points.
        "placing": summary.get("placing"),
        "goals": summary.get("goals"),
        "gave_up": summary.get("gave_up"),
        "longest_rally": summary.get("longest_rally"),
        "top_ball_speed": summary.get("top_ball_speed"),
        "lead_changes": count_lead_changes(points) if points else None,
        "head_to_head": get_head_to_head(match, players),
    }


def get_seat(player, points):
    return {
        "seat": player.seat,
        "name": player.user.username if player.user else player.name,
        "user_id": player.user_id,
        "username": player.user and player.user.username,
        "image_url": player.user and player.user.image_url,
        "is_computer": player.is_computer,
        "is_winner": player.is_winner,
        "score": player.score,
        "hits": player.hits,
        "top_ball_speed": player.top_ball_speed,
        "paddle_distance": player.paddle_distance,
        "pauses": player.pauses,
        "disconnects": player.disconnects,
        "experience_gained": player.experience_gained,
        "level_after": player.level_after,
        "hit_zones": player.hit_zones,
        "conceded_zones": player.conceded_zones,
        "character": player.character,
        "attacks": player.attacks,
        "orbs": player.orbs,
        "stats": summarize(points, player.seat) if points else None,
    }


def get_head_to_head(match, players):
    """Ranked matches won by each of the two players against the other, by seat."""
    if len(players) != 2 or not all(player.user_id for player in players):
        return None
    first, second = players
    # Only online matches of the other games count for a rank.
    modes = RANKED if match.game == "pong" else ("online",)
    shared = MatchPlayer.objects.filter(
        user=first.user_id,
        match__mode__in=modes,
        match__game=match.game,
        match__players__user=second.user_id,
    ).values_list("is_winner", flat=True)
    wins = sum(shared)
    return {first.seat: wins, second.seat: len(shared) - wins}
