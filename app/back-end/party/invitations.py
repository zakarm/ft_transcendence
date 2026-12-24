from django.conf import settings

from dashboards.notify import notify
from ft_transcendence.calls import tell

LINK = "/game?party="


def invite(user, friend, party_id):
    """Tell a friend that a party waits for them. The newest invitation replaces older ones."""
    link = f"{settings.FRONTEND_HOST}{LINK}"
    tell(
        "social.forget_invitations",
        user_id=friend.id,
        link_start=link,
        action_by=user.username,
    )
    notify(
        friend,
        title="Party invite",
        message=f"{user.username} invited you to their party.",
        image_url=user.image_url or user.dft_img,
        link=f"{link}{party_id}",
        is_match_notif=True,
        action_by=user.username,
    )


def forget_invitation(user, party_id):
    """The notification of an answered invitation has no use any more."""
    tell("social.forget_invitations", user_id=user.id, link_end=f"{LINK}{party_id}")
