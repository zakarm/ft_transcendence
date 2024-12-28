from django.urls import path

from .views import DeclineView

urlpatterns = [
    path("parties/<str:party_id>/decline", DeclineView.as_view(), name="decline-party"),
]
