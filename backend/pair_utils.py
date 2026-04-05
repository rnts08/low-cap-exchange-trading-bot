"""Helpers for managing enabled pairs per exchange."""

from typing import Iterable, Tuple, Any, Optional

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


def normalize_pair(raw_pair: Optional[str]) -> str | None:
    if not raw_pair:
        return None
    cleaned = str(raw_pair).replace("_", "/").replace("-", "/").strip().upper()
    return cleaned or None


def extract_pair_from_ticker(entry: Any) -> str | None:
    if isinstance(entry, dict):
        raw = (
            entry.get("pair")
            or entry.get("market")
            or entry.get("symbol")
            or entry.get("ticker_id")
        )
    elif isinstance(entry, (list, tuple)) and entry:
        raw = entry[0]
    elif isinstance(entry, str):
        raw = entry
    else:
        return None
    if not raw:
        return None
    normalized = normalize_pair(str(raw))
    return normalized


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
    pairs = []
    for ticker in raw or []:
        pair = extract_pair_from_ticker(ticker)
        if pair:
            pairs.append(pair)
    if pairs:
        set_pairs_for_exchange(config, exchange, pairs)
        return pairs
    return tuple(existing or default_marker)
