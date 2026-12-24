"""What the other services ask the games service for."""

from django.db import transaction
from django.db.models import Q

from authentication.models import User
from blockchain.models import PlayerSecret
from dashboards.utils import update_ranks
from ft_transcendence.calls import operation
from hockey.models import HockeyRating
from party import lobby as party_lobby

from . import achievements
from .engine import registry
from .models import GameTable, Match, MatchPlayer, Tournaments, UserAchievements
from .records import DEFAULT_TABLE
from .records import get_table as read_table
from .Tournament import tournaments


@operation
def get_table(user_id):
    table = read_table(User(pk=user_id))
    return {"user": user_id, "game_table": table.pk, **{
        name: getattr(table, name) for name in (*DEFAULT_TABLE, "game_difficulty")
    }}


@operation
def save_table(user_id, **changes):
    GameTable.objects.update_or_create(
        user_id=user_id,
        defaults=changes,
        create_defaults={"game_difficulty": 1, **DEFAULT_TABLE, **changes},
    )


@operation
def award_reached(user_id, names):
    """Award those of these achievements that the player has reached."""
    achievements.award_reached(User.objects.get(pk=user_id), *names)


@operation
def leave_games(user_id):
    """End the player's practice and stop looking for an opponent.

    Returns False when they are in a match or tournament that counts for other people too.
    """

    def leave():
        mine = [match for match in registry.matches.values() if match.seats_of(user_id)]
        if any(user_id in cup.players for cup in tournaments.values()):
            return False
        if any(not match.is_practice and match.status != "waiting" for match in mine):
            return False
        for match in mine:
            match.leave(user_id)
        party_lobby.withdraw(user_id)
        return True

    return registry.on_event_loop(leave)


@operation
def forget_player(user_id, name, is_leaving=False):
    """Put `name` in place of the player's, and take their pictures off their tournaments.

    A player who is leaving also loses everything that is only theirs. Matches against other people
    stay, so that the results and statistics of the others don't change.
    """
    covers = Tournaments.objects.filter(created_by=user_id).exclude(image_url="")
    both = Q(user_one=user_id) | Q(user_two=user_id)
    seats = MatchPlayer.objects.filter(user=user_id)
    with transaction.atomic():
        pictures = list(covers.values_list("image_url", flat=True))
        covers.update(image_url="")
        if is_leaving:
            for table in (
                GameTable,
                UserAchievements,
                HockeyRating,
                # Leaves hashes on the blockchain that lead to nobody.
                PlayerSecret,
            ):
                table.objects.filter(user=user_id).delete()
            Tournaments.objects.filter(created_by=user_id).update(created_by=None)
            # Nobody else took part in these.
            others = MatchPlayer.objects.filter(user__isnull=False).exclude(user=user_id)
            Match.objects.filter(players__user=user_id, user_one=None, user_two=None).exclude(
                players__in=others
            ).delete()
        seats.update(name=name)
    return {
        "pictures": pictures,
        "has_matches": seats.exists() or Match.objects.filter(both).exists(),
    }


@operation
def player_changed(user_id, name, is_deleted=False):
    """For what isn't in the database: call it once the change of the account is saved."""
    registry.on_event_loop(registry.forget_player, user_id, name, is_deleted)
    if is_deleted:
        update_ranks()
