"""Takes a player's personal data out of the game, or their whole account.

Every service removes what is in its own tables, in the forget_player() of its operations.py.

Matches belong to both players. When an account is deleted, the ones against other people stay, with
"Deleted player" in place of the name, so that the results and statistics of the others don't change.
"""

import logging
import secrets
import uuid

from django.contrib.admin.models import LogEntry
from django.contrib.auth.hashers import make_password
from django.contrib.contenttypes.models import ContentType
from django.db import router, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from authentication.models import DELETED_EMAIL_DOMAIN, User
from blockchain.models import PlayerSecret
from chat.models import Messages
from dashboards.models import Friendship, Notification
from dashboards.notify import push
from ft_transcendence.calls import call, check_running, tell
from game.models import GameTable, Match, MatchPlayer, Tournaments, UserAchievements
from hockey.models import HockeyRating
from stats.models import RankHistory

logger = logging.getLogger(__name__)

# The tables that point at a player, which deleting an account takes care of. A test fails when a new one
# is missing here: decide in the service that it belongs to what happens to its rows, then add it.
HANDLED_TABLES = {
    Friendship,
    GameTable,
    HockeyRating,
    LogEntry,
    Match,
    MatchPlayer,
    Messages,
    Notification,
    OutstandingToken,
    PlayerSecret,
    RankHistory,
    Tournaments,
    UserAchievements,
}

NO_PROFILE = {
    "first_name": None,
    "last_name": None,
    "image_url": User.dft_img,
    "location": None,
    "quote": "",
    "intro": "",
}


class StillPlaying(Exception):
    """The player is in a match or tournament that counts for other people too."""


def leave_games(user):
    if not call("games.leave_games", user_id=user.pk):
        raise StillPlaying


def free_name(make):
    """The first name from make() that nobody has."""
    while True:
        name = make()
        if not User.objects.filter(Q(username=name) | Q(display_name=name)).exists():
            return name


def lock(user):
    """One change of an account at a time. Other services can still save rows that point at it."""
    return User.objects.select_for_update(no_key=True).get(pk=user.pk)


def anonymize(user):
    """Replace what tells others who the player is. They keep their account, friends and results.

    Returns the addresses of the pictures that nobody uses any more.
    """
    with transaction.atomic():
        user = lock(user)
        name = free_name(lambda: f"Player_{secrets.token_hex(4)}")
        told, games = forget_elsewhere(user, name)
        pictures = find_unused(user, games["pictures"])
        rename(user, name, **NO_PROFILE)
    clean_up(user, name, told)
    logger.info("Anonymized player %s", user.pk)
    return pictures


def delete_account(user):
    """Returns the addresses of the pictures that nobody uses any more."""
    with transaction.atomic():
        user = lock(user)
        user_id = user.pk
        numbers = iter([str(user_id)])
        name = free_name(lambda: f"Deleted player {next(numbers, None) or secrets.token_hex(4)}")
        told, games = forget_elsewhere(user, name, is_leaving=True)
        call("statistics.forget_player", user_id=user_id)
        pictures = find_unused(user, games["pictures"])

        OutstandingToken.objects.filter(user=user).delete()
        LogEntry.objects.filter(
            Q(user=user)
            | Q(content_type=ContentType.objects.get_for_model(User), object_id=str(user_id))
        ).delete()
        user.groups.clear()
        user.user_permissions.clear()
        if games["has_matches"]:
            empty_account(user, name)
        else:
            # Django's own delete() would also look for rows in the tables of other services, which
            # this one can't change. PostgreSQL refuses this if any of them still points here.
            User.objects.filter(pk=user_id)._raw_delete(router.db_for_write(User))
    clean_up(User(pk=user_id), name, told, is_deleted=True)
    logger.info("Deleted player %s", user_id)
    return pictures


def forget_elsewhere(user, name, is_leaving=False):
    """Let the other services do their part, before the account itself changes.

    When all services share a process, this is part of one transaction. Otherwise each service saves
    its own part, so nothing starts while one of them is down. If one stops halfway, the parts that
    are done stay done. The account is still there then, and the player can ask again: doing a part
    twice changes nothing.
    """
    check_running("social", "games", "statistics")
    told = call(
        "social.forget_player",
        user_id=user.pk,
        username=user.username,
        picture=user.image_url if user.image_url != User.dft_img else None,
        is_leaving=is_leaving,
    )
    return told, call(
        "games.forget_player", user_id=user.pk, name=name, is_leaving=is_leaving
    )


def empty_account(user, name):
    """Leave only a number that the matches of other players can point at."""
    now = timezone.now()
    rename(
        user,
        name,
        **NO_PROFILE,
        email=f"{uuid.uuid4().hex}@{DELETED_EMAIL_DOMAIN}",
        password=make_password(None),
        two_fa_secret_key=None,
        is_2fa_enabled=False,
        failed_checks=0,
        locked_until=None,
        is_active=False,
        is_staff=False,
        is_superuser=False,
        is_local=False,
        is_online=0,
        score=0,
        xp=100,
        level=1,
        rank=0,
        date_joined=now,
        last_login=now,
    )


def rename(user, name, **fields):
    User.objects.filter(pk=user.pk).update(username=name, display_name=name, **fields)


def find_unused(user, covers):
    """Which of the player's picture and the covers of their tournaments nobody else shows."""
    pictures = {user.image_url, *covers} - {None, "", User.dft_img}
    # Anybody can enter the address of somebody else's picture as their own.
    others = User.objects.exclude(pk=user.pk)
    used = {
        *others.filter(image_url__in=pictures).values_list("image_url", flat=True),
        *Tournaments.objects.filter(image_url__in=pictures).values_list("image_url", flat=True),
    }
    return sorted(pictures - used)


def clean_up(user, name, told, is_deleted=False):
    """What isn't in the database. The change is done by now, so a problem here must not undo it."""
    try:
        tell("games.player_changed", user_id=user.pk, name=name, is_deleted=is_deleted)
        tell("statistics.forget_platform")
        for user_id in told:
            push(User(pk=user_id))
    except Exception:
        logger.exception("Could not tell the others that player %s changed", user.pk)
