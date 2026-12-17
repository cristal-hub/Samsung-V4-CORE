# Owner Correction 01 — Historical Backtester

Scope: `historical_backtest/` only. Protected stages and trading modules are unchanged.

- BAR_CLOSED close mark is validated and published before composition/Risk Gate; non-bar events are untouched.
- Execution prices use tick_size; BUY rounds upward and SELL downward. Config requires finite positive tick_size.
- total_costs contains commissions only because slippage is already embedded in execution prices and reported separately.
- Profit Factor uses net winning and losing trade sums.
- Maximum drawdown starts from initial capital and tracks absolute and percentage maxima.
- Missing marks for open positions fail closed.

Windows acceptance is pending. Run:
```powershell
py -3.11 -m pytest -q -W error::FutureWarning historical_backtest/tests
```
No live execution or strategy-threshold changes.
