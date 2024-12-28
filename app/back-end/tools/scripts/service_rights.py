"""Give each service its own database user, who can only write to the tables of that service.

It runs as the owner of the database, after the migrations. services.py says which table belongs to
which service. Every start sets all of it again, so a new table or password needs nothing else.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ft_transcendence.settings")

import django

django.setup()

from ft_transcendence.rights import set_rights
from ft_transcendence.services import SERVICES, get_password_variable

if __name__ == "__main__":
    set_rights({name: os.environ[get_password_variable(name)] for name in SERVICES})
