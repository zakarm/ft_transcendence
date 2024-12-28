"""Leads the player from signing in to a match, and back."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import getpass
import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable

from . import views
from .arsenal import ARENAS, CHARACTERS, STYLES
from .match import Match
from .screen import clean
from .site import LIVE_SITE, LOCAL_SITE, Site, SiteError
from .steering import DOWN, UP, Steering
from .terminal import Key, Mouse, Terminal
from .websocket import ConnectionLost, WebSocket

FRAMES_PER_SECOND = 30
SECONDS_BETWEEN_PINGS = 2
# The server waits this long for a player who is gone.
SECONDS_TO_RETURN = 20
SECONDS_BETWEEN_INVITATION_CHECKS = 10

KEYS_UP, KEYS_DOWN = ("up", "w", "z", "k"), ("down", "s", "j")
LEVELS = {
    "easy": ("Easy", "A slow ball, and it often misses."),
    "medium": ("Medium", "The usual speed."),
    "hard": ("Hard", "A fast ball, and few mistakes."),
}
DUEL_LINK = re.compile(r"/game/RemoteMatchGame/?\?room=([0-9a-f]{32})$")
PARTY_LINK = re.compile(r"/game\?party=([0-9a-f]{32})$")
PARTY_PROBLEMS = {
    "closed": "This party is over.",
    "uninvited": "This invitation is not open any more.",
    "full": "This party is full.",
    "removed": "The host removed you from the party.",
}


def in_background(function, *arguments):
    """Like asyncio.to_thread, but a slow server can't keep the program from ending."""
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def finish(method, value):
        if not future.done():
            getattr(future, method)(value)

    def work():
        try:
            answer = "set_result", function(*arguments)
        except Exception as error:
            answer = "set_exception", error
        with contextlib.suppress(RuntimeError):  # The program has ended.
            loop.call_soon_threadsafe(finish, *answer)

    threading.Thread(target=work, daemon=True).start()
    return future


class Quit(Exception):
    pass


class SignedOut(Exception):
    pass


@dataclass
class Item:
    """A line of a menu. `change` makes it a setting for the left and right keys."""

    label: str
    text: str = ""
    value: str | None = None
    change: Callable | None = None


def next_of(options, current, step):
    options = list(options)
    return options[(options.index(current) + step) % len(options)]


