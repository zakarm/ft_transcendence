from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from authentication.tests import create_user
from dashboards.models import Friendship, Notification
from dashboards.tests import add_match


class PredictionsTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client.force_authenticate(self.alice)

    def predictions(self):
        return self.client.get("/api/statistics/predictions").data["future_predictions"]

    def test_needs_two_matches(self):
        self.assertIn("error", self.predictions())

    def test_is_worked_out_again_only_after_a_new_match(self):
        now = timezone.now()
        for days in (2, 1):
            add_match(self.alice, self.bob, 7, 3, now - timedelta(days=days))
        with patch("compu_ai.predictions.fit", return_value=[]) as fit:
            self.predictions()
            self.predictions()
            self.assertEqual(fit.call_count, 1)
            add_match(self.bob, self.alice, 7, 3, now)
            self.predictions()
            self.assertEqual(fit.call_count, 2)


class QueryCountTest(APITestCase):
    """A page must not ask the database more as a player gets more matches and friends."""

    paths = ("friends", "blocked-friends", "notifications", "dashboard", "profile", "statistics")

    def setUp(self):
        self.alice = create_user("alice")
        self.client.force_authenticate(self.alice)

    def add_history(self, *names):
        for name in names:
            player = create_user(name)
            add_match(self.alice, player, 7, 3)
            Friendship.objects.create(user_from=self.alice, user_to=player, is_accepted=True)
            Notification.objects.create(user=self.alice, message=name, title="", link="")

    def count(self, path):
        with CaptureQueriesContext(connection) as queries:
            self.client.get(f"/api/{path}")
        return len(queries)

    def test_stays_the_same(self):
        self.add_history("bob")
        before = {path: self.count(path) for path in self.paths}
        self.add_history("carol", "dave", "erin", "frank")
        self.assertEqual({path: self.count(path) for path in self.paths}, before)
