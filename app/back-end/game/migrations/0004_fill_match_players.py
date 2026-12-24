from django.db import migrations


def fill(apps, schema_editor):
    """Give the matches played before MatchPlayer existed their two players."""
    Match = apps.get_model("game", "Match")
    MatchPlayer = apps.get_model("game", "MatchPlayer")
    Tournamentsmatches = apps.get_model("game", "Tournamentsmatches")

    matches = Match.objects.filter(players=None, user_one__isnull=False, user_two__isnull=False)
    players = []
    for match in matches.select_related("user_one", "user_two").iterator(500):
        scores = (match.score_user_one, match.score_user_two)
        for seat, user, score, hits in (
            (1, match.user_one, scores[0], match.tackle_user_one),
            (2, match.user_two, scores[1], match.tackle_user_two),
        ):
            players.append(
                MatchPlayer(
                    match=match,
                    seat=seat,
                    user=user,
                    name=user.username,
                    score=score,
                    hits=hits,
                    is_winner=score == max(scores) and scores[0] != scores[1],
                )
            )
    MatchPlayer.objects.bulk_create(players, batch_size=500)
    Match.objects.filter(
        match_id__in=Tournamentsmatches.objects.values("match_id")
    ).update(mode="tournament")


class Migration(migrations.Migration):

    dependencies = [("game", "0003_match_players")]

    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
