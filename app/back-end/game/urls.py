from django.urls import path
from .api import (
    ControlMatchView,
    JoinMatchView,
    LiveMatchView,
    MatchesView,
    MatchRecordView,
)
from .views import (
    TournamentsDataView,
    AchievementsDataViews,
    CreateTournament,
)

urlpatterns = [
    path("matches", MatchesView.as_view(), name="matches"),
    path("matches/records/<int:record_id>", MatchRecordView.as_view(), name="match-record"),
    path("matches/<str:match_id>", LiveMatchView.as_view(), name="match"),
    path("matches/<str:match_id>/join", JoinMatchView.as_view(), name="join-match"),
    path("matches/<str:match_id>/control", ControlMatchView.as_view(), name="control-match"),
    path("tournaments", TournamentsDataView.as_view(), name="tournaments"),
    path("achievements", AchievementsDataViews.as_view(), name="achievements"),
    path("create-tournament", CreateTournament.as_view(), name="create-tournament"),
]
