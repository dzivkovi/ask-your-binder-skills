#!/usr/bin/env python3
"""ayb: ask an Ask Your Binder service from the command line.

Standard library only. Subcommands: ask, find, outline, topic, feedback,
tenants, status, login, logout (one command for each of the service's eight
API operations, plus sign-in). The skills of the `ayb` Claude Code plugin call this script; you
can also run it directly.

Setup (environment variables):
  AYB_URL   the binder's address as opened in a browser, for example
            https://<service host>/handbook or http://127.0.0.1:8080/handbook.
            The last path segment is the binder every command uses, unless
            the command is given --binder <id> (same service, same sign-in).
            `tenants` lists the binders this sign-in may open. When AYB_URL
            and AYB_AUTH are both unset, the default is the book binder on the
            live service (DEFAULT_URL); with no saved sign-in for it, nothing
            is sent.
  AYB_AUTH  user:password for the shared-password gate (unset when the
            server has no gate). When set, it always wins.
  AYB_OAUTH_CLIENT_ID, AYB_OAUTH_CLIENT_SECRET
            the Desktop sign-in client the service owner sends, read only by
            `login` (or give `login --client-file`).
  AYB_TOKEN_FILE
            where the Google sign-in is saved (default: %APPDATA%/ayb/ on
            Windows, $XDG_CONFIG_HOME/ayb/ or ~/.config/ayb/ elsewhere).

For a service behind Google sign-in, `login` signs in once in the
browser and saves a refresh token per service origin; every later command
sends a fresh ID token as `Authorization: Bearer`.

The script never follows a redirect, never uses a proxy, never switches
address by itself and never prints the password, a token, a sign-in code, a
client secret, an email address, a cookie or a request header. Text from the
service is printed between two fixed lines the script owns, with terminal
control characters shown as visible escapes.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import hmac
import http.client
import http.server
import ipaddress
import json
import os
import re
import secrets
import socket
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.5.0"
# The book binder on the live service. Used only when AYB_URL and AYB_AUTH are
# both unset; with no saved sign-in for it, a command sends nothing (exit 27).
DEFAULT_URL = "https://app.askyourbinder.com/toolbox"
BOOK_ACCESS_PAGE = "https://magmainc.ca/systems-thinking-assistant/"
QUESTION_MAX_CHARS = 2000
ASK_TIMEOUT_S = 300
OTHER_TIMEOUT_S = 30
MAX_REPLY_BYTES = 5 * 1024 * 1024
STATE_FILE = "ayb-state.json"
# The service's binder-id rule: 2 to 63
# characters, lowercase letters, digits and hyphens, not starting with a hyphen.
BINDER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}\Z")
FEEDBACK_QUESTION_MAX_CHARS = 2000
FEEDBACK_ANSWER_MAX_CHARS = 20000
FEEDBACK_NOTE_MAX_CHARS = 2000
NODE_RE = re.compile(r"^[0-9]+(\.[0-9]+)*\Z")
NODE_MAX_CHARS = 64
# Letters, digits and . _ : + - only: a fingerprint goes into a command line.
# Never a leading -: the skill passes it as an argument, and a
# value that starts with - would be read as an option.
# Every pattern here ends in \Z, never $, which lets a trailing newline through.
FINGERPRINT_RE = re.compile(r"^[A-Za-z0-9._:+][A-Za-z0-9._:+-]{0,127}\Z")
BUILD_RE = re.compile(r"^[A-Za-z0-9._:+-]{1,80}\Z")
OUTLINE_DESCRIPTION_CHARS = 140
OUTLINE_MAX_DEPTH = 32
SESSION_HEADER = "X-AYB-Session"
SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}\Z")
COOKIE_NAME_RE = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]{1,256}\Z")
COOKIE_VALUE_RE = re.compile(
    r'^(?:[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]{0,4096}|"[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]{0,4094}")\Z'
)
# Google sign-in. Module constants on purpose: no environment
# variable can point the sign-in code and the client secret elsewhere; the
# tests set these attributes to a fake loopback server.
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_SIGNIN_HOST = "accounts.google.com"
SIGNIN_SCOPE = "openid email"
SIGNIN_FILE = "signin.json"
REFRESH_MARGIN_S = 300
LOGIN_WAIT_DEFAULT_S = 300
LOGIN_WAIT_MIN_S = 10
LOGIN_WAIT_MAX_S = 900
CLIENT_ID_RE = re.compile(r"^[0-9]{1,30}-[a-z0-9]{1,64}\.apps\.googleusercontent\.com\Z")
CLIENT_SECRET_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}\Z")
# Printable ASCII with no space: safe in a form field and a header.
OPAQUE_RE = re.compile(r"^[\x21-\x7e]{1,4096}\Z")
CODE_RE = re.compile(r"^[\x21-\x7e]{1,2048}\Z")
JWT_RE = re.compile(r"^[A-Za-z0-9_-]{1,8192}\.[A-Za-z0-9_-]{1,16384}\.[A-Za-z0-9_-]{0,8192}\Z")
QUOTE_START = "--- from the service (quoted) ---"
QUOTE_END = "--- end ---"

# Exit codes, one per distinct failure.
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NO_FOLLOW_UP = 3
EXIT_AUTH = 10
EXIT_BINDER = 11
EXIT_BLOCKED = 12
EXIT_REJECTED = 13
EXIT_DAILY_LIMIT = 14
EXIT_UNAVAILABLE = 15
EXIT_TIMEOUT = 16
EXIT_NETWORK = 17
EXIT_REDIRECT = 18
EXIT_HTTP_OTHER = 19
EXIT_BAD_REPLY = 20
EXIT_INTERNAL = 21
EXIT_NO_MAP = 22
EXIT_NO_STORED_ONLY = 23
EXIT_SIGNIN_REFUSED = 24
EXIT_SIGNIN_EXPIRED = 25
EXIT_LOGIN_FAILED = 26
EXIT_SIGNIN_NEEDED = 27
EXIT_NO_ANSWER = 28
EXIT_ANSWER_TOO_LONG = 29
EXIT_SIGNIN_UNREADABLE = 30

UNDERSTOOD = "ayb: the service sent a reply this version does not understand"
# Fixed wording, never the value: a topic id or fingerprint from the service
# is printed only when it is safe to paste into a command.
UNSAFE_OUTLINE = (
    "ayb: the service sent a topic id or map fingerprint outside the allowed "
    "characters; nothing was printed"
)
# A 503 on a stored-only topic read: the service could not read
# its map or its stored summaries, so whether the topic is stored is not known.
# Never the NOT_STORED path, which offers a paid generation.
STORED_READ_FAILED = (
    "ayb: the service could not read the binder's map or its stored summaries "
    "just now (503); "
    "nothing was generated; try the same command again later"
)
# tenants: fixed lines for the two lists with nothing to show.
TENANTS_NONE_LISTED = (
    "NO BINDER LIST: this service lists no binders (it has no sign-in and no password)"
)
TENANTS_EMPTY = "NO BINDERS: this sign-in may open no binder on this service"
UNSAFE_TENANTS = (
    "ayb: the service sent a binder id outside the allowed characters; nothing was printed"
)
# feedback
FEEDBACK_NO_CONVERSATION = (
    "ayb: no conversation with this binder is saved for this session; ask a question "
    "first, then rate its answer"
)
FEEDBACK_FORGOTTEN = (
    "ayb: the service no longer holds this conversation, so its last answer cannot be "
    "rated; no rating was sent"
)
FEEDBACK_TOO_LONG = (
    "ayb: the last answer (or its question) is longer than a rating may echo "
    f"({FEEDBACK_ANSWER_MAX_CHARS} characters of answer, {FEEDBACK_QUESTION_MAX_CHARS} of "
    "question); no rating was sent"
)
NOT_A_STORED_REPLY = (
    "ayb: the service answered a stored-only read without a stored summary; nothing was printed"
)


class AybError(Exception):
    """A failure the script reports as one fixed line on stderr.

    `message` is always the script's own words. Anything the service said
    about the failure goes in `service_text`, which main prints only inside
    the quoted block."""

    def __init__(self, message: str, code: int, service_text: str = "", *, not_sent: bool = False):
        super().__init__(message)
        self.message = message
        self.code = code
        self.service_text = service_text
        # True only when the failure provably came before any byte of the
        # request was written, so no question can have counted.
        self.not_sent = not_sent


# ------------------------------------------------------------ output safety


def _escape_char(ch: str) -> str:
    return f"\\x{ord(ch):02x}"


def clean(text, keep_lines: bool = True) -> str:
    """Show terminal control characters as visible escapes.

    Newline and tab survive in body text (`keep_lines`); everything else
    below 0x20, DEL and the C1 range (0x80 to 0x9f, CSI 0x9b among them) is
    escaped. With `keep_lines=False` the result is always one line."""
    if text is None:
        return ""
    text = str(text)
    out = []
    for ch in text:
        code = ord(ch)
        if keep_lines and ch in "\n\t":
            out.append(ch)
        elif code < 0x20 or code == 0x7F or 0x80 <= code <= 0x9F:
            out.append(_escape_char(ch))
        else:
            out.append(ch)
    return "".join(out)


def one_line(text) -> str:
    return clean(text, keep_lines=False)


# ---------------------------------------------------------------- setup


class Target:
    """The confined service address: scheme, host, port, base path, binder."""

    def __init__(self, scheme: str, host: str, port: int, base: str, binder: str):
        # True when the address is DEFAULT_URL because AYB_URL was not set.
        self.default = False
        self.scheme = scheme
        self.host = host
        self.port = port
        self.base = base  # "" or "/prefix" (no trailing slash)
        self.binder = binder

    @property
    def origin(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        default = 443 if self.scheme == "https" else 80
        port = "" if self.port == default else f":{self.port}"
        return f"{self.scheme}://{host}{port}"

    def url(self, path: str, query: dict | None = None) -> str:
        out = f"{self.origin}{self.base}{path}"
        if query is not None:
            out += "?" + urllib.parse.urlencode(query)
        return out

    @property
    def root(self) -> str:
        """The service's own address: AYB_URL without its binder segment."""
        return f"{self.origin}{self.base}"

    def binder_url(self, path: str, query: dict | None = None) -> str:
        return self.url(f"/{self.binder}{path}", query)

    def state_key(self, session_key: str) -> str:
        return "|".join(
            [self.scheme, self.host, str(self.port), self.base, self.binder, session_key]
        )


