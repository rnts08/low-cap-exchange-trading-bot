"""Utilities for historical data lookups."""

import ast
from typing import Iterable, Dict, Any

from backend.db_trading import get_trading_connection


def get_recent_snapshots(pair: str, limit: int = 50) -> Iterable[Dict[str, Any]]:
    """Return the most recent snapshots for pair."""
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT data FROM snapshots WHERE pair = ? ORDER BY timestamp DESC LIMIT ?",
        (pair, limit),
    )
    rows = cursor.fetchall()
    conn.close()
    for row in rows:
        yield ast.literal_eval(row["data"])


def build_correction_graph(pair: str) -> Dict[str, Any]:
    """Produce correction metrics (placeholder)."""
    snapshots = list(get_recent_snapshots(pair))
    mids = [
        (float(s["bids"][0]["price"]) + float(s["asks"][0]["price"])) / 2
        for s in snapshots
        if s.get("bids") and s.get("asks")
    ]
    return {"median_mid": sum(mids) / max(len(mids), 1), "points": mids}
