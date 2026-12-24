"""Start the server: one service, or all of them in one process on a hosting platform.

Without BACKEND_SERVICE it also prepares the database, as init.py does for separate services. Starting
Django once for both keeps wake-ups short on small servers. Live matches are held in memory, so there
must never be a second process with the games service.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ft_transcendence.settings")

import django

django.setup()

from daphne.cli import CommandLineInterface
from django.core.management import call_command

from authentication.models import User
from ft_transcendence.services import CURRENT, runs


def main():
    if CURRENT is None:
        call_command("migrate", interactive=False)
        # Adds the achievements that do not exist yet when it is imported.
        import achievements  # noqa: F401

    if runs("social"):
        # Nobody is connected yet, so clear online counters left by an unclean shutdown.
        User.objects.filter(is_online__gt=0).update(is_online=0)

    CommandLineInterface().run(
        ["-b", "0.0.0.0", "-p", os.environ.get("PORT", "8000"), "--proxy-headers",
         "ft_transcendence.asgi:application"]
    )


if __name__ == "__main__":
    main()
