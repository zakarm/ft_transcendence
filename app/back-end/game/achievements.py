"""Everything a player can unlock, and the rules that unlock it."""

import logging

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from dashboards.models import Friendship
from dashboards.notify import notify
from dashboards.utils import get_tackles, get_total_games, get_win_games

from .models import Achievements, Match, UserAchievements

logger = logging.getLogger(__name__)

BADGES = "/assets/images/badges"

# The front end holds the descriptions, in src/lib/achievements.ts.
ACHIEVEMENTS = {
    "early": {"type": "tournament", "title": "Early bird", "image": "early.webp"},
    "unstoppable": {
        "type": "tournament",
        "title": "Unstoppable force",
        "image": "unstoppable.webp",
    },
    "front": {"type": "tournament", "title": "Frontrunner", "image": "front.webp"},
    "champion": {"type": "tournament", "title": "Champion", "image": "champion.svg"},
    "first_win": {"type": "match", "title": "First blood", "image": "first_win.svg"},
    "speedy": {"type": "match", "title": "Speedy victory", "image": "speedy.webp"},
    "win20": {
        "type": "match",
        "title": "Twenty wins",
        "image": "win20.webp",
        "target": 20,
    },
    "king": {
        "type": "match",
        "title": "Table king / queen",
        "image": "king.webp",
        "target": 10,
    },
    "veteran": {
        "type": "career",
        "title": "Veteran",
        "image": "veteran.svg",
        "target": 50,
    },
    "rally": {
        "type": "career",
        "title": "Rally master",
        "image": "rally.svg",
        "target": 500,
    },
    "squad": {
        "type": "career",
        "title": "Squad up",
        "image": "squad.svg",
        "target": 5,
    },
    "level5": {
        "type": "career",
        "title": "Rising star",
        "image": "level5.svg",
        "target": 5,
    },
}


def get_win_streak(user):
    """Matches won in a row, up to the ten that count."""
    streak = 0
    matches = Match.objects.filter(Q(user_one=user) | Q(user_two=user))
    for match in matches.order_by("-match_end")[:10]:
        if match.get_match_result(user) != "WIN":
            break
        streak += 1
    return streak


def get_friend_count(user):
    return Friendship.objects.filter(
        Q(user_from=user) | Q(user_to=user), is_accepted=True
    ).count()


PROGRESS = {
    "win20": get_win_games,
    "king": get_win_streak,
    "veteran": get_total_games,
    "rally": get_tackles,
    "squad": get_friend_count,
    "level5": lambda user: int(user.level or 0),
}


def award(user, name, date=None):
    details = ACHIEVEMENTS[name]
    achievement, _ = Achievements.objects.get_or_create(
        achievement_name=name, defaults={"achievement_type": details["type"]}
    )
    _, created = UserAchievements.objects.get_or_create(
        user=user,
        achievement=achievement,
        defaults={"achive_date": date or timezone.now()},
    )
    if created:
        notify(
            user,
            title="Achievement unlocked",
            message=details["title"],
            image_url=f"{BADGES}/{details['image']}",
            link=f"{settings.FRONTEND_HOST}/profile?tab=badges",
        )


def award_reached(user, *names):
    """Award the achievements whose target the player has reached."""
    for name in names:
        if PROGRESS[name](user) >= ACHIEVEMENTS[name]["target"]:
            award(user, name)


def award_past_matches(user):
    """Award what the player had already reached before the achievement existed."""
    unlocked = set(
        UserAchievements.objects.filter(user=user).values_list(
            "achievement__achievement_name", flat=True
        )
    )
    award_reached(user, *(name for name in PROGRESS if name not in unlocked))
    if "first_win" not in unlocked and get_win_games(user):
        award(user, "first_win")


def award_match(match, tournament_round=None, difficulty=None):
    """Award what a finished match unlocks for its two players."""
    try:
        winner = match.get_winner()
        seconds = (match.match_end - match.match_start).total_seconds()
        points_apart = abs(match.score_user_one - match.score_user_two)
        final = tournament_round == "final"
        unlocked = {
            "first_win": True,
            "speedy": points_apart == 7 and seconds < 180,
            "early": tournament_round == "quarter_final" and seconds < 180,
            "front": final and seconds < 300,
            "unstoppable": final and difficulty == 2,
            "champion": final,
        }
        if winner:
            for name, earned in unlocked.items():
                if earned:
                    award(winner, name, match.match_end)
            award_reached(winner, "win20", "king")
        for player in (match.user_one, match.user_two):
            award_reached(player, "veteran", "rally")
    except Exception:
        # A match result is worth more than a badge, so it is never lost over one.
        logger.exception("Could not award achievements for match %s", match.match_id)


def list_achievements(user):
    dates = dict(
        UserAchievements.objects.filter(user=user).values_list(
            "achievement__achievement_name", "achive_date"
        )
    )
    achievements = []
    for name, details in ACHIEVEMENTS.items():
        target = details.get("target")
        value = None
        if target:
            value = target if name in dates else min(PROGRESS[name](user), target)
        achievements.append(
            {
                "name": name,
                "type": details["type"],
                "unlocked": name in dates,
                "date": dates.get(name),
                "value": value,
                "target": target,
            }
        )
    return achievements
