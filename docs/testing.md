# Testing

## Unit tests

- `python3 -m pytest tests/test_exchange_manager.py`: Exercises `ExchangeManager` behaviors (normalized tickers, duplicate filtering, balance capitalization, trade normalization, and selecting pairs from balance-bearing assets) without touching external services or persistence.

## End-to-end verification

- `python3 -m pytest tests/test_status_endpoint.py`: Spins up `TradingStatusHandler` with stubbed managers/connections to ensure the `/api/status` payload still surfaces normalized balances, trades, and training metadata while the HTTP handler runs in a temporary thread.

Both suites avoid writing to `data/system.db` or `data/trading.db`; fake connections and patched helpers keep the database untouched.
