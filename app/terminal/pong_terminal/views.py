"""Draws every screen. Nothing here remembers or decides anything."""

from __future__ import annotations

from .arsenal import ARENA_COLORS, ARENAS, ATTACKS, CHARACTERS, FULL_ENERGY, ORBS, STYLES, name_of
from .screen import Canvas, Picture, big_number, clean, mix, shorten

RED, WHITE, GREY, DIM, GREEN, GOLD = (
    "#ff4655", "#ece8e1", "#9a9aac", "#5d5d70", "#3ddc97", "#ffd35c",
)  # fmt: skip
GATE = "#f0c35a"
SMALLEST = (60, 18)
LOGO = (
    "█▀█ █▀█ █▄ █ █▀▀",
    "█▀▀ █▄█ █ ▀█ █▄█",
)


def too_small(size):
    width, height = size
    canvas = Canvas(width, height)
    canvas.center(height // 2, "Make this window larger", RED, bold=True)
    canvas.center(height // 2 + 1, f"{SMALLEST[0]} by {SMALLEST[1]} or more", GREY)
    return canvas


def heading(canvas, title, note=None):
    for number, line in enumerate(LOGO):
        canvas.text(4, 1 + number, line, RED, bold=True)
    canvas.text(24, 1, title, WHITE, bold=True)
    if note:
        canvas.text(24, 2, shorten(note, canvas.width - 26), GREY)


def hints(canvas, *pairs):
    """Keys and what they do, on the last row."""
    x = 4
    for key, meaning in pairs:
        x = canvas.text(x, canvas.height - 1, key, WHITE, bold=True)
        x = canvas.text(x + 1, canvas.height - 1, meaning, GREY) + 3


def menu(size, title, note, items, chosen, notice=None, footer=()):
    """Items are a label, an explanation, a value or None, and whether the player can change it."""
    canvas = Canvas(*size)
    heading(canvas, title, note)
    room = canvas.height - 9
    first = max(0, min(chosen - room // 2, len(items) - room))
    for row, (label, _, value, is_setting) in enumerate(items[first : first + room]):
        is_chosen = first + row == chosen
        y = 4 + row
        color = WHITE if is_chosen else GREY
        if is_chosen:
            canvas.text(4, y, "▌", RED)
        end = canvas.text(6, y, shorten(label, 32), color, bold=is_chosen)
        if value is not None:
            is_open = is_chosen and is_setting
            value = f"‹ {value} ›" if is_open else value
            canvas.text(max(end + 2, 20), y, value, RED if is_open else DIM, bold=is_open)
    if items:
        canvas.text(6, canvas.height - 4, shorten(items[chosen][1], canvas.width - 8), GREY)
    if notice:
        canvas.text(6, canvas.height - 3, shorten(notice, canvas.width - 8), GOLD)
    hints(canvas, *footer)
    return canvas


def message(size, title, lines, footer=()):
    canvas = Canvas(*size)
    top = max(1, (canvas.height - len(lines)) // 2 - 2)
    canvas.center(top, title, WHITE, bold=True)
    for number, line in enumerate(lines):
        canvas.center(top + 2 + number, shorten(line, canvas.width - 4), GREY)
    hints(canvas, *footer)
    return canvas


def rally(now):
    """A ball that goes from side to side, while something takes time."""
    width, place = 17, now * 18 % 32
    place = round(place if place <= 16 else 32 - place)
    return "▐" + " " * place + "●" + " " * (width - 1 - place) + "▌"


def match(size, state, now, steering, has_mouse, is_leaving, waited):
    """The screen for where the match is."""
    canvas = Canvas(*size)
    draw = {
        "searching": _searching,
        "found": _found,
        "select": _select,
        "versus": _versus,
        "finished": _finished,
    }.get(state.stage)
    if draw is _searching:
        _searching(canvas, state, now, waited)
    elif draw:
        draw(canvas, state, now)
    else:
        _table(canvas, state, now, steering, has_mouse)
    if is_leaving:
        text = "Leave? Your rival wins the match." if state.is_ranked else "Leave the match?"
        _banner(canvas, text, "Y  leave     N  keep playing")
    return canvas


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


def _searching(canvas, state, now, waited):
    middle = canvas.height // 2
    canvas.center(middle - 3, rally(now), RED)
    if state.mode == "private":
        canvas.center(middle - 1, "Waiting for your friend", WHITE, bold=True)
        canvas.center(middle, "The match starts when both of you are here.", GREY)
    elif state.mode == "online":
        canvas.center(middle - 1, "Finding an opponent", WHITE, bold=True)
        canvas.center(middle, f"{clock(waited)} in the queue", GREY)
        if state.is_requeued:
            note = "Your opponent didn’t accept. You’re back in the queue."
        elif waited > 10:
            note = "Nobody else is looking for a match yet. You can keep waiting."
        else:
            note = ""
        canvas.center(middle + 2, note, GREY)
    else:
        canvas.center(middle - 1, "Setting up the table", WHITE, bold=True)
    hints(canvas, ("Esc", "back"))


def _bar(canvas, y, part, width=30):
    """How much time is left."""
    start = (canvas.width - width) // 2
    full = round(width * max(0, min(1, part)))
    canvas.text(start, y, "━" * full, RED)
    canvas.text(start + full, y, "━" * (width - full), DIM)


def _found(canvas, state, now):
    middle, left = canvas.height // 2, state.seconds_left(now)
    canvas.center(middle - 3, "MATCH FOUND", RED, bold=True)
    _bar(canvas, middle - 1, left / 10)
    if state.has_accepted:
        canvas.center(middle + 1, "Accepted. Waiting for your opponent.", GREY)
    else:
        canvas.center(middle + 1, "Press Enter to accept", WHITE, bold=True)
        hints(canvas, ("Enter", "accept"), ("Esc", "decline"))


def _select(canvas, state, now):
    left = state.seconds_left(now)
    canvas.text(4, 0, "CHOOSE YOUR CHARACTER", WHITE, bold=True)
    canvas.right(canvas.width - 4, 0, f"{left:.0f} s", RED if left < 5 else GREY, bold=True)
    for row, (name, (title, role, _, color)) in enumerate(CHARACTERS.items()):
        is_mine = name == state.me.character
        y = 2 + row
        if is_mine:
            canvas.text(4, y, "▌", color)
        canvas.text(6, y, title, color if is_mine else GREY, bold=is_mine)
        canvas.text(16, y, role, WHITE if is_mine else DIM)
    if state.me.character in CHARACTERS:
        attack, text = ATTACKS[state.me.attack]
        canvas.text(6, 11, attack, CHARACTERS[state.me.character][3], bold=True)
        canvas.text(6, 12, shorten(text, canvas.width - 8), GREY)
    rival = "Your opponent is ready" if state.rival_locked else "Your opponent is choosing"
    canvas.text(6, 14, "Locked in. " * state.has_locked + rival, GREEN if state.has_locked else DIM)
    if not state.has_locked:
        hints(canvas, ("↑↓", "choose"), ("Enter", "lock in"))


def _color_of(player, other):
    known = CHARACTERS.get(player.character)
    return known[3] if known else other


def _versus(canvas, state, now):
    middle = canvas.height // 2
    quarter = canvas.width / 4
    for player, place, color in ((state.me, quarter, RED), (state.rival, quarter * 3, WHITE)):
        width = canvas.width // 2 - 6
        canvas.center(middle - 2, shorten(player.name, width), color, bold=True, middle=place)
        detail = "The computer" if player.level is None else f"Level {int(player.level)}"
        canvas.center(middle - 1, detail, GREY, middle=place)
        if player.character in CHARACTERS:
            title = CHARACTERS[player.character][0]
            canvas.center(middle, title, _color_of(player, color), middle=place)
            canvas.center(middle + 1, name_of(player.attack), DIM, middle=place)
    canvas.center(middle - 1, "VS", WHITE, bold=True)
    name, rule = ARENAS[state.arena]
    rule = STYLES["classic"][1] if state.style == "classic" else rule
    canvas.center(canvas.height - 4, name, ARENA_COLORS[state.arena][1], bold=True)
    canvas.center(canvas.height - 3, shorten(rule, canvas.width - 4), GREY)
    canvas.center(1, "First to 7", GREY)


def _finished(canvas, state, now):
    result, top = state.result, max(1, canvas.height // 2 - 7)
    has_won = result["has_won"]
    canvas.center(top, "VICTORY" if has_won else "DEFEAT", GREEN if has_won else RED, bold=True)
    _score(canvas, state, top + 2)
    summary = result.get("summary") or {}
    facts = []
    if "longest_rally" in summary:
        hits = summary["longest_rally"]
        facts.append(f"Longest rally: {hits} hit{'s' * (hits != 1)}")
    if "seconds" in summary:
        facts.append(f"Time played: {clock(summary['seconds'])}")
    canvas.center(top + 6, "     ".join(facts), GREY)
    if state.reward:
        before, after = int(state.reward["level_before"]), int(state.reward["level_after"])
        text = f"+{state.reward['experience']} XP     Level {after}"
        text += "     Level up!" if after > before else ""
        if state.reward.get("rank_after"):
            text += f"     Rank {state.reward['rank_after']}"
        canvas.center(top + 8, text, GOLD, bold=True)
    elif not state.is_ranked:
        canvas.center(top + 8, "Practice doesn’t change your level or rank.", DIM)
    keys = [("Esc", "menu")]
    if state.is_ranked:
        if not state.rematch["is_possible"]:
            note = f"{state.rival.name} left, so there is no rematch."
        elif state.wants_rematch:
            note = f"Waiting for {state.rival.name}"
        elif state.rival_wants_rematch:
            note = f"{state.rival.name} wants a rematch. Press R to accept."
        else:
            note = ""
        canvas.center(top + 10, shorten(note, canvas.width - 4), WHITE)
        if state.rematch["is_possible"] and not state.wants_rematch:
            keys.insert(0, ("R", "rematch"))
    if state.mode != "private":
        keys.insert(0, ("N", "new match"))
    hints(canvas, *keys)


# ---- The table ----


def _score(canvas, state, y):
    middle = canvas.width // 2
    canvas.picture(middle - 6, y, big_number(state.me.score, RED))
    canvas.picture(middle + 3, y, big_number(state.rival.score, WHITE))
    canvas.text(middle - 1, y + 1, "—", DIM)
    room = middle - 12
    canvas.right(middle - 8, y + 1, shorten(state.me.name, room), RED, bold=True)
    canvas.text(middle + 8, y + 1, shorten(state.rival.name, room), WHITE, bold=True)


def table_place(size):
    """Column and row of the table's corner, and pixels for each unit of the table."""
    width, height = size
    # A row holds two square pixels, and the table is twice as long as it is wide.
    rows = min(height - 7, (width - 2) // 4)
    return (width - 4 * rows) // 2, 4, rows * 2 / 5


def pointed_z(size, row):
    """The place on the table that the mouse points at."""
    _, top, scale = table_place(size)
    return (2 * (row - top) + 1) / scale - 2.5


def _table(canvas, state, now, steering, has_mouse):
    size = (canvas.width, canvas.height)
    left, top, scale = table_place(size)
    background, glow = ARENA_COLORS[state.arena]
    picture = Picture(round(10 * scale), round(5 * scale), background)
    # The player sits on the left, whichever seat is theirs.
    turn = 1 if state.seat == 2 else -1

    def block(x, z, width, depth, color):
        """Something with its middle at x and z, in units of the table."""
        columns, rows = max(1, round(width * scale)), max(1, round(depth * scale))
        column = round((x * turn + 5) * scale - columns / 2)
        picture.fill(column, round((z + 2.5) * scale - rows / 2), columns, rows, color)

    line = mix(background, glow, 0.35)
    for row in range(0, picture.height, 4):
        picture.fill(picture.width // 2 - 1, row, 2, 2, line)
    if state.gate is not None:
        block(0, state.gate, 0.25, 1.2, GATE)
    if state.orb:
        block(state.orb["x"], state.orb["z"], 0.4, 0.4, ORBS[state.orb["kind"]][1])
    mine = steering.place(now) if state.stage == "playing" else state.me.z
    for player, side, z, color in ((state.me, -1, mine, RED), (state.rival, 1, state.rival.z, WHITE)):
        x = side * turn
        if "barrier" in player.effects or "shield" in player.effects:
            block(x * 4.95, 0, 0.1, 5, CHARACTERS["aldric"][3] if "barrier" in player.effects else GOLD)
        block(x * 4.8, z, 0.24, player.length, color)
    ball = state.ball_place(now)
    if ball and state.updates:
        block(*ball, 0.3, 0.3, "#ffffff")

    _score(canvas, state, 0)
    edge = "─" * picture.width
    canvas.text(left, top - 1, edge, glow)
    canvas.picture(left, top, picture)
    canvas.text(left, top + picture.height // 2, edge, glow)
    if state.wind:
        canvas.center(top - 1, " wind ↓ " if state.wind > 0 else " wind ↑ ", glow)

    if state.style == "arcade":
        _powers(canvas, state)
    if state.news and now < state.news_until:
        canvas.center(canvas.height - 1, shorten(state.news, canvas.width - 4), WHITE, bold=True)
    else:
        keys = [("↑↓", "move"), ("Space", "pause"), ("M", f"mouse {'on' if has_mouse else 'off'}")]
        if state.style == "arcade":
            keys.insert(1, ("Enter", "attack"))
        hints(canvas, *keys, ("Esc", "leave"))
    _notice(canvas, state, now)


def _powers(canvas, state):
    y, middle = canvas.height - 2, canvas.width // 2
    for player, is_me in ((state.me, True), (state.rival, False)):
        color = _color_of(player, WHITE)
        pips = "◆" * player.energy + "◇" * (FULL_ENERGY - player.energy)
        # The attack first, then whatever changes the player right now.
        active = [name_of(name) for name in (*player.armed, *player.effects)]
        attack = name_of(player.attack) if player.attack else ""
        color = color if player.is_charged else mix("#000000", color, 0.7)
        text = shorten("  ".join([pips, attack, *active]), middle - 5)
        if is_me:
            canvas.text(4, y, text, color, bold=player.is_charged)
        else:
            canvas.right(canvas.width - 4, y, text, color, bold=player.is_charged)


def _notice(canvas, state, now):
    left = state.seconds_left(now)
    if state.stage == "paused":
        if left is None:
            _banner(canvas, "Paused", "Space  go on")
        else:
            _banner(canvas, "Paused", f"The match goes on in {left:.0f} s")
    elif state.stage == "waiting":
        _banner(canvas, "Reconnecting", f"Waiting {left or 0:.0f} s for a player to come back")
    elif state.stage == "lost":
        _banner(canvas, "Connection lost", "Trying to get back to the match")
    elif state.stage == "playing" and not state.updates:
        _banner(canvas, "Get ready", "First to 7")


def _banner(canvas, title, text):
    middle, width = canvas.height // 2, max(len(title), len(text)) + 6
    start = (canvas.width - width) // 2
    for y in range(middle - 2, middle + 3):
        canvas.text(start, y, " " * width, WHITE, "#0d0d17")
    canvas.center(middle - 1, title, WHITE, "#0d0d17", bold=True)
    canvas.center(middle + 1, clean(text), GREY, "#0d0d17")