def _is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def parse_target(raw: str, binder: str | None = None) -> Target:
    """Only called with a non-blank address: target_from_env handles an
    absent or blank AYB_URL before this."""
    raw = raw.strip()
    if "?" in raw or "#" in raw:
        raise AybError("ayb: AYB_URL must not carry a query or a fragment", EXIT_USAGE)
    try:
        parts = urllib.parse.urlsplit(raw)
        port = parts.port
    except ValueError:
        raise AybError("ayb: AYB_URL is not a valid address", EXIT_USAGE) from None
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    if not host:
        raise AybError("ayb: AYB_URL has no host", EXIT_USAGE)
    if "@" in parts.netloc:
        raise AybError(
            "ayb: AYB_URL must not contain a user name or password; use AYB_AUTH",
            EXIT_USAGE,
        )
    if scheme == "https":
        pass
    elif scheme == "http":
        if not _is_loopback(host):
            raise AybError(
                "ayb: AYB_URL must use https (http is allowed only for this computer)",
                EXIT_USAGE,
            )
    else:
        raise AybError("ayb: AYB_URL must start with https://", EXIT_USAGE)
    segments = [s for s in parts.path.split("/") if s]
    if not segments:
        raise AybError(
            "ayb: AYB_URL must end with the binder id, for example .../handbook", EXIT_USAGE
        )
    chosen = binder if binder is not None else segments[-1]
    if not BINDER_RE.match(chosen):
        raise AybError(
            "ayb: a binder id is 2 to 63 lowercase letters, digits and hyphens, "
            "not starting with a hyphen",
            EXIT_USAGE,
        )
    base = "".join(f"/{s}" for s in segments[:-1])
    if port is None:
        port = 443 if scheme == "https" else 80
    return Target(scheme, host, port, base, chosen)


URL_BLANK = (
    "ayb: AYB_URL is set but empty; remove it to use the default service, or set it to an "
    "address, for example https://<service host>/<binder>"
)
AUTH_WITHOUT_URL = (
    "ayb: AYB_AUTH is set but AYB_URL is not; set AYB_URL to the address that password "
    "belongs to, for example https://<service host>/<binder>"
)


def target_from_env(env: dict, binder: str | None = None) -> Target:
    """AYB_URL when set; else, only when AYB_URL is absent, the default book
    binder, but never with a password: AYB_AUTH always wins, so it must not go
    to the default service. A set but blank AYB_URL is a setup error."""
    raw = env.get("AYB_URL")
    if raw is not None:
        if not raw.strip():
            raise AybError(URL_BLANK, EXIT_USAGE)
        return parse_target(raw, binder)
    if env.get("AYB_AUTH"):
        raise AybError(AUTH_WITHOUT_URL, EXIT_USAGE)
    target = parse_target(DEFAULT_URL, binder)
    target.default = True
    return target


def auth_header(env: dict) -> str | None:
    raw = env.get("AYB_AUTH")
    if raw is None or raw == "":
        return None
    if ":" not in raw:
        raise AybError("ayb: AYB_AUTH must have the form user:password", EXIT_USAGE)
    token = base64.b64encode(raw.encode("utf-8")).decode("ascii")
    return f"Basic {token}"


class Cred:
    """The credential a command sends: the header value and its kind.

    kind is "password" (AYB_AUTH), "google" (a saved Google sign-in) or
    "none"."""

    def __init__(self, header: str | None, kind: str):
        self.header = header
        self.kind = kind


# ------------------------------------------------------- Google sign-in

SIGNIN_REFUSED = (
    "ayb: Google sign-in was refused by this service (HTTP {status}); run login again, "
    "or ask the service owner to admit your Google account as a reader"
)


def _login_command(os_name: str | None = None) -> str:
    """The sign-in command with the running Python and this script's own path:
    a marketplace install lives in a hidden cache folder whose name carries the
    version. Never passed through str.format: a path may hold braces. On
    Windows it is written for PowerShell, the default terminal there, where a
    line that starts with a quoted path is a syntax error and `& ` runs it."""
    launcher = one_line(sys.executable) if sys.executable else "python"
    here = one_line(os.path.abspath(__file__))
    command = '"' + launcher + '" "' + here + '" login --client-file <the file you were sent>'
    if (os_name or os.name) == "nt":
        return "In PowerShell: & " + command
    return command


LOGIN_COMMAND = _login_command()
SIGNIN_EXPIRED = (
    "ayb: the saved Google sign-in no longer works (expired or revoked); sign in again with: "
    + LOGIN_COMMAND
    + " (see the plugin README)"
)
SIGNIN_NEEDED = (
    "ayb: this service is behind Google sign-in; sign in once with: "
    + LOGIN_COMMAND
    + " (see the plugin README)"
)
# The default service with no saved sign-in, said before anything is sent. The
# short line ends every command but status; only status carries the command.
NO_SIGNIN_DEFAULT = (
    "ayb: no sign-in for the default service {origin} (binder {binder}); nothing was sent. "
    "For the sign-in steps: /ayb:status"
)
NO_SIGNIN_DEFAULT_STATUS = (
    "ayb: no sign-in for the default service {origin} (binder {binder}); nothing was sent. "
    "Invited readers sign in once with: {command} (see the plugin README); "
    "for another service, set AYB_URL"
)
SIGNIN_UNREADABLE = (
    "ayb: the saved sign-in file {path} could not be read; nothing was sent. "
    "Move or remove that file, then sign in again"
)


def signin_unreadable(path) -> AybError:
    # The path goes in as a format argument: it may hold braces.
    return AybError(
        SIGNIN_UNREADABLE.format(path=one_line(str(path))), EXIT_SIGNIN_UNREADABLE, not_sent=True
    )


GOOGLE_UNREACHABLE = "ayb: Google's sign-in service could not be reached (network failure)"
GOOGLE_HTTP = "ayb: Google's sign-in service answered with HTTP {status}; try again later"
GOOGLE_PREFIX = "ayb: Google's sign-in service"
TOKEN_FILE_RELATIVE = "ayb: AYB_TOKEN_FILE must be an absolute path"
LOGIN_FAILED = "ayb: sign-in did not complete: {reason}; nothing was saved"
PASSWORD_WINS = (
    "ayb: warning: AYB_AUTH is set, so the password is used and this Google sign-in "
    "is not, until AYB_AUTH is unset"
)
LOGIN_PAGE_OK = (
    b"<!doctype html><meta charset=utf-8><title>ayb</title>"
    b"<p>Signed in. You can close this tab and go back to the terminal.</p>"
)
LOGIN_PAGE_FAILED = (
    b"<!doctype html><meta charset=utf-8><title>ayb</title>"
    b"<p>Sign-in did not complete. Go back to the terminal for the reason.</p>"
)


def signin_file(env: dict) -> Path:
    """Where the Google sign-in is saved: AYB_TOKEN_FILE, else the user's
    own settings folder (outside every repository)."""
    override = env.get("AYB_TOKEN_FILE")
    if override:
        if not os.path.isabs(override):
            raise AybError(TOKEN_FILE_RELATIVE, EXIT_USAGE)
        return Path(override)
    if os.name == "nt":
        base = env.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    else:
        xdg = env.get("XDG_CONFIG_HOME") or ""
        base = xdg if os.path.isabs(xdg) else str(Path.home() / ".config")
    return Path(base) / "ayb" / SIGNIN_FILE


def _valid_entry(entry) -> dict | None:
    """A saved sign-in with every value checked before it can reach a form
    field or a header; anything else counts as no sign-in."""
    if not isinstance(entry, dict):
        return None
    cid, secret = entry.get("client_id"), entry.get("client_secret")
    refresh, id_token = entry.get("refresh_token"), entry.get("id_token")
    exp = entry.get("id_token_exp")
    if not (isinstance(cid, str) and CLIENT_ID_RE.match(cid)):
        return None
    if not (isinstance(secret, str) and CLIENT_SECRET_RE.match(secret)):
        return None
    if not (isinstance(refresh, str) and OPAQUE_RE.match(refresh)):
        return None
    if not (isinstance(id_token, str) and JWT_RE.match(id_token)):
        return None
    if isinstance(exp, bool) or not isinstance(exp, int):
        return None
    return {
        "client_id": cid,
        "client_secret": secret,
        "refresh_token": refresh,
        "id_token": id_token,
        "id_token_exp": exp,
        "saved": str(entry.get("saved") or ""),
    }


