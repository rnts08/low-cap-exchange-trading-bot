# Low-Cap Cryptocurrency Trading Algorithms
Structured overview of commonly used strategies, their core mechanics, and tunable variables (“constitutional variables”) for optimization across volatile, low-liquidity crypto markets.

---

## 1. Market Making (MM)

### Description
Provides liquidity by placing simultaneous bid/ask orders around the mid-price. Profits from spread capture.

### Core Logic
- Continuously quote buy and sell orders
- Adjust spreads based on volatility and inventory

### Constitutional Variables
- `spread_base`: Minimum bid/ask spread (%)
- `spread_dynamic_factor`: Multiplier based on volatility
- `inventory_target`: Desired asset balance
- `inventory_skew_factor`: How aggressively to rebalance inventory
- `order_size`: Base order size
- `order_refresh_rate`: Time between quote updates
- `max_exposure`: Max capital allocated per asset
- `volatility_window`: Lookback period for volatility estimation
- `latency_tolerance`: Max acceptable delay before cancel/requote

### Notes for Low-Cap Coins
- Increase spreads due to slippage risk
- Lower order sizes to avoid market impact

---

## 2. Momentum / Trend Following

### Description
Buys assets trending upward and sells assets trending downward.

### Core Logic
- Identify directional momentum via indicators
- Enter positions aligned with trend

### Constitutional Variables
- `lookback_period`: Candles used for trend detection
- `entry_threshold`: Minimum momentum strength
- `exit_threshold`: Momentum reversal trigger
- `position_size`: Capital allocation per trade
- `stop_loss`: % loss before exit
- `take_profit`: % gain before exit
- `indicator_type`: EMA, SMA, RSI, MACD
- `signal_smoothing`: Noise reduction factor

### Notes
- Works best in trending microcaps post-news or hype cycles
- Vulnerable to fake breakouts

---

## 3. Mean Reversion

### Description
Assumes price returns to a statistical mean after deviation.

### Core Logic
- Detect overbought/oversold conditions
- Enter opposite to deviation

### Constitutional Variables
- `mean_window`: Lookback period for mean
- `deviation_threshold`: Standard deviation or % distance
- `entry_z_score`: Z-score threshold for entry
- `exit_z_score`: Return-to-mean threshold
- `max_hold_time`: Time limit before forced exit
- `position_size`
- `stop_loss`

### Notes
- Effective in low-liquidity sideways markets
- Dangerous during strong trends

---

## 4. Arbitrage

### Description
Exploits price differences across exchanges or pairs.

### Types
- Spatial (cross-exchange)
- Triangular (within exchange)
- Latency arbitrage

### Constitutional Variables
- `min_price_diff`: Minimum % difference to act
- `execution_latency_limit`
- `transfer_time_estimate`: For cross-exchange
- `fees_model`: Trading + withdrawal fees
- `capital_allocation_per_leg`
- `slippage_tolerance`
- `order_book_depth_threshold`

### Notes
- For low-cap coins, liquidity fragmentation is common
- Often limited by withdrawal delays

---

## 5. Breakout Trading

### Description
Enters positions when price breaks key levels (support/resistance).

### Core Logic
- Detect consolidation zones
- Trigger on breakout with volume confirmation

### Constitutional Variables
- `range_window`: Period to define support/resistance
- `breakout_threshold`: % beyond level
- `volume_multiplier`: Required volume spike
- `false_breakout_filter`: Time/volume validation
- `stop_loss`
- `take_profit`
- `retest_logic`: Optional confirmation

### Notes
- Highly effective in low-cap coins with sudden pumps
- Needs protection against manipulation

---

## 6. Order Book Imbalance Strategy

### Description
Uses bid/ask depth imbalance to predict short-term moves.

### Core Logic
- Analyze order book ratios
- Enter based on imbalance signals

