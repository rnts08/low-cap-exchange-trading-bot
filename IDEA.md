# Low-Cap Exchange Trade Bot

Purpose: a multi-exchange and common algorithms training and trading tool that can model trades, perform arbitrage, exploit spread and price volatility to make money.

The application should have two modes: 
    - Training: follow actual trades, compare to historical trades/orderbook, calculate fees and slippage then ghost trade and analyze - use common trading algorithms and make simulated trades and after a session compare to how the actual market moved via the collected ghost trade data. Compare it with historical data via continous backpressure testing then suggest changes to the algorithm to make the next training session more accurate. 
    - Execution: use configured balance/resources to perform actual trades using training data and algorithm parameters that have been tuned by analysis and training. Add warnings and circuit breakers to make sure the bot doesn't go crazy or makes incorrect trades for too long (stop loss etc).

The application is using an exchange abstraction layer and can use multiple exchanges as pluggable modules that normalize data and actions for the application. Balances and trades and information can be shared. 

When switchin between analytics and execution the applciation should continously keep data. The user should also be able to restrict execution mode to a certain amount or a set of trading pairs. 

## Stack

* Python backend that continously monitors prices and trades to build up and train a trading model, using balances with the single ultimate goal to make money.
* HTML/CSS/Javascript frontend to see progress and set parameters and configure the application.
Sqlite database to keep settings, training data, historical data, price data, outcomes and more.

## Requirements

Run completely in a container, collect as much data as possible, no frameworks unless absolutely necessary

## Features

Dashboard: show overall balance, P&L, win/loss ratio, number of trades, api status, portfolio value graph, exchange balances (+graph), training progress, background process status, correction graph comparing actual vs. predicted and simulated values - equity bond curve graph.
Trading: show trades being executed, values, results, prices must have at least 8 decimals to capture small value coins as well. The trading interface should show simulated buys/sells as well when the application is running in training mode.
Settings: applcation settings, api key(s), market pair exceptions, application run mode (training/execution), algortihm parameters, data housekeeping

## Notes:
- All features and functions should be covered by unit tests and e2e tests where applicable.
- The repository should be structured for git, and no cache/bytecode/test-data should be commited to the repo.
- Develop each feature one by one and make the function complete, then develop tests and run integration tests and commit to git one by one. 