class SignInStore:
    """One saved Google sign-in per service origin, in one JSON file."""

    def __init__(self, path: Path):
        self.path = path

    def load_all(self) -> dict:
        """Only a missing file is no sign-in. A file that cannot be read, or
        is not a sign-in file, stops the command: read as empty, it would hide
        a sign-in, and a login would overwrite other services' entries."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise signin_unreadable(self.path) from None
        entries = data.get("entries") if isinstance(data, dict) else None
        if not isinstance(entries, dict):
            raise signin_unreadable(self.path)
        return entries

    def get(self, origin: str) -> dict | None:
        return _valid_entry(self.load_all().get(origin))

    def _write(self, entries: dict) -> None:
        folder = self.path.parent
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = folder / f".{self.path.name}.{secrets.token_hex(8)}.tmp"
        # Created owner-only (POSIX) from the first byte: never chmod after
        # writing. On Windows the mode is ignored and the file inherits the
        # permissions of the user's own profile folder.
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        fd = os.open(str(tmp), flags, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "entries": entries}, fh)
            os.replace(str(tmp), str(self.path))
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(str(tmp))
            raise

    def put(self, origin: str, entry: dict) -> None:
        entries = self.load_all()
        entries[origin] = entry
        self._write(entries)

    def delete(self, origin: str) -> bool:
        entries = self.load_all()
        if origin not in entries:
            return False
        del entries[origin]
        self._write(entries)
        return True


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def token_expiry(id_token: str, expires_in, now: float) -> int:
    """When the ID token stops working: `expires_in` from the token reply,
    counted from the local clock (so a skewed clock does not matter), else
    the token's `exp` claim (read only for timing, never verified, never
    printed), else an hour."""
    if isinstance(expires_in, int) and not isinstance(expires_in, bool) and 0 < expires_in <= 86400:
        return int(now + expires_in)
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        exp = claims.get("exp") if isinstance(claims, dict) else None
        if isinstance(exp, (int, float)) and not isinstance(exp, bool):
            return int(min(exp, now + 86400))
    except (ValueError, IndexError, TypeError):
        pass
    return int(now + 3600)


def _post_form(url: str, fields: dict, timeout: float = OTHER_TIMEOUT_S) -> Reply:
    """One form POST to Google's token endpoint through the script's own
    opener (no proxy, no redirect followed). Never retried: a sign-in code
    works once."""
    data = urllib.parse.urlencode(fields).encode("ascii")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("User-Agent", f"ayb-plugin/{VERSION}")
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    deadline = time.monotonic() + timeout
    try:
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                return Reply(resp.status, resp.headers, _read_capped(resp, deadline))
        except urllib.error.HTTPError as exc:
            body = b""
            with contextlib.suppress(Exception):
                body = _read_capped(exc, deadline)
            return Reply(exc.code, exc.headers, body)
    except AybError:
        raise
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise AybError(GOOGLE_UNREACHABLE, EXIT_NETWORK) from None


def _token_reply(reply: Reply) -> dict:
    try:
        data = json.loads(reply.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        data = None
    return data if isinstance(data, dict) else {}


def refresh_signin(store: SignInStore, origin: str, entry: dict) -> dict:
    reply = _post_form(
        GOOGLE_TOKEN_URL,
        {
            "client_id": entry["client_id"],
            "client_secret": entry["client_secret"],
            "refresh_token": entry["refresh_token"],
            "grant_type": "refresh_token",
        },
    )
    if reply.status in (400, 401):
        raise AybError(SIGNIN_EXPIRED, EXIT_SIGNIN_EXPIRED)
    if not 200 <= reply.status < 300:
        raise AybError(GOOGLE_HTTP.format(status=int(reply.status)), EXIT_UNAVAILABLE)
    data = _token_reply(reply)
    id_token = data.get("id_token")
    if not (isinstance(id_token, str) and JWT_RE.match(id_token)):
        # IAP's page documents a new id_token on refresh; without one the
        # saved sign-in cannot reach the service.
        raise AybError(SIGNIN_EXPIRED, EXIT_SIGNIN_EXPIRED)
    updated = dict(entry)
    updated["id_token"] = id_token
    updated["id_token_exp"] = token_expiry(id_token, data.get("expires_in"), time.time())
    rotated = data.get("refresh_token")
    if isinstance(rotated, str) and OPAQUE_RE.match(rotated):
        updated["refresh_token"] = rotated
    try:
        # Saved only if the entry still holds the refresh token this run used:
        # a logout or a new login meanwhile must not be undone. Otherwise the
        # fresh token serves this run only.
        current = store.get(origin)
        if current is not None and current["refresh_token"] == entry["refresh_token"]:
            store.put(origin, updated)
    except OSError:
        print(
            "ayb: warning: the refreshed sign-in could not be saved; the next command "
            "refreshes it again",
            file=sys.stderr,
        )
    return updated


def no_signin_default(target: Target, *, status: bool = False) -> str:
    origin = f"{target.origin}{target.base}"
    if status:
        return NO_SIGNIN_DEFAULT_STATUS.format(
            origin=origin, binder=target.binder, command=LOGIN_COMMAND
        )
    return NO_SIGNIN_DEFAULT.format(origin=origin, binder=target.binder)


def require_signin_for_default(env: dict, target: Target) -> None:
    """On the default service with no saved sign-in, stop before any request:
    no wait behind Google's wall or a blocked network."""
    if (
        target.default
        and not auth_header(env)
        and SignInStore(signin_file(env)).get(target.origin) is None
    ):
        raise AybError(no_signin_default(target), EXIT_SIGNIN_NEEDED, not_sent=True)


def credential(env: dict, target: Target) -> Cred:
    """AYB_AUTH wins and the sign-in file is then not read at all; else a
    saved Google sign-in for this origin, refreshed when nearly expired."""
    password = auth_header(env)
    if password:
        return Cred(password, "password")
    store = SignInStore(signin_file(env))
    entry = store.get(target.origin)
    if entry is None:
        require_signin_for_default(env, target)
        return Cred(None, "none")
    if entry["id_token_exp"] - time.time() < REFRESH_MARGIN_S:
        entry = refresh_signin(store, target.origin, entry)
    return Cred(f"Bearer {entry['id_token']}", "google")


# ----------------------------------------------------------------- HTTP


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the 3xx reply comes back as an HTTPError."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_opener():
    """No redirects and no proxy: the empty ProxyHandler replaces urllib's
    default one, which would read http_proxy and friends from the
    environment and send the password and cookies to the proxy."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


_OPENER = build_opener()


class Reply:
    def __init__(self, status: int, headers, body: bytes):
        self.status = status
        self.headers = headers
        self.body = body

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise AybError(
                "ayb: the service sent a reply that is not readable", EXIT_BAD_REPLY
            ) from None

    def header(self, name: str) -> str:
        if self.headers is None:
            return ""
        try:
            return str(self.headers.get(name, "") or "")
        except Exception:
            return ""

    def set_cookies(self) -> list[str]:
        if self.headers is None:
            return []
        try:
            return [str(h) for h in (self.headers.get_all("Set-Cookie") or [])]
        except Exception:
            return []


def _send(
    method: str,
    url: str,
    *,
    auth: str | None,
    headers: dict | None = None,
    body: bytes | None = None,
    timeout: float,
) -> Reply:
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("User-Agent", f"ayb-plugin/{VERSION}")
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    for name, value in (headers or {}).items():
        req.add_header(name, value)
    if auth:
        # Unredirected: even if a redirect were ever followed, this header
        # would not be copied onto the new request.
        req.add_unredirected_header("Authorization", auth)
    # The socket timeout bounds each connect and read; this deadline bounds
    # the whole exchange, so a reply that trickles in cannot outlast it.
    deadline = time.monotonic() + timeout
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return Reply(resp.status, resp.headers, _read_capped(resp, deadline))
    except urllib.error.HTTPError as exc:
        try:
            data = _read_capped(exc, deadline)
        except (AybError, TimeoutError):
            raise
        except Exception:
            data = b""
        return Reply(exc.code, exc.headers, data)


def _read_capped(stream, deadline: float) -> bytes:
    """Read the body in pieces, at most MAX_REPLY_BYTES, before the deadline."""
    if time.monotonic() > deadline:
        raise TimeoutError()
    read1 = getattr(stream, "read1", None)
    if read1 is None:
        data = stream.read(MAX_REPLY_BYTES + 1)
        if len(data) > MAX_REPLY_BYTES:
            raise AybError(UNDERSTOOD, EXIT_BAD_REPLY)
        return data
    chunks: list[bytes] = []
    size = 0
    while True:
        chunk = read1(65536)
        if not chunk:
            break
        chunks.append(chunk)
        size += len(chunk)
        if size > MAX_REPLY_BYTES:
            raise AybError(UNDERSTOOD, EXIT_BAD_REPLY)
        if time.monotonic() > deadline:
            raise TimeoutError()
    return b"".join(chunks)


def _timeout_error(method: str, timeout: float) -> AybError:
    if method == "POST":
        return AybError(
            f"ayb: no answer within {int(timeout)} s; the question may already "
            "count against the daily limit; it was not sent again",
            EXIT_TIMEOUT,
        )
    return AybError(f"ayb: no reply within {int(timeout)} s", EXIT_TIMEOUT)


# A refused connection and a failed name lookup are raised while connecting,
# before anything is written. Every other network failure may come
# after the request went out, so it keeps "may have been counted".
NOT_SENT_LINE = (
    "ayb: the service at {origin} could not be reached (network failure); nothing was sent"
)


def not_sent_line(url: str) -> str:
    """NOT_SENT_LINE for the origin of a request address the script built."""
    parts = urllib.parse.urlsplit(url)
    return NOT_SENT_LINE.format(origin=one_line(f"{parts.scheme}://{parts.netloc}"))


def _before_send(exc: BaseException) -> bool:
    reason = getattr(exc, "reason", None) if isinstance(exc, urllib.error.URLError) else exc
    return isinstance(reason, (ConnectionRefusedError, socket.gaierror))


def request(
    method: str,
    url: str,
    *,
    auth: str | None,
    headers: dict | None = None,
    body: bytes | None = None,
    timeout: float,
    retry: bool,
) -> Reply:
    attempts = 2 if retry else 1
    # True once any attempt failed in a way that could have sent the request,
    # so "nothing was sent" is said only when no attempt could have sent it.
    maybe_sent = False
    for attempt in range(attempts):
        last = attempt + 1 >= attempts
        try:
            return _send(method, url, auth=auth, headers=headers, body=body, timeout=timeout)
        except TimeoutError:
            if last:
                raise _timeout_error(method, timeout) from None
            maybe_sent = True
        except ValueError:
            # http.client refuses a header value it cannot send; nothing went out.
            raise AybError("ayb: a request header could not be built", EXIT_USAGE) from None
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, OSError) as exc:
            reason = getattr(exc, "reason", None)
            if isinstance(reason, (TimeoutError, socket.timeout)):
                if last:
                    raise _timeout_error(method, timeout) from None
                maybe_sent = True
            elif not last:
                maybe_sent = maybe_sent or not _before_send(exc)
            else:
                if _before_send(exc) and not maybe_sent:
                    raise AybError(not_sent_line(url), EXIT_NETWORK, not_sent=True) from None
                raise AybError(
                    "ayb: the service could not be reached or broke off its reply "
                    "(network failure)",
                    EXIT_NETWORK,
                ) from None
    raise AybError("ayb: the service could not be reached", EXIT_NETWORK)  # pragma: no cover


def _detail(reply: Reply) -> str:
    try:
        data = json.loads(reply.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return ""
    if isinstance(data, dict) and isinstance(data.get("detail"), str):
        return one_line(data["detail"])[:300]
    return ""


def _is_cloudflare_block(reply: Reply) -> bool:
    text = reply.text()
    server = reply.header("Server").lower()
    return "1010" in text and ("error code" in text.lower() or server == "cloudflare")


def _to_google_signin(reply: Reply) -> bool:
    """A redirect to Google's sign-in page (how IAP answers a request it
    does not let through)."""
    try:
        host = urllib.parse.urlsplit(reply.header("Location")).hostname or ""
    except ValueError:
        return False
    return host.lower() == GOOGLE_SIGNIN_HOST


def _google_wall_401(reply: Reply) -> bool:
    """A 401 that Google's sign-in wall generated. The header is
    the primary mark; Google's own body counts only without a password
    challenge, which the service's own gate always sends."""
    if reply.header("x-goog-iap-generated-response").strip().lower() == "true":
        return True
    if reply.header("WWW-Authenticate").strip().lower().startswith("basic"):
        return False
    return reply.body.lstrip().startswith(b"Invalid IAP credentials")


