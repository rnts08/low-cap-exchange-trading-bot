# Architecture Overview

## Data Flow

- **Market ingestion:** shapes data from the Nestex private API into normalized snapshots (orderbooks, trades, balances) and persists them in SQLite.
- **Analytics pipeline:** consumes snapshot history to compute fee/slippage, win/loss metrics, backpressure comparisons, and training dataset updates.
- **Execution pipeline:** triggers actual trading decisions based on tuned parameters, current balances, and risk evaluations, while logging every attempt for audit/replay.
- **Session continuity:** a shared registry keeps both pipelines aware of the current mode, configured trade limits, restricted pairs, and circuit breaker state so analytics and execution never diverge.

## Training Mode

1. Collect live market data and mirror trades into simulated ("ghost") trades.
2. Record the combined dataset with timestamps tied to historical sequences for replay/backpressure testing.
3. Run analysis to adjust algorithm weights (slippage, price prediction bias) and surface suggested configuration tweaks.
4. Persist the resulting analytics, epoch metrics, and differential graphs for the dashboard to visualize.

## Execution Mode

1. Validate configured balances, pair restrictions, and knob settings loaded from the database.
2. Use the latest analytics output to seed the trading strategy while enforcing circuit breakers (stop losses, max drawdown, stale market detection).
3. Write every decision, outcome, and warning back into the shared database so training data reflects actual behavior for future tuning.
4. Provide APIs for frontend controls to restrict execution to certain trading pairs or budgets mid-session.

## Persistence Layers

- **SQLite schema:** settings, API keys, sessions, snapshots, trades, analytics, risk events, and circuit breaker logs.
- **Data retention:** housekeeping routines prune snapshots older than `N` days and archive sessions marked as complete.
- **Sync routines:** scheduled jobs keep the in-memory state aligned with persisted session metadata whenever modes switch or diagnostics run.

## Interfaces

- **Backend services:** REST/WS endpoints for the frontend plus CLI scripts for training/execution entry points.
- **Frontend dashboard:** real-time balance graphs, P&L, API health, simulated vs. real trade visualizations, and configurable controls.
- **Containerization:** Dockerfiles wrap the backend + frontend so the entire system runs uniformly in a containerized environment.
- **Status API:** `backend/server.py` exposes `/api/status` to surface snapshots, analytics, and audit logs so the frontend can stay in sync without an external framework.
- **Audit logging:** every action or decision emitted by the bot is persisted via the `audit_log` table so issues can be replayed and successes reproduced.
- **Database strategy:** configuration, audit, and sessions live in `system.db`, while snapshots/trades/analytics/risk data reside in `trading.db`; see `docs/database.md` for the migration policy and credential gating stage.
- **Nestex APIs:** the service hits the documented public `/api/cg` endpoints for tickers/orderbooks and the private `/api/v2` endpoints for balances, trades, and order placements so every balance + market update reflects the real exchange; the client enforces the 5-second rate limit described in the docs.
