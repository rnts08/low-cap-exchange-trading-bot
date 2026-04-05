"""Manage the lifecycle between training and execution."""

from datetime import datetime
from typing import Dict, Any, Iterable

from backend.audit import log_action
from backend.config import AppConfig, load_settings, persist_settings
from backend.db_system import get_system_connection


def create_session_context(mode: str, metadata: Dict[str, Any]) -> None:
    """Insert a new session record."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO sessions (mode, metadata) VALUES (?, ?)",
        (mode, repr(metadata)),
    )
    conn.commit()
    conn.close()
    log_action("create_session", {"mode": mode, "metadata": metadata})


def apply_training_metrics(session_id: int, metrics: Dict[str, Any]) -> None:
    """Update the session record with training metrics."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE sessions SET metadata = metadata || ? WHERE id = ?",
        (repr(metrics), session_id),
    )
    conn.commit()
    conn.close()
    log_action("apply_training_metrics", {"session_id": session_id, "metrics": metrics})


def snapshot_session_state(session_id: int, state: Dict[str, Any]) -> None:
    """Store the current state of the session."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE sessions SET metadata = metadata || ? WHERE id = ?",
        (repr(state), session_id),
    )
    conn.commit()
    conn.close()
    log_action("snapshot_session_state", {"session_id": session_id, "state": state})


def sync_training_state() -> AppConfig:
    """Reload settings and return the latest mode context."""
    return load_settings()


def toggle_mode(mode: str, restricted_pairs: Iterable[str]) -> None:
    """Switch between training and execution."""
    config = load_settings()
    config.mode = mode
    config.enabled_pairs = tuple(restricted_pairs)
    persist_settings(config)  # type: ignore[name-defined]
    log_action("toggle_mode", {"mode": mode, "restricted_pairs": restricted_pairs})


def track_mode_history() -> Iterable[Dict[str, Any]]:
    """Yield previous session metadata records."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT mode, metadata FROM sessions ORDER BY started DESC")
    rows = cursor.fetchall()
    conn.close()
    for row in rows:
        yield {"mode": row["mode"], "metadata": row["metadata"]}
