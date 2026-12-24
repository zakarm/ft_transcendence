"""Everything the pages say about how somebody plays."""

from collections import Counter, defaultdict
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, F, Q, Sum
from django.utils import timezone

from game.models import Match, MatchPlayer, Tournamentsmatches

from .models import PlayerMatchStats, RankHistory
from .records import fill_match_stats

RANKED = ("online", "private", "tournament")
MODES = {
    "ranked": RANKED,
    "online": ("online", "private"),
    "tournament": ("tournament",),
    "computer": ("computer",),
}
PERIODS = {"all": None, "7": 7, "30": 30, "90": 90}

CLOSE_SCORE = 2  # Points apart, at most.
COMEBACK = 3  # Points behind, at least.
ACTIVITY_WEEKS = 26
TIME_WEEKS = 12
FORM_LENGTH = 10  # Matches behind each point of the win rate over time.
RECENT = 100  # Matches whose points are looked at one by one.
RALLIES = (0, 4, 7, 10)  # Hits at which each group of rallies starts.
# The table is 10 units long, and a real one 2.74 m. The front end tells speeds the same way.
KMH = 0.274 * 3.6
AVERAGES_KEPT_FOR = 10 * 60

STATS = [
    field.attname for field in PlayerMatchStats._meta.concrete_fields if not field.primary_key
]
ROUND_ORDER = {"quarter_final": 1, "semi_final": 2, "final": 3}


def share(part, whole):
    """A percentage, or None when there is nothing to divide."""
    return round(100 * part / whole, 1) if whole else None


def ratio(part, whole, digits=1):
    return round(part / whole, digits) if whole else None


def total(rows, field):
    return sum(row[field] or 0 for row in rows)


def add_zones(rows, field):
    zones = [row[field] for row in rows if row[field]]
    return [sum(counts) for counts in zip(*zones)] if zones else None


def load_matches(user, modes, since=None):
    """The player's matches, oldest first, each as one flat dictionary."""
    fill_match_stats(user=user)
    players = MatchPlayer.objects.filter(user=user, match__game="pong", match__mode__in=modes)
    if since:
        players = players.filter(match__match_start__gte=since)
    rows = list(
        players.order_by("match__match_start", "match_id").values(
            "match_id",
            "seat",
            "score",
            "hits",
            "is_winner",
            "top_ball_speed",
            "paddle_distance",
            "pauses",
            "disconnects",
            "experience_gained",
            "level_after",
            "hit_zones",
            "conceded_zones",
            "character",
            "attacks",
            "orbs",
            mode=F("match__mode"),
            level=F("match__level"),
            arena=F("match__arena"),
            ball_speed=F("match__ball_speed"),
            ended_by=F("match__ended_by"),
            start=F("match__match_start"),
            end=F("match__match_end"),
            seconds_played=F("match__seconds_played"),
            recorded=F("stats__player_id"),
            **{name: F(f"stats__{name}") for name in STATS},
        )
    )
    others = {
        row["match_id"]: row
        for row in MatchPlayer.objects.filter(match__in=[row["match_id"] for row in rows])
        .exclude(user=user)
        .values(
            "match_id",
            "score",
            "is_computer",
            "user_id",
            "name",
            "character",
            username=F("user__username"),
            image=F("user__image_url"),
        )
    }
    for row in rows:
        row["other"] = others.get(row["match_id"])
        row["other_score"] = row["other"]["score"] if row["other"] else 0
        # Older matches have no time without pauses.
        row["seconds"] = (
            row["seconds_played"]
            if row["seconds_played"] is not None
            else (row["end"] - row["start"]).total_seconds()
        )
    return rows


def get_streaks(rows):
    """Matches in a row: the current streak (below 0 for losses) and the longest of each kind."""
    current = best = worst = 0
    for row in rows:
        step = 1 if row["is_winner"] else -1
        current = current + step if current * step > 0 else step
        best, worst = max(best, current), min(worst, current)
    return {"current": current, "best": best, "worst": -worst}


def get_results(rows):
    wins = sum(row["is_winner"] for row in rows)
    seconds = total(rows, "seconds")
    close = [
        row
        for row in rows
        if row["ended_by"] != "forfeit" and abs(row["score"] - row["other_score"]) <= CLOSE_SCORE
    ]
    return {
        "played": len(rows),
        "wins": wins,
        "losses": len(rows) - wins,
        "win_rate": share(wins, len(rows)),
        "seconds": round(seconds),
        "average_seconds": ratio(seconds, len(rows)),
        "points_for": total(rows, "score"),
        "points_against": total(rows, "other_score"),
        "average_score": ratio(total(rows, "score"), len(rows)),
        "average_conceded": ratio(total(rows, "other_score"), len(rows)),
        "shutouts": sum(row["is_winner"] and row["other_score"] == 0 for row in rows),
        "close": len(close),
        "close_wins": sum(row["is_winner"] for row in close),
        "forfeit_wins": sum(row["ended_by"] == "forfeit" and row["is_winner"] for row in rows),
        "forfeit_losses": sum(
            row["ended_by"] == "forfeit" and not row["is_winner"] for row in rows
        ),
        "experience": total(rows, "experience_gained"),
        "streak": get_streaks(rows),
    }


