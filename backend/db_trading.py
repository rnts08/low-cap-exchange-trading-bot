"""Trading database helpers (snapshots, trades, analytics, risk events)."""

from pathlib import Path
from typing import Dict, Any, Optional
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
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exchange TEXT NOT NULL,
            pair TEXT NOT NULL,
            side TEXT NOT NULL,
            price TEXT NOT NULL,
            quantity TEXT NOT NULL,
            order_id TEXT,
            status TEXT DEFAULT 'pending',
            filled_price TEXT,
            filled_quantity TEXT,
            raw TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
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


def write_order(
    exchange: str,
    pair: str,
    side: str,
    price: float,
    quantity: float,
    order_id: Optional[str] = None,
    raw: Optional[dict] = None,
) -> int:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO orders (exchange, pair, side, price, quantity, order_id, status, raw)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            exchange,
            pair,
            side,
            str(price),
            str(quantity),
            order_id,
            "pending",
            repr(raw) if raw else None,
        ),
    )
    conn.commit()
    order_id_db = cursor.lastrowid
    conn.close()
    return order_id_db


def update_order_status(
    order_id_db: int,
    status: str,
    filled_price: Optional[float] = None,
    filled_quantity: Optional[float] = None,
) -> None:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE orders SET status = ?, filled_price = ?, filled_quantity = ?, updated_at = CURRENT_TIMESTAMP
           WHERE id = ?""",
        (
            status,
            str(filled_price) if filled_price else None,
            str(filled_quantity) if filled_quantity else None,
            order_id_db,
        ),
    )
    conn.commit()
    conn.close()


def get_pending_orders() -> list:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM orders WHERE status IN ('pending', 'partial') ORDER BY created_at"
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_order_history(limit: int = 50) -> list:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
