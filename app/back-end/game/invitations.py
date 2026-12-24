from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from authentication.models import User
from dashboards.models import Friendship
from dashboards.notify import notify

from .models import Match

REMATCH_TIME = timedelta(days=1)


def are_friends(user_id, other_id):
    return Friendship.objects.filter(
        Q(user_from=user_id, user_to=other_id) | Q(user_from=other_id, user_to=user_id),
        is_accepted=True,
        u_one_is_blocked_u_two=False,
        u_two_is_blocked_u_one=False,
    ).exists()


def find_friend(user, username):
    friend = User.objects.filter(username=username).first()
    return friend if friend and are_friends(user.id, friend.id) else None


def can_rematch(user_id, other_id):
    """People who played each other lately can ask for another match, unless one blocked the other."""
    is_blocked = Friendship.objects.filter(
        Q(user_from=user_id, user_to=other_id) | Q(user_from=other_id, user_to=user_id),
        Q(u_one_is_blocked_u_two=True) | Q(u_two_is_blocked_u_one=True),
    ).exists()
    return not is_blocked and Match.objects.filter(
        Q(user_one=user_id, user_two=other_id) | Q(user_one=other_id, user_two=user_id),
        match_end__gt=timezone.now() - REMATCH_TIME,
    ).exists()


def can_invite(user_id, other_id):
    return are_friends(user_id, other_id) or can_rematch(user_id, other_id)


def invite(user, friend, match_id, game="pong"):
    """Tell a friend that a private match waits for them."""
    title = "Game Invite"
    page = "hockey" if game == "hockey" else "RemoteMatchGame/"
    link = f"{settings.FRONTEND_HOST}/game/{page}?room={match_id}"
    notify(
        friend,
        title=title,
        message=f"{user.username} has invited you to a game. Click the link below to join.",
        image_url=user.image_url or user.dft_img,
        link=link,
        is_match_notif=True,
        action_by=user.username,
        shown={
            "title": title,
            "message": f"{user.username} challenged you to a match.",
            "link": link,
        },
    )


def announce_tournament_match(user, tournament_id):
    notify(
        user,
        title="Game warning!",
        message="Match will start soon",
        image_url=user.image_url or user.dft_img,
        link=f"{settings.FRONTEND_HOST}/game/Tournament/{tournament_id}",
        is_tourn_notif=True,
        action_by="Tournament",
        # They are on the page of the tournament already.
        shown={},
    )
