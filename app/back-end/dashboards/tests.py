from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from authentication.models import User
from authentication.tests import create_user
from game.models import Match

from .models import Friendship, Notification
from .utils import update_ranks

CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
    "game": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
}


def add_match(user_one, user_two, score_one, score_two, start=None, minutes=5):
    start = start or timezone.now()
    return Match.objects.create(
        user_one=user_one,
        user_two=user_two,
        score_user_one=score_one,
        score_user_two=score_two,
        match_start=start,
        match_end=start + timedelta(minutes=minutes),
        tackle_user_one=1,
        tackle_user_two=2,
    )


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class FriendsTest(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")

    def post(self, user, path, username):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/{path}", {"username": username}).status_code

    def test_request_is_accepted_by_the_other_player(self):
        self.assertEqual(self.post(self.alice, "friends-add", "bob"), 200)
        self.assertEqual(self.post(self.alice, "friends-add", "bob"), 400)
        self.assertEqual(self.post(self.bob, "friends-add", "alice"), 400)
        self.assertEqual(self.post(self.alice, "friends-accept", "bob"), 400)
        self.assertFalse(Friendship.objects.get().is_accepted)
        self.assertEqual(self.post(self.bob, "friends-accept", "alice"), 200)
        self.assertTrue(Friendship.objects.get().is_accepted)

    def test_request_from_a_user_without_an_image(self):
        User.objects.filter(id=self.alice.id).update(image_url=None)
        self.alice.refresh_from_db()
        self.assertEqual(self.post(self.alice, "friends-add", "bob"), 200)
        self.assertEqual(Notification.objects.get(user=self.bob).image_url, User.dft_img)

    def test_block_hides_the_friend_until_unblocked(self):
        Friendship.objects.create(
            user_from=self.alice, user_to=self.bob, is_accepted=True
        )
        self.assertEqual(self.post(self.bob, "friends-block", "alice"), 200)
        self.assertEqual(self.client.get("/api/friends").data["friends"], [])
        self.assertEqual(self.post(self.alice, "friends-unblock", "bob"), 400)
        self.assertEqual(self.post(self.bob, "friends-unblock", "alice"), 200)
        self.assertEqual(len(self.client.get("/api/friends").data["friends"]), 1)

    def test_search_ignores_case_and_leaves_yourself_out(self):
        self.client.force_authenticate(self.alice)
        for search, found in (("BO", ["bob"]), ("ali", []), ("", ["bob"])):
            response = self.client.post("/api/user-search", {"username_search": search})
            self.assertEqual([user["username"] for user in response.data], found)

    def test_only_the_owner_deletes_a_notification(self):
        self.post(self.alice, "friends-add", "bob")
        url = f"/api/notification-delete/{Notification.objects.get().notification_id}"
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_accepting_tells_the_sender_and_answers_the_request(self):
        self.post(self.alice, "friends-add", "bob")
        self.post(self.bob, "friends-accept", "alice")
        notification = Notification.objects.get()
        self.assertEqual(notification.user, self.alice)
        self.assertIn("bob", notification.message)

    def test_declining_removes_the_request_everywhere(self):
        self.post(self.alice, "friends-add", "bob")
        self.assertEqual(self.post(self.bob, "friends-remove", "alice"), 200)
        self.assertFalse(Friendship.objects.exists())
        self.assertFalse(Notification.objects.exists())

    def test_clearing_only_touches_your_own_notifications(self):
        self.post(self.alice, "friends-add", "bob")
        self.assertEqual(self.client.delete("/api/notifications").status_code, 200)
        self.assertEqual(Notification.objects.count(), 1)
        self.client.force_authenticate(self.bob)
        self.client.delete("/api/notifications")
        self.assertEqual(Notification.objects.count(), 0)

    def relation(self, viewer, username):
        self.client.force_authenticate(viewer)
        return self.client.get(f"/api/profile/{username}").data["relation"]

    def test_relation_on_a_profile(self):
        self.assertEqual(self.relation(self.alice, "alice"), "self")
        self.assertEqual(self.relation(self.alice, "bob"), "none")
        self.post(self.alice, "friends-add", "bob")
        self.assertEqual(self.relation(self.alice, "bob"), "sent")
        self.assertEqual(self.relation(self.bob, "alice"), "received")
        self.post(self.bob, "friends-accept", "alice")
        self.assertEqual(self.relation(self.alice, "bob"), "friend")
        self.post(self.bob, "friends-block", "alice")
        self.assertEqual(self.relation(self.bob, "alice"), "blocked")
        self.assertEqual(self.relation(self.alice, "bob"), "unavailable")


class StatisticsTest(APITestCase):
    def setUp(self):
        self.alice = create_user("alice")
        self.bob = create_user("bob")
        self.client.force_authenticate(self.alice)

    def test_a_new_user_has_empty_pages(self):
        for path in ("dashboard", "profile", "notifications", "blocked-friends"):
            self.assertEqual(self.client.get(f"/api/{path}").status_code, 200, path)

    def test_games_count_on_both_sides_of_the_table(self):
        add_match(self.alice, self.bob, 7, 3)
        add_match(self.bob, self.alice, 2, 7)
        add_match(self.bob, self.alice, 7, 0)
        data = self.client.get("/api/profile").data
        self.assertEqual(
            (data["total_games"], data["win_games"], data["lose_games"]), (3, 2, 1)
        )
        self.assertEqual(data["all_time_minutes"], 15)
        self.assertEqual(self.client.get("/api/profile/bob").data["win_games"], 1)

    def test_dashboard_shows_the_latest_ten_matches(self):
        now = timezone.now()
        for day in range(12):
            add_match(self.alice, self.bob, 7, 1, start=now - timedelta(days=day))
        matches = self.client.get("/api/dashboard").data["matches_as_user_one"]
        self.assertEqual(len(matches), 10)
        self.assertEqual(
            matches[0]["match_id"], Match.objects.latest("match_start").match_id
        )

    def test_report_periods(self):
        add_match(self.alice, self.bob, 7, 1)
        for period in ("day", "month", "year"):
            response = self.client.post("/api/game-stats-report", {"period": period})
            self.assertEqual(response.status_code, 200, period)
            self.assertEqual(len(response.data["matches_as_user_one"]), 1, period)
        response = self.client.post("/api/game-stats-report", {"period": "wrong"})
        self.assertEqual(response.status_code, 200)

    def test_matches_name_the_opponent_from_your_side(self):
        add_match(self.bob, self.alice, 2, 7)
        for data in (
            self.client.get("/api/dashboard").data["recent_matches"],
            self.client.get("/api/profile").data["recent_matches"],
            self.client.post("/api/game-stats-report", {"period": "day"}).data["matches"],
        ):
            match = data[0]
            self.assertEqual(
                (match["opponent"], match["score"], match["opponent_score"], match["result"]),
                ("bob", 7, 2, "WIN"),
            )

    def test_a_profile_hides_the_email_and_counts_shared_matches(self):
        add_match(self.alice, self.bob, 7, 3)
        add_match(self.bob, self.alice, 7, 3)
        add_match(self.bob, create_user("eve"), 7, 3)
        data = self.client.get("/api/profile/bob").data
        self.assertNotIn("email", data)
        self.assertEqual(data["head_to_head"], {"won": 1, "lost": 1})

    def test_leaderboard(self):
        eve = create_user("eve")
        create_user("idle")
        add_match(self.alice, self.bob, 7, 3)
        add_match(self.bob, eve, 7, 3)
        User.objects.filter(id=self.bob.id).update(level=3)
        Friendship.objects.create(user_from=eve, user_to=self.alice, is_accepted=True)
        data = self.client.get("/api/leaderboard").data
        self.assertEqual(
            [(row["rank"], row["username"]) for row in data["players"]],
            [(1, "bob"), (2, "alice"), (3, "eve")],
        )
        self.assertEqual(data["me"]["rank"], 2)
        bob = data["players"][0]
        self.assertEqual((bob["played"], bob["wins"], bob["losses"]), (2, 1, 1))
        friends = self.client.get("/api/leaderboard?scope=friends").data["players"]
        self.assertEqual(
            [(row["rank"], row["username"]) for row in friends], [(2, "alice"), (3, "eve")]
        )
        update_ranks()
        self.assertEqual(User.objects.get(username="eve").rank, 3)
        self.assertEqual(User.objects.get(username="idle").rank, 0)
