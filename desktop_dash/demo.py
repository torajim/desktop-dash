"""Made-up data for `--demo`, to check the layout without network access."""

from __future__ import annotations

import math
import random
import time
from typing import Any


def _walk(start: float, n: int, vol: float, seed: int) -> list[float]:
    rnd = random.Random(seed)
    out, v = [], start
    for i in range(n):
        v *= 1 + rnd.gauss(0, vol) + 0.0004 * math.sin(i / 9)
        out.append(round(v, 2))
    return out


def _hours(base: float, wet: bool, seed: int) -> list[dict[str, Any]]:
    rnd = random.Random(seed)
    now = time.localtime()
    start = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, now.tm_hour, 0, 0, 0, 0, -1))
    out = []
    for i in range(24):
        t = time.localtime(start + i * 3600)
        temp = base + 3.5 * math.sin((t.tm_hour - 9) / 24 * 2 * math.pi) + rnd.uniform(-0.4, 0.4)
        rain = wet and 6 <= i <= 11
        precip = round(rnd.uniform(0.2, 1.8), 1) if rain else 0.0
        out.append({"time": time.strftime("%Y-%m-%dT%H:00", t), "hour": t.tm_hour, "temp": round(temp, 1),
                    "precip": precip, "chance": rnd.randint(50, 90) if rain else rnd.randint(0, 20),
                    "icon": "snow" if rain else ("clear" if seed == 0 else "partly"),
                    "is_day": 7 <= t.tm_hour < 18})
    return out


def _week(hi: float, lo: float, seed: int) -> list[dict[str, Any]]:
    rnd = random.Random(100 + seed)
    kinds = [("맑음", "clear"), ("구름 조금", "partly"), ("흐림", "cloudy"), ("비", "rain"), ("약한 눈", "snow")]
    out = []
    for i in range(7):
        t = time.localtime(time.time() + i * 86400)
        label, icon = kinds[rnd.randrange(len(kinds))] if i else kinds[seed % len(kinds)]
        wet = icon in ("rain", "snow")
        out.append({"date": time.strftime("%Y-%m-%d", t), "high": round(hi + rnd.uniform(-3, 3), 1),
                    "low": round(lo + rnd.uniform(-3, 3), 1), "chance": rnd.randint(50, 90) if wet else rnd.randint(0, 20),
                    "precip": round(rnd.uniform(0.5, 8), 1) if wet else 0.0, "label": label, "icon": icon})
    return out


def weather(cfg: dict[str, Any]) -> dict[str, Any]:
    samples = [
        (2.4, -1.8, 4, -5, 10, 0, "맑음", "clear"),
        (1.9, -2.6, 3, -6, 20, 2, "구름 조금", "partly"),
        (3.1, 0.2, 5, -3, 60, 71, "약한 눈", "snow"),
    ]
    hour = time.localtime().tm_hour
    out = []
    for n, (city, (t, f, hi, lo, rain, code, label, icon)) in enumerate(zip(cfg["cities"], samples)):
        out.append(
            {"name": city["name"], "temp": t, "feels": f, "humidity": 48, "wind": 2.1, "code": code,
             "label": label, "icon": icon, "is_day": 7 <= hour < 18, "high": hi, "low": lo, "rain_chance": rain,
             "hourly": _hours(t, n == 2, n), "daily": _week(hi, lo, n)}
        )
    return {"cities": out}


def stocks(cfg: dict[str, Any]) -> dict[str, Any]:
    base = [(71800, 1), (181500, 2)]
    items = []
    for stock, (prev, seed) in zip(cfg["stocks"], base):
        series = _walk(prev, 78, 0.0025, seed)
        price = round(series[-1] / 100) * 100
        items.append({"name": stock["name"], "code": stock["code"], "price": price, "change": price - prev,
                      "change_pct": (price - prev) / prev * 100, "prev_close": prev, "market_open": True,
                      "series": series})
    return {"items": items}


def crypto(cfg: dict[str, Any]) -> dict[str, Any]:
    prev = 143_210_000
    series = _walk(prev, 144, 0.0018, 7 + int(time.time() // 10) % 3)
    price = round(series[-1] / 1000) * 1000
    return {"items": [{"name": c["name"], "market": c["market"], "price": price, "change": price - prev,
                       "change_pct": (price - prev) / prev * 100, "prev_close": prev,
                       "high": max(series), "low": min(series), "series": series} for c in cfg["crypto"]]}


def news(cfg: dict[str, Any]) -> dict[str, Any]:
    now = time.time()
    titles = [
        ("한은, 기준금리 연 2.50%로 동결", "연합뉴스", True),
        ("수도권 내일 아침 영하 7도까지 내려가…출근길 빙판 주의", "연합뉴스", False),
        ("반도체 수출 11월 역대 최대 기록", "Google 뉴스", False),
        ("경부고속도로 수원 부근 다중 추돌, 상행선 2개 차로 통제", "연합뉴스", True),
        ("정부, 내년 상반기 재정 신속집행 목표 65%로 상향", "Google 뉴스", False),
        ("코스피 장중 2,700선 회복…외국인 사흘째 순매수", "연합뉴스", False),
    ]
    return {"items": [{"title": t, "source": s, "urgent": u, "published": now - i * 600}
                      for i, (t, s, u) in enumerate(titles)]}


FETCHERS = {"weather": weather, "stocks": stocks, "crypto": crypto, "news": news}
