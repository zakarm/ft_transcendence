import calendar
from collections import defaultdict

from django.db.models import Q
from django.utils import timezone

from game.models import Match


def _month_days(year, month):
    days = calendar.monthrange(year, month)[1]
    return [(year, month, day) for day in range(1, days + 1)]


def get_minutes_per_day(obj, period):
    """Minutes played on each day of the period, as (month, day, minutes)."""
    now = timezone.localtime()
    if period == "month":
        months = [(now.year, now.month)]
    elif period == "3_months":
        index = now.year * 12 + now.month - 1
        months = [(i // 12, i % 12 + 1) for i in range(index, index - 3, -1)]
    elif period == "year":
        months = [(now.year, month) for month in range(1, 13)]
    else:
        return []

    minutes = defaultdict(float)
    for match in Match.objects.filter(Q(user_one=obj) | Q(user_two=obj)):
        start = timezone.localtime(match.match_start)
        duration = (match.match_end - match.match_start).total_seconds() / 60
        minutes[(start.year, start.month, start.day)] += duration

    return [
        (month, day, minutes[(year, month, day)])
        for year_, month_ in months
        for year, month, day in _month_days(year_, month_)
    ]
