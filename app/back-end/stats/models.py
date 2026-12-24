from django.db import models


class PlayerMatchStats(models.Model):
    """What one player did in one match, worked out from the story of its points.

    It can always be made again from the match, so it is only here to add up many matches quickly.
    A match without recorded points has no row.
    """

    player = models.OneToOneField(
        "game.MatchPlayer", models.CASCADE, primary_key=True, related_name="stats"
    )
    points = models.PositiveSmallIntegerField()  # Played, by both players.
    points_won = models.PositiveSmallIntegerField()
    rally_hits = models.PositiveIntegerField()  # In all the points together.
    rally_seconds = models.FloatField()
    longest_rally_won = models.PositiveIntegerField()  # In hits.
    long_rallies = models.PositiveSmallIntegerField()
    long_rallies_won = models.PositiveSmallIntegerField()
    winners = models.PositiveSmallIntegerField()  # Points won with the player's own last hit.
    openings = models.PositiveSmallIntegerField()  # Opening balls that came to the player.
    openings_missed = models.PositiveSmallIntegerField()
    late_touches = models.PositiveSmallIntegerField()  # Touched, but the point was still lost.
    fastest_point = models.FloatField(blank=True, null=True)  # Seconds of rally, of those won.
    best_run = models.PositiveSmallIntegerField()  # Points in a row.
    biggest_lead = models.PositiveSmallIntegerField()
    biggest_deficit = models.PositiveSmallIntegerField()
    match_points = models.PositiveSmallIntegerField()
    match_points_saved = models.PositiveSmallIntegerField()  # Of the opponent's.
    scored_first = models.BooleanField()

    class Meta:
        db_table = "PlayerMatchStats"


class RankHistory(models.Model):
    """The rank a player ended a day with. Only days on which it changed have a row."""

    user = models.ForeignKey(
        "authentication.User", models.CASCADE, related_name="rank_history"
    )
    day = models.DateField()
    rank = models.PositiveIntegerField()

    class Meta:
        db_table = "RankHistory"
        ordering = ("day",)
        constraints = [
            models.UniqueConstraint(fields=("user", "day"), name="one_rank_a_day")
        ]
