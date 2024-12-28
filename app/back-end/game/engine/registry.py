"""The live matches of this server, and how players find one.

There is no `await` between looking for a match and changing it, so two players who arrive together
always meet.
"""

import asyncio
import contextvars
import os
import random

from asgiref.sync import async_to_sync

from hockey.live import HockeyMatch
from hockey.rules import Hockey

from .arsenal import ARENAS
from .computer import LEVELS
from .four import Four
from .four_live import FourMatch
from .live import LiveMatch
from .pong import Pong

GAMES = {game.name: game for game in (Pong, Four, Hockey)}
# Matches of other games are a plain LiveMatch.
MATCH_CLASSES = {"four": FourMatch, "hockey": HockeyMatch}

# An invitation that nobody waits for is forgotten after this long.
INVITATION_SECONDS = 600
# How many finished matches the API can still show in full.
KEPT_RESULTS = 200
# With this many matches running, no new practice starts, so that the others stay smooth. The
# default suits a tenth of a processor. Measure other servers with tools/scripts/load_test.py.
MATCH_LIMIT = int(os.environ.get("MATCH_LIMIT") or 10)

matches = {}
results = {}


def pick_arena(style):
    """For a match whose players leave it to chance."""
    # The court has no rule, which is what the classic style is about.
    return "court" if style == "classic" else random.choice([*ARENAS.keys() - {"court"}])


def add(mode, ball_speed, game="pong", arena=None, style="arcade"):
    rules = GAMES[game](ball_speed, arena=arena or pick_arena(style), style=style)
    match = MATCH_CLASSES.get(game, LiveMatch)(rules, mode, on_end=_retire, on_refusal=_requeue)
    matches[match.id] = match
    return match


def _retire(match):
    if matches.pop(match.id, None) and match.game.winner:
        results[match.id] = match.describe()
        while len(results) > KEPT_RESULTS:
            del results[next(iter(results))]


def forget_player(user_id, name, is_deleted=False):
    """Take the player's name and picture out of the finished matches."""
    for result in results.values():
        for player in result["players"]:
            if player["user_id"] == user_id:
                player.update(name=name, image_url=None)
                if is_deleted:
                    player["user_id"] = None


def _forget_abandoned():
    for match in list(matches.values()):
        if match.status != "waiting" or match.mode == "tournament":
            continue
        if isinstance(match, FourMatch):
            match.drop_absent()
        is_new_invitation = (
            match.mode == "private"
            and not match.seats
            and match.now() - match.created_at < INVITATION_SECONDS
        )
        if match.everyone_is_away() and not is_new_invitation:
            match.stop()


def find_online(
    user, ball_speed, connection=None, game="pong", arena=None, style="arcade", character=None
):
    """Return to the player's running match, join one that waits, or open a new one.

    Only players who want the same style meet. The arena is up to the one who came first.
    """
    _forget_abandoned()
    online = [
        match
        for match in matches.values()
        if match.mode == "online" and match.game.name == game
    ]
    for match in online:
        if match.holds(user.id):
            return match, "reconnected"
    for match in online:
        if match.status == "waiting" and not match.is_full and match.style == style:
            match.choose(match.add_user(user, connection), character)
            return match, "joined"
    match = add("online", ball_speed, game, arena, style)
    match.choose(match.add_user(user, connection), character)
    return match, "created"


async def _requeue(match, accepted):
    """Somebody didn't accept the match. Whoever did goes on looking for an opponent."""
    moves = []
    for seat in accepted:
        connection = seat.connection
        found, _ = find_online(
            seat.user,
            match.game.ball_speed,
            connection,
            match.game.name,
            match.arena,
            match.style,
            seat.character,
        )
        if connection:
            connection.match = found
        else:
            found.touch(seat.user_id)
        moves.append((seat, found))
    for seat in match.seats:
        if seat not in accepted and seat.connection:
            seat.connection.match = None
            if seat.number not in match.lobby.declined:
                await match.send_to(seat, {"action": "missed"})
    for seat, found in moves:
        await match.send_to(seat, {"action": "requeued"})
        await found.welcome(seat.user_id)
        found.launch()


