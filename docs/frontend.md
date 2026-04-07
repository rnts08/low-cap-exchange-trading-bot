# Frontend Overview

## Dashboard
- Displays key balance information, P&L breakdown, analytics bars, and training status cards so you can see how every enabled exchange contributes to the model.
- Shows the dashboard-level API heartbeat, portfolio snapshots, background job status, and recent trade feed for normalized data from all exchanges.
- Provides progress bars that compare average slippage and insight throughput, alongside quick-hit metrics for the training loop and insight history.
- Includes stream-fed chart cards for pair mid-price/slippage trends and cycle success timelines so training drift is visible across consecutive loops.

## Trading Interface
- Shows live trades executed during execution mode and simulated trades during training, with each row annotated by exchange, side, price, quantity, and timestamp.
- Prices and quantities rendered with eight decimal places so the UI tracks tiny price moves across low-cap markets.
- Displays a simulation overlay whenever training is active so you can compare ghost activity with the recent order feed.
- Adds a ghost-vs-market review table that compares real trade sides/prices against best algorithm suggestions and marks alignment (`match`/`mismatch`/`unknown`) per training sample.

## Settings
- Lets users manage API keys for each registered exchange, pair restrictions, and housekeeping (mode selection, retention, budget).
- Includes exchange toggles, a pair grid that defaults to balances with coins, and separate actions to save API credentials or pair selections.
- Exposes limits/risk controls (budget, drawdown, retention, training/execution intervals, circuit-breaker duration, stale-data threshold) through dedicated settings inputs.
- Includes a live-order safety toggle; keep it off to validate execution logic without placing real orders.
- Provides a training/execution mode switch so you can pause the analytics loop when switching to real trades and resume once the algorithm is dialed in.

## Balances Page
- Adds a dedicated page that lists every token balance above `0.00000000` across enabled exchanges.
- Each token opens a coin-focused modal with normalized exchange + token details, pair-level settings toggles, filtered algorithm summaries, ghost-vs-real trade comparisons, and recent coin analytics.
- Coin settings save through `/api/settings` and only update the selected coin's related pairs for the selected exchange.

## Architecture
- Built on vanilla HTML/CSS/JS.
- `frontend/app.js` bootstraps the page, fetches backend endpoints, and wires widgets.
- Modular scripts (`dashboard.js`, `trading_panel.js`, `settings_panel.js`, `balances_page.js`) encapsulate rendering logic and state updates.
- `frontend/status_stream.js` opens `/ws/prices?stream=1` via SSE and falls back to `/api/status` polling, then broadcasts normalized status updates to dashboard/trading/settings modules.
- Dashboard/trading views consume streamed status events first and use `http://localhost:8000/api/status` as fallback to surface balances, analytics, and recent audit actions from `backend/server.py`.
- The dashboard also surfaces background job data, available market counts, and average slippage progress so you can see how the analytics pipelines are behaving.
- Settings now POST to `/api/settings`, store API credentials, and offer pair selection so the next training/execution run respects your current focus.
