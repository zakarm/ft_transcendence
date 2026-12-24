from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from authentication.tests import create_user
from dashboards.tests import CHANNEL_LAYERS
from dashboards.utils import update_ranks
from game.achievements import award
from game.models import Match, MatchPlayer, Tournaments, Tournamentsmatches
from hockey.models import HockeyRating
from stats.tests import play

from .history import PAGE_LENGTH
from .ranks import STEPS, get_crest


def play_four(users, placing, **details):
    """Save a finished match of four players. "placing" holds the seats from first to last."""
    match = Match.objects.create(
        game="four",
        mode="online",
        match_start=timezone.now(),
        match_end=timezone.now(),
        seconds_played=60,
        summary={"placing": placing, "ratings": {"1": [1000, 1012]}},
        ended_by="score",
        arena="skyline",
        style="arcade",
        **details,
    )
    for seat, user in enumerate(users, start=1):
        MatchPlayer.objects.create(
            match=match,
            seat=seat,
            user=user,
            name=user.username if user else "Volt",
            is_computer=user is None,
            score=3 if seat == placing[0] else 1,
            is_winner=seat == placing[0],
        )
    return match


class CrestTest(SimpleTestCase):
    def name(self, game, value):
        crest = get_crest(game, value)
        return crest["tier"], crest["division"]

    def test_the_tier_and_division_follow_the_level(self):
        for level, expected in (
            (1, ("bronze", 3)),
            (4.99, ("bronze", 1)),
            (5, ("silver", 3)),
            (12, ("gold", 2)),
            (29.9, ("diamond", 1)),
            (30, ("master", None)),
            (75.5, ("master", None)),
        ):
            with self.subTest(level=level):
                self.assertEqual(self.name("pong", level), expected)

    def test_the_tiers_of_air_hockey_are_those_of_its_leaderboard(self):
        from game.rating import tier_of

        for rating in range(100, 1700, 7):
            self.assertEqual(get_crest("hockey", rating)["tier"], tier_of(rating), rating)

    def test_progress_leads_to_the_next_division(self):
        crest = get_crest("pong", 11)
        self.assertEqual(crest["progress"], 50)
        self.assertEqual(crest["next"], {"tier": "gold", "division": 2})
        self.assertEqual(get_crest("hockey", 100)["progress"], 0)
        top = get_crest("pong", 40)
        self.assertEqual((top["progress"], top["next"]), (None, None))

    def test_steps_rise_and_never_show_a_full_bar(self):
        for game, steps in STEPS.items():
            starts = [start for start, _, _ in steps]
            self.assertEqual(starts, sorted(set(starts)))
            for start in starts[1:]:
                self.assertLess(get_crest(game, start - 0.005)["progress"], 100)


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class CareerTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.alice, self.bob, self.eve = map(create_user, ("alice", "bob", "eve"))
        self.client.force_authenticate(self.alice)

    def get(self, path, expected=200, **query):
        response = self.client.get(f"/api/career/{path}", query)
        self.assertEqual(response.status_code, expected, response.data)
        return response.json()

    def test_a_new_player_has_no_rank_yet(self):
        career = self.get("me")
        self.assertEqual([rank["crest"] for rank in career["ranks"]], [None] * 2)
        self.assertEqual(career["totals"], {"played": 0, "wins": 0, "seconds": 0, "games": {}})
        self.assertEqual(self.get("me/matches")["matches"], [])

    def test_ranks_in_every_game(self):
        play(self.alice, self.bob, [1] * 7)
        self.alice.level = 5.5
        self.alice.save()
        update_ranks()
        HockeyRating.objects.create(user=self.alice, rating=1100, best=1210)
        HockeyRating.objects.create(user=self.bob, rating=1300)
        pong, hockey = self.get("players/alice")["ranks"]
        self.assertEqual((pong["crest"]["tier"], pong["position"], pong["level"]), ("silver", 1, 5))
        self.assertEqual((hockey["crest"]["tier"], hockey["position"]), ("gold", 2))
        self.assertEqual((hockey["rating"], hockey["best_rating"]), (1100, 1210))

    def test_history_holds_every_game_from_the_players_side(self):
        cup = Tournaments.objects.create(
            tournament_name="Cup", tournament_start=timezone.now(), image_url="https://x.test/a.png"
        )
        final = play(self.bob, self.alice, [1] * 7 + [2] * 3, mode="tournament")
        Tournamentsmatches.objects.create(tournament=cup, match=final, tournament_round="final")
        play(self.alice, None, [1] * 7, mode="computer", level="hard")
        play_four([self.alice, self.bob, None], [2, 1, 3])
        play(self.bob, self.eve, [1] * 7)
        four, practice, lost = self.get("me/matches")["matches"]

        self.assertEqual((four["game"], four["place"], four["won"]), ("four", 2, False))
        self.assertEqual(four["rating"], [1000, 1012])
        self.assertEqual([other["place"] for other in four["others"]], [1, 3])
        self.assertEqual((practice["level"], practice["won"], practice["score"]), ("hard", True, 7))
        self.assertTrue(practice["others"][0]["is_computer"])
        self.assertIsNone(practice["others"][0]["username"])
        self.assertEqual((lost["score"], lost["others"][0]["score"]), (3, 7))
        self.assertEqual(lost["tournament"], {"name": "Cup", "round": "final"})

    def test_history_can_be_filtered(self):
        play(self.alice, self.bob, [1] * 7)
        play(self.bob, self.alice, [1] * 7)
        play(self.alice, None, [1] * 7, mode="computer")
        play_four([self.alice, self.bob], [1, 2])
        for filters, played, wins in (
            ({}, 4, 3),
            ({"game": "pong"}, 3, 2),
            ({"game": "four"}, 1, 1),
            ({"game": "pong", "mode": "online"}, 2, 1),
            ({"result": "lost"}, 1, 0),
        ):
            with self.subTest(filters=filters):
                answer = self.get("me/matches", **filters)
                self.assertEqual(len(answer["matches"]), played)
                self.assertEqual(
                    (answer["totals"]["played"], answer["totals"]["wins"]), (played, wins)
                )
        self.get("me/matches", 400, game="chess")

    def test_older_matches_come_page_by_page(self):
        for _ in range(PAGE_LENGTH + 2):
            play_four([self.alice, self.bob], [1, 2])
        first = self.get("me/matches")
        self.assertEqual(len(first["matches"]), PAGE_LENGTH)
        second = self.get("me/matches", before=first["next"])
        self.assertEqual((len(second["matches"]), second["next"]), (2, None))
        ids = [match["match_id"] for match in first["matches"] + second["matches"]]
        self.assertEqual(ids, sorted(set(ids), reverse=True))

    def test_a_page_of_matches_needs_few_queries(self):
        for _ in range(8):
            play_four([self.alice, self.bob, self.eve], [1, 2, 3])
        with self.assertNumQueries(4):
            self.get("me/matches")

    def test_badges_tell_how_rare_they_are(self):
        award(self.alice, "first_win")
        play(self.alice, self.bob, [1] * 7)
        mine = {badge["name"]: badge for badge in self.get("me")["badges"]}
        self.assertEqual((mine["first_win"]["unlocked"], mine["first_win"]["share"]), (True, 33.3))
        self.assertEqual((mine["veteran"]["value"], mine["veteran"]["target"]), (1, 50))
        self.client.force_authenticate(self.bob)
        theirs = {badge["name"]: badge for badge in self.get("players/alice")["badges"]}
        self.assertTrue(theirs["first_win"]["unlocked"])
        self.assertIsNone(theirs["veteran"]["value"])

    def test_only_active_players_have_a_career(self):
        self.get("players/nobody", 404)
        self.bob.is_active = False
        self.bob.save()
        self.get("players/bob", 404)
        self.get("players/bob/matches", 404)
        self.client.force_authenticate(None)
        self.get("me", 401)