def _service_json(reply: Reply) -> bool:
    """The service's own JSON error ({"detail": ...}), not Google's page."""
    try:
        data = json.loads(reply.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False
    return isinstance(data, dict) and "detail" in data


def check_status(reply: Reply, target: Target, cred: Cred | None = None) -> None:
    """Raise one distinct AybError for every reply that is not a success."""
    s = reply.status
    kind = cred.kind if cred is not None else "password"
    if 200 <= s < 300:
        return
    if 300 <= s < 400 and kind != "password" and _to_google_signin(reply):
        if kind == "google":
            raise AybError(SIGNIN_REFUSED.format(status=int(s)), EXIT_SIGNIN_REFUSED)
        raise AybError(SIGNIN_NEEDED, EXIT_SIGNIN_NEEDED)
    if s == 401 and kind == "google":
        raise AybError(SIGNIN_REFUSED.format(status=401), EXIT_SIGNIN_REFUSED)
    if s == 401 and kind == "none" and _google_wall_401(reply):
        raise AybError(SIGNIN_NEEDED, EXIT_SIGNIN_NEEDED)
    if 300 <= s < 400:
        raise AybError(
            "ayb: the service answered with a redirect, which is never followed; "
            "check that AYB_URL is the address the service answers on",
            EXIT_REDIRECT,
        )
    if s == 401:
        raise AybError(
            "ayb: password refused; check AYB_AUTH (user:password for this service)",
            EXIT_AUTH,
        )
    if s == 403:
        if _is_cloudflare_block(reply):
            raise AybError(
                "ayb: this address blocks scripts; ask the service owner for a direct address",
                EXIT_BLOCKED,
            )
        if kind == "google" and not _service_json(reply):
            # Google's own refusal page: signed in, but not admitted at the door.
            raise AybError(SIGNIN_REFUSED.format(status=403), EXIT_SIGNIN_REFUSED)
        raise AybError(
            f"ayb: binder '{target.binder}' is not served at {target.origin}{target.base}",
            EXIT_BINDER,
        )
    if s == 422:
        raise AybError("ayb: the service rejected the request (422)", EXIT_REJECTED)
    if s == 429:
        raise AybError("ayb: daily question limit reached", EXIT_DAILY_LIMIT, _detail(reply))
    if s == 503:
        raise AybError(
            "ayb: the service is temporarily unavailable (503); try again later",
            EXIT_UNAVAILABLE,
        )
    raise AybError(f"ayb: the service answered with HTTP {int(s)}", EXIT_HTTP_OTHER)


# ---------------------------------------------------------- reply shapes


def _need(cond: bool) -> None:
    if not cond:
        raise AybError(UNDERSTOOD, EXIT_BAD_REPLY)


def check_answer_shape(data) -> None:
    _need(isinstance(data, dict))
    _need(isinstance(data.get("answer", ""), (str, type(None))))
    _need(isinstance(data.get("citations", []), (list, type(None))))
    _need(all(isinstance(c, dict) for c in data.get("citations") or []))
    _need(isinstance(data.get("route", {}), (dict, type(None))))
    _need(isinstance(data.get("conflicts", []), (list, type(None))))
    _need(all(isinstance(c, dict) for c in data.get("conflicts") or []))
    _need(isinstance(data.get("conflict_winner", {}), (dict, type(None))))


def _segments_ok(value) -> bool:
    if value is None or isinstance(value, str):
        return True
    return isinstance(value, list) and all(
        isinstance(s, str) or (isinstance(s, dict) and isinstance(s.get("text", ""), str))
        for s in value
    )


def check_find_shape(data) -> None:
    _need(isinstance(data, dict))
    _need(isinstance(data.get("groups", []), (list, type(None))))
    _need(isinstance(data.get("words", []), (list, type(None))))
    for group in data.get("groups") or []:
        _need(isinstance(group, dict))
        _need(isinstance(group.get("rows", []), (list, type(None))))
        for row in group.get("rows") or []:
            _need(isinstance(row, dict))
            _need(_segments_ok(row.get("heading")) and _segments_ok(row.get("excerpt")))


def check_turns_shape(data) -> None:
    _need(isinstance(data, dict) and isinstance(data.get("turns", []), list))


def _check_outline_node(node, depth: int) -> None:
    _need(depth <= OUTLINE_MAX_DEPTH)
    _need(isinstance(node, dict))
    _need(isinstance(node.get("id"), str))
    if not (len(node["id"]) <= NODE_MAX_CHARS and NODE_RE.match(node["id"])):
        raise AybError(UNSAFE_OUTLINE, EXIT_BAD_REPLY)
    _need(isinstance(node.get("label"), str))
    _need(isinstance(node.get("description", ""), (str, type(None))))
    _need(isinstance(node.get("children", []), (list, type(None))))
    for child in node.get("children") or []:
        _check_outline_node(child, depth + 1)


def check_outline_shape(data) -> None:
    _need(isinstance(data, dict))
    _need(isinstance(data.get("fingerprint"), str) and data["fingerprint"] != "")
    if not FINGERPRINT_RE.match(data["fingerprint"]):
        raise AybError(UNSAFE_OUTLINE, EXIT_BAD_REPLY)
    _check_outline_node(data.get("root"), 0)


def sse_events(body: bytes) -> list[dict]:
    """The JSON object of every `data:` event; anything else is skipped."""
    text = body.decode("utf-8", errors="replace").replace("\r\n", "\n")
    events = []
    for block in text.split("\n\n"):
        data = "\n".join(
            line[5:].lstrip(" ") for line in block.split("\n") if line.startswith("data:")
        )
        if not data:
            continue
        try:
            event = json.loads(data)
        except ValueError:
            raise AybError(UNDERSTOOD, EXIT_BAD_REPLY) from None
        if isinstance(event, dict):
            events.append(event)
    return events


def _knows_no_stored_only(reply: Reply) -> bool:
    """A 422 from a service whose body model forbids the stored_only field."""
    try:
        data = json.loads(reply.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False
    detail = data.get("detail") if isinstance(data, dict) else None
    if not isinstance(detail, list):
        return False
    return any(
        isinstance(item, dict)
        and isinstance(item.get("loc"), list)
        and "stored_only" in item["loc"]
        and str(item.get("type") or "").startswith("extra")
        for item in detail
    )


# ---------------------------------------------------------------- state


def _usable_session_key(key: str | None) -> bool:
    return bool(key) and "${" not in key and "CLAUDE_SESSION_ID" not in key


def _usable_state_dir(path: str | None) -> bool:
    return bool(path) and "${" not in path and "CLAUDE_PLUGIN_DATA" not in path


def valid_cookies(cookies) -> dict:
    """Keep only well-formed cookie names and values; drop the rest silently."""
    if not isinstance(cookies, dict):
        return {}
    return {
        k: v
        for k, v in cookies.items()
        if isinstance(k, str)
        and isinstance(v, str)
        and COOKIE_NAME_RE.match(k)
        and COOKIE_VALUE_RE.match(v)
    }


class State:
    """Per-key conversation pointers: the latest session id and the cookies."""

    def __init__(self, directory: str):
        self.dir = Path(directory)
        self.path = self.dir / STATE_FILE

    def load_all(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        entries = data.get("entries") if isinstance(data, dict) else None
        return entries if isinstance(entries, dict) else {}

    def get(self, key: str) -> dict | None:
        entry = self.load_all().get(key)
        if not isinstance(entry, dict):
            return None
        session = entry.get("session")
        if not isinstance(session, str) or not SESSION_ID_RE.match(session):
            return None
        return {"session": session, "cookies": valid_cookies(entry.get("cookies"))}

    def _write(self, entries: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            os.chmod(self.dir, 0o700)
        fd, tmp = tempfile.mkstemp(prefix=".ayb-state-", dir=str(self.dir))
        try:
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "entries": entries}, fh)
            os.replace(tmp, self.path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise

    def put(self, key: str, entry: dict) -> None:
        entries = self.load_all()
        entries[key] = entry
        self._write(entries)

    def delete(self, key: str) -> None:
        entries = self.load_all()
        if key in entries:
            del entries[key]
            self._write(entries)


def merge_cookies(cookies: dict, set_cookie_headers: list[str]) -> dict:
    out = valid_cookies(cookies)
    for header in set_cookie_headers:
        first, _, attrs = header.partition(";")
        name, sep, value = first.partition("=")
        name, value = name.strip(), value.strip()
        if not sep or not COOKIE_NAME_RE.match(name):
            continue
        expired = any(a.strip().lower().replace(" ", "") == "max-age=0" for a in attrs.split(";"))
        if expired:
            out.pop(name, None)
        elif COOKIE_VALUE_RE.match(value):
            out[name] = value
    return out


def cookie_header(cookies: dict) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookies.items())


def _set_cookie_header(headers: dict, cookies: dict) -> None:
    if cookies:
        headers["Cookie"] = cookie_header(cookies)
    else:
        headers.pop("Cookie", None)


# ---------------------------------------------------------------- input

TEXT_FILE_NAME_REFUSED = (
    "ayb: the text file must be one the skill wrote (ayb-text-<id>.txt); "
    "nothing was read or removed"
)


def read_text_file(path: str) -> str:
    """Read the text the skill wrote with its file tool, then remove the file
    so a question does not stay on disk. Line ends become LF and one
    trailing newline is dropped; nothing else changes. Only a file named like
    the skills' own (ayb-text-<id>.txt) is touched, so a mistyped path can
    never make the script read and delete another file."""
    p = Path(path)
    # A ":" in the name is refused too: on Windows "a.docx:x.txt" names an
    # alternate data stream of another file. The drive letter is not in the name.
    if not (p.name.startswith("ayb-text-") and p.name.endswith(".txt")) or ":" in p.name:
        raise AybError(TEXT_FILE_NAME_REFUSED, EXIT_USAGE)
    try:
        info = os.lstat(p)
    except FileNotFoundError:
        raise AybError("ayb: the text file was not found", EXIT_USAGE) from None
    except OSError:
        raise AybError("ayb: the text file could not be read", EXIT_USAGE) from None
    if not stat.S_ISREG(info.st_mode):
        # A link, a directory or a device is never followed: not for the
        # read, the removal or the empty-the-file fallback.
        raise AybError("ayb: the text file is not a regular file; nothing was read", EXIT_USAGE)
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        raise AybError("ayb: the text file was not found", EXIT_USAGE) from None
    except OSError:
        raise AybError("ayb: the text file could not be read", EXIT_USAGE) from None
    try:
        # Removed rather than emptied, so the skill's file tool can write the
        # next text to the same path without reading this one first.
        p.unlink()
    except OSError:
        with contextlib.suppress(OSError):
            p.write_bytes(b"")
        print("ayb: warning: the text file could not be removed", file=sys.stderr)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AybError("ayb: the text file is not UTF-8", EXIT_USAGE) from None
    text = text.replace("\r\n", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    return text


def read_text(args) -> str:
    if getattr(args, "text_file", None):
        text = args.preread if getattr(args, "preread", None) is not None else ""
    elif args.stdin:
        text = sys.stdin.read().strip()
    else:
        text = " ".join(args.words or []).strip()
    return text if text.strip() else ""


def _setup_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):
                reconfigure(encoding="utf-8", errors="replace")


# --------------------------------------------------------------- output


def answer_label(data: dict) -> str:
    route = data.get("route") or {}
    matched = str(route.get("matched") or "")
    if data.get("outage"):
        return "UNAVAILABLE"
    if data.get("refused"):
        return "DECLINED"
    if matched.startswith("front-door-"):
        return "CONVERSATION"
    if data.get("degraded"):
        return "ANSWER (sources only)"
    return "ANSWER"


def quote(lines: list[str]) -> list[str]:
    """Mark every line of service text, so a quoted line can never pass for
    one of the script's own lines (label, delimiter, `ayb:` or count)."""
    out = [QUOTE_START]
    for block in lines:
        for line in block.split("\n"):
            out.append(f"> {line}" if line else ">")
    out.append(QUOTE_END)
    return out


# The route tasks the script names outside the quoted block; any other
# value the service sends prints as "other".
KNOWN_TASKS = frozenset(
    {
        "lookup",
        "count",
        "enumerate",
        "summarize",
        "compare",
        "meta",
        "edition",
        "outline",
        "transform",
        "conversation",
        "outage",
    }
)


def task_name(route: dict) -> str:
    task = route.get("task")
    if not task:
        return "unknown"
    return task if isinstance(task, str) and task in KNOWN_TASKS else "other"


def format_answer(data: dict, binder: str) -> str:
    route = data.get("route") or {}
    task = task_name(route if isinstance(route, dict) else {})
    quoted, conflicts = answer_quoted(data)
    lines = [f"{answer_label(data)} (binder: {binder}, task: {task})", *quote(quoted)]
    lines.append(f"Differences reported: {len(conflicts)}")
    return "\n".join(lines)


def answer_quoted(data: dict) -> tuple[list[str], list]:
    """The answer text, its links and its differences, as service text to quote."""
    quoted = [clean(data.get("answer") or "").rstrip()]
    links = [
        f"- {one_line(c.get('rendered'))}: {one_line(c['link'])}"
        for c in data.get("citations") or []
        if c.get("link")
    ]
    if links:
        quoted += ["", "Links:", *links]
    conflicts = data.get("conflicts") or []
    if conflicts:
        quoted += ["", "Differences between documents:"]
        winner = data.get("conflict_winner") or {}
        if winner.get("rendered"):
            quoted.append(f"- leading source: {one_line(winner.get('rendered'))}")
        for c in conflicts:
            where = " > ".join(
                one_line(x) for x in (c.get("doc_title"), c.get("heading_path")) if x
            )
            note = " (not shown to visitors)" if c.get("suppressed") else ""
            quoted.append(f"- differs: {where}{note}")
    return quoted, conflicts


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def outline_lines(node: dict, depth: int, full: bool) -> list[str]:
    """One line per node: indentation by depth, id, label, description."""
    label = one_line(node.get("label"))
    desc = one_line(node.get("description") or "").strip()
    if desc and not full:
        desc = _cut(desc, OUTLINE_DESCRIPTION_CHARS)
    line = f"{'  ' * depth}{one_line(node.get('id'))}  {label}"
    if desc:
        line += f": {desc}"
    out = [line]
    for child in node.get("children") or []:
        out += outline_lines(child, depth + 1, full)
    return out


def find_node(node: dict, node_id: str) -> dict | None:
    if node.get("id") == node_id:
        return node
    for child in node.get("children") or []:
        found = find_node(child, node_id)
        if found is not None:
            return found
    return None


def format_topic(label: str, node: str, data: dict, binder: str) -> str:
    quoted, conflicts = answer_quoted(data)
    lines = [label, f"Topic: {node} (binder: {binder})"]
    kind = answer_label(data)
    if kind != "ANSWER":
        lines.append(f"Answer kind: {kind}")
    lines += quote(quoted)
    lines.append(f"Differences reported: {len(conflicts)}")
    return "\n".join(lines)


def join_segments(segments) -> str:
    if isinstance(segments, str):
        return one_line(segments)
    out = []
    for seg in segments or []:
        if isinstance(seg, dict):
            out.append(str(seg.get("text") or ""))
        elif isinstance(seg, str):
            out.append(seg)
    return one_line(" ".join("".join(out).split()))


def format_find(data: dict, binder: str) -> str:
    words = data.get("words") or []
    shown = " ".join(str(w) for w in words) if words else str(data.get("query") or "")
    lines = [f"PASSAGES (binder: {binder})"]
    lines.append("Word matches only: this list is not everything the binder holds on the topic.")
    if data.get("weak"):
        lines.append("No passage holds all the words; these hold some of them.")
    # The words as the service read them are service text: quoted.
    quoted: list[str] = [f"Words: {one_line(shown)[:200]}"]
    for group in data.get("groups") or []:
        title = one_line(group.get("doc_title"))
        label = one_line(group.get("count_label"))[:60]
        quoted += ["", f"{title} ({label})"]
        for row in group.get("rows") or []:
            heading = join_segments(row.get("heading"))
            excerpt = join_segments(row.get("excerpt"))
            quoted.append(f"  - {heading}" if heading else "  -")
            if excerpt:
                quoted.append(f"    {excerpt}")
            if row.get("link"):
                quoted.append(f"    {one_line(row['link'])}")
    summary = one_line(data.get("summary") or "").strip()
    if summary:
        quoted += ["", summary]
    lines += [*quote(quoted), "Questions used: 0"]
    return "\n".join(lines)


def print_json(data) -> None:
    """The service's JSON, re-encoded as ASCII so no control character
    reaches the terminal; the data itself is unchanged."""
    print(json.dumps(data, ensure_ascii=True, indent=1))


# ----------------------------------------------------------- subcommands


def cmd_ask(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    cred = credential(env, target)
    question = read_text(args)
    if not question:
        raise AybError("ayb: no question given", EXIT_USAGE)
    if len(question) > QUESTION_MAX_CHARS:
        raise AybError(
            f"ayb: the question has {len(question)} characters; the service takes at most "
            f"{QUESTION_MAX_CHARS}. Shorten it and ask again",
            EXIT_USAGE,
        )
    memory_ok = _usable_session_key(args.session_key) and _usable_state_dir(args.state_dir)
    state = State(args.state_dir) if memory_ok and not args.no_memory else None
    key = target.state_key(args.session_key) if state is not None else None

    headers: dict = {}
    cookies: dict = {}
    if args.follow_up:
        if state is None:
            raise AybError(
                "ayb: follow-ups are not available here (no session key or state folder); "
                "ask a standalone question instead",
                EXIT_NO_FOLLOW_UP,
            )
        entry = state.get(key)
        if entry is None:
            raise AybError(
                "ayb: no earlier binder conversation is remembered for this session; "
                "ask a standalone question instead",
                EXIT_NO_FOLLOW_UP,
            )
        cookies = entry["cookies"]
        headers[SESSION_HEADER] = entry["session"]
        _set_cookie_header(headers, cookies)
        turns_reply = request(
            "GET",
            target.binder_url("/session/turns"),
            auth=cred.header,
            headers=headers,
            timeout=OTHER_TIMEOUT_S,
            retry=True,
        )
        check_status(turns_reply, target, cred)
        turns = turns_reply.json()
        check_turns_shape(turns)
        cookies = merge_cookies(cookies, turns_reply.set_cookies())
        _set_cookie_header(headers, cookies)
        if not turns.get("turns"):
            raise AybError(
                "ayb: the service no longer holds the earlier conversation (or keeps none); "
                "ask a standalone question instead",
                EXIT_NO_FOLLOW_UP,
            )

    body = json.dumps({"question": question}).encode("utf-8")
    # From here on the question may count against the daily limit (main
    # prints the right "Questions used" line on a failure).
    args.sent = True
    reply = request(
        "POST",
        target.binder_url("/ask"),
        auth=cred.header,
        headers=headers,
        body=body,
        timeout=ASK_TIMEOUT_S,
        retry=False,
    )
    check_status(reply, target, cred)
    data = reply.json()
    check_answer_shape(data)

    warning = ""
    if state is not None:
        session = reply.header(SESSION_HEADER)
        try:
            if SESSION_ID_RE.match(session):
                new_cookies = merge_cookies(cookies if args.follow_up else {}, reply.set_cookies())
                state.put(key, {"session": session, "cookies": new_cookies})
            else:
                # No usable pointer in this reply: follow-ups are unavailable
                # until the next fresh question, never pointed at an old turn.
                state.delete(key)
        except OSError:
            warning = (
                "ayb: warning: the conversation pointer could not be saved; "
                "a follow-up to this answer is not available"
            )

    if args.json:
        print_json(data)
    else:
        print(format_answer(data, target.binder))
    sys.stdout.flush()
    if warning:
        print(warning, file=sys.stderr)
        sys.stderr.flush()
    print("Questions used: 1", file=sys.stderr if args.json else sys.stdout)
    return EXIT_OK


def cmd_find(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    cred = credential(env, target)
    words = read_text(args)
    if not words:
        raise AybError("ayb: no words to look for", EXIT_USAGE)
    reply = request(
        "GET",
        target.binder_url("/search/data", {"q": words}),
        auth=cred.header,
        timeout=OTHER_TIMEOUT_S,
        retry=True,
    )
    check_status(reply, target, cred)
    data = reply.json()
    check_find_shape(data)
    if args.json:
        print_json(data)
    else:
        print(format_find(data, target.binder))
    return EXIT_OK


def _check_node(node: str, flag: str) -> None:
    if not (len(node) <= NODE_MAX_CHARS and NODE_RE.match(node)):
        raise AybError(
            f"ayb: {flag} takes a topic id from the outline, for example 0.2.1", EXIT_USAGE
        )


def cmd_outline(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    cred = credential(env, target)
    if args.under is not None:
        _check_node(args.under, "--under")
    reply = request(
        "GET", target.binder_url("/map/data"), auth=cred.header, timeout=OTHER_TIMEOUT_S, retry=True
    )
    if reply.status == 404:
        raise AybError(f"ayb: binder '{target.binder}' has no topic map yet", EXIT_NO_MAP)
    check_status(reply, target, cred)
    data = reply.json()
    check_outline_shape(data)
    if args.json:
        print_json(data)
        sys.stdout.flush()
        print("Questions used: 0", file=sys.stderr)
        return EXIT_OK
    root = data["root"]
    if args.under is not None:
        branch = find_node(root, args.under)
        if branch is None:
            raise AybError(
                f"ayb: topic {args.under} is not on the outline of binder '{target.binder}'",
                EXIT_NO_MAP,
            )
        tree = outline_lines(branch, 0, full=True)
    else:
        tree = outline_lines(root, 0, full=False)
    lines = [
        "OUTLINE",
        f"Binder: {target.binder}",
        # Checked whole against FINGERPRINT_RE by check_outline_shape.
        f"Fingerprint: {data['fingerprint']}",
        *quote(tree),
        "Questions used: 0",
    ]
    print("\n".join(lines))
    return EXIT_OK


def cmd_topic(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    cred = credential(env, target)
    _check_node(args.node, "--node")
    if not FINGERPRINT_RE.match(args.fingerprint):
        raise AybError(
            "ayb: --fingerprint takes the Fingerprint line of the outline, as printed",
            EXIT_USAGE,
        )
    generate = bool(args.allow_generate)
    payload = {"node": args.node, "fingerprint": args.fingerprint}
    if not generate:
        # Sent only for a stored-only read: a generation request without the
        # field also works on a service deployed before stored_only existed.
        payload["stored_only"] = True
    body = json.dumps(payload).encode("utf-8")
    if generate:
        # From here on a generation may count against the daily limit.
        args.sent = True
        reply = request(
            "POST",
            target.binder_url("/map/summary"),
            auth=cred.header,
            body=body,
            timeout=ASK_TIMEOUT_S,
            retry=False,
        )
    else:
        try:
            reply = request(
                "POST",
                target.binder_url("/map/summary"),
                auth=cred.header,
                body=body,
                timeout=OTHER_TIMEOUT_S,
                retry=True,
            )
        except AybError as exc:
            if exc.code == EXIT_TIMEOUT:
                raise AybError(
                    f"ayb: no reply within {int(OTHER_TIMEOUT_S)} s; nothing was generated",
                    EXIT_TIMEOUT,
                ) from None
            raise
    if reply.status == 409 and not generate:
        if args.json:
            print_json({"status": "NOT_STORED", "node": args.node})
            sys.stdout.flush()
            print("Questions used: 0", file=sys.stderr)
            return EXIT_OK
        print(
            "\n".join(
                [
                    "NOT_STORED",
                    f"Topic: {args.node} (binder: {target.binder})",
                    "This topic has no stored summary; reading it would use one question "
                    "(topic --allow-generate).",
                    "Questions used: 0",
                ]
            )
        )
        return EXIT_OK
    if reply.status == 404:
        raise AybError(
            f"ayb: topic {args.node} is not on the current map of binder '{target.binder}' "
            "(or the binder has no map); run outline again",
            EXIT_NO_MAP,
        )
    if reply.status == 503 and not generate:
        raise AybError(STORED_READ_FAILED, EXIT_UNAVAILABLE)
    if reply.status == 422 and _knows_no_stored_only(reply):
        raise AybError(
            "ayb: this service cannot do stored-only topic reads (it needs an update); "
            "nothing was generated",
            EXIT_NO_STORED_ONLY,
        )
    check_status(reply, target, cred)
    events = sse_events(reply.body)
    cached = any(e.get("type") == "meta" and e.get("cached") is True for e in events)
    for event in events:
        if event.get("type") == "aborted":
            raise AybError(
                "ayb: the service stopped this topic summary",
                EXIT_UNAVAILABLE,
                one_line(event.get("safe_message") or "")[:300],
            )
    complete = [e for e in events if e.get("type") == "complete"]
    if not complete:
        raise AybError(
            "ayb: the service broke off the topic reply before it finished", EXIT_NETWORK
        )
    if not generate and not cached:
        # A stored-only read is printed only as the stored summary it claims.
        raise AybError(NOT_A_STORED_REPLY, EXIT_BAD_REPLY)
    data = complete[-1].get("answer")
    check_answer_shape(data)
    label = "STORED" if cached else "GENERATED"
    # An account stop gives the question back (the service returns the cap
    # slot), so an outage reply counts nothing.
    charged = label == "GENERATED" and not data.get("outage")
    used = "Questions used: 1" if charged else "Questions used: 0"
    if args.json:
        print_json({"status": label, "node": args.node, "answer": data})
        sys.stdout.flush()
        print(used, file=sys.stderr)
        return EXIT_OK
    print(format_topic(label, args.node, data, target.binder))
    print(used)
    return EXIT_OK


def cmd_tenants(args, env: dict) -> int:
    """GET <service root>/tenants: the binders this sign-in may open."""
    target = target_from_env(env, args.binder)
    cred = credential(env, target)
    reply = request(
        "GET", target.url("/tenants"), auth=cred.header, timeout=OTHER_TIMEOUT_S, retry=True
    )
    if reply.status == 404 and (cred.kind != "google" or _service_json(reply)):
        if args.json:
            print_json({"tenants": None, "status": "NOT_LISTED"})
            sys.stdout.flush()
            print("Questions used: 0", file=sys.stderr)
            return EXIT_OK
        print("\n".join([TENANTS_NONE_LISTED, "Questions used: 0"]))
        return EXIT_OK
    check_status(reply, target, cred)
    data = reply.json()
    _need(isinstance(data, dict) and isinstance(data.get("tenants"), list))
    for entry in data["tenants"]:
        _need(isinstance(entry, dict))
        _need(isinstance(entry.get("id"), str) and isinstance(entry.get("name"), str))
        if not BINDER_RE.match(entry["id"]):
            raise AybError(UNSAFE_TENANTS, EXIT_BAD_REPLY)
    if args.json:
        print_json(data)
        sys.stdout.flush()
        print("Questions used: 0", file=sys.stderr)
        return EXIT_OK
    if not data["tenants"]:
        print("\n".join([TENANTS_EMPTY, "Questions used: 0"]))
        return EXIT_OK
    lines = [
        "BINDERS",
        f"Service: {target.root}",
        f"Binders this sign-in may open: {len(data['tenants'])}",
    ]
    # Ids are checked whole against BINDER_RE above, so they are safe on the
    # script's own lines and in a command; the display names are service text.
    lines += [f"{e['id']}  (use: --binder {e['id']})" for e in data["tenants"]]
    lines += quote([f"{e['id']}: {one_line(e['name'])[:200]}" for e in data["tenants"]])
    if target.default:
        lines.append(f"Default binder (AYB_URL is not set): {target.binder}")
    else:
        lines.append(f"Default binder (last part of AYB_URL): {target.binder}")
    lines.append("Questions used: 0")
    print("\n".join(lines))
    return EXIT_OK


def cmd_feedback(args, env: dict) -> int:
    """Rate the last answer of the saved conversation with this binder.

    The script keeps no answer text on disk: it reads the saved session
    pointer, asks the service for the conversation's remembered turns and
    echoes the last answered turn's question and answer, as the service's
    feedback route requires."""
    target = target_from_env(env, args.binder)
    require_signin_for_default(env, target)
    note = args.note if args.note is not None else getattr(args, "prenote", None)
    if note is not None and args.verdict != "down":
        raise AybError("ayb: --note goes only with a down rating", EXIT_USAGE)
    if note is not None and len(note) > FEEDBACK_NOTE_MAX_CHARS:
        raise AybError(
            f"ayb: the note takes at most {FEEDBACK_NOTE_MAX_CHARS} characters", EXIT_USAGE
        )
    if not (_usable_session_key(args.session_key) and _usable_state_dir(args.state_dir)):
        raise AybError(FEEDBACK_NO_CONVERSATION, EXIT_NO_ANSWER)
    state = State(args.state_dir)
    key = target.state_key(args.session_key)
    entry = state.get(key)
    if entry is None:
        raise AybError(FEEDBACK_NO_CONVERSATION, EXIT_NO_ANSWER)
    cred = credential(env, target)
    cookies = entry["cookies"]
    headers: dict = {SESSION_HEADER: entry["session"]}
    _set_cookie_header(headers, cookies)
    turns_reply = request(
        "GET",
        target.binder_url("/session/turns"),
        auth=cred.header,
        headers=headers,
        timeout=OTHER_TIMEOUT_S,
        retry=True,
    )
    check_status(turns_reply, target, cred)
    turns = turns_reply.json()
    check_turns_shape(turns)
    cookies = merge_cookies(cookies, turns_reply.set_cookies())
    _set_cookie_header(headers, cookies)
    last = None
    for turn in reversed(turns.get("turns") or []):
        if (
            isinstance(turn, dict)
            and isinstance(turn.get("answer"), str)
            and turn["answer"].strip()
            and isinstance(turn.get("question"), str)
            and turn["question"].strip()
        ):
            last = turn
            break
    if last is None:
        raise AybError(FEEDBACK_FORGOTTEN, EXIT_NO_ANSWER)
    if (
        len(last["answer"]) > FEEDBACK_ANSWER_MAX_CHARS
        or len(last["question"]) > FEEDBACK_QUESTION_MAX_CHARS
    ):
        raise AybError(FEEDBACK_TOO_LONG, EXIT_ANSWER_TOO_LONG)
    # revises: the chat page sends true when this answer already carries a
    # vote from this page. The script keeps no record of its own votes, so it
    # claims a revision only for "none", which takes back a standing vote by
    # definition. The service folds latest-wins either way (the flag only
    # marks the record), so a re-vote sent with false is still counted right.
    payload = {
        "verdict": args.verdict,
        "question": last["question"],
        "answer": last["answer"],
        "revises": args.verdict == "none",
    }
    if note is not None:
        payload["note"] = note
    reply = request(
        "POST",
        target.binder_url("/feedback"),
        auth=cred.header,
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
        timeout=OTHER_TIMEOUT_S,
        retry=False,
    )
    if reply.status == 429:
        raise AybError(
            "ayb: the service's daily rating limit is reached; try again tomorrow",
            EXIT_DAILY_LIMIT,
            _detail(reply),
        )
    check_status(reply, target, cred)
    # The conversation state is never written here: a rating that overlaps
    # an `ask` must not put an older conversation pointer back.
    if args.json:
        print_json({"status": "RATED", "http_status": int(reply.status), "verdict": args.verdict})
        sys.stdout.flush()
        print("Questions used: 0", file=sys.stderr)
        return EXIT_OK
    lines = [
        f"RATED: {args.verdict}",
        f"Binder: {target.binder}",
        "Rated answer to:",
        *quote([clean(last["question"])]),
        "Questions used: 0",
    ]
    print("\n".join(lines))
    return EXIT_OK


def cmd_status(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    service = f"{target.origin}{target.base}"
    binder = target.binder
    if target.default:
        service += " (default, AYB_URL is not set)"
        if args.binder is None:
            binder += " (default)"
    path = signin_file(env)
    if auth_header(env):
        # AYB_AUTH wins; the sign-in file is not read at all.
        signin = "password (AYB_AUTH)"
        signin_file_line = f"Sign-in file: {one_line(str(path))} (not read: AYB_AUTH is set)"
    else:
        signin_file_line = f"Sign-in file: {one_line(str(path))}"
        try:
            saved = SignInStore(path).get(target.origin)
        except AybError:
            print(
                "\n".join(
                    [
                        "STATUS: saved sign-in unreadable",
                        f"Service: {service}",
                        f"Binder: {binder}",
                        signin_file_line,
                        "Result: nothing was sent",
                        "Questions used: 0",
                    ]
                )
            )
            sys.stdout.flush()
            raise
        signin = "Google (saved for this service)" if saved is not None else "none"
    if target.default and signin == "none":
        # Said first: what already works. Nothing is sent to the sign-in wall.
        print(
            "\n".join(
                [
                    "STATUS: ready for the free skill; binder "
                    + target.binder
                    + " not opened (no sign-in)",
                    "Works now: /ayb:systems-thinking <your problem> (free, no account)",
                    f"Service: {service}",
                    f"Binder: {binder}",
                    f"Sign-in: none. The book binder is for invited readers: {BOOK_ACCESS_PAGE}",
                    signin_file_line,
                    "Result: nothing was sent",
                    "Questions used: 0",
                ]
            )
        )
        sys.stdout.flush()
        raise AybError(no_signin_default(target, status=True), EXIT_SIGNIN_NEEDED, not_sent=True)
    lines = [
        "STATUS",
        f"Service: {service}",
        f"Binder: {binder}",
        f"Sign-in: {signin}",
        signin_file_line,
    ]
    try:
        cred = credential(env, target)
        # The shared-password gate leaves /health open; Google sign-in covers
        # the whole service, so there the ID token goes to /health too.
        health_auth = cred.header if cred.kind == "google" else None
        health = request(
            "GET", target.url("/health"), auth=health_auth, timeout=OTHER_TIMEOUT_S, retry=True
        )
        check_status(health, target, cred)
        build = ""
        with contextlib.suppress(AybError):
            hdata = health.json()
            if isinstance(hdata, dict):
                raw = hdata.get("build")
                if isinstance(raw, str) and raw:
                    # Printed on a header line, so only a checked value.
                    build = raw if BUILD_RE.match(raw) else "not shown (unexpected characters)"
        lines.append(f"Build: {build or 'not reported'}")
        probe = request(
            "GET",
            target.binder_url("/search/data", {"q": ""}),
            auth=cred.header,
            timeout=OTHER_TIMEOUT_S,
            retry=True,
        )
        check_status(probe, target, cred)
    except AybError as exc:
        verdict = {
            EXIT_AUTH: "password refused",
            EXIT_SIGNIN_REFUSED: "Google sign-in refused",
            EXIT_SIGNIN_EXPIRED: "Google sign-in expired",
            EXIT_SIGNIN_NEEDED: "Google sign-in needed",
            EXIT_BINDER: "binder not served here",
            EXIT_BLOCKED: "this address blocks scripts",
            EXIT_TIMEOUT: "service unreachable",
            EXIT_NETWORK: "service unreachable",
            EXIT_UNAVAILABLE: "service unavailable",
        }.get(exc.code, "error")
        if exc.message == GOOGLE_UNREACHABLE:
            verdict = "Google sign-in service unreachable"
        elif exc.message.startswith(GOOGLE_PREFIX):
            verdict = "Google sign-in service unavailable"
        lines[0] = f"STATUS: {verdict}"
        print("\n".join([*lines, f"Result: {verdict}", "Questions used: 0"]))
        raise
    lines[0] = "STATUS: ready"
    print("\n".join([*lines, "Result: ready", "Questions used: 0"]))
    return EXIT_OK


def _client_settings(args, env: dict) -> tuple[str, str]:
    """The Desktop sign-in client: --client-id, else the client file, else
    AYB_OAUTH_CLIENT_ID; the secret from the client file, else
    AYB_OAUTH_CLIENT_SECRET (never a flag, so it stays off command lines)."""
    cid = secret = None
    if args.client_file:
        try:
            data = json.loads(Path(args.client_file).read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            raise AybError("ayb: the client file was not found", EXIT_USAGE) from None
        except (OSError, ValueError):
            raise AybError("ayb: the client file could not be read as JSON", EXIT_USAGE) from None
        installed = data.get("installed") if isinstance(data, dict) else None
        if not isinstance(installed, dict):
            raise AybError(
                "ayb: the client file is not a Desktop app client (Google's download "
                'starts with "installed")',
                EXIT_USAGE,
            )
        cid, secret = installed.get("client_id"), installed.get("client_secret")
    if args.client_id:
        cid = args.client_id
    cid = cid or env.get("AYB_OAUTH_CLIENT_ID") or ""
    secret = secret or env.get("AYB_OAUTH_CLIENT_SECRET") or ""
    if not cid:
        raise AybError(
            "ayb: no sign-in client id; give --client-file, or set AYB_OAUTH_CLIENT_ID "
            "(the service owner sends it)",
            EXIT_USAGE,
        )
    if not (isinstance(cid, str) and CLIENT_ID_RE.match(cid)):
        raise AybError(
            "ayb: the sign-in client id is not a Google client id "
            "(digits-letters.apps.googleusercontent.com)",
            EXIT_USAGE,
        )
    if not secret:
        raise AybError(
            "ayb: no sign-in client secret; give --client-file, or set "
            "AYB_OAUTH_CLIENT_SECRET (the service owner sends it)",
            EXIT_USAGE,
        )
    if not (isinstance(secret, str) and CLIENT_SECRET_RE.match(secret)):
        raise AybError("ayb: the sign-in client secret has unexpected characters", EXIT_USAGE)
    return cid, secret


class _Callback(http.server.HTTPServer):
    """The loopback listener for the one browser reply of a sign-in."""

    allow_reuse_address = False

    def __init__(self, state: str):
        self.expected_state = state
        self.result: tuple | None = None
        super().__init__(("127.0.0.1", 0), _CallbackHandler)

    def handle_error(self, request, client_address):
        # The default prints a traceback, which can quote the request line
        # (and so a sign-in code). Nothing is printed; the wait goes on.
        pass


class _CallbackHandler(http.server.BaseHTTPRequestHandler):
    timeout = 10  # a connection that sends nothing cannot hold the listener

    def log_message(self, *args):  # the request line carries the code: never logged
        pass

    def _page(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        server = self.server
        try:
            parts = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
        except ValueError:
            self._page(400, b"")
            return
        if parts.path != "/" or server.result is not None:
            self._page(404, b"")
            return
        got = (query.get("state") or [""])[0]
        if not hmac.compare_digest(got.encode("utf-8"), server.expected_state.encode("utf-8")):
            server.result = ("state",)
        elif "error" in query:
            server.result = ("cancelled",)
        else:
            code = (query.get("code") or [""])[0]
            server.result = ("code", code) if CODE_RE.match(code) else ("nocode",)
        ok = server.result[0] == "code"
        self._page(200, LOGIN_PAGE_OK if ok else LOGIN_PAGE_FAILED)


def open_browser(url: str) -> bool:
    """Open the system browser; any failure only means the reader opens the
    printed address by hand."""
    try:
        import webbrowser

        return bool(webbrowser.open(url, new=1))
    except Exception:
        return False


def _wait_for_callback(server: _Callback, wait_s: int) -> tuple | None:
    deadline = time.monotonic() + wait_s
    while server.result is None:
        left = deadline - time.monotonic()
        if left <= 0:
            return None
        server.timeout = min(left, 1.0)
        with contextlib.suppress(OSError):
            server.handle_request()
    return server.result


def cmd_login(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    cid, secret = _client_settings(args, env)
    wait_s = args.wait
    if not LOGIN_WAIT_MIN_S <= wait_s <= LOGIN_WAIT_MAX_S:
        raise AybError(
            f"ayb: --wait takes {LOGIN_WAIT_MIN_S} to {LOGIN_WAIT_MAX_S} seconds", EXIT_USAGE
        )
    # Before the browser opens: a saved file that cannot be read is never
    # overwritten, so other services' sign-ins are not dropped (put reads it
    # again before writing).
    SignInStore(signin_file(env)).load_all()
    verifier = _b64url(secrets.token_bytes(64))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = secrets.token_urlsafe(32)
    server = _Callback(state)
    try:
        redirect_uri = f"http://127.0.0.1:{server.server_address[1]}/"
        url = (
            GOOGLE_AUTH_URL
            + "?"
            + urllib.parse.urlencode(
                {
                    "client_id": cid,
                    "redirect_uri": redirect_uri,
                    "response_type": "code",
                    "scope": SIGNIN_SCOPE,
                    "access_type": "offline",
                    "state": state,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                }
            )
        )
        if args.no_browser:
            print("ayb: open this address in a browser to sign in:", file=sys.stderr)
        else:
            print(
                "ayb: opening the browser for Google sign-in; if none opens, open this address:",
                file=sys.stderr,
            )
        print(url, file=sys.stderr)
        sys.stderr.flush()
        if not args.no_browser:
            open_browser(url)
        try:
            result = _wait_for_callback(server, wait_s)
        except KeyboardInterrupt:
            raise AybError(
                LOGIN_FAILED.format(reason="stopped before the browser replied"),
                EXIT_LOGIN_FAILED,
            ) from None
    finally:
        server.server_close()
    if result is None:
        raise AybError(f"ayb: no sign-in reply within {wait_s} s; nothing was saved", EXIT_TIMEOUT)
    reasons = {
        "state": "the browser reply did not match this sign-in (state)",
        "cancelled": "sign-in was cancelled or refused in the browser",
        "nocode": "the browser reply carried no code",
    }
    if result[0] != "code":
        raise AybError(LOGIN_FAILED.format(reason=reasons[result[0]]), EXIT_LOGIN_FAILED)
    reply = _post_form(
        GOOGLE_TOKEN_URL,
        {
            "client_id": cid,
            "client_secret": secret,
            "code": result[1],
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
    )
    if reply.status in (400, 401):
        raise AybError(
            LOGIN_FAILED.format(reason="Google did not accept the sign-in code"), EXIT_LOGIN_FAILED
        )
    if not 200 <= reply.status < 300:
        raise AybError(
            f"ayb: Google's sign-in service answered with HTTP {int(reply.status)}; "
            "nothing was saved; try again later",
            EXIT_UNAVAILABLE,
        )
    data = _token_reply(reply)
    id_token, refresh = data.get("id_token"), data.get("refresh_token")
    if not (
        isinstance(id_token, str)
        and JWT_RE.match(id_token)
        and isinstance(refresh, str)
        and OPAQUE_RE.match(refresh)
    ):
        raise AybError(
            LOGIN_FAILED.format(reason="Google sent a reply this version does not understand"),
            EXIT_LOGIN_FAILED,
        )
    entry = {
        "client_id": cid,
        "client_secret": secret,
        "refresh_token": refresh,
        "id_token": id_token,
        "id_token_exp": token_expiry(id_token, data.get("expires_in"), time.time()),
        "saved": time.strftime("%Y-%m-%d", time.gmtime()),
    }
    path = signin_file(env)
    try:
        SignInStore(path).put(target.origin, entry)
    except OSError:
        raise AybError(
            LOGIN_FAILED.format(reason="the sign-in file could not be written"), EXIT_LOGIN_FAILED
        ) from None
    print("\n".join(["SIGNED IN", f"Service: {target.origin}", f"Saved in: {path}"]))
    if env.get("AYB_AUTH"):
        sys.stdout.flush()
        print(PASSWORD_WINS, file=sys.stderr)
    return EXIT_OK


def cmd_logout(args, env: dict) -> int:
    target = target_from_env(env, args.binder)
    try:
        removed = SignInStore(signin_file(env)).delete(target.origin)
    except OSError:
        raise AybError("ayb: the sign-in file could not be written", EXIT_INTERNAL) from None
    if removed:
        print("\n".join(["SIGNED OUT", f"Service: {target.origin}"]))
    else:
        print(
            "\n".join(
                [
                    "NOT SIGNED IN",
                    f"Service: {target.origin}",
                    "No Google sign-in was saved for this service.",
                ]
            )
        )
    return EXIT_OK


# ------------------------------------------------------------------ main


def _add_text_args(p) -> None:
    p.add_argument("words", nargs="*", help="the text (prefer --text-file)")
    src = p.add_mutually_exclusive_group()
    src.add_argument(
        "--text-file",
        help="read the text from this UTF-8 file, then remove the file (what the skills use)",
    )
    src.add_argument("--stdin", action="store_true", help="read the text from standard input")


EXIT_HELP = (
    "Exit codes: 0 ok, 2 usage or setup, 3 follow-up not possible, 10 password "
    "refused, 11 binder not served, 12 address blocks scripts, 13 request rejected, "
    "14 daily limit, 15 service unavailable, 16 timeout, 17 network failure, "
    "18 redirect, 19 other HTTP status, 20 reply not understood, 21 internal error, "
    "22 no topic map or topic not on it, 23 service cannot do stored-only topic reads, "
    "24 Google sign-in refused, 25 saved Google sign-in expired or revoked, "
    "26 sign-in did not complete, 27 service needs Google sign-in (or no sign-in "
    "for the default service), "
    "28 no saved answer to rate, 29 answer too long to rate, "
    "30 saved sign-in file could not be read."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ayb.py",
        description=(
            "Ask an Ask Your Binder service. Reads AYB_URL, and AYB_AUTH or the saved "
            "Google sign-in. The binder is the last part of AYB_URL unless a command is "
            "given --binder <id>; run `tenants` to list the binders you may open. With "
            f"AYB_URL and AYB_AUTH unset, the address is {DEFAULT_URL}."
        ),
        epilog=EXIT_HELP,
    )
    parser.add_argument("--version", action="version", version=f"ayb {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser(
        "ask",
        epilog=EXIT_HELP,
        help="ask a question (one model-backed question)",
        description=(
            "Ask the binder a question. A question starts a new conversation and is "
            "remembered as the current one; --follow-up continues the current one."
        ),
    )
    _add_text_args(ask)
    ask.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")
    mode = ask.add_mutually_exclusive_group()
    mode.add_argument(
        "--follow-up",
        action="store_true",
        help="continue the current conversation (checked with the service first)",
    )
    mode.add_argument(
        "--no-memory",
        action="store_true",
        help="load, send and save no conversation state; the current one is left untouched",
    )
    ask.add_argument("--session-key", help="key of the calling session (keeps conversations apart)")
    ask.add_argument("--state-dir", help="folder for the conversation pointer file")
    ask.add_argument("--json", action="store_true", help="print the service's JSON (ASCII)")

    find = sub.add_parser(
        "find",
        epilog=EXIT_HELP,
        help="list passages holding the words (no model call)",
        description="Exact-word search: passages that hold the words, per document.",
    )
    _add_text_args(find)
    find.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")
    find.add_argument("--json", action="store_true", help="print the service's JSON (ASCII)")

    outline = sub.add_parser(
        "outline",
        epilog=EXIT_HELP,
        help="print the binder's topic outline (no model call)",
        description=(
            "The binder's topic map as an outline: topic id, label and description, "
            "plus the Fingerprint that topic needs."
        ),
    )
    outline.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")
    outline.add_argument("--under", help="print only this topic's branch, with full descriptions")
    outline.add_argument("--json", action="store_true", help="print the service's JSON (ASCII)")

    topic = sub.add_parser(
        "topic",
        epilog=EXIT_HELP,
        help="print a topic's stored summary with its sources (no model call)",
        description=(
            "Read one topic's stored summary. A topic with no stored summary answers "
            "NOT_STORED and nothing is generated, unless --allow-generate is given."
        ),
    )
    topic.add_argument("--node", required=True, help="topic id from the outline, e.g. 0.2.1")
    topic.add_argument(
        "--fingerprint", required=True, help="the outline's Fingerprint line, as printed"
    )
    topic.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")
    topic.add_argument(
        "--allow-generate",
        action="store_true",
        help="compose the summary when none is stored (one model-backed question)",
    )
    topic.add_argument("--json", action="store_true", help="print the reply as JSON (ASCII)")

    tenants = sub.add_parser(
        "tenants",
        epilog=EXIT_HELP,
        help="list the binders this sign-in may open, with the --binder option for each",
        description=(
            "List the binders of the service in AYB_URL that this sign-in may open, each "
            "with the exact --binder option to use. Uses no questions."
        ),
    )
    tenants.add_argument("--json", action="store_true", help="print the service's JSON (ASCII)")
    tenants.add_argument("--binder", help=argparse.SUPPRESS)

    feedback = sub.add_parser(
        "feedback",
        epilog=EXIT_HELP,
        help="rate the last answer of the saved conversation (no model call)",
        description=(
            "Rate the last answer of the conversation saved for this binder and session "
            "key: up, down (with an optional --note) or none (takes back a rating). "
            "Uses no questions."
        ),
    )
    feedback.add_argument("verdict", choices=["up", "down", "none"])
    notes = feedback.add_mutually_exclusive_group()
    notes.add_argument("--note", help="why the answer was not useful (only with down)")
    notes.add_argument(
        "--note-file",
        help="read the note from this UTF-8 file, then remove the file (what the skill uses)",
    )
    feedback.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")
    feedback.add_argument("--session-key", help="key of the calling session (as given to ask)")
    feedback.add_argument("--state-dir", help="folder of the conversation pointer file")
    feedback.add_argument("--json", action="store_true", help="print the result as JSON (ASCII)")

    status = sub.add_parser(
        "status",
        help="check the service, the binder and the password (no model call)",
        epilog=EXIT_HELP,
    )
    status.add_argument("--binder", help="binder id; replaces the last segment of AYB_URL")

    login = sub.add_parser(
        "login",
        epilog=EXIT_HELP,
        help="sign in once with Google for a service behind Google sign-in",
        description=(
            "Sign in once in the browser for the service in AYB_URL and save the sign-in "
            "for that service on this computer. Needs the Desktop sign-in client the "
            "service owner sends: --client-file, or AYB_OAUTH_CLIENT_ID and "
            "AYB_OAUTH_CLIENT_SECRET."
        ),
    )
    login.add_argument("--client-file", help="the client file the service owner sent (JSON)")
    login.add_argument("--client-id", help="the client id, when not in the client file")
    login.add_argument("--no-browser", action="store_true", help="only print the address to open")
    login.add_argument(
        "--wait",
        type=int,
        default=LOGIN_WAIT_DEFAULT_S,
        help=f"seconds to wait for the browser (default {LOGIN_WAIT_DEFAULT_S})",
    )
    login.add_argument("--binder", help=argparse.SUPPRESS)

    logout = sub.add_parser(
        "logout",
        epilog=EXIT_HELP,
        help="forget the saved Google sign-in for the service in AYB_URL",
    )
    logout.add_argument("--binder", help=argparse.SUPPRESS)
    return parser


# Replies the service gives before it takes a question from the daily limit.
NOT_CHARGED = {
    EXIT_AUTH,
    EXIT_BINDER,
    EXIT_BLOCKED,
    EXIT_REJECTED,
    EXIT_DAILY_LIMIT,
    EXIT_REDIRECT,
    EXIT_NO_MAP,
    EXIT_NO_STORED_ONLY,
    EXIT_SIGNIN_REFUSED,
    EXIT_SIGNIN_EXPIRED,
    EXIT_SIGNIN_NEEDED,
}


def main(argv: list[str] | None = None) -> int:
    _setup_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    args.sent = False
    not_sent = False
    env = dict(os.environ)
    handlers = {
        "ask": cmd_ask,
        "find": cmd_find,
        "outline": cmd_outline,
        "topic": cmd_topic,
        "tenants": cmd_tenants,
        "feedback": cmd_feedback,
        "status": cmd_status,
        "login": cmd_login,
        "logout": cmd_logout,
    }
    try:
        # The text file is read and removed first, before any setup check,
        # so a failed setup never leaves a question on disk.
        args.preread = read_text_file(args.text_file) if getattr(args, "text_file", None) else None
        note_file = getattr(args, "note_file", None)
        args.prenote = read_text_file(note_file) if note_file else None
        return handlers[args.command](args, env)
    except AybError as exc:
        print(exc.message, file=sys.stderr)
        if exc.service_text:
            print("\n".join(quote([exc.service_text])), file=sys.stderr)
        code = exc.code
        not_sent = exc.not_sent
    except Exception:
        # Last resort: a fixed line, never exception text (it can hold a URL,
        # a header or a cookie).
        print("ayb: internal error; nothing more is shown", file=sys.stderr)
        code = EXIT_INTERNAL
    if args.command not in ("status", "login", "logout"):
        if args.sent and code not in NOT_CHARGED and not not_sent:
            line = "Questions used: 1 (may have been counted)"
        else:
            line = "Questions used: 0"
        print(line, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
