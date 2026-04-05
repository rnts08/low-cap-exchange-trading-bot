"""Helpers for managing enabled pairs per exchange."""

from typing import Iterable, Tuple

from backend.config import AppConfig, persist_settings
from backend.audit import log_action


def pairs_for_exchange(config: AppConfig, exchange: str) -> Tuple[str, ...]:
    """Return the configured pairs for the given exchange."""
    return tuple(config.enabled_pairs.get(exchange, ()))


def set_pairs_for_exchange(config: AppConfig, exchange: str, pairs: Iterable[str]) -> None:
    """Persist the enabled pairs for an exchange."""
    normalized = tuple(pairs or ())
    config.enabled_pairs = {**config.enabled_pairs, exchange: normalized}
    persist_settings(config)
    log_action("update_pairs", {"exchange": exchange, "count": len(normalized)})


def hydrate_pairs_from_market(
    config: AppConfig,
    exchange: str,
    client,
    fallback: tuple[str, ...] = (),
) -> Tuple[str, ...]:
    """Populate enabled pairs using exchange tickers when defaults exist."""
    existing = set(pairs_for_exchange(config, exchange))
    default_marker = tuple(fallback or ())
    if existing and existing != set(default_marker):
        return tuple(existing)
    raw = client.fetch_tickers()
    pairs = tuple(
        ticker.get("pair") or ticker.get("market") or ticker.get("ticker_id") or ""
        for ticker in raw
        if ticker.get("pair") or ticker.get("market") or ticker.get("ticker_id")
    )
    if pairs:
        set_pairs_for_exchange(config, exchange, pairs)
        return pairs
    return tuple(existing or default_marker)
