"""Secrets that Vault hands to this container, one file for each.

They become environment variables, so the rest of the code doesn't need to know where they come from.
Hosted copies set real environment variables instead, and leave SECRETS_DIR out.
"""

import os
from pathlib import Path


def load_secrets():
    folder = os.environ.get("SECRETS_DIR")
    if not folder:
        return
    # Vault writes a file under a number first, then gives it its name
    files = [file for file in Path(folder).iterdir() if file.name.isidentifier()]
    if not files:
        # Happens for a moment after the computer restarts. Docker then starts this container again.
        raise RuntimeError(f"Vault has not written the secrets to {folder} yet")
    for file in files:
        os.environ[file.name] = file.read_text()
