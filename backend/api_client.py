"""Registry for pluggable exchange clients."""

import importlib

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List

from backend.exchanges.base import ExchangeClient

_EXCHANGE_FACTORIES: Dict[str, Callable[[Dict[str, str]], ExchangeClient]] = {}
_EXCHANGE_LABELS: Dict[str, str] = {}


@dataclass(frozen=True)
class ExchangeDescriptor:
    id: str
    label: str


def register_exchange(
    name: str,
    factory: Callable[[Dict[str, str]], ExchangeClient],
    *,
    display_name: str | None = None,
) -> None:
    """Register an exchange factory with optional display metadata."""
    key = name.lower()
    _EXCHANGE_FACTORIES[key] = factory
    _EXCHANGE_LABELS[key] = display_name or name


def get_exchange_client(name: str, credentials: Dict[str, str]) -> ExchangeClient:
    """Return a configured exchange client."""
    key = name.lower()
    factory = _EXCHANGE_FACTORIES.get(key)
    if not factory:
        raise ValueError(f"Unknown exchange client: {name}")
    return factory(credentials)


def available_exchanges() -> List[ExchangeDescriptor]:
    """Return registered exchange descriptors."""
    ids = sorted(_EXCHANGE_FACTORIES.keys())
    return [
        ExchangeDescriptor(id=exchange_id, label=_EXCHANGE_LABELS.get(exchange_id, exchange_id))
        for exchange_id in ids
    ]


def normalize_exchange_name(value: str | None) -> str | None:
    if not value:
        return None
    return value.strip().lower()


def exchange_exists(name: str | None) -> bool:
    if not name:
        return False
    return name.lower() in _EXCHANGE_FACTORIES


def _ensure_builtin_exchanges() -> None:
    for module in (
        "backend.exchanges.nestex",
        "backend.exchanges.cexius",
        "backend.exchanges.klingex",
    ):
        importlib.import_module(module)


_ensure_builtin_exchanges()
