"""Audit logging utilities to capture every action."""

import json
from typing import Any, Dict

from backend.db_system import get_system_connection


def log_action(action: str, detail: Dict[str, Any] | None = None) -> None:
    """Record an action with optional structured detail."""
    payload = detail or {}
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO audit_log (action, detail) VALUES (?, ?)",
        (action, json.dumps(payload)),
    )
    conn.commit()
    conn.close()


def fetch_recent_actions(limit: int = 20) -> list[Dict[str, Any]]:
    """Return the most recent audit entries."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT action, detail, timestamp FROM audit_log ORDER BY timestamp DESC LIMIT ?",
        (limit,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {"action": row["action"], "detail": json.loads(row["detail"] or "{}"), "timestamp": row["timestamp"]}
        for row in rows
    ]
