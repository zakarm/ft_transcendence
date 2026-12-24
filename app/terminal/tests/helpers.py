import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
# The rules of the real game, which need nothing but Python.
sys.path.insert(0, str(APP / "back-end"))
