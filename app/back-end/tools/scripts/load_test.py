"""Measure how many matches a server can run at once.

Start the back end on this computer first, with MATCH_LIMIT=1000 so that it refuses no match. Then,
with the same environment variables:

    pip install websockets
    python tools/scripts/load_test.py --matches 1 10 20 --pid <process id of the server>

Every match is played against the computer over its own WebSocket. For each number of matches, it
prints the server's processor use and how late the updates arrive. A steady server sends an update
every 33 ms. The script adds players called load_test_1, load_test_2 and so on, and removes them at
the end, so never point it at the live site's database.
"""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ft_transcendence.settings")

import django

django.setup()

import requests
import websockets
from rest_framework_simplejwt.tokens import AccessToken

from authentication.models import User
from game.models import GameTable, Match


def processor_seconds(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def add_players(count):
    players = [
        User.objects.create_user(
            email=f"load_test_{number}@example.com",
            username=f"load_test_{number}",
            display_name=f"load_test_{number}",
        )
        for number in range(1, count + 1)
    ]
    return [str(AccessToken.for_user(player)) for player in players]


def remove_players():
    players = User.objects.filter(username__startswith="load_test_")
    Match.objects.filter(players__user__in=players).delete()
    GameTable.objects.filter(user__in=players).delete()
    players.delete()


async def play(address, token, gaps, until):
    """Play against the computer until the time is over, and note the time between updates."""

    def create():
        return requests.post(
            f"http://{address}/api/matches",
            json={"mode": "computer", "level": "hard"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=60,
        ).json()["id"]

    while time.monotonic() < until:
        match_id = await asyncio.to_thread(create)
        url = f"ws://{address}/ws/pingpong/match/{match_id}/?token={token}"
        async with websockets.connect(url, open_timeout=60) as socket:
            last, moves = None, 0
            async for text in socket:
                now = time.monotonic()
                message = json.loads(text)["message"]
                if message["action"] == "end_game" or now > until:
                    break
                if message["action"] != "update":
                    last = None
                    continue
                if last:
                    gaps.append((now, now - last))
                last = now
                moves += 1
                if moves % 10 == 0:
                    # Follow the ball, so that the match goes on.
                    distance = message["ball_position_z"] - message["paddles"][1]
                    speed = 0.1 if distance > 0 else -0.1
                    await socket.send(json.dumps({"action": "paddle_move", "speed": speed}))


async def measure(address, pid, tokens, seconds):
    warm_up = 8
    start = time.monotonic() + warm_up
    gaps = []
    players = [
        asyncio.ensure_future(play(address, token, gaps, start + seconds)) for token in tokens
    ]
    await asyncio.sleep(warm_up)
    before = processor_seconds(pid)
    await asyncio.sleep(seconds)
    used = (processor_seconds(pid) - before) / seconds
    for result in await asyncio.gather(*players, return_exceptions=True):
        if isinstance(result, Exception):
            print("A match failed:", repr(result))
    late = sorted(gap for at, gap in gaps if at > start)
    if not late:
        print(f"{len(tokens):4} matches  no updates arrived")
        return
    rate = len(late) / seconds / len(tokens)
    print(
        f"{len(tokens):4} matches  {used:6.1%} of a processor  {rate:5.1f} updates/s each  "
        f"gap: middle {late[len(late) // 2] * 1000:.0f} ms, "
        f"slowest 1% {late[int(len(late) * 0.99)] * 1000:.0f} ms"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--address", default="localhost:8000")
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--matches", type=int, nargs="+", default=[1, 10, 20])
    parser.add_argument("--seconds", type=int, default=15)
    options = parser.parse_args()
    if not options.address.startswith(("localhost", "127.0.0.1")):
        parser.error("Only test a server on this computer.")
    remove_players()
    try:
        tokens = add_players(max(options.matches))
        for count in options.matches:
            asyncio.run(
                measure(options.address, options.pid, tokens[:count], options.seconds)
            )
    finally:
        remove_players()


if __name__ == "__main__":
    main()
