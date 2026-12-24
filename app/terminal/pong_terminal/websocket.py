"""A small WebSocket client (RFC 6455): text messages, and how long a message takes there and back."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import struct
import time
from urllib.parse import urlsplit

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
TEXT, CLOSE, PING, PONG = 0x1, 0x8, 0x9, 0xA
CONTINUATION = 0x0
MAX_MESSAGE = 1 << 20
SECONDS_TO_CONNECT = 30


class ConnectionLost(Exception):
    pass


def mask(data, key):
    if not data:
        return b""
    size = len(data)
    pad = (key * (size // 4 + 1))[:size]
    return (int.from_bytes(data, "big") ^ int.from_bytes(pad, "big")).to_bytes(size, "big")


def frame(kind, data):
    """One message from a client, which has to be masked."""
    size = len(data)
    if size < 126:
        head = struct.pack("!BB", 0x80 | kind, 0x80 | size)
    elif size < 1 << 16:
        head = struct.pack("!BBH", 0x80 | kind, 0x80 | 126, size)
    else:
        head = struct.pack("!BBQ", 0x80 | kind, 0x80 | 127, size)
    key = os.urandom(4)
    return head + key + mask(data, key)


class WebSocket:
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer
        # Seconds there and back, of the last few pings.
        self.round_trip = 0.05
        self._is_closed = False

    @classmethod
    async def connect(cls, url, tls=None, headers=()):
        try:
            return await asyncio.wait_for(cls._connect(url, tls, headers), SECONDS_TO_CONNECT)
        except (OSError, EOFError, asyncio.TimeoutError, asyncio.LimitOverrunError) as error:
            raise ConnectionLost("The server can't be reached.") from error

    @classmethod
    async def _connect(cls, url, tls, headers):
        address = urlsplit(url)
        is_secure = address.scheme == "wss"
        port = address.port or (443 if is_secure else 80)
        reader, writer = await asyncio.open_connection(
            address.hostname, port, ssl=tls if is_secure else None
        )
        key = base64.b64encode(os.urandom(16)).decode()
        path = f"{address.path}?{address.query}" if address.query else address.path
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {address.netloc}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
            *(f"{name}: {value}" for name, value in dict(headers).items()),
        ]
        try:
            writer.write(("\r\n".join(lines) + "\r\n\r\n").encode())
            await writer.drain()
            answer = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
            status, *rest = answer.split("\r\n")
            found = dict(line.lower().split(": ", 1) for line in rest if ": " in line)
            expected = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
            is_right = found.get("sec-websocket-accept") == expected.lower()
            if status.split(" ")[1:2] != ["101"] or not is_right:
                raise ConnectionLost("The server refused the connection.")
        except BaseException:
            writer.close()
            raise
        return cls(reader, writer)

    def send(self, text):
        self._write(TEXT, text.encode())

    def ping(self):
        """The answer updates `round_trip`."""
        self._write(PING, struct.pack("!d", time.monotonic()))

    def close(self):
        if not self._is_closed:
            self._write(CLOSE, struct.pack("!H", 1000))
            self._is_closed = True
            self.writer.close()

    def _write(self, kind, data):
        if not self._is_closed and not self.writer.is_closing():
            self.writer.write(frame(kind, data))

    async def receive(self):
        """The next text message, or None once the connection has ended."""
        parts, size = [], 0
        try:
            while True:
                is_last, kind, data = await self._read_frame()
                if kind == PING:
                    self._write(PONG, data)
                elif kind == PONG:
                    self._measure(data)
                elif kind == CLOSE:
                    self.close()
                    return None
                elif kind in (TEXT, CONTINUATION):
                    parts.append(data)
                    size += len(data)
                    if size > MAX_MESSAGE:
                        raise ConnectionLost("A message is too long.")
                    if is_last:
                        return b"".join(parts).decode(errors="replace")
        except (OSError, EOFError, ConnectionLost):
            self.close()
            return None

    async def _read_frame(self):
        first, second = await self.reader.readexactly(2)
        size = second & 0x7F
        if size == 126:
            (size,) = struct.unpack("!H", await self.reader.readexactly(2))
        elif size == 127:
            (size,) = struct.unpack("!Q", await self.reader.readexactly(8))
        if size > MAX_MESSAGE:
            raise ConnectionLost("A message is too long.")
        key = await self.reader.readexactly(4) if second & 0x80 else None
        data = await self.reader.readexactly(size)
        return bool(first & 0x80), first & 0x0F, mask(data, key) if key else data

    def _measure(self, data):
        if len(data) == 8:
            took = time.monotonic() - struct.unpack("!d", data)[0]
            if 0 <= took < 5:
                self.round_trip += (took - self.round_trip) * 0.4
