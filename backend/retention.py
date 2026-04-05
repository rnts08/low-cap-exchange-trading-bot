"""Housekeeping helpers for data retention."""

from datetime import datetime, timedelta
from typing import Iterable

from backend.audit import log_action
from backend.db_trading import get_trading_connection


def purge_old_snapshots(days: int) -> None:
    """Delete snapshots older than `days`."""
    cutoff = datetime.utcnow() - timedelta(days=days)
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM snapshots WHERE timestamp < ?", (cutoff,))
    conn.commit()
    conn.close()
    log_action("purge_old_snapshots", {"days": days})


def archive_completed_sessions(session_ids: Iterable[int]) -> None:
    """Mark sessions as archived (metadata flag)."""
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.executemany("UPDATE sessions SET metadata = metadata || ' ARCHIVED' WHERE id = ?", ((sid,) for sid in session_ids))
    conn.commit()
    conn.close()
    log_action("archive_completed_sessions", {"session_ids": list(session_ids)})


def compact_database() -> None:
    """Run VACUUM to reclaim SQLite space."""
    conn = get_trading_connection()
    conn.execute("VACUUM;")
    conn.close()
    log_action("compact_database", {})
