from django.urls import path

from .views import TournamentResultsView

urlpatterns = [
    path(
        "tournaments/<int:tournament_id>/results",
        TournamentResultsView.as_view(),
        name="tournament-results",
    ),
]
