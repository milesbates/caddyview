"""Tiny HTTP helpers (stdlib only — no third-party deps for the reference engine)."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

USER_AGENT = "CaddyView/0.1 (golf caddy reference engine)"
DEFAULT_TIMEOUT = 60


class NetworkError(RuntimeError):
    pass


def get_json(url: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001 - normalize to one error type for callers
        raise NetworkError(f"GET {url} failed: {e}") from e


def post_form_json(url: str, fields: dict[str, str], timeout: int = DEFAULT_TIMEOUT) -> dict:
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001
        raise NetworkError(f"POST {url} failed: {e}") from e
