from django.urls import path

from .views import LeaderboardView

urlpatterns = [
    path("hockey/leaderboard", LeaderboardView.as_view(), name="hockey-leaderboard"),
]
