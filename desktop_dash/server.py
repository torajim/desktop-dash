"""Local web server: serves the page and a small JSON API that caches upstream data.

Routes
  GET /                 the dashboard page
  GET /api/config       what the page needs to know (intervals, names)
  GET /api/<source>     weather | stocks | crypto | news
  GET /api/health       used to detect an instance that is already running
"""

from __future__ import annotations

import json
import logging
import mimetypes
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from . import __version__
from .config import resource_dir
from .sources import FETCHERS

log = logging.getLogger(__name__)

APP_ID = "desktop-dash"


class Cache:
    """Keeps the last good answer per source and refreshes it at most once per TTL.

    If a refresh fails, the last good answer is returned with stale=True so the
    page keeps showing numbers and can mark them as old.
    """

    def __init__(self, fetchers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]], cfg: dict[str, Any]):
        self.fetchers = fetchers
        self.cfg = cfg
        self.entries: dict[str, dict[str, Any]] = {}
        self.locks = {name: threading.Lock() for name in fetchers}

    def ttl(self, name: str) -> float:
        # Refresh a little early so the page's poll finds fresh data.
        return max(5.0, float(self.cfg["refresh"].get(name, 60)) * 0.9)

    def get(self, name: str) -> dict[str, Any]:
        with self.locks[name]:
            entry = self.entries.get(name)
            now = time.time()
            if entry and now - entry["attempted_at"] < self.ttl(name):
                return entry["body"]
            try:
                data = self.fetchers[name](self.cfg)
                body = {"ok": True, "stale": False, "updated_at": now, "data": data}
            except Exception as exc:  # noqa: BLE001 - report, keep last good data
                log.warning("%s refresh failed: %s", name, exc)
                if entry and entry["body"].get("data") is not None:
                    body = dict(entry["body"], stale=True, error=str(exc))
                else:
                    body = {"ok": False, "stale": True, "updated_at": None, "data": None, "error": str(exc)}
            self.entries[name] = {"attempted_at": now, "body": body}
            return body


def make_handler(cache: Cache, cfg: dict[str, Any], web_root: Path) -> type[BaseHTTPRequestHandler]:
    public_cfg = {
        "refresh": cfg["refresh"],
        "ticker_speed": cfg["ticker_speed"],
        "pixel_shift": cfg["pixel_shift"],
        "cities": [c["name"] for c in cfg["cities"]],
        "version": __version__,
    }

    class Handler(BaseHTTPRequestHandler):
        server_version = f"desktop-dash/{__version__}"

        def log_message(self, fmt: str, *args: Any) -> None:  # quieter than stderr per request
            log.debug("%s - %s", self.address_string(), fmt % args)

        def _send(self, status: int, body: bytes, ctype: str, cache_control: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache_control)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, payload: Any, status: int = 200) -> None:
            self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            path = urlparse(self.path).path
            if path == "/api/health":
                return self._json({"app": APP_ID, "version": __version__})
            if path == "/api/config":
                return self._json(public_cfg)
            if path.startswith("/api/"):
                name = path[len("/api/"):]
                if name in cache.fetchers:
                    return self._json(cache.get(name))
                return self._json({"error": "unknown source"}, HTTPStatus.NOT_FOUND)
            return self._static(path)

        def _static(self, path: str) -> None:
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            target = (web_root / rel).resolve()
            if web_root.resolve() not in target.parents and target != web_root.resolve():
                return self._send(HTTPStatus.FORBIDDEN, b"forbidden", "text/plain")
            if not target.is_file():
                return self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript",):
                ctype += "; charset=utf-8"
            self._send(HTTPStatus.OK, target.read_bytes(), ctype)

    return Handler


def create_server(cfg: dict[str, Any], *, demo: bool = False) -> ThreadingHTTPServer:
    fetchers = FETCHERS
    if demo:
        from . import demo as demo_data

        fetchers = demo_data.FETCHERS
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    mimetypes.add_type("application/manifest+json", ".webmanifest")
    cache = Cache(fetchers, cfg)
    handler = make_handler(cache, cfg, resource_dir() / "web")
    # Bind to localhost only: nothing outside this PC can reach the server.
    server = ThreadingHTTPServer(("127.0.0.1", int(cfg["port"])), handler)
    server.daemon_threads = True
    return server
