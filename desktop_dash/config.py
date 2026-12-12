"""Settings with sensible defaults, optionally overridden by a config.json file.

Where config.json is looked up, first match wins:
  1. the path passed with --config
  2. next to DesktopDash.exe (packaged build) or the repository root (source run)
  3. %APPDATA%\\desktop-dash\\config.json (Windows) or ~/.config/desktop-dash/config.json

Only the keys you set are changed; everything else keeps its default.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

DEFAULTS: dict[str, Any] = {
    "port": 8765,
    # "secondary" picks the first monitor that is not the primary one.
    # A number (0, 1, 2, ...) picks a monitor by its order in Windows.
    "monitor": "secondary",
    # "auto" tries Microsoft Edge first, then Google Chrome.
    # You can also give "edge", "chrome" or a full path to a browser .exe.
    "browser": "auto",
    "cities": [
        {"name": "수원", "lat": 37.2636, "lon": 127.0286},
        {"name": "분당", "lat": 37.3827, "lon": 127.1189},
        {"name": "서울", "lat": 37.5665, "lon": 126.9780},
    ],
    "stocks": [
        {"name": "삼성전자", "code": "005930"},
        {"name": "SK하이닉스", "code": "000660"},
    ],
    "crypto": [
        {"name": "비트코인", "market": "KRW-BTC"},
    ],
    "news_feeds": [
        {"name": "연합뉴스", "url": "https://www.yna.co.kr/rss/news.xml"},
        {"name": "Google 뉴스", "url": "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"},
    ],
    # Seconds between refreshes. The page polls the local server at these
    # intervals, and the server caches upstream answers for the same time.
    "refresh": {
        "weather": 600,
        "stocks": 30,
        "crypto": 10,
        "news": 180,
    },
    # Pixels per second for the news ticker.
    "ticker_speed": 90,
    # Shift the whole layout by a few pixels every few minutes so a screen
    # that stays on all day doesn't keep the same pixels lit.
    "pixel_shift": True,
}


def app_dir() -> Path:
    """Folder that holds the exe (packaged) or the repository root (source)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_dir() -> Path:
    """Folder with the bundled web files."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "desktop_dash"
    return Path(__file__).resolve().parent


def user_config_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home())) / "desktop-dash"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "desktop-dash"


def user_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "desktop-dash"
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "desktop-dash"


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def find_config(explicit: str | None = None) -> Path | None:
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.append(app_dir() / "config.json")
    candidates.append(user_config_dir() / "config.json")
    for path in candidates:
        if path.is_file():
            return path
    return None


def load_config(explicit: str | None = None) -> dict[str, Any]:
    path = find_config(explicit)
    if path is None:
        return copy.deepcopy(DEFAULTS)
    try:
        with path.open(encoding="utf-8-sig") as fh:
            override = json.load(fh)
    except (OSError, ValueError) as exc:
        log.warning("Could not read %s (%s); using defaults", path, exc)
        return copy.deepcopy(DEFAULTS)
    log.info("Using config %s", path)
    return _merge(DEFAULTS, override)
