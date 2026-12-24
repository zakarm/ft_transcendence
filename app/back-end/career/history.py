"""The matches a player finished, in every game, told from their side."""

from django.db.models import Count, Prefetch, Q, Sum

from game.models import MatchPlayer, Tournamentsmatches

PAGE_LENGTH = 20
GAMES = ("pong", "four", "hockey")
MODES = ("online", "private", "tournament", "computer")
RESULTS = ("won", "lost")


def filter_seats(user, game=None, mode=None, result=None):
    seats = MatchPlayer.objects.filter(user=user)
    if game:
        seats = seats.filter(match__game=game)
    if mode:
        seats = seats.filter(match__mode=mode)
    if result:
        seats = seats.filter(is_winner=result == "won")
    return seats


def get_totals(seats):
    """Matches, wins and time of these seats, in all and in each game."""
    rows = seats.values("match__game").annotate(
        played=Count("id"),
        wins=Count("id", filter=Q(is_winner=True)),
        seconds=Sum("match__seconds_played", default=0),
    )
    games = {
        row["match__game"]: {
            "played": row["played"],
            "wins": row["wins"],
            "seconds": round(row["seconds"]),
        }
        for row in rows
    }
    return {
        **{name: sum(game[name] for game in games.values()) for name in ("played", "wins", "seconds")},
        "games": games,
    }


def get_page(seats, before=None):
    """Up to 20 matches, newest first, and the id to ask for the ones after them."""
    if before:
        seats = seats.filter(match_id__lt=before)
    rows = list(
        seats.select_related("match")
        .defer("hit_zones", "conceded_zones")
        .prefetch_related(
            Prefetch("match__players", MatchPlayer.objects.select_related("user").order_by("seat"))
        )
        .order_by("-match_id")[: PAGE_LENGTH + 1]
    )
    page = rows[:PAGE_LENGTH]
    rounds = {
        cup.match_id: {"name": cup.tournament.tournament_name, "round": cup.tournament_round}
        for cup in Tournamentsmatches.objects.filter(
            match__in=[seat.match_id for seat in page]
        ).select_related("tournament")
    }
    return {
        "matches": [describe(seat, rounds.get(seat.match_id)) for seat in page],
        "next": page[-1].match_id if len(rows) > PAGE_LENGTH else None,
    }


def describe(seat, tournament=None):
    match = seat.match
    summary = match.summary or {}
    placing = summary.get("placing") or []
    ratings = (summary.get("ratings") or {}).get(str(seat.seat))

    def place_of(player):
        return placing.index(player.seat) + 1 if player.seat in placing else None

    others = [player for player in match.players.all() if player.seat != seat.seat]
    return {
        "match_id": match.match_id,
        "game": match.game,
        "mode": match.mode,
        "level": match.level,
        "arena": match.arena,
        "style": match.style,
        "date": match.match_start,
        "seconds": (
            match.seconds_played
            if match.seconds_played is not None
            else (match.match_end - match.match_start).total_seconds()
        ),
        "ended_by": match.ended_by,
        "tournament": tournament,
        "won": seat.is_winner,
        "score": seat.score,
        "place": place_of(seat),
        "character": seat.character,
        "experience": seat.experience_gained,
        # Before and after the match. Only where a rating is at stake.
        "rating": ratings,
        "others": [
            {
                "name": player.user.username if player.user else player.name,
                "username": player.user and player.user.username,
                "image_url": player.user and player.user.image_url,
                "is_computer": player.is_computer,
                "is_winner": player.is_winner,
                "score": player.score,
                "place": place_of(player),
            }
            for player in others
        ],
    }