### Constitutional Variables
- `imbalance_ratio_threshold`: e.g., bid/ask > 2
- `depth_levels`: Number of levels to analyze
- `refresh_rate`: Frequency of sampling
- `min_liquidity_threshold`
- `position_size`
- `exit_time`: Short holding period

### Notes
- Works best on exchanges with transparent order books
- Easily manipulated in microcaps

---

## 7. Sniping / Event-Driven Bots

### Description
Executes trades on new listings, liquidity adds, or contract events.

### Core Logic
- Monitor mempool / listings / APIs
- Execute immediately on trigger

### Constitutional Variables
- `gas_price_strategy` (for DEX)
- `slippage_tolerance`
- `max_entry_price`
- `liquidity_threshold`
- `blacklist_filters` (scam detection)
- `execution_priority`

### Notes
- Critical in early-stage token launches
- Requires strong anti-rug heuristics

---

## 8. Grid Trading

### Description
Places buy/sell orders at fixed intervals around a price range.

### Core Logic
- Define grid levels
- Profit from oscillations

### Constitutional Variables
- `grid_spacing`: % between levels
- `grid_levels`: Number of orders
- `price_range`: Upper/lower bounds
- `order_size_per_level`
- `rebalance_logic`
- `stop_loss_boundary`

### Notes
- Suitable for sideways low-cap markets
- Poor performance in strong trends

---

## 9. Volume Spike Trading

### Description
Trades based on abnormal volume increases.

### Core Logic
- Detect volume spikes vs baseline
- Enter with direction of price movement

### Constitutional Variables
- `volume_window`
- `spike_multiplier`: e.g., 3x average volume
- `price_confirmation`: Required price movement
- `entry_delay`: Avoid immediate fake spikes
- `exit_strategy`

### Notes
- Common in pump-and-dump environments
- Combine with other filters

---

## 10. Reinforcement Learning / Adaptive Strategies

### Description
Uses ML agents to adapt strategies dynamically.

### Core Logic
- State: price, volume, order book, indicators
- Actions: buy/sell/hold
- Reward: PnL, Sharpe ratio

### Constitutional Variables
- `state_features`
- `reward_function`
- `exploration_rate`
- `discount_factor`
- `training_window`
- `retraining_frequency`
- `risk_penalty`

### Notes
- Useful for regime-switching markets
- Requires significant data and simulation fidelity

---

# Cross-Strategy Shared Parameters

These apply across most algorithms:

- `fee_model`: maker/taker fees per exchange
- `latency`: API + execution delay
- `slippage_model`
- `capital_allocation_strategy`
- `risk_limits`:
  - max drawdown
  - max position size
- `market_selection_criteria`:
  - min volume
  - spread
  - volatility
- `data_resolution`: tick, 1s, 1m candles
- `backtesting_window`
- `forward_testing_mode` (paper trading vs live)

---

# Exchange Integration Considerations

- REST vs WebSocket latency differences
- Rate limits and throttling
- Order types supported (limit, market, IOC, FOK)
- Precision constraints (tick size, lot size)
- Partial fills handling
- API reliability / downtime fallback
- Cross-exchange normalization layer

---

# Low-Cap Crypto Specific Risks

- Extreme slippage
- Thin order books
- Wash trading / fake volume
- Sudden liquidity removal (rug pulls)
- Exchange delistings
- High volatility clusters

Mitigation variables:
- `min_real_volume_estimator`
- `liquidity_score`
- `rug_risk_score`
- `max_trade_size_vs_liquidity`

---

# Suggested Architecture for AI Agent Integration

## Modules
- Data Ingestion Layer (multi-exchange)
- Signal Engine (strategy implementations)
- Risk Engine
- Execution Engine
- Portfolio Manager
- Backtesting Framework
- Monitoring + Metrics

## Interfaces
```yaml
strategy:
  name: string
  parameters: dict
  inputs:
    - market_data
    - order_book
  outputs:
    - signals (buy/sell/hold)

execution:
  order_type: limit/market
  size: float
  price: float

risk:
  max_drawdown: float
  exposure_limit: float
