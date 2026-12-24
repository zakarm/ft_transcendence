from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from ft_transcendence.calls import tell

from .models import Notification


def notify(user, shown=None, **fields):
    """Save a notification and show it to the user straight away if they are online.

    `shown` replaces the title, message and link that pop up.
    """
    tell("social.save_notification", user_id=user.id, fields=fields, shown=shown)


def push(user, notification_id=None, **details):
    """Tell the user's open pages that their list of notifications has changed.

    Any service can do this. Redis brings it to the one that holds the user's connection.
    """
    async_to_sync(get_channel_layer().group_send)(
        f"user_{user.id}",
        {
            "type": "send_notification",
            "notification_id": notification_id,
            "count": Notification.objects.filter(user=user).count(),
            **details,
        },
    )
