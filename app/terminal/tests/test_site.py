"""Talks to a small server on this computer that answers like the site."""

import asyncio
import base64
import hashlib
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pong_terminal.app import App
from pong_terminal.site import SessionFile, SignInNeeded, Site, SiteError
from pong_terminal.websocket import GUID, ConnectionLost, WebSocket, mask


class Handler(BaseHTTPRequestHandler):
    def answer(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "http://127.0.0.1:1/steal")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(size)) if size else {}
        path, token = self.path.replace("/api/", ""), self.headers.get("Authorization")
        self.server.calls.append((path, token))
        if path == "sign-in" and body["password"] != "right":
            self.answer(401, {"error": ["Wrong email or password."]})
        elif path == "sign-in" and body["email"] == "careful":
            self.answer(200, {"is_2fa_enabled": "True", "two_fa_token": "proof"})
        elif path == "sign-in":
            self.answer(200, {"access": "old", "refresh": "long"})
        elif path == "two-fa":
            is_right = body == {"two_fa_token": "proof", "otp": "123456"}
            self.answer(200 if is_right else 401, {"access": "new", "refresh": "long"} if is_right
                        else {"error": ["Invalid 2FA code."]})  # fmt: skip
        elif path == "refresh":
            is_right = body["refresh"] == "long"
            self.answer(200 if is_right else 401, {"access": "new"} if is_right else {"detail": "No"})
        elif path == "profile":
            is_right = token == "Bearer new"
            self.answer(200 if is_right else 401, {"username": "amal"})
        elif path == "elsewhere":
            self.answer(302, {})
        else:
            self.answer(500, {"error": ["Something went wrong on the server"]})

    do_POST = do_GET

    def log_message(self, *arguments):
        pass


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.calls = []
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.file = SessionFile(Path(folder.name) / "deep" / "session.json")
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        self.site = Site(self.address, sessions=self.file)

    def test_signing_in_is_remembered(self):
        self.assertIsNone(self.site.sign_in("amal", "right"))
        self.assertEqual(Site(self.address, sessions=self.file).tokens["refresh"], "long")
        if os.name != "nt":
            self.assertEqual(self.file.path.stat().st_mode & 0o777, 0o600)
        self.site.sign_out()
        self.assertEqual(Site(self.address, sessions=self.file).tokens, {})

    def test_a_wrong_password(self):
        with self.assertRaisesRegex(SiteError, "Wrong email or password"):
            self.site.sign_in("amal", "wrong")
        self.assertEqual(self.site.tokens, {})

    def test_a_second_factor(self):
        proof = self.site.sign_in("careful", "right")
        self.assertEqual((proof, self.site.tokens), ("proof", {}))
        with self.assertRaisesRegex(SiteError, "Invalid 2FA code"):
            self.site.confirm(proof, "1")
        self.site.confirm(proof, "123456")
        self.assertEqual(self.site.tokens["access"], "new")

    def test_an_old_token_is_renewed(self):
        self.site.sign_in("amal", "right")
        self.assertEqual(self.site.call("GET", "profile"), {"username": "amal"})
        self.assertEqual(self.file.read(self.address), {"access": "new", "refresh": "long"})

    def test_an_old_session_needs_a_new_sign_in(self):
        self.site.tokens = {"access": "old", "refresh": "old"}
        with self.assertRaises(SignInNeeded):
            self.site.call("GET", "profile")
        self.assertEqual(self.site.tokens, {})

    def test_problems_are_explained(self):
        with self.assertRaisesRegex(SiteError, "The server has a problem"):
            self.site.call("GET", "broken")
        with self.assertRaisesRegex(SiteError, "can't be reached"):
            Site("http://127.0.0.1:1", sessions=self.file).wait_until_awake()

    def test_a_token_never_follows_a_redirect(self):
        self.site.tokens = {"access": "new", "refresh": "long"}
        with self.assertRaises(SiteError) as caught:
            self.site.call("GET", "elsewhere")
        self.assertEqual(caught.exception.status, 302)

    def test_only_safe_addresses(self):
        for address in ("http://example.com", "ftp://localhost", "https://"):
            with self.subTest(address=address), self.assertRaises(SiteError):
                Site(address, sessions=self.file)
        self.assertEqual(Site("example.com/", sessions=self.file).address, "https://example.com")

    def test_certificates_are_checked_unless_the_site_is_local(self):
        self.assertTrue(Site("https://example.com", sessions=self.file).tls.check_hostname)
        self.assertFalse(Site("https://localhost", sessions=self.file).tls.check_hostname)

    def test_a_broken_session_file_is_no_session(self):
        self.file.path.parent.mkdir()
        self.file.path.write_text("{")
        self.assertEqual(self.file.read(self.address), {})

    def test_the_address_of_a_socket(self):
        self.site.tokens = {"access": "a.b"}
        self.assertEqual(
            self.site.socket_address("pingpong/", arena=None, style="classic"),
            self.address.replace("http", "ws") + "/ws/pingpong/?token=a.b&style=classic",
        )


