"""Contract tests for src/fetch.py (docs/collect.md, "Shared rules").

All HTTP goes to the scripted local server of conftest.py. Retry count, pauses and caps are set to
values that differ from config/settings.yaml, so a test passes only if the code reads them from cfg.
"""
import copy

import pytest

from src import fetch, settings
from tests.conftest import Delay, Drop, Reply

RETRIES = 2            # real file: 4
RETRY_PAUSE = 17       # real file: 70
MAX_RETRY_AFTER = 33   # real file: 600
UA = "stephen-king-catalog/0.1 (+https://github.com/pavel-polozhii)"


@pytest.fixture
def cfg():
    c = copy.deepcopy(settings.load())
    c["http"].update(retries=RETRIES, retry_pause_s=RETRY_PAUSE, max_retry_after_s=MAX_RETRY_AFTER,
                     timeout_s=1)
    return c


def test_real_config_signature_has_contact():
    assert settings.load()["source"]["user_agent"] == UA


def test_ok_answer_with_signature_and_params(server, cfg, sleeper):
    server.add_static("/a", b"hello")
    ans = fetch.get(server.url("/a"), cfg, params={"x": "1 2", "y": "ü"}, sleep=sleeper)
    assert ans.status == 200 and ans.body == b"hello"
    (req,) = server.requests
    assert req.headers["user-agent"] == UA
    assert req.query == {"x": "1 2", "y": "ü"}
    assert sleeper.calls == []


def test_extra_headers_do_not_replace_signature(server, cfg, sleeper):
    server.add_static("/a", b"x")
    fetch.get(server.url("/a"), cfg, headers={"Accept": "application/json", "User-Agent": "other"},
              sleep=sleeper)
    (req,) = server.requests
    assert req.headers["user-agent"] == UA
    assert req.headers["accept"] == "application/json"


def test_answer_headers_lower_cased(server, cfg, sleeper):
    server.add_static("/a", b"x", headers={"X-Thing": "v"})
    ans = fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert ans.headers["x-thing"] == "v"


def test_404_is_error_unless_allowed(server, cfg, sleeper):
    with pytest.raises(fetch.FetchError):
        fetch.get(server.url("/missing"), cfg, sleep=sleeper)
    assert len(server.requests) == 1 and sleeper.calls == []
    ans = fetch.get(server.url("/missing"), cfg, allow_404=True, sleep=sleeper)
    assert ans.status == 404
    assert fetch.get_json(server.url("/missing"), cfg, allow_404=True, sleep=sleeper) is None
    assert len(server.requests) == 3 and sleeper.calls == []


@pytest.mark.parametrize("status", [403, 429, 500, 502, 503, 504])
def test_refusals_and_server_errors_are_retried(server, cfg, sleeper, status):
    server.add_static("/a", b"ok")
    server.script("/a", [Reply(status)])
    ans = fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert ans.body == b"ok"
    assert [r.status for r in server.requests] == [status, 200]
    assert sleeper.calls == [RETRY_PAUSE]


def test_retry_after_is_honoured(server, cfg, sleeper):
    server.add_static("/a", b"ok")
    server.script("/a", [Reply(429, headers={"Retry-After": "5"})])
    fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert sleeper.calls == [5]


def test_retry_after_is_capped(server, cfg, sleeper):
    server.add_static("/a", b"ok")
    server.script("/a", [Reply(503, headers={"Retry-After": "10000"})])
    fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert sleeper.calls == [MAX_RETRY_AFTER]


def test_gives_up_after_retries(server, cfg, sleeper):
    server.add_static("/a", b"", status=503)
    with pytest.raises(fetch.FetchError) as e:
        fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert "/a" in str(e.value)
    assert len(server.requests) == RETRIES + 1
    assert sleeper.calls == [RETRY_PAUSE] * RETRIES


@pytest.mark.parametrize("status", [400, 401, 410])
def test_other_statuses_fail_at_once(server, cfg, sleeper, status):
    server.add_static("/a", b"", status=status)
    with pytest.raises(fetch.FetchError):
        fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert len(server.requests) == 1 and sleeper.calls == []


def test_dropped_body_is_retried(server, cfg, sleeper):
    server.add_static("/a", b"0123456789" * 50)
    server.script("/a", [Drop(after=10)])
    ans = fetch.get(server.url("/a"), cfg, sleep=sleeper)
    assert ans.body == b"0123456789" * 50
    assert len(server.requests) == 2 and sleeper.calls == [RETRY_PAUSE]


def test_timeout_is_retried(server, cfg, sleeper):
    server.add_static("/a", b"ok")
    server.script("/a", [Delay(2.5)])
    assert fetch.get(server.url("/a"), cfg, sleep=sleeper).body == b"ok"
    assert sleeper.calls == [RETRY_PAUSE]


def test_refused_connection_is_retried_then_error(cfg, sleeper, free_port):
    with pytest.raises(fetch.FetchError):
        fetch.get(f"http://127.0.0.1:{free_port}/a", cfg, sleep=sleeper)
    assert sleeper.calls == [RETRY_PAUSE] * RETRIES


def test_json_parsed(server, cfg, sleeper):
    server.add_json("/j", {"a": [1, 2]})
    assert fetch.get_json(server.url("/j"), cfg, sleep=sleeper) == {"a": [1, 2]}


def test_json_broken_body_is_retried(server, cfg, sleeper):
    server.add_json("/j", {"ok": True})
    server.script("/j", [Reply(200, b"java.util.concurrent.TimeoutException")])
    assert fetch.get_json(server.url("/j"), cfg, sleep=sleeper) == {"ok": True}
    assert len(server.requests) == 2 and sleeper.calls == [RETRY_PAUSE]


def test_json_always_broken_is_error(server, cfg, sleeper):
    server.add_static("/j", b"<html>not json</html>")
    with pytest.raises(fetch.FetchError):
        fetch.get_json(server.url("/j"), cfg, sleep=sleeper)
    assert len(server.requests) == RETRIES + 1
