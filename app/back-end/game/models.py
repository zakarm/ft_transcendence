from django.db import models

from .engine.arsenal import STYLES


class Match(models.Model):
    """A finished match of any game. Its players are in MatchPlayer.

    The user, score and tackle columns below only hold ranked Pong matches between two players. The
    statistics, ranks and achievements read them.
    """

    match_id = models.AutoField(primary_key=True)
    # The database fills these in too, so a server that runs older code can still save matches.
    game = models.CharField(max_length=20, default="pong", db_default="pong")
    mode = models.CharField(max_length=20, default="online", db_default="online")
    # What the game kept about the match, such as its longest rally and the story of each point.
    summary = models.JSONField(
        default=dict, db_default=models.Value({}, models.JSONField()), blank=True
    )
    # Empty for matches played before these were recorded, here and in MatchPlayer.
    ended_by = models.CharField(
        max_length=10, choices=[("score", "Score"), ("forfeit", "Forfeit")], blank=True, null=True
    )
    level = models.CharField(max_length=10, blank=True, null=True)  # Of the computer.
    ball_speed = models.FloatField(blank=True, null=True)  # At a serve, in units a second.
    seconds_played = models.FloatField(blank=True, null=True)  # Without pauses.
    # Ids of engine/arsenal.py. Empty for matches played before there was a choice.
    arena = models.CharField(max_length=20, blank=True, null=True)
    style = models.CharField(max_length=10, blank=True, null=True)
    user_one = models.ForeignKey(
        "authentication.User",
        models.DO_NOTHING,
        blank=True,
        null=True,
        db_column="user_one",
        related_name="match_user_one_set",
    )
    user_two = models.ForeignKey(
        "authentication.User",
        models.DO_NOTHING,
        blank=True,
        null=True,
        db_column="user_two",
        related_name="match_user_two_set",
    )
    score_user_one = models.IntegerField(default=0)
    score_user_two = models.IntegerField(default=0)
    match_start = models.DateTimeField()
    match_end = models.DateTimeField()
    tackle_user_one = models.IntegerField(default=0)
    tackle_user_two = models.IntegerField(default=0)

    class Meta:
        db_table = "Matches"

    def get_winner(self):
        if self.score_user_one > self.score_user_two:
            return self.user_one
        elif self.score_user_two > self.score_user_one:
            return self.user_two
        return None

    def get_match_result(self, player):
        # Compares ids, so that listing matches doesn't load both players of each one.
        if self.score_user_one == self.score_user_two:
            return "Draw"
        first_won = self.score_user_one > self.score_user_two
        winner_id = self.user_one_id if first_won else self.user_two_id
        return "WIN" if winner_id == player.id else "LOSS"


class MatchPlayer(models.Model):
    """One seat of a finished match, played by a person or the computer."""

    match = models.ForeignKey(Match, models.CASCADE, related_name="players")
    seat = models.PositiveSmallIntegerField()
    user = models.ForeignKey(
        "authentication.User",
        models.SET_NULL,
        blank=True,
        null=True,
        related_name="match_seats",
    )
    name = models.CharField(max_length=30)
    is_computer = models.BooleanField(default=False)
    score = models.IntegerField(default=0)
    hits = models.IntegerField(default=0)
    is_winner = models.BooleanField(default=False)
    top_ball_speed = models.FloatField(blank=True, null=True)  # Of the balls they sent back.
    paddle_distance = models.FloatField(blank=True, null=True)
    pauses = models.PositiveSmallIntegerField(blank=True, null=True)
    disconnects = models.PositiveSmallIntegerField(blank=True, null=True)
    experience_gained = models.IntegerField(blank=True, null=True)  # Only in ranked matches.
    level_after = models.FloatField(blank=True, null=True)
    # Five counts each, from the player's left hand to their right: where on their paddle they hit
    # the ball, and where on their side they let it through.
    hit_zones = models.JSONField(blank=True, null=True)
    conceded_zones = models.JSONField(blank=True, null=True)
    # Only in the arcade style: who they played as, and how often they used an attack or got an orb.
    character = models.CharField(max_length=20, blank=True, null=True)
    attacks = models.PositiveSmallIntegerField(blank=True, null=True)
    orbs = models.PositiveSmallIntegerField(blank=True, null=True)

    class Meta:
        db_table = "MatchPlayers"
        ordering = ("seat",)
        unique_together = (("match", "seat"),)


class Tournaments(models.Model):
    tournament_id = models.AutoField(primary_key=True)
    tournament_name = models.CharField(max_length=30, unique=True)
    tournament_start = models.DateTimeField()
    tournament_end = models.DateTimeField(blank=True, null=True)
    crated_by_me = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        "authentication.User",
        models.SET_NULL,
        blank=True,
        null=True,
        related_name="created_tournaments",
    )
    image_url = models.URLField(max_length=350)
    game_difficulty = models.IntegerField(default=1)
    style = models.CharField(
        max_length=10,
        choices=[(style, style.capitalize()) for style in STYLES],
        default="arcade",
        db_default="arcade",
    )
    participantsJoined = models.IntegerField(default=0)

    class Meta:
        db_table = "Tournaments"


class Tournamentsmatches(models.Model):
    id = models.AutoField(primary_key=True)
    tournament = models.ForeignKey(Tournaments, models.DO_NOTHING)
    match = models.ForeignKey(Match, models.DO_NOTHING)
    tournament_round = models.CharField(max_length=30)

    class Meta:
        db_table = "TournamentsMatches"
        unique_together = (("tournament", "match"),)


class Achievements(models.Model):
    achievement_id = models.AutoField(primary_key=True)
    achievement_name = models.CharField(max_length=45, unique=True)
    achievement_type = models.CharField(max_length=45)

    class Meta:
        db_table = "Achievements"


class UserAchievements(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey("authentication.User", models.DO_NOTHING)
    achievement = models.ForeignKey(Achievements, models.DO_NOTHING)
    achive_date = models.DateTimeField()

    class Meta:
        db_table = "UserAchievements"
        unique_together = (("user", "achievement"),)


class GameTable(models.Model):
    user = models.ForeignKey("authentication.User", models.DO_NOTHING, db_column="user")
    game_table = models.AutoField(primary_key=True)
    table_color = models.CharField(max_length=10, blank=True)
    ball_color = models.CharField(max_length=10, blank=True)
    paddle_color = models.CharField(max_length=10, blank=True)
    table_position = models.CharField(max_length=255, blank=True)
    game_difficulty = models.IntegerField()

    class Meta:
        db_table = "GameTable"
