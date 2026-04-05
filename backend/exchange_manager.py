"""Utility to orchestrate multiple exchange clients."""

from dataclasses import dataclass
from typing import Dict, Iterable, Tuple, List

from backend.api_client import get_exchange_client
from backend.config import AppConfig
from backend.pair_utils import hydrate_pairs_from_market, pairs_for_exchange
from backend.exchanges.base import ExchangeClient


@dataclass
class ExchangeContext:
    name: str
    client: ExchangeClient
    pairs: Tuple[str, ...]


class ExchangeManager:
    def __init__(self, config: AppConfig):
        self.config = config

    def contexts(self) -> Iterable[ExchangeContext]:
        for name in self.config.enabled_exchanges:
            creds = self.config.exchange_credentials.get(name, {})
            if not creds:
                continue
            try:
                client = get_exchange_client(name, creds)
            except ValueError:
                continue
            pairs = pairs_for_exchange(self.config, name)
            if not pairs:
                pairs = tuple(
                    hydrate_pairs_from_market(self.config, name, client) or ()
                )
            yield ExchangeContext(name=name, client=client, pairs=pairs)

    def available_pairs(self) -> List[Dict[str, str]]:
        pairs: List[Dict[str, str]] = []
        for ctx in self.contexts():
            try:
                tickers = ctx.client.fetch_tickers()
            except Exception:
                continue
            for ticker in tickers:
                pair = ticker.get("pair") or ticker.get("market") or ticker.get("ticker_id")
                if pair:
                    pairs.append({"exchange": ctx.name, "pair": pair})
        return pairs

    def balance_summary(self) -> Dict[str, Dict[str, float]]:
        summary = {}
        for ctx in self.contexts():
            try:
                balances = ctx.client.fetch_balances()
            except Exception:
                continue
            summary[ctx.name] = balances
        return summary
