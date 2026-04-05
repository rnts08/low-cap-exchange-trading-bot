"""Registry for pluggable exchange clients."""

from typing import Callable, Dict, Iterable

from backend.exchanges.base import ExchangeClient

_EXCHANGE_FACTORIES: Dict[str, Callable[[Dict[str, str]], ExchangeClient]] = {}


def register_exchange(name: str, factory: Callable[[Dict[str, str]], ExchangeClient]) -> None:
    """Register an exchange factory."""
    _EXCHANGE_FACTORIES[name.lower()] = factory


def get_exchange_client(name: str, credentials: Dict[str, str]) -> ExchangeClient:
    """Return a configured exchange client."""
    factory = _EXCHANGE_FACTORIES.get(name.lower())
    if not factory:
        raise ValueError(f"Unknown exchange client: {name}")
    return factory(credentials)


def available_exchanges() -> Iterable[str]:
    """Return registered exchange names."""
    return sorted(_EXCHANGE_FACTORIES.keys())
