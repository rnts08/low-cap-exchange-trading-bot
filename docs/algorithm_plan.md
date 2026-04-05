# Algorithm Implementation Plan

**Updated:** 2026-04-06

## Purpose
Document how the repository will translate the high-level strategies in `ALGORITHMS.md` and the practical observations in `ALGO_NOTES.md` into pluggable signal generators that feed `TrainingManager` and surface structured insights to the dashboard.

## Inputs and Normalization
- **Market snapshot:** best bid/ask levels with volumes (from `collect_tick()` snapshots written to `snapshots`).
- **Recent trades:** normalized via `ExchangeManager.recent_trades()` so all exchanges produce dictionaries with `exchange`, `pair`, `side`, `price`, `quantity`, and `timestamp`.
- **Balances / enabled pairs:** the context already honors `normalize_pair()` so algorithms can trust their pair strings even when data comes from multiple exchanges.

## Strategy Registry
- Continue using `backend.algorithms.registry` so each `Algorithm` subclass registers itself by name and exposes `parameters`. `get_algorithms()` re-instantiates every run, so training cycles reapply default constitutional variables unless persisted/overridden later.
- Each algorithm returns a dictionary with measurable metrics (for example: `{"spread": 0.01, "signal": "bid"}`) so the `TrainingManager` insight queue remains uniform and dashboard-friendly.

## Planned Strategy Implementations
1. **Market Making:** already in place; build upon `snapshot["bids"][0]`/`["asks"][0]` to derive spread, mid, and volume-skew metrics.
2. **Momentum / Trend Following:** also present; keep capturing short-term price deltas from recent trades to highlight run-ups.
3. **Order Book Imbalance:** compute top-level volume ratio (bid vs ask) and flag large imbalances, referencing `Order Book Imbalance Strategy` from `ALGORITHMS.md`.
4. **Mean Reversion:** compare the current mid-price to the average price of the last few trades; report deviation and a signal strength that can feed the slippage analytics.
5. **Grid Trading Signal:** use a configured `grid_spacing` to determine how far the mid-price sits from synthetic grid levels, returning a normalized offset and recommended entry/exit direction.
6. **Volume Spike Detector:** track the sum/average of the last `N` trades and flag outsized ticks relative to the lookback; this mirrors the `Volume Spike Trading` notes in `ALGO_NOTES.md`.

## Metrics & Persistence
- Each insight is logged via `TrainingManager._apply_algorithms()`, so ensure algorithms return stable data (no `None` values) to avoid polluting the `insights` list shown on the dashboard.
- Extend `training.py` helpers (slippage, ghost trades) only if needed to ingest algorithm-specific `parameters` in future iterations.

## Testing Expectations
- Add unit tests that instantiate each algorithm with controlled contexts and assert the returned metrics contain the expected keys/values (see `tests/test_algorithms.py` plan).
- Exercise the registry to ensure algorithms register automatically, keeping the dashboard `insights` loop healthy.
- Preserve current `tests/test_exchange_manager.py` coverage; the new tests should not touch the SQLite files (use in-memory mocks).

## Next Steps for Implementation
1. Expand `backend/algorithms/strategies.py` with the new strategy classes outlined above.
2. Write `tests/test_algorithms.py` that feeds synthetic snapshots/trades into each strategy and validates non-empty results plus expected signal names.
3. Update documentation (README/testing section) to mention the new tests and algorithms, so future contributors understand expectations before editing the training loop.