def get_play(rows):
    """How the player hits, moves and defends. Only in matches that recorded it."""
    rows = [row for row in rows if row["recorded"]]
    if not rows:
        return None
    points = total(rows, "points")
    won = total(rows, "points_won")
    speeds = [row["top_ball_speed"] for row in rows if row["top_ball_speed"]]
    return {
        "matches": len(rows),
        "points": points,
        "points_won_rate": share(won, points),
        "hits": total(rows, "hits"),
        "hits_per_match": ratio(total(rows, "hits"), len(rows)),
        "average_rally": ratio(total(rows, "rally_hits"), points),
        "average_rally_seconds": ratio(total(rows, "rally_seconds"), points),
        "long_rallies": total(rows, "long_rallies"),
        "long_rallies_won_rate": share(
            total(rows, "long_rallies_won"), total(rows, "long_rallies")
        ),
        "winners": total(rows, "winners"),
        "winners_rate": share(total(rows, "winners"), won),
        "openings": total(rows, "openings"),
        "openings_returned_rate": share(
            total(rows, "openings") - total(rows, "openings_missed"), total(rows, "openings")
        ),
        "late_touches": total(rows, "late_touches"),
        "average_top_speed": ratio(sum(speeds), len(speeds)),
        "distance": round(total(rows, "paddle_distance")),
        "distance_per_match": ratio(total(rows, "paddle_distance"), len(rows)),
        "pauses": total(rows, "pauses"),
        "disconnects": total(rows, "disconnects"),
        "hit_zones": add_zones(rows, "hit_zones"),
        "conceded_zones": add_zones(rows, "conceded_zones"),
    }


def get_pressure(rows):
    """What the player does when it counts."""
    rows = [row for row in rows if row["recorded"]]
    if not rows:
        return None
    first = [row for row in rows if row["scored_first"]]
    second = [row for row in rows if not row["scored_first"]]
    behind = [row for row in rows if row["biggest_deficit"] >= COMEBACK]
    ahead = [row for row in rows if row["biggest_lead"] >= COMEBACK]
    return {
        "behind": len(behind),
        "comebacks": sum(row["is_winner"] for row in behind),
        "ahead": len(ahead),
        "leads_kept": sum(row["is_winner"] for row in ahead),
        "scored_first": len(first),
        "scored_first_win_rate": share(sum(row["is_winner"] for row in first), len(first)),
        "conceded_first": len(second),
        "conceded_first_win_rate": share(sum(row["is_winner"] for row in second), len(second)),
        "match_points": total(rows, "match_points"),
        "match_points_won": sum(row["is_winner"] and row["ended_by"] == "score" for row in rows),
        "match_points_saved": total(rows, "match_points_saved"),
        "best_run": max(row["best_run"] for row in rows),
    }


def get_records(rows):
    """The player's best, each with the match it happened in."""

    def best(field, matches=rows, pick=max):
        matches = [row for row in matches if row[field]]
        if not matches:
            return None
        row = pick(matches, key=lambda match: match[field])
        return {
            "value": row[field],
            "match_id": row["match_id"],
            "opponent": get_name(row["other"]),
            "opponent_image": row["other"] and row["other"]["image"],
            "date": row["start"],
        }

    wins = [row for row in rows if row["is_winner"]]
    return {
        "longest_rally_won": best("longest_rally_won"),
        "top_ball_speed": best("top_ball_speed"),
        "fastest_win": best("seconds", [row for row in wins if row["ended_by"] != "forfeit"], min),
        "longest_match": best("seconds"),
        "biggest_comeback": best("biggest_deficit", wins),
        "best_run": best("best_run"),
        "fastest_point": best("fastest_point", pick=min),
        "most_hits": best("hits"),
        "most_distance": best("paddle_distance"),
    }


def get_name(other):
    """Computers and players who left have no username."""
    if not other:
        return None
    return other["username"] or other["name"]


def get_usual_character(others):
    """Whom somebody plays as most often."""
    played = Counter(other["character"] for other in others if other["character"])
    return played.most_common(1)[0][0] if played else None


