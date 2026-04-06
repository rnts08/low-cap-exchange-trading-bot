"""Manage the lifecycle between training and execution."""

import json
from collections.abc import Mapping
from typing import Dict, Any, Iterable

from backend.audit import log_action
from backend.config import AppConfig, load_settings, persist_settings
from backend.db_system import get_system_connection


def create_session_context(mode: str, metadata: Dict[str, Any]) -> int:
    """Insert a new session record."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO sessions (mode, metadata) VALUES (?, ?)",
        (mode, json.dumps(metadata or {})),
    )
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    log_action("create_session", {"mode": mode, "metadata": metadata})
    return session_id


def apply_training_metrics(session_id: int, metrics: Dict[str, Any]) -> None:
    """Update the session record with training metrics."""
    _merge_metadata(session_id, metrics)
    log_action("apply_training_metrics", {"session_id": session_id, "metrics": metrics})


def snapshot_session_state(session_id: int, state: Dict[str, Any]) -> None:
    """Store the current state of the session."""
    _merge_metadata(session_id, state)
    log_action("snapshot_session_state", {"session_id": session_id, "state": state})


def sync_training_state() -> AppConfig:
    """Reload settings and return the latest mode context."""
    return load_settings()


def toggle_mode(mode: str, restricted_pairs: Mapping[str, Iterable[str]] | Iterable[str]) -> None:
    """Switch between training and execution."""
    config = load_settings()
    config.mode = mode
    if isinstance(restricted_pairs, Mapping):
        normalized = {}
        for exchange, pairs in restricted_pairs.items():
            if not isinstance(exchange, str):
                continue
            bucket = tuple(str(pair) for pair in (pairs or ()))
            normalized[exchange.lower()] = bucket
        if normalized:
            config.enabled_pairs = normalized
    else:
        # Backward-compatible path for legacy callers that only pass a pair list.
        config.enabled_pairs = {**config.enabled_pairs, "nestex": tuple(str(pair) for pair in restricted_pairs)}
    persist_settings(config)
    log_action("toggle_mode", {"mode": mode, "restricted_pairs": restricted_pairs})


def track_mode_history() -> Iterable[Dict[str, Any]]:
    """Yield previous session metadata records."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT mode, metadata FROM sessions ORDER BY started DESC")
    rows = cursor.fetchall()
    conn.close()
    for row in rows:
        try:
            metadata = json.loads(row["metadata"] or "{}")
        except json.JSONDecodeError:
            metadata = row["metadata"]
        yield {"mode": row["mode"], "metadata": metadata}


def _merge_metadata(session_id: int, extra: Dict[str, Any]) -> None:
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT metadata FROM sessions WHERE id = ?", (session_id,))
    row = cursor.fetchone()
    existing = {}
    if row and row["metadata"]:
        try:
            existing = json.loads(row["metadata"])
        except json.JSONDecodeError:
            existing = {}
    merged = {**existing, **(extra or {})}
    cursor.execute("UPDATE sessions SET metadata = ? WHERE id = ?", (json.dumps(merged), session_id))
    conn.commit()
    conn.close()
