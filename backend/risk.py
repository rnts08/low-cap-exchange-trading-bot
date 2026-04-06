"""Risk evaluation routines."""

from datetime import datetime, timedelta

from backend.db_trading import get_trading_connection


def evaluate_risk(pair: str, budget: float, stale_data_seconds: int = 30) -> bool:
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
    conn.close()
    if row is None:
        record_risk_event(pair, "warning", "No market data yet")
        return True

    last_seen = datetime.fromisoformat(row["timestamp"])
    if datetime.utcnow() - last_seen > timedelta(seconds=max(stale_data_seconds, 1)):
        record_risk_event(pair, "warning", "Stale order book")
        return False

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