class App:
    def __init__(self, site, terminal, player):
        self.site = site
        self.terminal = terminal
        self.player = player
        self.style = "arcade"
        self.arena = self.character = None  # None leaves it to chance.
        self.socket = None

    # ---- Screens in general ----

    async def _event(self, seconds):
        """The next key that was pressed, or None after a while."""
        try:
            event = await asyncio.wait_for(self.terminal.events.get(), seconds)
        except asyncio.TimeoutError:
            return None
        if not isinstance(event, Key) or event.is_release:
            return None
        if event.name == "quit":
            raise Quit
        return event.name

    def _show(self, view, *details):
        size = self.terminal.size
        is_small = size[0] < views.SMALLEST[0] or size[1] < views.SMALLEST[1]
        self.terminal.show(views.too_small(size) if is_small else view(size, *details))

    async def _choose(self, title, note, make_items, refresh=None, chosen=0, back="back"):
        """Returns the number of the item the player opened, or None."""
        while True:
            items = make_items()
            chosen = min(chosen, len(items) - 1)
            footer = [("↑↓", "choose"), ("Enter", "open"), ("Esc", back)]
            if items[chosen].change:
                footer[1] = ("←→", "change")
            lines = [(item.label, item.text, item.value, bool(item.change)) for item in items]
            notice = refresh() if refresh else None
            self._show(views.menu, title, note, lines, chosen, notice, footer)
            key = await self._event(0.5)
            if key in KEYS_UP:
                chosen = (chosen - 1) % len(items)
            elif key in (*KEYS_DOWN, "tab"):
                chosen = (chosen + 1) % len(items)
            elif key in ("left", "right") and items[chosen].change:
                items[chosen].change(-1 if key == "left" else 1)
            elif key in ("enter", "space"):
                if not items[chosen].change:
                    return chosen
                items[chosen].change(1)
            elif key == "escape":
                return None

    async def _tell(self, title, *lines):
        while True:
            self._show(views.message, title, lines, [("Enter", "go on")])
            if await self._event(0.5) in ("enter", "escape", "space"):
                return

    async def _call(self, method, path, body=None):
        """Call the API while the screen stays alive. Escape gives up and returns None."""
        work = in_background(self.site.call, method, path, body)
        started = time.monotonic()
        while not work.done():
            waited = time.monotonic() - started
            if waited > 0.3:
                slow = "The server is waking up. This can take a minute." if waited > 5 else ""
                self._show(views.message, views.rally(waited), ["", slow], [("Esc", "back")])
            if await self._event(0.05) == "escape":
                work.cancel()
                return None
        try:
            return work.result()
        except SiteError as error:
            if error.status == 401:
                raise SignedOut(str(error)) from None
            await self._tell("That didn’t work", str(error))
            return None

    # ---- The menu ----

    async def run(self):
        self.invitations = []
        watcher = asyncio.ensure_future(self._watch_invitations())
        try:
            chosen = 0
            while True:
                chosen = await self._choose(
                    f"Signed in as {clean(self.player['username'])}",
                    f"Level {int(self.player['level'] or 1)}     {self.site.address}",
                    self._main_items,
                    self._notice,
                    chosen,
                    back="quit",
                )
                if chosen is None:
                    raise Quit
                if chosen == 0:
                    await self._play_online()
                elif chosen == 1:
                    await self._challenge()
                elif chosen == 2:
                    await self._answer_invitation()
                elif chosen == 3:
                    await self._practice()
                elif chosen == 7:
                    await in_background(self.site.sign_out)
                    raise SignedOut
                else:
                    raise Quit
        finally:
            watcher.cancel()

    def _main_items(self):
        def setting(name, options):
            def change(step):
                setattr(self, name, next_of(options, getattr(self, name), step))

            return change

        count = len(self.invitations)
        arena, character = ARENAS.get(self.arena), CHARACTERS.get(self.character)
        role = character[1] if character else "You can still choose before an online match."
        return [
            Item("Find an opponent", "Play whoever is looking for a match on the website or here."),
            Item("Challenge a friend", "They get a notification on the website."),
            Item(f"Invitations ({count})", "Matches and parties that friends asked you to."),
            Item("Practice", "Play the computer. It doesn’t change your level."),
            Item("Style", STYLES[self.style][1], STYLES[self.style][0], setting("style", STYLES)),
            Item(
                "Arena",
                arena[1] if arena else "A random one. In a queue, whoever came first decides.",
                arena[0] if arena else "Any",
                setting("arena", [None, *ARENAS]),
            ),
            Item(
                "Character",
                role,
                character[0] if character else "Any",
                setting("character", [None, *CHARACTERS]),
            ),
            Item("Sign out", "The next player signs in with their own account."),
            Item("Quit", "You stay signed in on this computer."),
        ]

    def _notice(self):
        if self.invitations:
            return f"{self.invitations[0]['from']} invited you. Open Invitations to join."
        return None

    async def _watch_invitations(self):
        """Look for new invitations now and then, but not during a match."""
        while True:
            if self.socket is None:
                try:
                    found = self._read_invitations(
                        await in_background(self.site.call, "GET", "notifications")
                    )
                    if len(found) > len(self.invitations):
                        self.terminal.ring()
                    self.invitations = found
                except (SiteError, KeyError, TypeError):
                    # The next call that the player makes shows what is wrong.
                    pass
            await asyncio.sleep(SECONDS_BETWEEN_INVITATION_CHECKS)

    @staticmethod
    def _read_invitations(answer):
        """Matches and parties, the newest first. Other notifications are for the website."""
        found = []
        for notification in answer["notifications"]:
            link = notification.get("link") or ""
            duel, party = DUEL_LINK.search(link), PARTY_LINK.search(link)
            if duel or party:
                found.append(
                    {
                        "id": notification["notification_id"],
                        "from": clean(notification.get("action_by") or "A friend"),
                        "kind": "duel" if duel else "party",
                        "room": (duel or party).group(1),
                    }
                )
        return sorted(found, key=lambda invitation: -invitation["id"])

    # ---- Ways into a match ----

    async def _play_online(self):
        while True:
            wants = {"style": self.style, "arena": self.arena, "character": self.character}
            if await self._play("online", "pingpong/", **wants) != "again":
                return

    async def _challenge(self):
        answer = await self._call("GET", "friends")
        if answer is None:
            return
        friends = [entry["user"] for entry in answer["friends"] if entry["is_accepted"]]
        if not friends:
            await self._tell("No friends yet", "Add them on the website, on the Chat page.")
            return
        friends.sort(key=lambda friend: (not friend["is_online"], friend["username"].lower()))
        items = [
            Item(
                clean(friend["username"]),
                "Open a match and tell them.",
                "online" if friend["is_online"] else "offline",
            )
            for friend in friends
        ]
        chosen = await self._choose("Challenge a friend", None, lambda: items)
        if chosen is None:
            return
        match = await self._call(
            "POST", "matches", self._wishes("private", opponent=friends[chosen]["username"])
        )
        if match:
            await self._play("private", "pingpong/", private="true", room=match["id"])

    def _wishes(self, mode, **more):
        wishes = {"mode": mode, "style": self.style, **more}
        if self.arena:
            wishes["arena"] = self.arena
        if self.character:
            wishes["characters"] = [self.character]
        return wishes

    async def _practice(self):
        items = [Item(*texts) for texts in LEVELS.values()]
        chosen = await self._choose("Practice", None, lambda: items, chosen=1)
        while chosen is not None:
            level = list(LEVELS)[chosen]
            match = await self._call("POST", "matches", self._wishes("computer", level=level))
            if not match:
                return
            if await self._play("computer", f"pingpong/match/{match['id']}/") != "again":
                return

    async def _answer_invitation(self):
        if not self.invitations:
            await self._tell("No invitations", "They show up here when a friend asks you to play.")
            return
        invitations = self.invitations
        items = [
            Item(
                invitation["from"],
                "Join the match." if invitation["kind"] == "duel" else "Join their party.",
                "match" if invitation["kind"] == "duel" else "party",
            )
            for invitation in invitations
        ]
        chosen = await self._choose("Invitations", None, lambda: items)
        if chosen is None:
            return
        invitation = invitations[chosen]
        self.invitations = [other for other in invitations if other is not invitation]
        if invitation["kind"] == "party":
            room = await self._join_party(invitation["room"])
        else:
            # An invitation is used up, whether or not the match is still there.
            await self._call("DELETE", f"notification-delete/{invitation['id']}")
            room = invitation["room"]
        if room:
            await self._play(
                "private", "pingpong/", private="true", room=room, character=self.character
            )

    async def _join_party(self, party_id):
        """Wait in a friend's party until the host starts. Returns the match, or None."""
        url = self.site.socket_address("party/", party=party_id, character=self.character)
        try:
            socket = await WebSocket.connect(url, self.site.tls)
        except ConnectionLost as error:
            await self._tell("That didn’t work", str(error))
            return None
        self.socket = socket
        reading = asyncio.ensure_future(socket.receive())
        names, problem = [], None
        try:
            while problem is None:
                if reading.done():
                    text = reading.result()
                    if text is None:
                        problem = "The connection to the party was lost."
                        break
                    message = json.loads(text)["message"]
                    reading = asyncio.ensure_future(socket.receive())
                    if message["action"] == "party":
                        names = [clean(member["name"]) for member in message["members"]]
                    elif message["action"] == "problem":
                        problem = PARTY_PROBLEMS.get(message["problem"], "You can’t join now.")
                    elif message["action"] == "moved":
                        problem = "You opened the lobby somewhere else."
                    elif message["action"] == "launch":
                        found = DUEL_LINK.search(message["link"])
                        if found:
                            return found.group(1)
                        problem = "The host chose a game that only the website has."
                lines = ["Waiting for the host to start a duel.", "", *names]
                self._show(views.message, "In the party", lines, [("Esc", "leave the party")])
                if await self._event(0.1) == "escape":
                    socket.send(json.dumps({"action": "leave"}))
                    return None
        finally:
            reading.cancel()
            socket.close()
            self.socket = None
        await self._tell("You left the party", problem)
        return None

    # ---- A match ----

    async def _play(self, mode, path, **parameters):
        """Returns "again" if the player wants another match of this kind."""
        self.terminal.pending()
        state = Match(mode)
        connection = asyncio.ensure_future(self._follow(state, path, parameters))
        try:
            answer = await MatchScreen(self, state).run()
        finally:
            connection.cancel()
            self.terminal.follow_mouse(False)
            if self.socket:
                self.socket.close()
                self.socket = None
        if state.reward:
            self.player["level"] = state.reward["level_after"]
        return answer

    async def _follow(self, state, path, parameters):
        """Keep the match connected, and pass on what it says."""
        lost_at = None
        while True:
            try:
                url = self.site.socket_address(path, **parameters)
                self.socket = await WebSocket.connect(url, self.site.tls)
            except ConnectionLost as error:
                if lost_at is None or time.monotonic() - lost_at > SECONDS_TO_RETURN:
                    state.refuse(str(error))
                    return
                await asyncio.sleep(1)
                continue
            while (text := await self.socket.receive()) is not None:
                state.take(text, time.monotonic())
                if state.stage != "lost":
                    lost_at = None
            self.socket = None
            if state.is_running and state.id and state.is_ranked:
                lost_at = lost_at or time.monotonic()
                state.stage = "lost"
                # The way back into this match, and never into another one.
                path, parameters = f"pingpong/match/{state.id}/", {}
                await asyncio.sleep(0.5)
                continue
            if state.stage == "finished":
                state.rematch = {"seats": [], "is_possible": False}
            elif not state.has_ended:
                state.refuse("The connection to the server was lost.")
            return


