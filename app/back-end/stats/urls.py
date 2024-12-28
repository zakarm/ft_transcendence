from django.urls import path

from .views import (
    MatchStatisticsView,
    PlatformStatisticsView,
    PlayerHighlightsView,
    PlayerStatisticsView,
)

# "statistics" itself and "statistics/predictions" are in compu_ai.
urlpatterns = [
    path("statistics/platform", PlatformStatisticsView.as_view(), name="platform-statistics"),
    path("statistics/me", PlayerStatisticsView.as_view(), name="my-statistics"),
    path("statistics/me/highlights", PlayerHighlightsView.as_view(), name="my-highlights"),
    path(
        "statistics/matches/<int:match_id>", MatchStatisticsView.as_view(), name="match-statistics"
    ),
    path(
        "statistics/players/<str:username>",
        PlayerStatisticsView.as_view(),
        name="player-statistics",
    ),
    path(
        "statistics/players/<str:username>/highlights",
        PlayerHighlightsView.as_view(),
        name="player-highlights",
    ),
]
