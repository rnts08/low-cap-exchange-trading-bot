"""System database helpers (settings, audit, sessions)."""

from pathlib import Path
import sqlite3

SYSTEM_DB_PATH = Path("data/system.db")
SYSTEM_DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_system_connection() -> sqlite3.Connection:
    """Return a system SQLite connection."""
    conn = sqlite3.connect(SYSTEM_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_system_schema() -> None:
    """Ensure system tables exist (idempotent)."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            detail TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mode TEXT NOT NULL,
            started DATETIME DEFAULT CURRENT_TIMESTAMP,
            metadata TEXT
        );
        """
    )
    conn.commit()
    conn.close()
