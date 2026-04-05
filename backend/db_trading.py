"""Trading database helpers (snapshots, trades, analytics, risk events)."""

from pathlib import Path
import sqlite3

TRADING_DB_PATH = Path("data/trading.db")
TRADING_DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_trading_connection() -> sqlite3.Connection:
    """Return a trading SQLite connection."""
    conn = sqlite3.connect(TRADING_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_trading_schema() -> None:
    """Ensure trading tables exist (idempotent)."""
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair TEXT NOT NULL,
            data TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair TEXT NOT NULL,
            side TEXT NOT NULL,
            price TEXT NOT NULL,
            quantity TEXT NOT NULL,
            raw TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair TEXT NOT NULL,
            metric TEXT NOT NULL,
            value TEXT NOT NULL,
            recorded DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS risk_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            context TEXT NOT NULL,
            severity TEXT NOT NULL,
            detail TEXT,
            recorded DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
    conn.close()


def write_market_snapshot(pair: str, data: dict) -> None:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO snapshots (pair, data, timestamp) VALUES (?, ?, CURRENT_TIMESTAMP)",
        (pair, repr(data)),
    )
    conn.commit()
    conn.close()
