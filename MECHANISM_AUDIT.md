# Offline RSI/EMA mechanism audit

On the feature/rsi-ema-strategies branch, from the repository root:

```powershell
py -3.11 -m historical_backtest.mechanism_audit --data-dir "$HOME\Desktop\MOEX_VOLATILE_5_2Y" --reports "$HOME\Desktop\MOEX_VOLATILE_5_2Y\backtest_reports" --out "$HOME\Desktop\mechanism_audit.json"
```

Reads existing journals and candles; does not change strategy or submit orders.
Expected input layout: reports/TICKER/STRATEGY/trades.csv and data/TICKER_5m.csv.
For exact tick rounding, entry/exit fill, stop and target replay, supply
`--instruments PATH` with the exact metadata used in the original run:
a JSON object mapping each ticker to an object with `file` and `tick`.
Without it, tick-dependent checks are explicitly skipped. Use the same
historical candles and metadata as the original run; current tick sizes may differ.
The audit checks recorded entry signals, time ordering, P&L, and (with tick
metadata) stop/target and exit sequencing. It uses the same indicator
implementation as the strategy, so it does not independently validate indicators.
It cannot establish the true intrabar price path or validate exchange calendars.
Weekend counts are descriptive, not proof of invalid data. No parameter tuning.
