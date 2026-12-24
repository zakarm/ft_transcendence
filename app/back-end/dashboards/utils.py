import calendar
from authentication.models import User
from game.models import Match
from ft_transcendence.calls import tell
from django.db.models import Count, F, Q, Sum
from django.utils import timezone

def get_total_games(obj):
    user_matches_as_one = Match.objects.filter(user_one=obj)
    user_matches_as_two = Match.objects.filter(user_two=obj)
    return user_matches_as_one.count() + user_matches_as_two.count()

def get_tackles(obj):
    tackles_as_user_one = Match.objects.filter(user_one=obj).aggregate(Sum('tackle_user_one'))['tackle_user_one__sum']
    tackles_as_user_two = Match.objects.filter(user_two=obj).aggregate(Sum('tackle_user_two'))['tackle_user_two__sum']
    return (tackles_as_user_one or 0) + (tackles_as_user_two or 0)

def get_scores(obj):
    scores_as_user_one = Match.objects.filter(user_one=obj).aggregate(Sum('score_user_one'))['score_user_one__sum']
    scores_as_user_two = Match.objects.filter(user_two=obj).aggregate(Sum('score_user_two'))['score_user_two__sum']
    return (scores_as_user_one or 0) + (scores_as_user_two or 0)

def get_win_rate(obj):
    total_games = get_total_games(obj)
    wins = get_win_games(obj)
    if total_games > 0:
        return (wins / total_games) * 100
    else:
        return 0
    
def get_win_games(obj):
    win_matches_as_one = Match.objects.filter(user_one =
                                              obj).filter(score_user_one__gt =
                                                          F('score_user_two')).count()
    win_matches_as_two = Match.objects.filter(user_two =
                                              obj).filter(score_user_two__gt =
                                                          F('score_user_one')).count()
    return win_matches_as_one + win_matches_as_two

def get_lose_games(obj):
    lose_matches_as_one = Match.objects.filter(user_one =
                                               obj).filter(score_user_one__lt =
                                                           F('score_user_two')).count()
    lose_matches_as_two = Match.objects.filter(user_two = obj).filter(score_user_two__lt =
                                                                      F('score_user_one')).count()
    return lose_matches_as_one + lose_matches_as_two

def _last_six_months():
    """The current month and the five before it, oldest first, as (year, month)."""
    now = timezone.localtime()
    index = now.year * 12 + now.month - 1
    return [divmod(i, 12) for i in range(index - 5, index + 1)]


def _matches_by_month(obj):
    months = [(year, month + 1) for year, month in _last_six_months()]
    by_month = {key: [] for key in months}
    for match in Match.objects.filter(Q(user_one=obj) | Q(user_two=obj)):
        start = timezone.localtime(match.match_start)
        if (start.year, start.month) in by_month:
            by_month[(start.year, start.month)].append(match)
    return by_month


def _minutes(match):
    return (match.match_end - match.match_start).total_seconds() / 60


def get_monthly_game_stats(obj):
    by_month = _matches_by_month(obj)
    results = [
        [match.get_match_result(obj) for match in matches]
        for matches in by_month.values()
    ]
    return {
        'months': [calendar.month_name[month] for _, month in by_month],
        'win': [result.count('WIN') for result in results],
        'lose': [result.count('LOSS') for result in results],
    }


def get_total_minutes(obj):
    by_month = _matches_by_month(obj)
    return {
        "months": [calendar.month_name[month] for _, month in by_month],
        "minutes_months": [
            sum(_minutes(match) for match in matches) for matches in by_month.values()
        ],
    }


def get_total_minutes_played(obj) -> float:
    matches = Match.objects.filter(Q(user_one=obj) | Q(user_two=obj))
    match_durations = []
    for match in matches:
        match_duration = match.match_end - match.match_start
        match_durations.append(match_duration.total_seconds() / 60)
    return sum(match_durations)


def get_records():
    """Matches played and won by every player with at least one match, by user id."""
    records = {}
    for me, other in (("one", "two"), ("two", "one")):
        won = Q(**{f"score_user_{me}__gt": F(f"score_user_{other}")})
        rows = Match.objects.values_list(f"user_{me}").annotate(
            played=Count("match_id"), wins=Count("match_id", filter=won)
        )
        for user_id, played, wins in rows:
            record = records.setdefault(user_id, {"played": 0, "wins": 0})
            record["played"] += played
            record["wins"] += wins
    return records


def get_ranked_players(records):
    """Only players with a match have a rank. The highest level comes first."""
    return User.objects.filter(id__in=records, is_active=True).order_by("-level", "id")


def update_ranks():
    moved = []
    players = get_ranked_players(get_records()).only("id", "rank")
    for rank, player in enumerate(players, start=1):
        if player.rank != rank:
            player.rank = rank
            moved.append(player)
    User.objects.bulk_update(moved, ["rank"], batch_size=500)
    if moved:
        tell("statistics.keep_ranks", ranks=[(player.id, player.rank) for player in moved])


def get_recent_matches(user, limit=10, opponent=None, **filters):
    """The user's matches, newest first, told from their side of the table."""
    if opponent:
        players = Q(user_one=user, user_two=opponent) | Q(user_one=opponent, user_two=user)
    else:
        players = Q(user_one=user) | Q(user_two=user)
    matches = (Match.objects.filter(players, **filters)
               .select_related("user_one", "user_two").order_by("-match_start")[:limit])
    rows = []
    for match in matches:
        first = match.user_one_id == user.id
        other = match.user_two if first else match.user_one
        scores = (match.score_user_one, match.score_user_two)
        rows.append({
            "match_id": match.match_id,
            "opponent": other.username,
            "opponent_image": other.image_url,
            "score": scores[0 if first else 1],
            "opponent_score": scores[1 if first else 0],
            "result": match.get_match_result(user),
            "date": match.match_start,
        })
    return rows
