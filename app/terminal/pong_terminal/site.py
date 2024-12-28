"""The site a player is signed in to: its API, and the tokens that prove who they are."""

from __future__ import annotations

import http.client
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urlsplit

LOCAL_SITE = "https://localhost"
# The server of https://ft-transcendence-pong.onrender.com, which the website calls as well.
LIVE_SITE = "https://ft-transcendence-api-hmpz.onrender.com"

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
AGENT = "PongTerminal/1.0"
# A free server that sleeps needs a minute to wake up.
SECONDS_TO_ANSWER = 100


class SiteError(Exception):
    """Something the player should read. `status` is 0 when the server can't be reached."""

    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status


class SignInNeeded(SiteError):
    pass


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """The API never redirects, and a token must not follow one to another site."""

    def redirect_request(self, *args, **kwargs):
        return None


def first_message(data):
    """The API's errors come as a text, a list, or either of them for each field."""
    while isinstance(data, (dict, list)) and data:
        data = data[0] if isinstance(data, list) else next(iter(data.values()))
    return data if isinstance(data, str) and data else None


class SessionFile:
    """Keeps the tokens of each site in the player's home, where only they can read them."""

    def __init__(self, path=None):
        home = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
        self.path = Path(path or Path(home) / "pong-terminal" / "session.json")

    def _read_all(self):
        try:
            sessions = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}
        return sessions if isinstance(sessions, dict) else {}

    def read(self, address):
        tokens = self._read_all().get(address)
        return tokens if isinstance(tokens, dict) else {}

    def write(self, address, tokens):
        """Without tokens, forget the site."""
        sessions = self._read_all()
        sessions.pop(address, None)
        if tokens:
            sessions[address] = tokens
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            # Created with these rights, so that nobody can read it in between.
            draft = self.path.with_suffix(".new")
            draft.unlink(missing_ok=True)
            handle = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(handle, "w") as file:
                json.dump(sessions, file)
            os.replace(draft, self.path)
        except OSError:
            # The player signs in again next time.
            pass


class Site:
    def __init__(self, address, insecure=False, sessions=None):
        if "://" not in address:
            address = f"https://{address}"
        parts = urlsplit(address)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise SiteError(f"{address} is not the address of a site.")
        is_local = parts.hostname in LOCAL_HOSTS
        if parts.scheme == "http" and not is_local:
            raise SiteError("Passwords only travel over https. Use an https address.")
        self.address = f"{parts.scheme}://{parts.netloc}"
        self.tls = ssl.create_default_context()
        if insecure or is_local:
            # A local copy signs its own certificate.
            self.tls.check_hostname = False
            self.tls.verify_mode = ssl.CERT_NONE
        self.sessions = sessions or SessionFile()
        self.tokens = self.sessions.read(self.address)
        self.opener = urllib.request.build_opener(
            NoRedirects, urllib.request.HTTPSHandler(context=self.tls)
        )

    # ---- Requests ----

    def call(self, method, path, body=None):
        """Call the API as the signed-in player."""
        try:
            return self._send(method, path, body, self.tokens.get("access"))
        except SiteError as error:
            if error.status != 401:
                raise
        self.refresh()
        return self._send(method, path, body, self.tokens["access"])

    def _send(self, method, path, body=None, token=None):
        headers = {"User-Agent": AGENT, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(
            f"{self.address}/api/{path}", data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(request, timeout=SECONDS_TO_ANSWER) as response:
                return self._decode(response.read())
        except urllib.error.HTTPError as error:
            answer = first_message(self._decode(error.read()))
            # 503 says that too many matches are running. Other failures say nothing useful.
            if error.code >= 500 and not (error.code == 503 and answer):
                answer = "The server has a problem. Try again in a moment."
            raise SiteError(answer or f"The server answered {error.code}.", error.code) from None
        except (OSError, http.client.HTTPException) as error:
            raise SiteError(self._explain(error)) from None

    @staticmethod
    def _decode(content):
        try:
            return json.loads(content)
        except ValueError:
            return None

    def _explain(self, error):
        reason = getattr(error, "reason", error)
        if isinstance(reason, ssl.SSLCertVerificationError):
            hint = "If this is your own copy of the site, add --insecure."
            if sys.platform == "darwin":
                hint += " Otherwise run Install Certificates.command from your Python folder."
            return f"The certificate of {self.address} can't be trusted. {hint}"
        if isinstance(reason, TimeoutError):
            return f"{self.address} takes too long to answer."
        return f"{self.address} can't be reached. Is the site running?"

    def wait_until_awake(self):
        self._send("GET", "health")

    def socket_address(self, path, **parameters):
        """Of a WebSocket. Parameters without a value are left out."""
        query = {key: value for key, value in parameters.items() if value is not None}
        host = self.address.replace("http", "ws", 1)
        return f"{host}/ws/{path}?{urlencode({'token': self.tokens.get('access'), **query})}"

    # ---- Signing in ----

    def sign_in(self, email, password):
        """Returns the proof that `confirm` needs with a 2FA code, or None if that was all."""
        answer = self._send("POST", "sign-in", {"email": email, "password": password})
        if "two_fa_token" in answer:
            return answer["two_fa_token"]
        self._keep(answer)
        return None

    def confirm(self, proof, code):
        self._keep(self._send("POST", "two-fa", {"two_fa_token": proof, "otp": code}))

    def refresh(self):
        """Get a new access token, which lasts a day."""
        refresh = self.tokens.get("refresh")
        try:
            if not refresh:
                raise SiteError("", 401)
            answer = self._send("POST", "refresh", {"refresh": refresh})
        except SiteError as error:
            if error.status in (400, 401):
                self._keep({})
                raise SignInNeeded("Your session has ended. Sign in again.", 401) from None
            raise
        self._keep({"refresh": refresh, **answer})

    def sign_out(self):
        """The server forgets the session too, if it can be reached."""
        try:
            self._send("POST", "sign-out", {"refresh": self.tokens.get("refresh")})
        except SiteError:
            pass
        self._keep({})

    def _keep(self, answer):
        self.tokens = {key: answer[key] for key in ("access", "refresh") if key in answer}
        self.sessions.write(self.address, self.tokens)
