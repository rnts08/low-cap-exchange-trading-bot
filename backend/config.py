"""Configuration helpers for the Nestex market maker."""

from dataclasses import dataclass, field
from typing import Iterable, Dict, Any, Mapping, Tuple

import json

from backend.audit import log_action
from backend.db_system import get_system_connection


@dataclass
class AppConfig:
    mode: str = "training"
    exchange_credentials: Dict[str, Dict[str, str]] = field(
        default_factory=lambda: {"nestex": {"api_key": "", "api_secret": ""}}
    )
    enabled_exchanges: Iterable[str] = ("nestex",)
    enabled_pairs: Dict[str, Tuple[str, ...]] = field(
        default_factory=lambda: {"nestex": ("NEX/USDT",)}
    )
    algorithm_params: Dict[str, Dict[str, Dict[str, Any]]] = field(
        default_factory=lambda: {}
    )
    budget_per_pair: float = 100.0
    max_drawdown: float = 5.0
    retention_days: int = 30
    training_interval: float = 1.0
    execution_interval: float = 0.5
    circuit_breaker_seconds: int = 60
    stale_data_seconds: int = 30
    live_trading_enabled: bool = False


def load_settings() -> AppConfig:
    """Load the application settings from the system database."""
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings")
    raw = dict(cursor.fetchall())
    conn.close()
    fields: Dict[str, Any] = {}
    for key, value in raw.items():
        if key in AppConfig.__annotations__:
            fields[key] = _cast_value(key, value)
    return AppConfig(**fields)  # type: ignore[arg-type]


def persist_settings(config: AppConfig) -> None:
    """Persist the configuration back into the system database."""
    conn = get_system_connection()
    cursor = conn.cursor()
    for field in config.__dataclass_fields__:
        value = getattr(config, field)
        if field == "enabled_exchanges":
            value = _sanitize_enabled_exchanges(value)
        cursor.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (field, json.dumps(value)),
        )
    conn.commit()
    conn.close()
    log_action(
        "persist_settings",
        {field: getattr(config, field) for field in config.__dataclass_fields__},
    )


def _cast_value(key: str, raw_value: str) -> Any:
    """Cast persisted settings to the AppConfig field type."""
    field_type = AppConfig.__annotations__.get(key, str)
    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError:
        parsed = raw_value
    if key == "enabled_pairs" and isinstance(parsed, dict):
        return {name: tuple(vals) for name, vals in parsed.items()}
    if key == "enabled_pairs" and isinstance(parsed, list):
        return {"nestex": tuple(parsed)}
    if key == "enabled_exchanges" and isinstance(parsed, list):
        return _sanitize_enabled_exchanges(parsed)
    if key == "exchange_credentials" and isinstance(parsed, dict):
        return {name: dict(vals) for name, vals in parsed.items()}
    if field_type == bool:
        return bool(parsed)
    if field_type == int:
        return int(parsed)
    if field_type == float:
        return float(parsed)
    return parsed


def _sanitize_enabled_exchanges(value: Iterable[str] | None) -> Tuple[str, ...]:
    if not value:
        return ("nestex",)
    from backend.api_client import normalize_exchange_name

    normalized = tuple(
        filter(
            None,
            (normalize_exchange_name(item) for item in value if isinstance(item, str)),
        )
    )
    return normalized or ("nestex",)
