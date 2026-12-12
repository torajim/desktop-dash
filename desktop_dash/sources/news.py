"""Headlines for the ticker, merged from RSS feeds.

Breaking items (titles that start with 속보, 긴급, 1보 and the like) are
flagged and kept at the front while they are recent.
"""

from __future__ import annotations

import email.utils
import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .http import fetch_bytes

log = logging.getLogger(__name__)

URGENT = re.compile(r"^\s*[\[【(<〈]?\s*(속보|긴급|\d+\s*보)\s*(?:[\]】)>〉]|\s|$)")
TAG = re.compile(r"^\s*[\[【(<〈]\s*[^\]】)>〉]{1,8}\s*[\]】)>〉]\s*")
SPACE = re.compile(r"\s+")
MAX_AGE = 24 * 3600
URGENT_WINDOW = 3 * 3600
LIMIT = 40


def _clean(text: str) -> str:
    return SPACE.sub(" ", html.unescape(text or "")).strip()


def _ts(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return email.utils.parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError):
        return None


def parse_feed(data: bytes, feed_name: str) -> list[dict[str, Any]]:
    root = ET.fromstring(data)
    items = []
    for node in root.iter("item"):
        title = _clean(node.findtext("title") or "")
        if not title:
            continue
        source = _clean(node.findtext("source") or "") or feed_name
        # Google News appends " - 언론사" to every title.
        if source != feed_name and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].rstrip()
        urgent = bool(URGENT.match(title))
        items.append(
            {
                "title": TAG.sub("", title) if urgent else title,
                "source": source,
                "urgent": urgent,
                "published": _ts(node.findtext("pubDate")),
            }
        )
    return items


def _key(title: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", title)[:40]


def merge(groups: list[list[dict[str, Any]]], now: float | None = None) -> list[dict[str, Any]]:
    now = now or time.time()
    seen: dict[str, dict[str, Any]] = {}
    for group in groups:
        for item in group:
            published = item.get("published")
            if published is not None and now - published > MAX_AGE:
                continue
            key = _key(item["title"])
            prev = seen.get(key)
            if prev is None:
                seen[key] = dict(item)
            else:
                prev["urgent"] = prev["urgent"] or item["urgent"]
    items = list(seen.values())

    def rank(item: dict[str, Any]) -> tuple[int, float]:
        published = item.get("published") or 0
        fresh_urgent = item["urgent"] and now - published < URGENT_WINDOW
        return (0 if fresh_urgent else 1, -published)

    items.sort(key=rank)
    return items[:LIMIT]


def _fetch_feed(feed: dict[str, Any]) -> list[dict[str, Any]]:
    return parse_feed(fetch_bytes(feed["url"]), feed["name"])


def fetch(cfg: dict[str, Any]) -> dict[str, Any]:
    feeds = cfg["news_feeds"]
    groups, errors = [], []
    if feeds:
        # Fetch the feeds at the same time; keep their configured order.
        with ThreadPoolExecutor(max_workers=len(feeds)) as pool:
            futures = [pool.submit(_fetch_feed, feed) for feed in feeds]
            for feed, fut in zip(feeds, futures):
                try:
                    groups.append(fut.result())
                except Exception as exc:  # noqa: BLE001
                    log.warning("Feed %s failed: %s", feed["name"], exc)
                    errors.append(f"{feed['name']}: {exc}")
    if not groups:
        raise RuntimeError("; ".join(errors) or "no feeds configured")
    return {"items": merge(groups)}
