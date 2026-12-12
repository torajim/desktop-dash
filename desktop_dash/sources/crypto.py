"""Crypto prices in KRW from Upbit's public quotation API (no API key)."""

from __future__ import annotations

from typing import Any

from .http import fetch_json

TICKER = "https://api.upbit.com/v1/ticker?markets={markets}"
CANDLES = "https://api.upbit.com/v1/candles/minutes/10?market={market}&count=144"


def parse_ticker(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "market": row["market"],
        "price": float(row["trade_price"]),
        "change": float(row.get("signed_change_price") or 0),
        "change_pct": float(row.get("signed_change_rate") or 0) * 100,
        "prev_close": row.get("prev_closing_price"),
        "high": row.get("high_price"),
        "low": row.get("low_price"),
        "traded_at": row.get("trade_timestamp"),
    }


def parse_candles(rows: list[dict[str, Any]]) -> list[float]:
    # Upbit returns newest first.
    return [float(r["trade_price"]) for r in reversed(rows) if r.get("trade_price") is not None]


def fetch(cfg: dict[str, Any]) -> dict[str, Any]:
    coins = cfg["crypto"]
    markets = ",".join(c["market"] for c in coins)
    tickers = {row["market"]: parse_ticker(row) for row in fetch_json(TICKER.format(markets=markets))}
    items = []
    for coin in coins:
        item = {"name": coin["name"], **tickers.get(coin["market"], {"error": True})}
        try:
            item["series"] = parse_candles(fetch_json(CANDLES.format(market=coin["market"])))
        except Exception:  # noqa: BLE001 - the line is optional
            item["series"] = []
        items.append(item)
    return {"items": items}
