"""Shared requests: the program's signature, retries and pauses (docs/collect.md, "Shared rules").

A refusal, a rate limit, a server error, a dropped connection or a broken body is waited out and
retried; when the retries are used up it is a FetchError, never "nothing new".
"""
import http.client
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlencode


class FetchError(Exception):
    """Any failure to get a source's answer; the CLI prints it and exits 1."""


@dataclass
class Answer:
    status: int
    body: bytes
    headers: dict = field(default_factory=dict)   # names lower-cased


_RETRY_STATUSES = {403, 429}


class _Retry(Exception):
    """One attempt failed in a way that is worth another try; the text names the problem."""

    def __init__(self, problem, retry_after=None):
        super().__init__(problem)
        self.problem = problem
        self.retry_after = retry_after


def _full_url(url, params):
    if not params:
        return url
    return url + ("&" if "?" in url else "?") + urlencode(params)


def _attempt(url, cfg, headers, allow_404):
    """One GET. Returns an Answer, or raises _Retry (try again) or FetchError (give up now)."""
    # The signature goes last so that extra headers can never replace it.
    sent = {k: v for k, v in (headers or {}).items() if k.lower() != "user-agent"}
    sent["User-Agent"] = cfg["source"]["user_agent"]
    request = urllib.request.Request(url, headers=sent, method="GET")
    try:
        try:
            with urllib.request.urlopen(request, timeout=cfg["http"]["timeout_s"]) as response:
                status, body, got = response.status, response.read(), response.headers
        except urllib.error.HTTPError as e:
            status, body, got = e.code, e.read(), e.headers
    except (OSError, http.client.HTTPException) as e:    # timeouts, refused or dropped connections
        raise _Retry(f"{type(e).__name__}: {e}") from e
    answer = Answer(status, body, {k.lower(): v for k, v in got.items()})
    if status == 200:
        declared = answer.headers.get("content-length")
        if declared is not None and declared.isdigit() and len(body) < int(declared):
            raise _Retry(f"body of {len(body)} bytes, shorter than Content-Length {declared}")
        return answer
    if status == 404 and allow_404:
        return answer
    if status in _RETRY_STATUSES or status >= 500:
        raise _Retry(f"status {status}", answer.headers.get("retry-after"))
    raise FetchError(f"{url}: status {status}")


def _wait(error, cfg):
    """Seconds to wait before the next attempt: the server's Retry-After (capped) or the usual pause."""
    http_cfg = cfg["http"]
    try:
        seconds = int(str(error.retry_after).strip())
    except (TypeError, ValueError):
        return http_cfg["retry_pause_s"]
    return min(max(seconds, 0), http_cfg["max_retry_after_s"])


def _fetch(url, cfg, params, headers, allow_404, sleep, parse):
    """GET with retries. `parse(answer)` may raise ValueError: a broken body is retried too."""
    url = _full_url(url, params)
    retries = cfg["http"]["retries"]
    problem = None
    for attempt in range(retries + 1):
        try:
            answer = _attempt(url, cfg, headers, allow_404)
            return parse(answer)
        except _Retry as e:
            problem, error = e.problem, e
        except ValueError as e:
            problem, error = f"broken answer: {e}", _Retry(str(e))
        if attempt < retries:
            sleep(_wait(error, cfg))
    raise FetchError(f"{url}: {problem} (after {retries + 1} attempts)")


def get(url, cfg, params=None, headers=None, allow_404=False, sleep=time.sleep) -> Answer:
    return _fetch(url, cfg, params, headers, allow_404, sleep, lambda answer: answer)


def get_json(url, cfg, params=None, headers=None, allow_404=False, sleep=time.sleep):
    def parse(answer):
        if answer.status == 404:
            return None
        return json.loads(answer.body.decode("utf-8"))    # JSONDecodeError and UnicodeDecodeError are ValueErrors
    return _fetch(url, cfg, params, headers, allow_404, sleep, parse)
