"""Continuous data collection loop for training."""

import threading
import time
from typing import Iterable, Dict, Any

from backend.audit import log_action
from backend.exchanges.base import ExchangeClient
from backend.db_trading import write_market_snapshot
from backend.orderbook import normalize_orderbook


class DataCollector(threading.Thread):
    def __init__(self, client: ExchangeClient, pairs: Iterable[str], interval: float = 1.0):
        super().__init__()
        self.client = client
        self.pairs = list(pairs)
        self.interval = interval
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            for pair in self.pairs:
                snapshot = normalize_orderbook(self.client.fetch_orderbook(pair), pair=pair)
                write_market_snapshot(pair, snapshot)
                log_action("collect_snapshot", {"pair": pair, "timestamp": snapshot["timestamp"]})
            time.sleep(self.interval)

    def stop(self):
        self._stop.set()


def collect_tick(client: ExchangeClient, pair: str) -> Dict[str, Any]:
    """Collect a single tick snapshot."""
    snapshot = normalize_orderbook(client.fetch_orderbook(pair), pair=pair)
    write_market_snapshot(pair, snapshot)
    log_action("collect_tick", {"pair": pair, "timestamp": snapshot["timestamp"]})
    return snapshot
