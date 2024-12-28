"""What the other services ask the social service for."""

from django.db import transaction
from django.db.models import Q

from authentication.models import User
from chat.models import Messages
from ft_transcendence.calls import operation

from .models import Friendship, Notification
from .notify import push


@operation
def save_notification(user_id, fields, shown=None):
    """`shown` is what an open page displays at once. Without it, that is the notification itself."""
    notification = Notification.objects.create(user_id=user_id, **fields)
    if shown is None:
        shown = {name: getattr(notification, name) for name in ("title", "message", "link")}
    push(User(pk=user_id), notification.notification_id, **shown)


@operation
def forget_invitations(user_id, link_start="", link_end="", action_by=None):
    """Remove notifications of this user that lead to these addresses."""
    found = Notification.objects.filter(
        user=user_id, link__startswith=link_start, link__endswith=link_end
    )
    if action_by is not None:
        found = found.filter(action_by=action_by)
    found.delete()


@operation
def rename_player(old, new):
    """Notifications are found by this name, for example when the account is deleted."""
    Notification.objects.filter(action_by=old, is_tourn_notif=False).update(action_by=new)


@operation
def forget_player(user_id, username, picture=None, is_leaving=False):
    """Remove what others were told about the player, with their name, picture and messages.

    A player who is leaving also loses their friends and messages. Returns the ids of everybody who
    has something less on their page now.
    """
    about = Q(action_by=username)
    if picture:
        about |= Q(image_url=picture)
    own = Q(user_from=user_id) | Q(user_to=user_id)
    with transaction.atomic():
        # Tournament notifications name no player, only "Tournament".
        notifications = Notification.objects.filter(about, is_tourn_notif=False).exclude(
            user=user_id
        )
        told = set(notifications.values_list("user_id", flat=True))
        for pair in Friendship.objects.filter(own).values_list("user_from_id", "user_to_id"):
            told.update(pair)
        notifications.delete()
        if is_leaving:
            Messages.objects.filter(Q(user_one=user_id) | Q(user_two=user_id)).delete()
            Friendship.objects.filter(own).delete()
            Notification.objects.filter(user=user_id).delete()
    return sorted(told - {user_id})
