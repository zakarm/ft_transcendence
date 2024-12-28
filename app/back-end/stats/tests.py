from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from authentication.models import User
from authentication.tests import create_user
from dashboards.utils import update_ranks
from game.models import Match, MatchPlayer, Tournaments, Tournamentsmatches

from .models import PlayerMatchStats, RankHistory
from .player import get_streaks
from .points import count_lead_changes, get_opening_seat, summarize


def make_points(winners, hits=3):
    """One point for each seat in winners. The one who scores hit last."""
    return [
        {
            "seat": seat,
            "seconds": 5.0 * number,
            "rally_seconds": 4.0,
            "hits": hits,
            "top_speed": 9.0,
            "z": 1.0,
            "last_hit": seat if hits else None,
        }
        for number, seat in enumerate(winners, start=1)
    ]


def play(one, two, winners, *, mode="online", days_ago=0, hits=3, **details):
    """Save a finished match the way the engine does. Without a second user, the computer plays."""
    start = timezone.now() - timedelta(days=days_ago, minutes=5)
    scores = {1: winners.count(1), 2: winners.count(2)}
    ranked = {}
    if mode != "computer":
        ranked = {
            "user_one": one,
            "user_two": two,
            "score_user_one": scores[1],
            "score_user_two": scores[2],
        }
    match = Match.objects.create(
        mode=mode,
        match_start=start,
        match_end=start + timedelta(minutes=2),
        summary={
            "points": make_points(winners, hits),
            "longest_rally": hits,
            "top_ball_speed": 9.0,
        },
        **{"ended_by": "score", "seconds_played": 90, "ball_speed": 6, **ranked, **details},
    )
    for seat, user in ((1, one), (2, two)):
        MatchPlayer.objects.create(
            match=match,
            seat=seat,
            user=user,
            name=user.username if user else "Computer",
            is_computer=user is None,
            score=scores[seat],
            is_winner=scores[seat] == max(scores.values()),
            hits=10 * seat,
            top_ball_speed=8 + seat,
            paddle_distance=30,
            pauses=0,
            disconnects=0,
            hit_zones=[1, 2, 3, 4, 0],
            conceded_zones=[scores[3 - seat], 0, 0, 0, 0],
        )
    return match


def play_old(one, two):
    """A match from before the details were recorded."""
    start = timezone.now() - timedelta(days=100)
    match = Match.objects.create(
        user_one=one,
        user_two=two,
        score_user_one=7,
        score_user_two=2,
        match_start=start,
        match_end=start + timedelta(minutes=3),
    )
    for seat, user, score in ((1, one, 7), (2, two, 2)):
        MatchPlayer.objects.create(
            match=match,
            seat=seat,
            user=user,
            name=user.username,
            score=score,
            is_winner=score == 7,
        )
    return match


class PointsTest(SimpleTestCase):
    def test_a_comeback(self):
        # From 0-6 to 7-6
        points = make_points([2] * 6 + [1] * 7)
        winner, loser = summarize(points, 1), summarize(points, 2)
        self.assertEqual(winner["biggest_deficit"], 6)
        self.assertEqual(winner["biggest_lead"], 1)
        self.assertEqual(winner["best_run"], 7)
        self.assertEqual(winner["match_points_saved"], 7)
        self.assertEqual(winner["match_points"], 1)
        self.assertEqual((loser["match_points"], loser["match_points_saved"]), (7, 0))
        self.assertTrue(loser["scored_first"])
        self.assertEqual(count_lead_changes(points), 1)

    def test_who_got_the_opening_ball(self):
        for hits, last_hit, opening in ((0, None, 2), (1, 1, 1), (2, 1, 2), (3, 1, 1)):
            point = {"seat": 1, "hits": hits, "last_hit": last_hit}
            self.assertEqual(get_opening_seat(point), opening, hits)

    def test_missed_openings_and_late_touches(self):
        missed = make_points([1], hits=0)[0]
        late = {**make_points([1], hits=1)[0], "last_hit": 2}
        stats = summarize([missed, late], 2)
        self.assertEqual((stats["openings"], stats["openings_missed"]), (2, 1))
        self.assertEqual(stats["late_touches"], 1)
        self.assertEqual(summarize([missed, late], 1)["winners"], 0)
        self.assertEqual(stats["fastest_point"], None)

    def test_long_rallies(self):
        points = make_points([1, 2], hits=8) + make_points([1], hits=2)
        stats = summarize(points, 1)
        self.assertEqual((stats["long_rallies"], stats["long_rallies_won"]), (2, 1))
        self.assertEqual((stats["longest_rally_won"], stats["rally_hits"]), (8, 18))

    def test_streaks(self):
        rows = [{"is_winner": won} for won in (1, 1, 1, 0, 0, 1, 0, 0)]
        self.assertEqual(get_streaks(rows), {"current": -2, "best": 3, "worst": 2})
        self.assertEqual(get_streaks([]), {"current": 0, "best": 0, "worst": 0})


class StatisticsTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client.force_authenticate(self.alice)

    def get(self, path, **filters):
        response = self.client.get(f"/api/statistics/{path}", filters)
        self.assertEqual(response.status_code, 200, path)
        return response.json()

    def test_a_new_player_has_empty_statistics(self):
        data = self.get("players/alice")
        self.assertEqual(data["results"]["played"], 0)
        self.assertIsNone(data["results"]["win_rate"])
        self.assertIsNone(data["play"])
        self.assertIsNone(data["records"]["longest_rally_won"])
        self.get("players/alice/highlights")
        self.assertEqual(self.get("me")["username"], "alice")
        self.get("me/highlights")
        self.assertIsNone(self.get("platform")["records"]["fastest_win"])

    def test_results_from_both_seats(self):
        play(self.alice, self.bob, [2] * 3 + [1] * 7, days_ago=2)
        play(self.bob, self.alice, [2] * 7, days_ago=1)
        lost = play(self.bob, self.alice, [1, 2] * 6 + [1])
        data = self.get("players/alice")
        results = data["results"]
        self.assertEqual((results["played"], results["wins"], results["losses"]), (3, 2, 1))
        self.assertEqual((results["points_for"], results["points_against"]), (20, 10))
        self.assertEqual((results["shutouts"], results["close"]), (1, 1))
        self.assertEqual(results["seconds"], 270)
        self.assertEqual(results["streak"], {"current": -1, "best": 2, "worst": 1})
        self.assertEqual(data["matches"][0]["match_id"], lost.match_id)
        self.assertEqual(data["pressure"]["comebacks"], 1)
        self.assertEqual(data["records"]["biggest_comeback"]["value"], 3)
        self.assertEqual(data["records"]["top_ball_speed"]["value"], 10)
        self.assertEqual(data["play"]["hits"], 50)
        self.assertEqual(data["play"]["hit_zones"], [3, 6, 9, 12, 0])
        self.assertEqual(data["play"]["conceded_zones"], [10, 0, 0, 0, 0])
        self.assertEqual(data["opponents"][0]["wins"], 2)
        self.assertEqual(data["rivals"], {"rival": "bob", "favourite": "bob", "nemesis": None})
        self.assertEqual(data["averages"]["hits_per_match"], 15)

    def test_points_and_time(self):
        play(self.alice, self.bob, [1] * 7 + [2] * 2, hits=8)
        play(self.alice, self.bob, [2] * 7, hits=1, days_ago=100)
        data = self.get("players/alice")
        self.assertEqual(
            data["points"]["rallies"],
            [
                {"from": 0, "played": 7, "won": 0},
                {"from": 4, "played": 0, "won": 0},
                {"from": 7, "played": 9, "won": 7},
                {"from": 10, "played": 0, "won": 0},
            ],
        )
        self.assertEqual(data["points"]["speeds"], [{"kmh": 8, "points": 16}])
        self.assertEqual(len(data["activity"]["time"]), 12)
        self.assertEqual(sum(week["seconds"] for week in data["activity"]["time"]), 90)

    def test_characters(self):
        for attacks, theirs in ((1, "rusk"), (4, "rusk"), (None, "oriel")):
            match = play(self.alice, self.bob, [1] * 7)
            match.players.filter(seat=1).update(character="lumen", attacks=attacks, orbs=2)
            match.players.filter(seat=2).update(character=theirs)
        data = self.get("players/alice")
        lumen = data["splits"]["characters"][0]
        self.assertEqual((lumen["played"], lumen["attacks"], lumen["orbs"]), (3, 2.5, 2))
        self.assertEqual(data["opponents"][0]["character"], "rusk")

    def test_the_win_rate_over_time_covers_the_last_ten(self):
        for won in [False] * 5 + [True] * 10:
            play(self.alice, self.bob, [1 if won else 2] * 7)
        rates = [match["win_rate"] for match in self.get("players/alice")["progress"]["matches"]]
        self.assertEqual((rates[0], rates[9], rates[-1]), (0, 50, 100))

    def test_practice_is_kept_apart(self):
        play(self.alice, None, [1] * 7, mode="computer", level="hard")
        self.assertEqual(self.get("players/alice")["results"]["played"], 0)
        data = self.get("players/alice", mode="computer")
        self.assertEqual(data["results"]["wins"], 1)
        self.assertEqual(data["splits"]["levels"][0]["name"], "hard")
        self.assertEqual((data["matches"][0]["opponent"], data["opponents"]), ("Computer", []))
        self.assertEqual(self.get("platform")["practice_matches"], 1)

    def test_old_matches_count_without_details(self):
        play_old(self.alice, self.bob)
        data = self.get("players/alice")
        self.assertEqual((data["results"]["wins"], data["results"]["seconds"]), (1, 180))
        self.assertIsNone(data["play"])
        play(self.alice, self.bob, [1] * 7)
        data = self.get("players/alice")
        self.assertEqual((data["results"]["played"], data["play"]["matches"]), (2, 1))
        self.assertEqual(self.get("players/alice", period="30")["results"]["played"], 1)

    def test_filters(self):
        self.get("players/alice", timezone="Africa/Casablanca")
        self.get("players/alice", timezone="../../etc/passwd")
        for filters in ({"mode": "chess"}, {"period": "5"}):
            response = self.client.get("/api/statistics/players/alice", filters)
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/statistics/players/nobody").status_code, 404)

    def test_a_match(self):
        play(self.bob, self.alice, [1] * 7)
        match = play(self.alice, self.bob, [2, 1, 1] + [1] * 5)
        data = self.get(f"matches/{match.match_id}")
        self.assertEqual([player["name"] for player in data["players"]], ["alice", "bob"])
        self.assertEqual(data["head_to_head"], {"1": 1, "2": 1})
        self.assertEqual(data["lead_changes"], 1)
        self.assertEqual(data["players"][0]["stats"]["best_run"], 7)
        self.assertEqual(len(data["points"]), 8)
        self.assertNotIn("@", str(data))
        self.assertEqual(self.client.get("/api/statistics/matches/0").status_code, 404)

    def test_old_and_practice_matches_have_a_page(self):
        data = self.get(f"matches/{play_old(self.alice, self.bob).match_id}")
        self.assertEqual((data["points"], data["players"][0]["stats"]), ([], None))
        self.assertEqual(data["seconds"], 180)
        practice = play(self.alice, None, [1] * 7, mode="computer", level="easy")
        data = self.get(f"matches/{practice.match_id}")
        self.assertEqual((data["head_to_head"], data["level"]), (None, "easy"))

    def test_tournaments(self):
        cup = Tournaments.objects.create(
            tournament_name="Cup", tournament_start=timezone.now(), image_url="https://a.b/c.png"
        )
        for name in ("quarter_final", "semi_final", "final"):
            match = play(self.alice, self.bob, [1] * 7, mode="tournament")
            Tournamentsmatches.objects.create(tournament=cup, match=match, tournament_round=name)
        tournaments = self.get("players/alice")["tournaments"]
        self.assertEqual(tournaments, {"played": 1, "semi_finals": 1, "finals": 1, "won": 1})
        self.assertEqual(self.get("players/bob")["tournaments"]["won"], 0)
        self.assertEqual(
            self.get(f"matches/{match.match_id}")["tournament"], {"name": "Cup", "round": "final"}
        )

    def test_ranks_are_kept_when_they_change(self):
        play(self.alice, self.bob, [1] * 7)
        User.objects.filter(id=self.alice.id).update(level=2)
        update_ranks()
        update_ranks()
        self.assertEqual(RankHistory.objects.count(), 2)
        User.objects.filter(id=self.bob.id).update(level=3)
        update_ranks()
        # The same day, so the row changes
        self.assertEqual(RankHistory.objects.count(), 2)
        self.assertEqual(self.get("players/bob")["progress"]["ranks"][0]["rank"], 1)

    def test_records_name_their_holder(self):
        play(self.alice, self.bob, [2] * 5 + [1] * 7)
        records = self.get("platform")["records"]
        self.assertEqual(records["biggest_comeback"]["username"], "alice")
        self.assertEqual(records["top_ball_speed"]["username"], "bob")

    def test_queries_do_not_grow_with_the_matches(self):
        def count():
            cache.clear()
            with CaptureQueriesContext(connection) as queries:
                self.get("players/alice")
            return len(queries)

        play(self.alice, self.bob, [1] * 7)
        self.get("players/alice")
        self.assertEqual(PlayerMatchStats.objects.count(), 2)
        before = count()
        for number in range(5):
            play(self.alice, create_user(f"player{number}"), [1] * 7)
        cache.clear()
        self.get("players/alice")
        self.assertEqual(count(), before)
