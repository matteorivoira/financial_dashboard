"""Small local research library for watchlists and point-in-time snapshots."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


STORE = Path(__file__).resolve().parents[1] / "data" / "research_library.json"


def _read() -> dict:
    if not STORE.exists():
        return {"watchlists": {}, "snapshots": []}
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"watchlists": {}, "snapshots": []}


def _write(data: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def save_watchlist(name: str, tickers: list[str]) -> None:
    data = _read(); data["watchlists"][name.strip()] = tickers; _write(data)


def watchlists() -> dict[str, list[str]]:
    return _read()["watchlists"]


def delete_watchlist(name: str) -> None:
    data = _read()
    data["watchlists"].pop(name, None)
    _write(data)


def save_snapshot(df: pd.DataFrame, name: str) -> None:
    data = _read()
    columns = [c for c in ["ticker", "quality_score", "rank", "revenue_growth", "operating_margin", "fcf_margin", "pe", "ev_to_ebitda"] if c in df]
    clean = df[columns].replace({float("inf"): None, float("-inf"): None}).where(pd.notna(df[columns]), None)
    data["snapshots"].append({"name": name.strip(), "saved_at": datetime.now(timezone.utc).isoformat(), "records": clean.to_dict("records")})
    data["snapshots"] = data["snapshots"][-20:]
    _write(data)


def snapshot_history() -> pd.DataFrame:
    rows = []
    for snap in _read()["snapshots"]:
        for record in snap["records"]:
            rows.append({"snapshot": snap["name"], "saved_at": snap["saved_at"], **record})
    return pd.DataFrame(rows)
