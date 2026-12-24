"""Everything the game keeps about a player, for the file they can download."""

from django.db.models import Q
from django.forms.models import model_to_dict
from django.utils import timezone

from blockchain.models import PlayerSecret
from chat.models import Messages
from dashboards.models import Friendship, Notification
from game.models import GameTable, MatchPlayer, Tournaments, UserAchievements
from hockey.models import HockeyRating

ACCOUNT = (
    "email", "username", "display_name", "first_name", "last_name", "image_url", "location",
    "quote", "intro", "level", "score", "xp", "rank", "date_joined", "last_login",
    "is_2fa_enabled",
)
TABLE = ("table_color", "ball_color", "paddle_color", "table_position", "game_difficulty")
SEAT = (
    "name", "score", "hits", "is_winner", "top_ball_speed", "paddle_distance", "pauses",
    "disconnects", "experience_gained", "level_after", "hit_zones", "conceded_zones",
    "character", "attacks", "orbs",
)


def pick(row, fields):
    return {field: getattr(row, field) for field in fields}


def export_data(user):
    """Passwords and 2FA secrets are left out: they only protect the account."""
    return {
        "exported_at": timezone.now(),
        "account": {**pick(user, ACCOUNT), "signs_in_with_password": user.is_local},
        "table_settings": [
            pick(table, TABLE) for table in GameTable.objects.filter(user=user)
        ],
        "matches": get_matches(user),
        "rank_history": list(user.rank_history.values("day", "rank")),
        "air_hockey_rating": HockeyRating.objects.filter(user=user)
        .values("rating", "best", "played", "wins")
        .first(),
        "achievements": list(
            UserAchievements.objects.filter(user=user)
            .order_by("achive_date")
            .values("achievement__achievement_name", "achive_date")
        ),
        "tournaments_created": list(
            Tournaments.objects.filter(created_by=user).values(
                "tournament_name", "tournament_start", "tournament_end", "image_url"
            )
        ),
        # keccak256(secret, player_id) is the player's hash in the smart contract.
        "blockchain": [
            {"tournament_id": row.tournament_id, "player_id": user.pk, "secret": f"0x{row.secret}"}
            for row in PlayerSecret.objects.filter(user=user)
        ],
        "friends": get_friends(user),
        "messages": [
            {
                "from": message.user_one.username,
                "to": message.user_two.username,
                "text": message.message_content,
                "date": message.message_date,
            }
            for message in Messages.objects.filter(Q(user_one=user) | Q(user_two=user))
            .select_related("user_one", "user_two")
            .order_by("message_date")
        ],
        "notifications": list(
            Notification.objects.filter(user=user).values(
                "title", "message", "link", "notification_date"
            )
        ),
    }


def get_matches(user):
    seats = (
        MatchPlayer.objects.filter(user=user)
        .select_related("match", "stats")
        .prefetch_related("match__players__user")
        .order_by("match__match_start")
    )
    rows = []
    for seat in seats:
        match = seat.match
        stats = getattr(seat, "stats", None)
        rows.append(
            {
                "match_id": match.match_id,
                "game": match.game,
                "mode": match.mode,
                "start": match.match_start,
                "end": match.match_end,
                "ended_by": match.ended_by,
                "computer_level": match.level,
                "arena": match.arena,
                "style": match.style,
                "you": pick(seat, SEAT),
                "your_statistics": stats and model_to_dict(stats, exclude=["player"]),
                "opponents": [
                    {
                        "name": other.user.username if other.user else other.name,
                        "score": other.score,
                    }
                    for other in match.players.all()
                    if other.id != seat.id
                ],
            }
        )
    return rows


def get_friends(user):
    """Leaves out that somebody blocked the player, which only that person may tell."""
    rows = []
    for friendship in Friendship.objects.filter(
        Q(user_from=user) | Q(user_to=user)
    ).select_related("user_from", "user_to"):
        sent = friendship.user_from_id == user.id
        rows.append(
            {
                "username": (friendship.user_to if sent else friendship.user_from).username,
                "request_sent_by_you": sent,
                "accepted": friendship.is_accepted,
                "blocked_by_you": (
                    friendship.u_one_is_blocked_u_two if sent else friendship.u_two_is_blocked_u_one
                ),
            }
        )
    return rows
