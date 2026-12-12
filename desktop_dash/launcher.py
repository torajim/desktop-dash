"""Starts the local server and opens the dashboard full screen on the chosen monitor.

On Windows the page opens in its own Edge (or Chrome) app window, with no tabs
or address bar, on the secondary monitor. Closing that window stops the app.
On other systems it opens in the default browser, which is handy for development.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__
from .config import load_config, user_data_dir
from .server import APP_ID, create_server

log = logging.getLogger("desktop_dash")


# --------------------------------------------------------------------------- monitors

def list_monitors() -> list[dict[str, Any]]:
    """Monitors in Windows' order, each with its virtual-desktop rectangle."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    user32 = ctypes.windll.user32
    monitors: list[dict[str, Any]] = []
    proc_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )

    def callback(hmon, _hdc, _rect, _data):  # noqa: ANN001 - ctypes callback
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            monitors.append(
                {
                    "left": r.left,
                    "top": r.top,
                    "width": r.right - r.left,
                    "height": r.bottom - r.top,
                    "primary": bool(info.dwFlags & 1),
                }
            )
        return 1

    user32.EnumDisplayMonitors(None, None, proc_type(callback), 0)
    return monitors


def pick_monitor(monitors: list[dict[str, Any]], choice: Any) -> dict[str, Any] | None:
    if not monitors:
        return None
    if isinstance(choice, int) or (isinstance(choice, str) and choice.isdigit()):
        index = int(choice)
        if 0 <= index < len(monitors):
            return monitors[index]
        log.warning("Monitor %s not found; %d connected", index, len(monitors))
    if choice == "primary":
        return next((m for m in monitors if m["primary"]), monitors[0])
    secondary = [m for m in monitors if not m["primary"]]
    if secondary:
        return secondary[0]
    log.info("Only one monitor found; using it")
    return monitors[0]


def wait_for_monitors(choice: Any, timeout: float) -> list[dict[str, Any]]:
    """At sign-in a second monitor can show up a few seconds late; wait for it."""
    deadline = time.time() + timeout
    monitors = list_monitors()
    while choice == "secondary" and len(monitors) < 2 and time.time() < deadline:
        time.sleep(2)
        monitors = list_monitors()
    return monitors


# --------------------------------------------------------------------------- browser

def find_browser(pref: str) -> str | None:
    if pref not in ("auto", "edge", "chrome"):
        return pref if Path(pref).is_file() else None
    roots = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    edge = [Path(r) / "Microsoft/Edge/Application/msedge.exe" for r in roots if r]
    chrome = [Path(r) / "Google/Chrome/Application/chrome.exe" for r in roots if r]
    order = {"auto": edge + chrome, "edge": edge, "chrome": chrome}[pref]
    for path in order:
        if path.is_file():
            return str(path)
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def browser_args(url: str, monitor: dict[str, Any] | None, profile: Path) -> list[str]:
    args = [
        f"--app={url}",
        f"--user-data-dir={profile}",
        "--start-fullscreen",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-session-crashed-bubble",
        "--hide-crash-restore-bubble",
        "--disable-features=Translate,msEdgeSidebarV2,msUndersideButton",
        "--autoplay-policy=no-user-gesture-required",
    ]
    if monitor:
        # Put the window inside the chosen monitor; full screen then fills that monitor.
        args.append(f"--window-position={monitor['left'] + 40},{monitor['top'] + 40}")
        args.append("--window-size=1280,720")
    return args


# --------------------------------------------------------------------------- app

def already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as resp:
            return json.loads(resp.read()).get("app") == APP_ID
    except Exception:  # noqa: BLE001
        return False


def setup_logging(verbose: bool) -> None:
    handlers: list[logging.Handler] = []
    log_dir = user_data_dir()
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_dir / "desktop-dash.log", encoding="utf-8"))
    except OSError:
        pass
    if not getattr(sys, "frozen", False):
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="desktop-dash", description="Full-screen dashboard for a secondary monitor")
    p.add_argument("--config", help="path to a config.json")
    p.add_argument("--port", type=int, help="local port (default 8765)")
    p.add_argument("--monitor", help='"secondary", "primary" or a monitor number')
    p.add_argument("--delay", type=float, default=0, help="seconds to wait before starting (useful at sign-in)")
    p.add_argument("--server-only", action="store_true", help="run the server without opening a window")
    p.add_argument("--demo", action="store_true", help="show made-up data, no network needed")
    p.add_argument("--list-monitors", action="store_true", help="print connected monitors and exit")
    p.add_argument("--check", action="store_true", help="test every data source once and exit")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--version", action="version", version=__version__)
    return p.parse_args(argv)


def _ensure_streams() -> None:
    """A windowed (no console) exe has no stdout/stderr; send prints to a file."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        user_data_dir().mkdir(parents=True, exist_ok=True)
        out = open(user_data_dir() / "console.txt", "w", encoding="utf-8")  # noqa: SIM115
    except OSError:
        out = open(os.devnull, "w")  # noqa: SIM115
    sys.stdout = sys.stdout or out
    sys.stderr = sys.stderr or out


def _utf8_console() -> None:
    """Windows consoles default to a legacy code page that can't print Korean."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    _ensure_streams()
    _utf8_console()
    args = parse_args(argv)
    setup_logging(args.verbose)
    cfg = load_config(args.config)
    if args.port:
        cfg["port"] = args.port
    if args.monitor:
        cfg["monitor"] = args.monitor

    if args.list_monitors:
        for i, m in enumerate(list_monitors()):
            print(f"{i}: {m['width']}x{m['height']} at ({m['left']},{m['top']}){' primary' if m['primary'] else ''}")
        return 0
    if args.check:
        from .check import run_checks

        return run_checks(cfg)

    if args.delay > 0:
        time.sleep(args.delay)

    port = int(cfg["port"])
    url = f"http://127.0.0.1:{port}/"
    if already_running(port):
        log.info("Desktop Dash is already running on port %d", port)
        return 0

    server = create_server(cfg, demo=args.demo)
    thread = threading.Thread(target=server.serve_forever, name="http", daemon=True)
    thread.start()
    log.info("Serving %s (demo=%s)", url, args.demo)

    try:
        if args.server_only:
            while True:
                time.sleep(3600)

        browser = find_browser(cfg["browser"]) if os.name == "nt" else None
        if not browser:
            if os.name == "nt":
                log.error("Microsoft Edge or Google Chrome was not found; opening the default browser")
            webbrowser.open(url)
            while True:
                time.sleep(3600)

        monitors = wait_for_monitors(cfg["monitor"], timeout=20)
        monitor = pick_monitor(monitors, cfg["monitor"])
        log.info("Monitors %s; using %s", monitors, monitor)
        profile = user_data_dir() / "browser-profile"
        profile.mkdir(parents=True, exist_ok=True)
        cmd = [browser, *browser_args(url, monitor, profile)]
        log.info("Launching %s", cmd)
        started = time.time()
        proc = subprocess.Popen(cmd)  # noqa: S603 - our own fixed arguments
        proc.wait()
        if time.time() - started < 5:
            # The browser handed the window to an already open instance of the
            # same profile; keep serving until that window is closed.
            log.info("Browser handed off to an existing window; keeping the server running")
            while True:
                time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
