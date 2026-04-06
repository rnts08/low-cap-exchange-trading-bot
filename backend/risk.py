"""Risk evaluation routines."""

import ast
from datetime import datetime, timedelta

from backend.db_trading import get_trading_connection
from backend.orderbook import normalize_orderbook, best_prices


def evaluate_risk(
    pair: str,
    budget: float,
    *,
    max_drawdown: float = 5.0,
    stale_data_seconds: int = 30,
) -> bool:
    """Return True if it's safe to trade based on budget and data freshness."""
    if budget <= 0:
        record_risk_event(pair, "critical", "Budget depleted")
        return False

    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT timestamp FROM snapshots WHERE pair = ? ORDER BY timestamp DESC LIMIT 1",
        (pair,),
    )
    row = cursor.fetchone()
    if row is None:
        conn.close()
        record_risk_event(pair, "warning", "No market data yet")
        return True

    last_seen = datetime.fromisoformat(row["timestamp"])
    if datetime.utcnow() - last_seen > timedelta(seconds=max(stale_data_seconds, 1)):
        conn.close()
        record_risk_event(pair, "warning", "Stale order book")
        return False

    if max_drawdown > 0:
        cursor.execute(
            "SELECT data FROM snapshots WHERE pair = ? ORDER BY timestamp DESC LIMIT 120",
            (pair,),
        )
        drawdown = _compute_drawdown(cursor.fetchall())
        if drawdown is not None and drawdown > max_drawdown:
            record_risk_event(
                pair,
                "warning",
                f"Drawdown {drawdown:.2f}% exceeds max {max_drawdown:.2f}%",
            )
            conn.close()
            return False

    conn.close()
    return True


def record_risk_event(context: str, severity: str, detail: str = "") -> None:
    """Store risk events when evaluation fails."""
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO risk_events (context, severity, detail) VALUES (?, ?, ?)",
        (context, severity, detail),
    )
    conn.commit()
    conn.close()


def _compute_drawdown(rows) -> float | None:
    mids = []
    for row in rows:
        raw = row["data"] if isinstance(row, dict) else row[0]
        try:
            payload = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            continue
        normalized = normalize_orderbook(payload)
        best_bid, best_ask = best_prices(normalized)
        if best_bid is None or best_ask is None:
            continue
        mids.append((best_bid + best_ask) / 2)
    if len(mids) < 2:
        return None
    current = mids[0]
    peak = max(mids)
    if peak <= 0:
        return None
    return ((peak - current) / peak) * 100.0
