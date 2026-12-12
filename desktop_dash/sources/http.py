"""Small HTTP helper on top of urllib, so the app needs no third-party packages."""

from __future__ import annotations

import gzip
import json
import urllib.request
import zlib
from typing import Any

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 desktop-dash/0.1"
)
TIMEOUT = 8


def fetch_bytes(url: str, *, headers: dict[str, str] | None = None, timeout: float = TIMEOUT) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
            **(headers or {}),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
        encoding = (resp.headers.get("Content-Encoding") or "").lower()
    if encoding == "gzip":
        data = gzip.decompress(data)
    elif encoding == "deflate":
        data = zlib.decompress(data)
    return data


def fetch_json(url: str, **kwargs: Any) -> Any:
    return json.loads(fetch_bytes(url, headers={"Accept": "application/json"}, **kwargs).decode("utf-8"))
