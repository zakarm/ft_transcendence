from django.apps import AppConfig


class StatsConfig(AppConfig):
    """Calculated statistics. Not called "statistics", because Python has a module with that name."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "stats"
