"""What the other services ask the statistics service for."""

from django.core.cache import cache
from django.utils import timezone

from ft_transcendence.calls import operation

from .models import RankHistory
from .platform import CACHE_KEY


@operation
def keep_ranks(ranks):
    """Remember today's ranks, given as pairs of a user's id and their rank."""
    today = timezone.localdate()
    RankHistory.objects.bulk_create(
        [RankHistory(user_id=user_id, day=today, rank=rank) for user_id, rank in ranks],
        update_conflicts=True,
        unique_fields=("user", "day"),
        update_fields=("rank",),
        batch_size=500,
    )


@operation
def forget_player(user_id):
    RankHistory.objects.filter(user=user_id).delete()


@operation
def forget_platform():
    """The statistics of everybody together name players, and are only worked out once a minute."""
    cache.delete(CACHE_KEY)
