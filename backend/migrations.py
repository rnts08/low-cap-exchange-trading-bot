"""Idempotent migration runner invoked at startup stages."""

from backend.db_system import initialize_system_schema
from backend.db_trading import initialize_trading_schema


def run_migrations() -> None:
    """Run every migration stage once, ensuring idempotency."""
    initialize_system_schema()
    initialize_trading_schema()
