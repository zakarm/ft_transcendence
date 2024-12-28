"""The four services of the back end, and what belongs to each of them.

All of them are this Django project. BACKEND_SERVICE names the one that a process runs, and a process
without it runs all four together, like the live site does. A service only answers its own addresses
and only writes to its own tables, which PostgreSQL enforces (see tools/scripts/service_rights.py).
Services ask each other for everything else, see calls.py.

services/nginx/services.conf sends the addresses to the services. A test compares it with this file.
"""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Service:
    # Django applications. Their tables belong to the service, and so do their pages of the admin site.
    apps: tuple
    urls: tuple  # Under /api/.
    sockets: tuple = ()
    operations: str = ""  # The module with what other services can ask for.
    # Exceptions to "only its own tables": columns it may change, and tables whose rows disappear
    # together with its own.
    changes: dict = field(default_factory=dict)
    deletes: tuple = ()


SERVICES = {
    # Who the players are: sign-in, settings, and what they can do with their personal data.
    "accounts": Service(
        apps=("authentication", "privacy", "auth", "contenttypes", "token_blacklist"),
        urls=("authentication.urls", "game.settings_urls", "privacy.urls"),
    ),
    # What happens between players: friends, presence, notifications and messages.
    "social": Service(
        apps=("dashboards", "chat"),
        urls=("dashboards.urls", "chat.urls"),
        sockets=("dashboards.routing", "chat.routing"),
        operations="dashboards.operations",
        changes={"authentication.User": ("is_online",)},
    ),
    # Everything that is played. Live matches are in the memory of this one process.
    "games": Service(
        apps=("game", "hockey", "party", "guests", "blockchain"),
        urls=("game.urls", "hockey.urls", "party.urls", "blockchain.urls"),
        sockets=("game.routing", "party.routing", "guests.routing"),
        operations="game.operations",
        changes={"authentication.User": ("score", "xp", "level", "rank")},
        deletes=("stats.PlayerMatchStats",),
    ),
    # What the matches say about the players.
    "statistics": Service(
        apps=("stats", "compu_ai", "career"),
        urls=("compu_ai.urls", "stats.urls", "career.urls"),
        operations="stats.operations",
    ),
}

# Every service signs people in to the admin site and notes what they change there.
SHARED_TABLES = ("sessions.Session", "admin.LogEntry")

# Only their own service reads these, and accounts, which writes the file that players can download.
PRIVATE_TABLES = (
    "chat.Messages",
    "blockchain.PlayerSecret",
    "token_blacklist.OutstandingToken",
    "token_blacklist.BlacklistedToken",
)

CURRENT = os.environ.get("BACKEND_SERVICE") or None
if CURRENT and CURRENT not in SERVICES:
    raise RuntimeError(f"BACKEND_SERVICE must be one of {', '.join(SERVICES)}, not {CURRENT}")


def runs(name):
    return CURRENT in (None, name)


def running():
    """The services of this process."""
    return [service for name, service in SERVICES.items() if runs(name)]


def get_database_user(name):
    return f"{name}_service"


def get_password_variable(name):
    return f"{name.upper()}_DB_PASSWORD"