class InvitationTests(unittest.TestCase):
    def test_which_notifications_are_invitations(self):
        room = "0123456789abcdef" * 2
        links = (
            f"https://localhost/game/RemoteMatchGame/?room={room}",
            f"https://localhost/game?party={room}",
            "https://localhost/profile/amal",
            None,
        )
        found = App._read_invitations(
            {
                "notifications": [
                    {"notification_id": number, "action_by": "amal", "link": link}
                    for number, link in enumerate(links)
                ]
            }
        )
        self.assertEqual([invitation["kind"] for invitation in found], ["party", "duel"])
        self.assertEqual({invitation["room"] for invitation in found}, {room})


def server_frame(first, data):
    size = len(data)
    head = bytes([first, size]) if size < 126 else bytes([first, 126]) + size.to_bytes(2, "big")
    return head + data


class WebSocketTests(unittest.IsolatedAsyncioTestCase):
    async def open(self, talk, accept=True):
        async def serve(reader, writer):
            request = (await reader.readuntil(b"\r\n\r\n")).decode()
            key = request.split("Sec-WebSocket-Key: ")[1].split("\r\n")[0]
            proof = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
            writer.write(
                f"HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: {proof}\r\n\r\n".encode()
                if accept
                else b"HTTP/1.1 403 Forbidden\r\n\r\n"
            )
            await talk(reader, writer)
            writer.close()

        server = await asyncio.start_server(serve, "127.0.0.1", 0)
        self.addCleanup(server.close)
        port = server.sockets[0].getsockname()[1]
        return await WebSocket.connect(f"ws://127.0.0.1:{port}/ws/?token=x")

    @staticmethod
    async def read_frame(reader):
        first, second = await reader.readexactly(2)
        size = second & 0x7F
        if size == 126:
            size = int.from_bytes(await reader.readexactly(2), "big")
        key = await reader.readexactly(4)
        return first, mask(await reader.readexactly(size), key)

    async def test_messages_in_both_directions(self):
        heard = []

        async def talk(reader, writer):
            heard.append(await self.read_frame(reader))
            heard.append(await self.read_frame(reader))
            # In two parts, with a ping in between.
            writer.write(server_frame(0x01, "sal".encode()) + server_frame(0x89, b"?"))
            writer.write(server_frame(0x80, "ut é".encode()) + server_frame(0x81, b"x" * 300))
            heard.append(await self.read_frame(reader))
            writer.write(server_frame(0x88, b""))

        socket = await self.open(talk)
        socket.send("hello")
        socket.send("y" * 200)
        self.assertEqual(await socket.receive(), "salut é")
        self.assertEqual(await socket.receive(), "x" * 300)
        self.assertIsNone(await socket.receive())
        self.assertEqual(heard, [(0x81, b"hello"), (0x81, b"y" * 200), (0x8A, b"?")])
        socket.send("nobody hears this")

    async def test_the_time_there_and_back(self):
        async def talk(reader, writer):
            _, data = await self.read_frame(reader)
            await asyncio.sleep(0.2)
            writer.write(server_frame(0x8A, data))

        socket = await self.open(talk)
        socket.ping()
        self.assertIsNone(await socket.receive())
        self.assertGreater(socket.round_trip, 0.08)

    async def test_a_refusal_and_a_dead_server(self):
        async def leave(reader, writer):
            pass

        with self.assertRaises(ConnectionLost):
            await self.open(leave, accept=False)
        with self.assertRaises(ConnectionLost):
            await WebSocket.connect("ws://127.0.0.1:1/")