class MatchScreen:
    """The keys and the drawing of one match."""

    def __init__(self, app, state):
        self.app = app
        self.terminal = app.terminal
        self.state = state
        self.steering = Steering(self._send_speed)
        self.is_leaving = False
        self.has_mouse = False
        self.seen_updates = 0
        self.stage = None
        self.stage_since = time.monotonic()

    def _send(self, **message):
        if self.app.socket:
            self.app.socket.send(json.dumps(message))

    def _send_speed(self, speed):
        if speed:
            self._send(action="paddle_move", speed=round(speed, 4))
        else:
            self._send(action="paddle_stop")

    async def run(self):
        frame, pinged_at = 0, 0
        while True:
            now = time.monotonic()
            self._notice_stage(now)
            for event in self.terminal.pending():
                answer = await self._obey(event, now)
                if answer:
                    return answer
            if self.state.stage in ("missed", "refused"):
                return await self._explain()
            self._steer(now)
            if self.app.socket and now - pinged_at > SECONDS_BETWEEN_PINGS:
                pinged_at = now
                self.app.socket.ping()
            # The paddle is moved more often than the screen is drawn.
            frame += 1
            if frame % 2:
                self.app._show(
                    views.match,
                    self.state,
                    now,
                    self.steering,
                    self.has_mouse,
                    self.is_leaving,
                    now - self.stage_since,
                )
            await asyncio.sleep(max(0, 1 / FRAMES_PER_SECOND / 2 - (time.monotonic() - now)))

    async def _explain(self):
        if self.state.stage == "missed":
            text = "You didn’t accept in time, so you left the queue."
            await self.app._tell("You missed it", text)
        else:
            await self.app._tell("No match", self.state.problem)
        return "menu"

    def _notice_stage(self, now):
        if self.state.stage == self.stage:
            return
        self.stage, self.stage_since = self.state.stage, now
        self.steering.stop()
        if self.stage == "found":
            self.terminal.ring()
        if not self.state.is_running:
            self.is_leaving = False
        self.terminal.follow_mouse(self.has_mouse and self.stage == "playing")

    def _steer(self, now):
        state = self.state
        if self.app.socket:
            self.steering.round_trip = self.app.socket.round_trip
        self.steering.reports_releases = self.terminal.reports_releases
        if state.updates != self.seen_updates:
            self.seen_updates = state.updates
            self.steering.see(state.me.z, state.me.length, state.me.pace, state.ball_at)
        if state.is_served:
            state.is_served = False
            if not self.has_mouse:
                # The paddle is back in the middle, and stays there until the next key.
                self.steering.goal = None
        if state.stage == "playing":
            self.steering.tick(now)

    async def _obey(self, event, now):
        """Do what a key says. Returns an answer when the match should be left."""
        state = self.state
        if isinstance(event, Mouse):
            if state.stage == "playing" and self.has_mouse:
                self.steering.point_at(views.pointed_z(self.terminal.size, event.row))
                if event.is_click:
                    self._send(action="attack")
            return None
        key = event.name
        direction = UP if key in KEYS_UP else DOWN if key in KEYS_DOWN else None
        if direction and state.stage == "playing":
            if event.is_release:
                self.steering.release(direction)
            else:
                self.steering.press(direction, now)
            return None
        if event.is_release or event.is_repeat and not direction:
            return None
        if key == "quit" and (self.is_leaving or not state.is_running):
            raise Quit
        if self.is_leaving:
            if key == "y":
                await self._leave()
                return "menu"
            self.is_leaving = not (key == "n" or key == "escape")
            return None
        if key in ("escape", "quit"):
            if state.is_running:
                self.is_leaving = True
                return None
            if state.stage == "found" and not state.has_accepted:
                self._send(action="decline")
            return "menu"
        if state.stage == "found" and key == "enter":
            self._send(action="accept")
        elif state.stage == "select" and not state.has_locked:
            self._choose(direction, key)
        elif state.stage in ("playing", "paused") and key in ("space", "p"):
            self._send(action="resume" if state.stage == "paused" else "pause")
        elif state.stage == "playing" and key == "enter":
            self._send(action="attack")
        elif state.stage == "playing" and key == "m":
            self.has_mouse = not self.has_mouse
            self.terminal.follow_mouse(self.has_mouse)
        elif state.stage == "finished":
            return self._after(key)
        return None

    def _choose(self, direction, key):
        chosen = self.state.me.character
        if direction or not chosen:
            step = direction or 1
            first = list(CHARACTERS)[0 if step > 0 else -1]
            chosen = next_of(CHARACTERS, chosen, step) if chosen else first
            # The server doesn't repeat a choice, only that somebody is ready.
            self.state.me.character = chosen
            self._send(action="choose", character=chosen)
        elif key == "enter":
            self._send(action="lock")

    def _after(self, key):
        state = self.state
        if key == "n" and state.mode != "private":
            return "again"
        can_ask = state.is_ranked and state.rematch["is_possible"] and not state.wants_rematch
        if key == "r" and can_ask:
            self._send(action="rematch")
        return None

    async def _leave(self):
        """Tell the server, so that the rival doesn't have to wait."""
        if self.state.id:
            try:
                work = in_background(self.app.site.call, "DELETE", f"matches/{self.state.id}")
                await asyncio.wait_for(work, 5)
            except (SiteError, asyncio.TimeoutError):
                pass


