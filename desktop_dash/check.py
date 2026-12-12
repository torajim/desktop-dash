"""`--check`: call every data source once and print what came back."""

from __future__ import annotations

from typing import Any

from .sources import FETCHERS


def _summary(name: str, data: dict[str, Any]) -> str:
    if name == "weather":
        return ", ".join(f"{c['name']} {c['temp']}° {c['label']}" for c in data["cities"])
    if name in ("stocks", "crypto"):
        parts = []
        for item in data["items"]:
            if item.get("error"):
                parts.append(f"{item['name']} 실패")
            else:
                parts.append(f"{item['name']} {item['price']:,.0f} ({item['change_pct']:+.2f}%, 선 {len(item.get('series') or [])}개)")
        return ", ".join(parts)
    if name == "news":
        items = data["items"]
        urgent = sum(1 for i in items if i["urgent"])
        first = items[0]["title"] if items else "-"
        return f"{len(items)}건 (속보 {urgent}건) 예: {first}"
    return "ok"


def run_checks(cfg: dict[str, Any]) -> int:
    failed = 0
    for name, fetch in FETCHERS.items():
        try:
            line = f"[OK]   {name:8} {_summary(name, fetch(cfg))}"
        except Exception as exc:  # noqa: BLE001
            failed += 1
            line = f"[FAIL] {name:8} {exc}"
        print(line, flush=True)
    return 1 if failed else 0
