"""Shared test fixtures: a scripted local HTTP server that stands in for every source.

No real source is contacted: every URL in the test config points at 127.0.0.1, and a guard refuses
any outgoing connection to another address.

How the fake host answers:
- `server.add(path, responder)`: `responder(request) -> Reply` decides the answer to every GET of that
  path (the query string is not part of the path; the parsed query is in `request.query`);
- `server.add_static(path, body, status=200, headers=None)` / `server.add_json(path, obj)`: always the
  same answer;
- each path can queue one-off answers (`server.script(path, [...])`), consumed in order before the
  responder: `Reply(...)`, `Drop(after)` (send the headers of the normal answer, `after` body bytes,
  then close), `Delay(seconds)` (wait, then answer normally);
- an unknown path -> 404.
Every request is recorded with its path, parsed query (`dict[str, str]`, last value wins), headers
(names lower-cased) and the status sent back.
Adapted from the fake host of `nyc-rideshare-analysis/tests/conftest.py` for API answers.
"""
import json
import socket
import sys
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@dataclass
class Reply:
    status: int = 200
    body: bytes = b""
    headers: dict = field(default_factory=dict)

    @staticmethod
    def json(obj, status=200, headers=None):
        return Reply(status, json.dumps(obj).encode("utf-8"),
                     {"Content-Type": "application/json", **(headers or {})})


@dataclass
class Drop:
    """Start the normal answer, send `after` body bytes, then close the connection."""
    after: int


@dataclass
class Delay:
    """Wait `seconds`, then answer normally (used to trigger the client timeout)."""
    seconds: float


@dataclass
class Request:
    path: str
    query: dict
    headers: dict
    status: int | None = None


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False

    def handle_error(self, request, client_address):
        pass


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    host = None

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        parts = urlsplit(self.path)
        rec = Request(parts.path, dict(parse_qsl(parts.query, keep_blank_values=True)),
                      {k.lower(): v for k, v in self.headers.items()})
        with self.host.lock:
            self.host.requests.append(rec)
            responder = self.host.routes.get(parts.path)
            queue = self.host.scripts.get(parts.path)
            action = queue.pop(0) if queue else None
        kind = type(action).__name__          # class name, not isinstance: conftest is imported twice
        if kind == "Delay":
            time.sleep(action.seconds)
            action, kind = None, "NoneType"
        if kind == "Reply":
            reply, drop = action, None
        else:
            drop = action.after if kind == "Drop" else None
            reply = responder(rec) if responder is not None else Reply(404, b"not found")
        self._send(rec, reply, drop)

    def _send(self, rec, reply, drop_after):
        self.send_response_only(reply.status)
        headers = {"Content-Length": str(len(reply.body)), **reply.headers}
        for name, value in headers.items():
            self.send_header(name, str(value))
        self.end_headers()
        rec.status = reply.status
        body = reply.body if drop_after is None else reply.body[:drop_after]
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True


class ScriptedServer:
    def __init__(self):
        self.routes = {}
        self.scripts = {}
        self.requests: list[Request] = []
        self.lock = threading.Lock()
        handler = type("Handler", (_Handler,), {"host": self})
        self._httpd = _HTTPServer(("127.0.0.1", 0), handler)
        self.base = f"http://127.0.0.1:{self._httpd.server_address[1]}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, kwargs={"poll_interval": 0.05},
                                        daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._httpd.shutdown()
        self._httpd.server_close()

    def url(self, path):
        return self.base + path

    def add(self, path, responder):
        self.routes[path] = responder

    def add_static(self, path, body, status=200, headers=None):
        reply = Reply(status, body if isinstance(body, bytes) else body.encode("utf-8"), headers or {})
        self.routes[path] = lambda request: reply

    def add_json(self, path, obj, status=200):
        reply = Reply.json(obj, status)
        self.routes[path] = lambda request: reply

    def script(self, path, actions):
        self.scripts.setdefault(path, []).extend(actions)

    def requests_for(self, path=None):
        return [r for r in self.requests if path is None or r.path == path]


class SleepRecorder:
    """Stands in for time.sleep: records the pause lengths, never sleeps."""

    def __init__(self):
        self.calls: list = []

    def __call__(self, seconds):
        self.calls.append(seconds)


@pytest.fixture
def server():
    s = ScriptedServer()
    s.start()
    yield s
    s.stop()


@pytest.fixture
def sleeper():
    return SleepRecorder()


@pytest.fixture
def free_port():
    """A local port with nothing listening on it (connection refused)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


@pytest.fixture(autouse=True)
def _local_network_only(monkeypatch):
    """No proxies, and no connection to anything but this machine."""
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    real = socket.create_connection

    def guarded(address, *args, **kwargs):
        if address[0] not in _LOOPBACK:
            raise OSError(f"test guard: no network access to {address[0]}")
        return real(address, *args, **kwargs)

    monkeypatch.setattr(socket, "create_connection", guarded)
