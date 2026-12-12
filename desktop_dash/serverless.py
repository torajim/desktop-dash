"""Shared handler for the Vercel functions in api/.

Each function fetches one source and returns the same JSON shape as the local
server. Vercel's CDN caches the answer for the source's refresh interval, so
the upstream sites see at most one request per interval however many screens
are open.
"""

from __future__ import annotations

import json
import logging
import time
from http.server import BaseHTTPRequestHandler
from typing import Any

from . import __version__
from .config import DEFAULTS, load_config
from .sources import FETCHERS

log = logging.getLogger(__name__)
CFG = load_config()


def public_config(cfg: dict[str, Any] = CFG) -> dict[str, Any]:
    return {
        "refresh": cfg["refresh"],
        "ticker_speed": cfg["ticker_speed"],
        "pixel_shift": cfg["pixel_shift"],
        "cities": [c["name"] for c in cfg["cities"]],
        "version": __version__,
    }


def build(name: str, cfg: dict[str, Any] = CFG) -> tuple[dict[str, Any], str]:
    """Body and Cache-Control header for one source."""
    if name == "config":
        return public_config(cfg), "public, s-maxage=3600, stale-while-revalidate=86400"
    ttl = max(5, int(float(cfg["refresh"].get(name, DEFAULTS["refresh"].get(name, 60))) * 0.9))
    try:
        data = FETCHERS[name](cfg)
        body = {"ok": True, "stale": False, "updated_at": time.time(), "data": data}
        return body, f"public, s-maxage={ttl}, stale-while-revalidate={max(60, ttl * 4)}"
    except Exception as exc:  # noqa: BLE001 - report to the page, don't cache
        log.warning("%s failed: %s", name, exc)
        body = {"ok": False, "stale": True, "updated_at": None, "data": None, "error": str(exc)}
        return body, "no-store"


def respond(handler: BaseHTTPRequestHandler, name: str) -> None:
    body, cache = build(name)
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", cache)
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.end_headers()
    handler.wfile.write(raw)
