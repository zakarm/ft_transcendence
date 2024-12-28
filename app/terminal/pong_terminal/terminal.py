"""The terminal itself: keys and the mouse come in, and a canvas goes out.

Most terminals only say that a key was pressed. Those that know the keyboard protocol of kitty
(https://sw.kovidgoyal.net/kitty/keyboard-protocol/) also say when it is released, which makes a
paddle as easy to stop as in a browser.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import shutil
import signal
import sys
import threading
import time
from dataclasses import dataclass

from .screen import Palette

IS_WINDOWS = os.name == "nt"
if IS_WINDOWS:
    import ctypes
    import msvcrt
else:
    import termios
    import tty

# A second screen without a cursor, where long lines don't wrap.
OPEN = "\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J"
CLOSE = "\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l"
# Ask for every key as a code, with its release. Then ask if that worked.
KEYS_ON, KEYS_OFF = "\x1b[>11u\x1b[?u", "\x1b[<u"
MOUSE_ON, MOUSE_OFF = "\x1b[?1003h\x1b[?1006h", "\x1b[?1006l\x1b[?1003l"
# Show a frame at once, in terminals that can.
FRAME_START, FRAME_END = "\x1b[?2026h", "\x1b[?2026l"

# After this long, an escape character is the Escape key and not the start of a code.
SECONDS_FOR_ESCAPE = 0.05


@dataclass(frozen=True)
class Key:
    name: str
    is_release: bool = False
    is_repeat: bool = False


@dataclass(frozen=True)
class Mouse:
    column: int
    row: int
    is_click: bool = False


@dataclass(frozen=True)
class ReportsReleases:
    """The terminal will say when a key is released."""


SEQUENCE = re.compile(r"\x1b(?:\[([<?>]?)([\d;:]*)([A-Za-z~])|O([A-Z]))")
UNFINISHED = re.compile(r"\x1b(?:\[[<?>]?[\d;:]*|O)?$")
LETTERS = {"A": "up", "B": "down", "C": "right", "D": "left", "M": "enter"}
CODES = {
    3: "quit", 8: "backspace", 9: "tab", 10: "enter", 13: "enter", 27: "escape", 32: "space",
    127: "backspace", 57414: "enter", 57417: "left", 57418: "right", 57419: "up", 57420: "down",
}  # fmt: skip
CONTROL = 4


class Decoder:
    """Turns what a terminal sends into keys and mouse moves."""

    def __init__(self):
        self.rest = ""

    def feed(self, text):
        self.rest += text
        events = []
        while self.rest:
            if self.rest[0] == "\x1b":
                found = SEQUENCE.match(self.rest)
                if not found:
                    if UNFINISHED.match(self.rest):
                        break
                    # Escape, then something else.
                    events.append(Key("escape"))
                    self.rest = self.rest[1:]
                    continue
                self.rest = self.rest[found.end() :]
                event = self._sequence(*found.groups())
            else:
                event = self._character(ord(self.rest[0]))
                self.rest = self.rest[1:]
            if event:
                events.append(event)
        return events

    def flush(self):
        """Nothing followed, so an escape character was the key."""
        is_key, self.rest = self.rest.startswith("\x1b"), ""
        return [Key("escape")] if is_key else []

    @staticmethod
    def _character(code, modifiers=0, action=1):
        name = CODES.get(code)
        if name is None:
            if code < 32 or 57344 <= code <= 63743:
                return None
            name = chr(code).lower()
        if modifiers & CONTROL:
            if name not in "cd":
                return None
            name = "quit"
        return Key(name, is_release=action == 3, is_repeat=action == 2)

    def _sequence(self, mark, numbers, end, letter):
        if letter:
            name = LETTERS.get(letter)
            return Key(name) if name else None
        fields = [part.split(":") for part in numbers.split(";")]

        def number(field, part=0, default=0):
            try:
                return int(fields[field][part])
            except (IndexError, ValueError):
                return default

        if mark == "<" and end in "Mm":
            button = number(0)
            # 32 is a move, and 64 the wheel.
            is_click = end == "M" and not button & 0b1100000 and button & 3 == 0
            return None if button & 64 else Mouse(number(1) - 1, number(2) - 1, is_click)
        if mark == "?" and end == "u":
            return ReportsReleases() if number(0) & 2 else None
        if mark:
            return None
        modifiers, action = number(1, default=1) - 1, number(1, 1, default=1)
        if end == "u":
            return self._character(number(0), modifiers, action)
        if end in "ABCD":
            return Key(LETTERS[end], is_release=action == 3, is_repeat=action == 2)
        return None


class Terminal:
    """Use it with `with`, so that the player always gets their terminal back."""

    def __init__(self, palette=None):
        self.palette = palette or Palette()
        self.events = asyncio.Queue()
        self.reports_releases = False
        self._decoder = Decoder()
        self._shown = []
        self._size = None
        self._flush = None
        self._has_mouse = False

    # ---- Coming and going ----

    def __enter__(self):
        self._loop = asyncio.get_running_loop()
        self._is_open = True
        if IS_WINDOWS:
            self._enter_windows()
        else:
            self._handle = sys.stdin.fileno()
            self._before = termios.tcgetattr(self._handle)
            tty.setraw(self._handle, termios.TCSANOW)
            self._loop.add_reader(self._handle, self._read)
            for name in ("SIGTERM", "SIGHUP"):
                self._loop.add_signal_handler(
                    getattr(signal, name), self.events.put_nowait, Key("quit")
                )
        self.write(OPEN + KEYS_ON)
        return self

    def __exit__(self, *details):
        self._is_open = False
        with contextlib.suppress(OSError):
            self.write((MOUSE_OFF if self._has_mouse else "") + KEYS_OFF + CLOSE)
        if IS_WINDOWS:
            for handle, mode in self._modes:
                ctypes.windll.kernel32.SetConsoleMode(handle, mode)
        else:
            self._loop.remove_reader(self._handle)
            for name in ("SIGTERM", "SIGHUP"):
                self._loop.remove_signal_handler(getattr(signal, name))
            # Also throws away keys that nobody read, so that they don't land in the shell.
            termios.tcsetattr(self._handle, termios.TCSAFLUSH, self._before)

    def _enter_windows(self):
        kernel = ctypes.windll.kernel32
        self._modes = []
        for number, flags in ((-10, 0x0200), (-11, 0x0004)):
            # Both sides talk in the codes that other systems use.
            handle, mode = kernel.GetStdHandle(number), ctypes.c_ulong()
            kernel.GetConsoleMode(handle, ctypes.byref(mode))
            self._modes.append((handle, mode.value))
            wanted = mode.value | flags
            if number == -10:
                # Keys arrive at once, without an echo, and Ctrl+C is a key.
                wanted &= ~0x0007
            kernel.SetConsoleMode(handle, wanted)
        threading.Thread(target=self._read_windows, daemon=True).start()

    # ---- Input ----

    def _read(self):
        try:
            data = os.read(self._handle, 4096)
        except OSError:
            data = b""
        if data:
            self._take(data.decode(errors="ignore"))
        else:
            self._loop.remove_reader(self._handle)
            self.events.put_nowait(Key("quit"))

    def _read_windows(self):
        while self._is_open:
            if msvcrt.kbhit():
                self._loop.call_soon_threadsafe(self._take, msvcrt.getwch())
            else:
                time.sleep(0.005)

    def _take(self, text):
        if self._flush:
            self._flush.cancel()
            self._flush = None
        self._announce(self._decoder.feed(text))
        if self._decoder.rest:
            self._flush = self._loop.call_later(
                SECONDS_FOR_ESCAPE, lambda: self._announce(self._decoder.flush())
            )

    def _announce(self, events):
        for event in events:
            if isinstance(event, ReportsReleases):
                self.reports_releases = True
            else:
                self.events.put_nowait(event)

    def pending(self):
        """The events since the last call."""
        events = []
        while not self.events.empty():
            events.append(self.events.get_nowait())
        return events

    # ---- Output ----

    @property
    def size(self):
        return shutil.get_terminal_size()

    def write(self, text):
        sys.stdout.write(text)
        sys.stdout.flush()

    def ring(self):
        self.write("\a")

    def follow_mouse(self, wanted):
        if wanted != self._has_mouse:
            self._has_mouse = wanted
            self.write(MOUSE_ON if wanted else MOUSE_OFF)

    def show(self, canvas):
        """Send the rows that changed."""
        size = (canvas.width, canvas.height)
        parts = []
        if size != self._size:
            self._size, self._shown = size, [None] * canvas.height
            parts.append("\x1b[0m\x1b[2J")
        for number, line in enumerate(canvas.lines(self.palette)):
            if line != self._shown[number]:
                self._shown[number] = line
                parts.append(f"\x1b[{number + 1};1H{line}")
        if parts:
            self.write(FRAME_START + "".join(parts) + FRAME_END)