def get_opponents(rows, limit=20):
    """The people the player met, most matches first."""
    met = defaultdict(list)
    for row in rows:
        if row["other"] and row["other"]["user_id"]:
            met[row["other"]["user_id"]].append(row)
    opponents = [
        {
            "username": matches[-1]["other"]["username"],
            "image_url": matches[-1]["other"]["image"],
            "played": len(matches),
            "wins": sum(row["is_winner"] for row in matches),
            "losses": sum(not row["is_winner"] for row in matches),
            "win_rate": share(sum(row["is_winner"] for row in matches), len(matches)),
            "points_for": total(matches, "score"),
            "points_against": total(matches, "other_score"),
            "last_played": matches[-1]["start"],
            "character": get_usual_character(row["other"] for row in matches),
        }
        for matches in met.values()
    ]
    opponents.sort(key=lambda row: (-row["played"], row["username"]))
    return opponents[:limit]


def get_rivals(opponents):
    """The opponents who stand out."""
    beaten = [row for row in opponents if row["wins"] > row["losses"]]
    lost_to = [row for row in opponents if row["losses"] > row["wins"]]
    names = {
        "rival": opponents[0] if opponents else None,
        "favourite": max(beaten, key=lambda row: row["wins"] - row["losses"], default=None),
        "nemesis": max(lost_to, key=lambda row: row["losses"] - row["wins"], default=None),
    }
    return {role: row and row["username"] for role, row in names.items()}


def get_splits(rows):
    """Results in each kind of match."""

    def split(field, matches):
        groups = defaultdict(list)
        for row in matches:
            if row[field] is not None:
                groups[row[field]].append(row)
        return [
            {
                "name": name,
                "played": len(group),
                "wins": sum(row["is_winner"] for row in group),
                "win_rate": share(sum(row["is_winner"] for row in group), len(group)),
            }
            for name, group in sorted(groups.items())
        ]

    def average(field, character):
        used = [
            row[field] for row in rows if row["character"] == character and row[field] is not None
        ]
        return ratio(sum(used), len(used))

    return {
        "modes": split("mode", rows),
        "ball_speeds": split("ball_speed", rows),
        "levels": split("level", rows),
        "characters": [
            group
            | {
                "attacks": average("attacks", group["name"]),
                "orbs": average("orbs", group["name"]),
            }
            for group in split("character", rows)
        ],
        "arenas": split("arena", rows),
    }


