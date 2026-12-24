from django.test import SimpleTestCase

from .rating import new_ratings, tier_of


class RatingTest(SimpleTestCase):
    def test_equal_players_exchange_the_same_points(self):
        self.assertEqual(new_ratings({1: 1000, 2: 1000}, [2, 1]), {1: 984, 2: 1016})

    def test_a_surprise_moves_more(self):
        expected = new_ratings({1: 1400, 2: 1000}, [1, 2])
        surprise = new_ratings({1: 1400, 2: 1000}, [2, 1])
        self.assertLess(expected[1] - 1400, 5)
        self.assertGreater(surprise[2] - 1000, 25)

    def test_places_count_in_a_match_of_four(self):
        ratings = new_ratings(dict.fromkeys((1, 2, 3, 4), 1000), [3, 1, 4, 2])
        self.assertEqual(sorted(ratings, key=ratings.get, reverse=True), [3, 1, 4, 2])

    def test_tiers(self):
        self.assertEqual(
            [tier_of(rating) for rating in (100, 1000, 1080, 2000)],
            ["bronze", "silver", "gold", "master"],
        )
