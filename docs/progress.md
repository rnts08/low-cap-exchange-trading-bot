# In-Flight Work Log
> Snapshot generated on 2026-04-06

## Status
- Application already captures training/execution lifecycle, exchange abstractions, and dashboards but several UX/backend gaps remain (settings panel, WebSocket stub, multi-exchange handling, algorithm evaluation, documentation).
- Current focus is: 1) stabilize configuration + training control flows, 2) normalize exchange data + implement richer algorithm evaluation, 3) add supporting docs/tests so the next agent can continue.

## Decisions & Context
- Base configuration lives in `backend/config.py` with persistent settings for credentials, enabled exchanges, and per-exchange pair limits. Training requires at least one exchange with `api_key`, otherwise it waits for credentials.
- `backend/exchange_manager.py` now orchestrates all enabled exchanges, normalizes balances/trades, and hydrates enabled pairs from market tickers and balance-owned assets (per instructions to follow coins with balances).
- Algorithms are pluggable through `backend/algorithms`. The plan is to grow the registry using the constitutional parameters documented in `ALGORITHMS.md` and `ALGO_NOTES.md` so the manager can score and compare them during training.

## Tests & Validation (updated as work completes)
- `python3 -m pytest` (unit/e2e stub suite).

## Constraints
- **No live trades**: execution must not hit real exchanges. The training manager can run but must only compare simulated outcomes.`
- **Training must stay running**: even while making changes, the daemon should keep collecting data once credentials exist so that data capture is uninterrupted.
- **DB safety**: tests should not mutate the production databases (`data/system.db`, `data/trading.db`).

## Tasks Remaining
1. Harden `/ws/prices`, settings controls, and UI to reflect training progress, pair selection, exchange lists, and analytics visuals so users can monitor data collection without noise.
2. Expand the Nestex exchange plugin using `Private API Document v1.1.pdf` and craft a companion Cexius client so the normalized manager can ingest multiple exchange feeds in a common format.
3. Plan and implement a suite of algorithms (market making, momentum, mean reversion, grid, volume spike) plus an evaluator that compares ghosted predictions to realized data and surfaces metrics to the dashboard.
4. Add durable documentation for the above (`docs/backend.md`, `docs/usage.md`, `docs/algorithm_plan.md`) and keep the README/TODO synced, then add unit + e2e coverage for the exchange abstraction + algorithm evaluator.

## Next Steps for the Next Agent
1. Fill out `docs/algorithm_plan.md` (see `ALGORITHMS.md` and `ALGO_NOTES.md`) to describe how each strategy will compute signals, which metrics will be recorded, and how to score accuracy against historical data.
2. Extend the training loop to consult the new algorithm evaluator, recording candidate pair/algorithm wins for the dashboard (status/insights sections already expect structured data).
3. Continue landing frontend polish: color-coded pair selectors, richer analytics charts (balance history, P&L, algorithm fit), and a transferable training/execution toggle with session persistence.