def get_activity(rows, zone):
    """When the player plays: matches on each day, and in each part of the week."""
    today = timezone.localdate(timezone=zone)
    first = today - timedelta(days=ACTIVITY_WEEKS * 7 - 1)
    days = defaultdict(int)
    week = [[0] * 8 for _ in range(7)]  # From Monday, in blocks of three hours.
    monday = today - timedelta(days=today.weekday())
    weeks = {monday - timedelta(weeks=ago): 0 for ago in range(TIME_WEEKS - 1, -1, -1)}
    for row in rows:
        start = timezone.localtime(row["start"], zone)
        week[start.weekday()][start.hour // 3] += 1
        if start.date() >= first:
            days[start.date().isoformat()] += 1
        in_week = start.date() - timedelta(days=start.weekday())
        if in_week in weeks:
            weeks[in_week] += row["seconds"]
    return {
        "from": first,
        "to": today,
        "days": days,
        "week": week,
        "time": [{"from": day, "seconds": round(seconds)} for day, seconds in weeks.items()],
    }


def get_points(rows):
    """How long the rallies last and how fast the ball gets, point by point, in recent matches."""
    seats = {row["match_id"]: row["seat"] for row in rows if row["recorded"]}
    recent = sorted(seats)[-RECENT:]
    rallies = [{"from": first, "played": 0, "won": 0} for first in RALLIES]
    speeds = Counter()
    for match_id, points in Match.objects.filter(match_id__in=recent).values_list(
        "match_id", "summary__points"
    ):
        for point in points or []:
            rally = max(
                (rally for rally in rallies if rally["from"] <= point["hits"]),
                key=lambda rally: rally["from"],
            )
            rally["played"] += 1
            rally["won"] += point["seat"] == seats[match_id]
            if point["hits"] and point["top_speed"]:
                speeds[int(point["top_speed"] * KMH)] += 1
    return {
        "matches": len(recent),
        "rallies": rallies,
        "speeds": [{"kmh": speed, "points": speeds[speed]} for speed in sorted(speeds)],
    }


def get_form(rows, limit=10):
    return [
        {
            "match_id": row["match_id"],
            "won": row["is_winner"],
            "score": row["score"],
            "opponent_score": row["other_score"],
            "opponent": get_name(row["other"]),
            "opponent_image": row["other"] and row["other"]["image"],
        }
        for row in rows[-limit:]
    ]


def get_progress(user, rows, since=None, limit=100):
    """The level and the win rate of the last matches after each match, and the rank by day."""
    matches = []
    for number, row in enumerate(rows, start=1):
        last = rows[max(0, number - FORM_LENGTH) : number]
        matches.append(
            {
                "match_id": row["match_id"],
                "date": row["start"],
                "level": row["level_after"],
                "win_rate": share(sum(row["is_winner"] for row in last), len(last)),
            }
        )
    ranks = RankHistory.objects.filter(user=user)
    if since:
        ranks = ranks.filter(day__gte=since)
    ranks = ranks.order_by("-day").values("day", "rank")[:limit]
    return {"matches": matches[-limit:], "ranks": list(ranks)[::-1]}


def get_tournaments(user):
    """The furthest round the player reached in each tournament, counted."""
    rounds = Tournamentsmatches.objects.filter(match__players__user=user).values_list(
        "tournament_id", "tournament_round", "match__players__is_winner"
    )
    reached = defaultdict(int)
    for tournament, name, won in rounds:
        reached[tournament] = max(reached[tournament], ROUND_ORDER.get(name, 0) + won)
    results = list(reached.values())
    return {
        "played": len(results),
        "semi_finals": sum(result >= 2 for result in results),
        "finals": sum(result >= 3 for result in results),
        "won": sum(result == 4 for result in results),
    }


def get_averages(modes):
    """What all players do in a match on average, to compare with."""
    key = f"stats:averages:{'-'.join(modes)}"
    averages = cache.get(key)
    if averages is None:
        fill_match_stats()
        played = MatchPlayer.objects.filter(
            match__game="pong", match__mode__in=modes, is_computer=False, stats__isnull=False
        ).aggregate(
            hits_per_match=Avg("hits"),
            average_top_speed=Avg("top_ball_speed", filter=Q(top_ball_speed__gt=0)),
            distance_per_match=Avg("paddle_distance"),
            rally_hits=Sum("stats__rally_hits"),
            points=Sum("stats__points"),
            points_won=Sum("stats__points_won"),
            winners=Sum("stats__winners"),
            openings=Sum("stats__openings"),
            missed=Sum("stats__openings_missed"),
        )
        openings = played["openings"] or 0
        averages = {
            name: played[name] if played[name] is None else round(played[name], 1)
            for name in ("hits_per_match", "average_top_speed", "distance_per_match")
        } | {
            "average_rally": ratio(played["rally_hits"] or 0, played["points"]),
            "winners_rate": share(played["winners"] or 0, played["points_won"]),
            "openings_returned_rate": share(openings - (played["missed"] or 0), openings),
        }
        cache.set(key, averages, AVERAGES_KEPT_FOR)
    return averages


def get_player_statistics(user, mode="ranked", period="all", zone=None):
    modes = MODES[mode]
    days = PERIODS[period]
    since = timezone.now() - timedelta(days=days) if days else None
    rows = load_matches(user, modes, since)
    opponents = get_opponents(rows)
    return {
        "username": user.username,
        "image_url": user.image_url,
        "mode": mode,
        "period": period,
        "results": get_results(rows),
        "play": get_play(rows),
        "pressure": get_pressure(rows),
        "points": get_points(rows),
        "averages": get_averages(modes),
        "records": get_records(rows),
        "form": get_form(rows),
        "progress": get_progress(user, rows, since),
        "splits": get_splits(rows),
        "activity": get_activity(rows, zone),
        "opponents": opponents,
        "rivals": get_rivals(opponents),
        "tournaments": get_tournaments(user),
        "matches": [
            {
                "match_id": row["match_id"],
                "opponent": get_name(row["other"]),
                "opponent_image": row["other"] and row["other"]["image"],
                "is_computer": bool(row["other"] and row["other"]["is_computer"]),
                "score": row["score"],
                "opponent_score": row["other_score"],
                "result": "WIN" if row["is_winner"] else "LOSS",
                "date": row["start"],
            }
            for row in rows[:-101:-1]
        ],
    }


def get_highlights(user):
    """The few figures that the home and profile pages show."""
    rows = load_matches(user, RANKED)
    records = get_records(rows)
    play = get_play(rows)
    week = timezone.now() - timedelta(days=7)
    opponents = get_opponents(rows)
    return {
        "form": get_form(rows),
        "results": {"played": len(rows), "wins": sum(row["is_winner"] for row in rows)},
        "streak": get_streaks(rows),
        "this_week": {
            "played": sum(row["start"] >= week for row in rows),
            "wins": sum(row["start"] >= week and row["is_winner"] for row in rows),
        },
        "play": play,
        "records": {
            name: records[name]
            for name in ("longest_rally_won", "top_ball_speed", "fastest_win", "biggest_comeback")
        },
        "rivals": get_rivals(opponents),
        "tournaments": get_tournaments(user),
    }
