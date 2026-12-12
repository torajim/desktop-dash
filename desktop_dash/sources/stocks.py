"""Korean stock quotes.

Price comes from Naver Finance's mobile API, which tracks KRX closely during
market hours. The intraday line comes from Yahoo Finance's chart API, which
is also used for the price if Naver doesn't answer. Neither needs an API key,
and neither is an official public API, so both are parsed defensively.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .http import fetch_json

log = logging.getLogger(__name__)

NAVER = "https://m.stock.naver.com/api/stock/{code}/basic"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{code}.KS?range=1d&interval=5m"

_UP = {"RISING", "UPPER_LIMIT", "1", "2"}
_DOWN = {"FALLING", "LOWER_LIMIT", "4", "5"}


def _num(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace(",", "").replace("+", "").replace("%", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_naver(payload: dict[str, Any]) -> dict[str, Any]:
    price = _num(payload.get("closePrice"))
    if price is None:
        raise ValueError("Naver answer has no closePrice")
    change = _num(payload.get("compareToPreviousClosePrice")) or 0.0
    ratio = _num(payload.get("fluctuationsRatio")) or 0.0
    direction = payload.get("compareToPreviousPrice") or {}
    key = str(direction.get("name") or direction.get("code") or "")
    if key in _UP:
        sign = 1
    elif key in _DOWN:
        sign = -1
    else:
        sign = 1 if ratio > 0 else -1 if ratio < 0 else 0
    status = str(payload.get("marketStatus") or "").upper()
    return {
        "price": price,
        "change": abs(change) * sign,
        "change_pct": abs(ratio) * sign,
        "prev_close": price - abs(change) * sign,
        "market_open": status == "OPEN",
        "traded_at": payload.get("localTradedAt"),
        "source": "naver",
    }


def parse_yahoo(payload: dict[str, Any]) -> dict[str, Any]:
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        raise ValueError("Yahoo answer has no chart result")
    res = result[0]
    meta = res.get("meta") or {}
    quotes = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    closes = quotes.get("close") or []
    series = [round(c, 2) for c in closes if c is not None]
    price = _num(meta.get("regularMarketPrice"))
    prev = _num(meta.get("chartPreviousClose")) or _num(meta.get("previousClose"))
    out: dict[str, Any] = {"series": series, "prev_close": prev}
    if price is not None:
        out["price"] = price
        if prev:
            out["change"] = price - prev
            out["change_pct"] = (price - prev) / prev * 100
    return out


def _try(fn, *args):
    try:
        return fn(*args), None
    except Exception as exc:  # noqa: BLE001 - reported by the caller
        return None, exc


def fetch_one(stock: dict[str, Any]) -> dict[str, Any]:
    code = stock["code"]
    item: dict[str, Any] = {"name": stock["name"], "code": code, "series": []}
    # Ask Naver and Yahoo at the same time so a slow one doesn't add up.
    with ThreadPoolExecutor(max_workers=2) as pool:
        naver_f = pool.submit(_try, fetch_json, NAVER.format(code=code))
        yahoo_f = pool.submit(_try, fetch_json, YAHOO.format(code=code))
        naver_raw, naver_err = naver_f.result()
        yahoo_raw, yahoo_err = yahoo_f.result()
    if naver_err is None:
        try:
            item.update(parse_naver(naver_raw))
        except Exception as exc:  # noqa: BLE001 - any failure falls back to Yahoo
            naver_err = exc
    if naver_err is not None:
        log.warning("Naver quote for %s failed: %s", code, naver_err)
    if yahoo_err is None:
        try:
            yahoo = parse_yahoo(yahoo_raw)
            item["series"] = yahoo["series"]
            if naver_err is not None and "price" in yahoo:
                item.update({k: v for k, v in yahoo.items() if k != "series"})
                item["source"] = "yahoo"
                item.setdefault("market_open", None)
            elif item.get("prev_close") is None:
                item["prev_close"] = yahoo.get("prev_close")
        except Exception as exc:  # noqa: BLE001
            yahoo_err = exc
    if yahoo_err is not None:
        log.warning("Yahoo chart for %s failed: %s", code, yahoo_err)
    if "price" not in item:
        raise RuntimeError(f"{stock['name']}: no quote ({naver_err}; {yahoo_err})")
    return item


def fetch(cfg: dict[str, Any]) -> dict[str, Any]:
    stocks = cfg["stocks"]
    with ThreadPoolExecutor(max_workers=max(1, len(stocks))) as pool:
        results = list(pool.map(lambda s: _try(fetch_one, s), stocks))
    items, errors = [], []
    for stock, (item, err) in zip(stocks, results):
        if err is None:
            items.append(item)
        else:
            errors.append(str(err))
            items.append({"name": stock["name"], "code": stock["code"], "error": True})
    if errors and len(errors) == len(stocks):
        raise RuntimeError("; ".join(errors))
    return {"items": items}
