"""The names of arenas, characters, attacks and orbs, as the website shows them.

The server's list is app/back-end/game/engine/arsenal.py, and the website's texts are in
app/front-end/src/text/en.json. A test compares all three.
"""

FULL_ENERGY = 4

STYLES = {
    "arcade": ("Arcade", "Attacks, orbs to catch, and a rule for each arena."),
    "classic": ("Classic", "Plain Pong. No attacks, no orbs, no arena rules."),
}

ARENAS = {
    "court": ("Court", "A plain table in your own colors."),
    "skyline": ("Skyline", "The wind pushes the ball to one side, and turns with every serve."),
    "emberforge": ("Emberforge", "The walls are hot. Every bounce makes the ball faster."),
    "frosthollow": ("Frosthollow", "Paddles slide on the ice. Let go early to stop in time."),
    "tidegate": ("Tidegate", "A gate glides along the middle and sends the ball back."),
}

# Of the table, and of its lines.
ARENA_COLORS = {
    "court": ("#161625", "#ff4655"),
    "skyline": ("#1c1140", "#ff3fb4"),
    "emberforge": ("#2b130d", "#ff7a1c"),
    "frosthollow": ("#1b4260", "#a8ecff"),
    "tidegate": ("#07383a", "#2fe0bd"),
}

# Name, role, attack and color.
CHARACTERS = {
    "lumen": ("Lumen", "Hides the ball", "blind_spot", "#3fe6ee"),
    "brakk": ("Brakk", "Hits hardest", "hammerfall", "#e2b04a"),
    "tamsin": ("Tamsin", "Bends the ball", "sunspin", "#ff8a2b"),
    "nulla": ("Nulla", "Slows rivals", "stasis", "#6d9bff"),
    "aldric": ("Aldric", "Guards the goal", "last_stand", "#ff4a62"),
    "vireo": ("Vireo", "Confuses rivals", "crosswire", "#46f07a"),
    "rusk": ("Rusk", "Tricks rivals", "feint", "#ff6a2e"),
    "oriel": ("Oriel", "Covers the table", "long_reach", "#47c8f0"),
}

ATTACKS = {
    "blind_spot": ("Blind Spot", "Your next return disappears as it crosses the middle."),
    "hammerfall": ("Hammerfall", "Your next return is much faster."),
    "sunspin": ("Sunspin", "Your next return curves away from your rival."),
    "stasis": ("Stasis", "Your rival’s paddle slows to a crawl for a moment."),
    "last_stand": (
        "Last Stand",
        "A barrier behind your paddle stops every goal for 4 seconds.",
    ),
    "crosswire": ("Crosswire", "Your rival’s controls are swapped for a moment."),
    "feint": ("Feint", "Your next return changes direction at the middle."),
    "long_reach": ("Long Reach", "Your paddle grows much longer for 6 seconds."),
}

ORBS = {
    "grow": ("Grow", "#3ddc97"),
    "shrink": ("Shrink", "#b57bff"),
    "slow": ("Slow", "#5cc8ff"),
    "rush": ("Rush", "#ff7a3d"),
    "shield": ("Shield", "#ffd35c"),
}

# What an effect does to the paddle's speed. Below 0, its keys are swapped.
PACES = {"slow": 0.65, "stasis": 0.35, "crossed": -1}

# These effects have the name of the attack they come from.
ATTACK_OF_EFFECT = {"reach": "long_reach", "crossed": "crosswire", "barrier": "last_stand"}


def name_of(power):
    """The name of an attack, an orb or an effect."""
    power = ATTACK_OF_EFFECT.get(power, power)
    known = ORBS.get(power) or ATTACKS.get(power)
    return known[0] if known else power.replace("_", " ").capitalize()