async def ask_rematch(match, user_id):
    """Play again once every player of a finished match wants to."""
    if match.mode not in ("online", "private") or not match.game.winner:
        return
    match.rematch_seats |= {seat.number for seat in match.seats_of(user_id)}
    players = match.rematch_voters()
    if not players or any(seat.number not in match.rematch_seats for seat in players):
        await tell_rematch(match)
        return
    match.rematch_seats = set()
    again = add(
        match.mode, match.game.ball_speed, match.game.name, match.arena, match.style
    )
    again.guests = match.guests
    again.is_agreed = True
    for seat in players:
        again.add_user(seat.user, seat.connection).character = seat.character
        if seat.connection:
            seat.connection.match = again
    for seat in again.seats:
        await again.welcome(seat.user_id)
    if match.game.name == "four":
        again.add_computers()
    again.launch()


async def tell_rematch(match):
    """Who wants to play again, and whether everyone is still there to do so."""
    await match.send(
        {
            "action": "rematch",
            "seats": sorted(match.rematch_seats),
            "is_possible": bool(match.rematch_voters()),
        }
    )


def add_private(user, friend, ball_speed, game="pong", arena=None, style="arcade"):
    _forget_abandoned()
    match = add("private", ball_speed, game, arena, style)
    match.guests = (user.id, friend.id)
    return match


def join_private(match_id, user, connection=None, character=None):
    match = matches.get(match_id)
    if match is None or match.mode != "private" or user.id not in match.guests:
        return None, None
    if match.seats_of(user.id):
        return match, "reconnected"
    match.choose(match.add_user(user, connection), character)
    return match, "joined"


def add_party(users, *, ball_speed, arena=None, style="arcade"):
    """Open a match for four, which only these one to four people may join.

    Its page is /game/four?room=<id of the match>. It starts when all of them are there, or without
    those who don't come in time. Computers take the empty seats. Returns None when the server is
    full.
    """
    _forget_abandoned()
    if _is_busy():
        return None
    match = add("private", ball_speed, "four", arena, style)
    match.guests = tuple(user.id for user in users)
    match.task = asyncio.ensure_future(match.wait_for_guests())
    return match


def count_running():
    # Players who still wait for an opponent cost nothing.
    return sum(match.is_practice or match.status != "waiting" for match in matches.values())


def _is_busy():
    return count_running() >= MATCH_LIMIT


def add_practice(
    user,
    mode,
    level="medium",
    ball_speed=0.1,
    names=("", ""),
    arena=None,
    style="arcade",
    characters=(None, None),
    game="pong",
):
    """Against the computer, or between friends at one keyboard. Everyone has one at a time.

    Returns None when the server is full.
    """
    _forget_abandoned()
    for match in list(matches.values()):
        if match.is_practice and match.seats_of(user.id):
            match.stop()
            matches.pop(match.id, None)
    if _is_busy():
        return None
    if game == "four":
        match = add(mode, LEVELS[level]["ball_speed"], game, arena, style)
        match.level = level
        match.add_user(user)
        match.add_computers()
    elif mode == "computer":
        match = add(mode, LEVELS[level]["ball_speed"], game, arena, style)
        match.add_user(user)
        match.add_seat("Computer", computer=level)
    else:
        match = add(mode, ball_speed, arena=arena, style=style)
        match.add_seat(names[0] or user.username, user=user)
        match.add_seat(names[1] or "Guest")
    for seat, character in zip(match.seats, characters):
        match.choose(seat, character)
    return match


async def _call(function, *args):
    result = function(*args)
    return await result if hasattr(result, "__await__") else result


async def _call_apart(function, *args):
    # A match that starts here goes on after the request. In the request's own context it would keep
    # using the request's thread for the database, which is gone when the match has to be saved.
    return await asyncio.create_task(_call(function, *args), context=contextvars.Context())


def on_event_loop(function, *args):
    """Run a function where the matches live. For views, which run in threads."""
    return async_to_sync(_call_apart)(function, *args)
