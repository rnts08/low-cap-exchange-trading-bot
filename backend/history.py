"""Utilities for historical data lookups."""

import ast
from typing import Iterable, Dict, Any

from backend.db_trading import get_trading_connection
from backend.orderbook import normalize_orderbook, best_prices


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
    mids = []
    for snapshot in snapshots:
        normalized = normalize_orderbook(snapshot, pair=pair)
        bid, ask = best_prices(normalized)
        if bid is None or ask is None:
            continue
        mids.append((bid + ask) / 2)
    return {"median_mid": sum(mids) / max(len(mids), 1), "points": mids}
