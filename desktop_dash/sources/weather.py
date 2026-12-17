"""Current weather, today's range and the next hours from Open-Meteo (free, no API key)."""

from __future__ import annotations

import urllib.parse
from typing import Any

from .http import fetch_json

API = "https://api.open-meteo.com/v1/forecast"

# WMO weather codes -> (Korean label, icon key used by the page)
WMO: dict[int, tuple[str, str]] = {
    0: ("맑음", "clear"),
    1: ("대체로 맑음", "clear"),
    2: ("구름 조금", "partly"),
    3: ("흐림", "cloudy"),
    45: ("안개", "fog"),
    48: ("짙은 안개", "fog"),
    51: ("약한 이슬비", "drizzle"),
    53: ("이슬비", "drizzle"),
    55: ("강한 이슬비", "drizzle"),
    56: ("어는 이슬비", "sleet"),
    57: ("어는 이슬비", "sleet"),
    61: ("약한 비", "rain"),
    63: ("비", "rain"),
    65: ("강한 비", "rain"),
    66: ("어는 비", "sleet"),
    67: ("강한 어는 비", "sleet"),
    71: ("약한 눈", "snow"),
    73: ("눈", "snow"),
    75: ("많은 눈", "snow"),
    77: ("싸락눈", "snow"),
    80: ("소나기", "rain"),
    81: ("소나기", "rain"),
    82: ("강한 소나기", "rain"),
    85: ("눈 소나기", "snow"),
    86: ("강한 눈 소나기", "snow"),
    95: ("뇌우", "thunder"),
    96: ("우박 동반 뇌우", "thunder"),
    99: ("강한 우박 뇌우", "thunder"),
}


def build_url(cities: list[dict[str, Any]]) -> str:
    params = {
        "latitude": ",".join(str(c["lat"]) for c in cities),
        "longitude": ",".join(str(c["lon"]) for c in cities),
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,weather_code",
        "hourly": "temperature_2m,precipitation,precipitation_probability,weather_code,is_day",
        "timezone": "Asia/Seoul",
        # A week for the daily list; the hourly view takes the next HOURS hours from it.
        "forecast_days": str(DAYS),
        "wind_speed_unit": "ms",
    }
    return f"{API}?{urllib.parse.urlencode(params)}"


HOURS = 24
DAYS = 7


def _label(code: Any) -> tuple[str, str]:
    if code is None:
        return ("알 수 없음", "cloudy")
    return WMO.get(int(code), ("알 수 없음", "cloudy"))


def parse_hourly(hourly: Any, now: str | None, hours: int = HOURS) -> list[dict[str, Any]]:
    """The next `hours` hours, starting with the hour that holds `now` (local time)."""
    if not isinstance(hourly, dict):
        return []
    times = hourly.get("time") or []
    cols = {k: hourly.get(k) or [] for k in ("temperature_2m", "precipitation", "precipitation_probability", "weather_code", "is_day")}

    def col(name: str, i: int) -> Any:
        values = cols[name]
        return values[i] if i < len(values) else None

    start = (now or "")[:13]  # "2026-12-12T18"
    out = []
    for i, t in enumerate(times):
        if start and t[:13] < start:
            continue
        code = col("weather_code", i)
        out.append(
            {
                "time": t,
                "hour": int(t[11:13]) if len(t) >= 13 and t[11:13].isdigit() else None,
                "temp": col("temperature_2m", i),
                "precip": col("precipitation", i),
                "chance": col("precipitation_probability", i),
                "icon": _label(code)[1],
                "is_day": bool(col("is_day", i) if col("is_day", i) is not None else 1),
            }
        )
        if len(out) >= hours:
            break
    return out


def parse_daily(daily: Any, days: int = DAYS) -> list[dict[str, Any]]:
    """One entry per day, today first."""
    if not isinstance(daily, dict):
        return []
    times = daily.get("time") or []

    def col(name: str, i: int) -> Any:
        values = daily.get(name) or []
        return values[i] if i < len(values) else None

    out = []
    for i, day in enumerate(times[:days]):
        label, icon = _label(col("weather_code", i))
        out.append(
            {
                "date": day,
                "high": col("temperature_2m_max", i),
                "low": col("temperature_2m_min", i),
                "chance": col("precipitation_probability_max", i),
                "precip": col("precipitation_sum", i),
                "label": label,
                "icon": icon,
            }
        )
    return out


def _first(values: Any) -> Any:
    if isinstance(values, list) and values:
        return values[0]
    return None


def parse(payload: Any, cities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # One location returns an object, several return a list in request order.
    items = payload if isinstance(payload, list) else [payload]
    out = []
    for city, item in zip(cities, items):
        cur = item.get("current", {})
        daily = item.get("daily", {})
        code = cur.get("weather_code")
        label, icon = _label(code)
        out.append(
            {
                "name": city["name"],
                "temp": cur.get("temperature_2m"),
                "feels": cur.get("apparent_temperature"),
                "humidity": cur.get("relative_humidity_2m"),
                "wind": cur.get("wind_speed_10m"),
                "code": code,
                "label": label,
                "icon": icon,
                "is_day": bool(cur.get("is_day", 1)),
                "high": _first(daily.get("temperature_2m_max")),
                "low": _first(daily.get("temperature_2m_min")),
                "rain_chance": _first(daily.get("precipitation_probability_max")),
                "observed_at": cur.get("time"),
                "hourly": parse_hourly(item.get("hourly"), cur.get("time")),
                "daily": parse_daily(daily),
            }
        )
    return out


def fetch(cfg: dict[str, Any]) -> dict[str, Any]:
    cities = cfg["cities"]
    return {"cities": parse(fetch_json(build_url(cities)), cities)}
