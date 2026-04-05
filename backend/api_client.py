"""Utility to choose an exchange client."""

from typing import Dict

from backend.exchanges.base import ExchangeClient
from backend.exchanges.nestex import NestexClient


def get_exchange_client(name: str, credentials: Dict[str, str]) -> ExchangeClient:
    """Return the requested exchange client."""

    if name.lower() == "nestex":
        return NestexClient(
            api_key=credentials.get("api_key", ""),
            api_secret=credentials.get("api_secret", ""),
        )

    raise ValueError(f"Unknown exchange client: {name}")
