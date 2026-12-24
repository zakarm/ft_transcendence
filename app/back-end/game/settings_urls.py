"""The settings page changes the account and the table together, so the accounts service answers it."""

from django.urls import path

from .views import GameSettingsView

urlpatterns = [path("game-settings", GameSettingsView.as_view(), name="game-settings")]