# ---- Before the first screen ----


def sign_in(site):
    """Ask for an account, on plain lines."""
    print(f"Sign in to {site.address}")
    print("Did you sign up with 42, Google or GitHub? Set a password")
    print("first, on the website in Settings.\n")
    while True:
        email = input("Email: ").strip()
        password = getpass.getpass("Password: ")
        try:
            proof = site.sign_in(email, password)
            while proof:
                try:
                    site.confirm(proof, input("Code of your authenticator app: ").strip())
                    proof = None
                except SiteError as error:
                    if "expired" in str(error) or error.status != 401:
                        raise
                    print(f"{error}\n")
            return
        except SiteError as error:
            print(f"{error}\n")
            if not error.status:
                raise


def open_session(site):
    """Sign in, unless the player still is. Returns their profile."""
    print("Connecting. A server that was asleep needs a minute.", end="\r", flush=True)
    try:
        site.wait_until_awake()
    finally:
        print("\x1b[2K", end="\r")
    if site.tokens:
        try:
            site.refresh()
            return site.call("GET", "profile")
        except SiteError as error:
            if not site.tokens:
                print(f"{error}\n")
            else:
                raise
    sign_in(site)
    return site.call("GET", "profile")


async def play(site, player):
    with Terminal() as terminal:
        await App(site, terminal, player).run()


def main():
    parser = argparse.ArgumentParser(
        prog="pong.py", description="Play Pong from a terminal, against people in their browser."
    )
    where = parser.add_mutually_exclusive_group()
    where.add_argument(
        "--site",
        default=os.environ.get("PONG_SITE") or LOCAL_SITE,
        help="address of the site (default: PONG_SITE, or %(default)s)",
    )
    where.add_argument(
        "--live", dest="site", action="store_const", const=LIVE_SITE, help="the public site"
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="accept a certificate that the site signed itself. Never needed for localhost",
    )
    options = parser.parse_args()
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("run this in a terminal")
    try:
        site = Site(options.site, options.insecure)
        while True:
            player = open_session(site)
            try:
                asyncio.run(play(site, player))
            except SignedOut as reason:
                print(f"{str(reason) or 'You are signed out.'}\n")
    except SiteError as error:
        sys.exit(str(error))
    except (Quit, KeyboardInterrupt, EOFError):
        print()
