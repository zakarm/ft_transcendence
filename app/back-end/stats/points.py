"""What the points of a match say about one of its players.

A point is {"seat", "seconds", "rally_seconds", "hits", "top_speed", "z", "last_hit"}, where seat is
the player who scored it. See game/engine/pong.py.
"""

TARGET_SCORE = 7
LONG_RALLY = 8  # Hits.


def get_opening_seat(point):
    """Whom the first ball of the point came to. The players hit in turns, so the count tells."""
    if not point["hits"]:
        return 3 - point["seat"]
    return point["last_hit"] if point["hits"] % 2 else 3 - point["last_hit"]


def summarize(points, seat):
    """The fields of PlayerMatchStats, for the player in this seat."""
    won = [point for point in points if point["seat"] == seat]
    lost = [point for point in points if point["seat"] != seat]
    long_ones = [point for point in points if point["hits"] >= LONG_RALLY]
    openings = [point for point in points if get_opening_seat(point) == seat]

    mine = theirs = run = best_run = lead = deficit = match_points = saved = 0
    for point in points:
        is_mine = point["seat"] == seat
        if mine == TARGET_SCORE - 1:
            match_points += 1
        if theirs == TARGET_SCORE - 1 and is_mine:
            saved += 1
        mine += is_mine
        theirs += not is_mine
        run = run + 1 if is_mine else 0
        best_run = max(best_run, run)
        lead = max(lead, mine - theirs)
        deficit = max(deficit, theirs - mine)

    return {
        "points": len(points),
        "points_won": len(won),
        "rally_hits": sum(point["hits"] for point in points),
        "rally_seconds": round(sum(point["rally_seconds"] for point in points), 1),
        "longest_rally_won": max((point["hits"] for point in won), default=0),
        "long_rallies": len(long_ones),
        "long_rallies_won": sum(point["seat"] == seat for point in long_ones),
        "winners": sum(point["last_hit"] == seat for point in won),
        "openings": len(openings),
        "openings_missed": sum(not point["hits"] for point in openings),
        "late_touches": sum(point["last_hit"] == seat for point in lost),
        "fastest_point": min((point["rally_seconds"] for point in won), default=None),
        "best_run": best_run,
        "biggest_lead": lead,
        "biggest_deficit": deficit,
        "match_points": match_points,
        "match_points_saved": saved,
        "scored_first": bool(points) and points[0]["seat"] == seat,
    }


def count_lead_changes(points):
    """How often the lead went from one player to the other."""
    changes = balance = leader = 0
    for point in points:
        balance += 1 if point["seat"] == 1 else -1
        now = (balance > 0) - (balance < 0)
        if now and leader and now != leader:
            changes += 1
        leader = now or leader
    return changes
