"""Everything a player can choose or pick up: arenas, characters with their attacks, and orbs.

The front end's names, texts and colors for these ids are in src/lib/game/arsenal.ts.
"""

from dataclasses import dataclass

STEPS = 60  # In a second.

# "arcade" has attacks, orbs and the arena's rule. "classic" is Pong without them.
STYLES = ("arcade", "classic")


@dataclass(frozen=True)
class Arena:
    """The rule of an arena. Without one it is a plain table."""

    wind: float = 0  # Pushes the ball sideways, at each step.
    wall_heat: float = 1  # What a wall does to the ball's speed.
    grip: float = 0  # How fast a paddle picks up speed. At 0, it does so at once.
    has_gate: bool = False  # A gate glides along the middle line.


ARENAS = {
    "court": Arena(),
    "skyline": Arena(wind=0.0004),
    "emberforge": Arena(wall_heat=1.03),
    "frosthollow": Arena(grip=0.008),
    "tidegate": Arena(has_gate=True),
}


@dataclass(frozen=True)
class Power:
    """What an attack or an orb does. It uses one of the three."""

    own: str = ""  # An effect on the player who uses it.
    rival: str = ""  # An effect on the other player.
    strike: str = ""  # Something the ball does after their next hit.
    seconds: float = 0


@dataclass(frozen=True)
class Effect:
    length: float = 1  # Of the paddle.
    pace: float = 1  # Of the paddle. Below 0, its keys are swapped.


EFFECTS = {
    "grow": Effect(length=1.4),
    "reach": Effect(length=1.8),
    "shrink": Effect(length=0.65),
    "slow": Effect(pace=0.65),
    "stasis": Effect(pace=0.35),
    "crossed": Effect(pace=-1),
    # These two stand behind the paddle. A goal breaks a shield, but not a barrier.
    "shield": Effect(),
    "barrier": Effect(),
}

# How much faster these make the ball, until somebody returns it.
BOOSTS = {"hammerfall": 1.6, "rush": 1.3}

ATTACKS = {
    "blind_spot": Power(strike="blind_spot"),
    "hammerfall": Power(strike="hammerfall"),
    "sunspin": Power(strike="sunspin"),
    "stasis": Power(rival="stasis", seconds=2.5),
    "last_stand": Power(own="barrier", seconds=4),
    "crosswire": Power(rival="crossed", seconds=2.5),
    "feint": Power(strike="feint"),
    "long_reach": Power(own="reach", seconds=6),
}

CHARACTERS = {
    "lumen": "blind_spot",
    "brakk": "hammerfall",
    "tamsin": "sunspin",
    "nulla": "stasis",
    "aldric": "last_stand",
    "vireo": "crosswire",
    "rusk": "feint",
    "oriel": "long_reach",
}

# A return gives one energy, and so does a goal of the rival. An attack takes all of it.
FULL_ENERGY = 4

ORBS = {
    "grow": Power(own="grow", seconds=8),
    "shrink": Power(rival="shrink", seconds=8),
    "slow": Power(rival="slow", seconds=6),
    "rush": Power(strike="rush"),
    "shield": Power(own="shield", seconds=12),
}
