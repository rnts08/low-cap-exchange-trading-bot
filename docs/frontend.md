# Frontend Overview

## Dashboard
- Displays key balance information, P&L, win/loss ratio, and number of trades.
- Includes API status indicator, portfolio value graph, exchange balances, and training progress bar.
- Correction graph visualizes simulated vs actual values, while an equity bond curve traces performance over time.

## Trading Interface
- Shows live trades executed during execution mode and simulated trades during training.
- Prices and quantities rendered with eight decimal places.
- Supports toggling simulated trade overlays to compare ghost trades against real orders.

## Settings
- Lets users manage API keys, pair restrictions, run modes, algorithm parameters, and housekeeping controls.
- Includes inputs for retention policy, training/execution intervals, and execution budget caps.
- Provides buttons to switch modes, refresh analytics, and trigger retention operations.

## Architecture
- Built on vanilla HTML/CSS/JS.
- `frontend/app.js` bootstraps the page, fetches backend endpoints, and wires widgets.
- Modular scripts (`dashboard.js`, `trading_panel.js`, `settings_panel.js`) encapsulate rendering logic and state updates.
- The dashboard now polls `http://localhost:8000/api/status` to surface balances, analytics, and recent audit actions from `backend/server.py`.
- The dashboard also surfaces background job data, available market counts, and average slippage progress so you can see how the analytics pipelines are behaving.
- Settings now POST to `/api/settings`, store API credentials, and offer pair selection so the next training/execution run respects your current focus.
