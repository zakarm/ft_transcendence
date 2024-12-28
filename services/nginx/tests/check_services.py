"""Use a running copy of the site as two players would, for what takes several services of the back end.

    python3 services/nginx/tests/check_services.py [https://localhost]

It creates two players and deletes them at the end. It needs only Python, and takes half a minute.
The site's certificate is not checked, because a local copy signs its own.
"""

import asyncio
import http.client
import json
import ssl
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app" / "terminal"))

from pong_terminal.websocket import WebSocket

SITE = urlsplit(sys.argv[1] if len(sys.argv) > 1 else "https://localhost")
PASSWORD = "Some-passw0rd"
ANY_CERTIFICATE = ssl._create_unverified_context()


def fail(about, details=""):
    sys.exit(f"FAILED  {about}: {details}")


def check(about, passed, details=""):
    if not passed:
        fail(about, details)
    print(f"ok      {about}")


class Player:
    @classmethod
    async def create(cls):
        self = cls()
        self.name = "svc" + uuid.uuid4().hex[:8]
        self.proof = {"username": self.name, "current_password": PASSWORD}
        self.headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        answer = await self.send("POST", "sign-up", {
            "email": f"{self.name}@example.com", "username": self.name, "display_name": self.name,
            "first_name": "Check", "last_name": "Services", "password": PASSWORD,
        }, 201)
        self.access = answer["access"]
        self.headers["Authorization"] = f"Bearer {self.access}"
        self.pages = await self.open("user_data")
        return self

    async def send(self, method, path, data=None, status=200):
        return await asyncio.to_thread(self._send, method, path, data, status)

    def _send(self, method, path, data, status):
        connection = http.client.HTTPSConnection(
            SITE.hostname, SITE.port or 443, timeout=30, context=ANY_CERTIFICATE
        )
        try:
            connection.request(
                method, f"/api/{path}", json.dumps(data) if data else None,
                {**self.headers, "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            text = response.read().decode()
        finally:
            connection.close()
        if response.status != status:
            fail(f"{method} {path}", f"{response.status} {text[:300]}")
        return json.loads(text) if text else None

    async def open(self, path):
        return await WebSocket.connect(
            f"wss://{SITE.netloc}/ws/{path}?token={self.access}", ANY_CERTIFICATE,
            {"User-Agent": "Mozilla/5.0"},
        )


async def expect(about, socket, **values):
    """Wait for a message with these values. Others that arrive before it are skipped."""

    async def find():
        while (text := await socket.receive()) is not None:
            message = json.loads(text)
            if all(message.get(name) == value for name, value in values.items()):
                return True

    try:
        check(about, await asyncio.wait_for(find(), 10), "the connection was closed")
    except asyncio.TimeoutError:
        fail(about, f"no message with {values}")


async def main():
    alice, bob = await Player.create(), await Player.create()

    await alice.send("PUT", "game-settings", {"ball_color": "#00ff00", "quote": "Hello"})
    settings = await alice.send("GET", "game-settings")
    check("accounts saves the table in games", settings["ball_color"] == "#00ff00", settings)

    await alice.send("POST", "friends-add", {"username": bob.name})
    await expect("social announces a friend request", bob.pages, title="Friend request")
    await bob.send("POST", "friends-accept", {"username": alice.name})
    await expect("and that it was accepted", alice.pages, title="Friend request accepted")
    writer, reader = await alice.open("chat/lobby"), await bob.open("chat/lobby")
    writer.send(json.dumps({"message": "good luck", "receiver": bob.name}))
    await expect("social delivers a message", reader, message="good luck", sender=alice.name)

    match = await alice.send(
        "POST", "matches", {"mode": "private", "opponent": bob.name, "style": "classic"}, 201
    )
    await expect("games invites through social", bob.pages, title="Game Invite")
    address = f"matches/{match['id']}"
    await bob.send("POST", f"{address}/join")
    while (await alice.send("GET", address))["status"] != "playing":
        await asyncio.sleep(0.5)
    await bob.send("POST", "account/delete", bob.proof, 409)
    check("accounts asks games whether the player is in a match", True)
    await bob.send("DELETE", address, status=204)
    await expect(
        "games announces an achievement through social", alice.pages,
        title="Achievement unlocked", message="First blood",
    )

    career = await alice.send("GET", "career/me/matches")
    check("statistics knows the match", len(career["matches"]) == 1, career)
    for path in ("statistics", "statistics/me", "statistics/platform", "career/me"):
        await alice.send("GET", path)

    export = await bob.send("POST", "account/export", bob.proof)
    empty = [part for part in ("matches", "messages", "rank_history", "friends") if not export[part]]
    check("the download has a part from every service", not empty, empty)
    await bob.send("POST", "account/delete", bob.proof)
    for path in ("friends", "messages", "notifications", "career/me/matches", "leaderboard"):
        answer = json.dumps(await alice.send("GET", path))
        check(f"a deleted player is gone from {path}", bob.name not in answer, answer[:300])
    await alice.send("POST", "account/delete", alice.proof)
    for socket in (alice.pages, bob.pages, writer, reader):
        socket.close()
    print("All checks passed")


asyncio.run(main())
