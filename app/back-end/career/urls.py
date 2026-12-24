from django.urls import path

from .views import CareerMatchesView, CareerView

urlpatterns = [
    path("career/me", CareerView.as_view(), name="my-career"),
    path("career/me/matches", CareerMatchesView.as_view(), name="my-career-matches"),
    path("career/players/<str:username>", CareerView.as_view(), name="career"),
    path(
        "career/players/<str:username>/matches",
        CareerMatchesView.as_view(),
        name="career-matches",
    ),
]
