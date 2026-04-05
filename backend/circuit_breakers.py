"""Circuit breaker utilities."""

from datetime import datetime, timedelta
from typing import Dict

from backend.db_trading import get_trading_connection

_ACTIVE_BREAKS: Dict[str, datetime] = {}


def apply_circuit_breakers(pair: str, duration_seconds: int = 60) -> None:
    """Activate a temporary circuit breaker."""
    expiry = datetime.utcnow() + timedelta(seconds=duration_seconds)
    _ACTIVE_BREAKS[pair] = expiry
    _record_breaker_event(pair, "activated", f"Expires at {expiry.isoformat()}")


def is_blocked(pair: str) -> bool:
    """Check whether the breaker is still active."""
    expiry = _ACTIVE_BREAKS.get(pair)
    if not expiry:
        return False
    now = datetime.utcnow()
    if now > expiry:
        del _ACTIVE_BREAKS[pair]
        _record_breaker_event(pair, "cleared", f"Expired at {expiry.isoformat()}")
        return False
    return True


def _record_breaker_event(pair: str, state: str, detail: str) -> None:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO risk_events (context, severity, detail) VALUES (?, ?, ?)",
        (f"circuit:{pair}", state, detail),
    )
    conn.commit()
    conn.close()
