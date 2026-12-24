import os
import django
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
sys.path.append(str(current_dir / "../../"))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ft_transcendence.settings")
django.setup()

from game.achievements import ACHIEVEMENTS
from game.models import Achievements


def generator():
    print("Creating achievements...")
    for name, details in ACHIEVEMENTS.items():
        _, created = Achievements.objects.get_or_create(
            achievement_name=name, defaults={"achievement_type": details["type"]}
        )
        print(f"    Achievement '{name}' {'created' if created else 'already exists'}.")
    print("Achievements created successfully.")


generator()
