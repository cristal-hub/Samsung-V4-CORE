# Owner Correction 01 — Historical Backtester

Scope: `historical_backtest/` only. Protected stages and trading modules are unchanged.

- BAR_CLOSED close mark is validated and published before composition/Risk Gate; non-bar events are untouched.
- Execution prices use tick_size; BUY rounds upward and SELL downward. Config requires finite positive tick_size.
- total_costs contains commissions only because slippage is already embedded in execution prices and reported separately.
- Profit Factor uses net winning and losing trade sums.
- Maximum drawdown starts from initial capital and tracks absolute and percentage maxima.
- Missing marks for open positions fail closed.

## Test-expectation correction (four outdated tests)

Four existing tests encoded pre-Correction-01 behaviour. Production code was NOT
changed to satisfy them; the tests were updated to the corrected semantics.
No assertion was removed or weakened; no skip/xfail was used; all Decimal
manual-arithmetic checks are preserved.

| Test | Old expectation | New expectation | Reason (manual arithmetic) |
|---|---|---|---|
| `test_backtest_report.py::test_max_drawdown_computed_from_equity_curve` | `_max_drawdown(points)` | `_max_drawdown(points, Decimal("100000"))` | New signature requires initial capital (drawdown is measured from initial capital, not from the first curve point). Expected values are unchanged: dd 1200; pct 1200/101000×100 = 1.1881…%. |
| `test_risk_management.py::test_stop_loss_integration_closes_position` | exec 128.51; gross −132.00; exit commission 6.4255; net −144.917 | exec 128.50; gross −133.00; exit commission 6.4250; net −145.9165 | SELL rounds DOWN to tick 0.01 (adverse direction): 128.5317 × (1 − 0.02%) = 128.50599… → 128.50. Full breakdown below. |
| `test_trading_costs.py::test_sell_slippage_and_commission_manual_arithmetic` | exec 100.9798; notional 10097.98; commission 5.048990; slippage 0.0202×100 | exec 100.97; notional 10097.00; commission 5.0485; slippage 0.03×100 | 101.00 × (1 − 0.02%) = 100.9798 is not a multiple of tick 0.01 — an unachievable exchange price. SELL floor-rounds to 100.97. This is exactly the defect Correction 01 removes. |
| `test_trading_costs.py::test_gross_net_no_double_counting` | gross 95.98; net 85.93001 | gross 95.00; net 84.9505 | Follows from the corrected SELL price: gross = (100.97 − 100.02) × 100 = 95.00; net = 95.00 − 5.001 − 5.0485 = 84.9505. |

Verdict for each of the four: test error, not production-code error.

## Losing trade example (STOP_LOSS exit) — full cost breakdown

Scenario of `test_stop_loss_integration_closes_position` (bar 17 low pierces the
stop; no gap). All numbers below are confirmed by the real pipeline output
(ENTRY_FILLED / EXIT_FILLED events and the journal TradeRecord), not only by
hand arithmetic.

```
ENTRY (bar 16, BUY at NEXT_BAR_OPEN):
  reference 129.80
  raw      129.80 × (1 + 0.02%) = 129.82596
  exec     129.83  (BUY rounds UP to tick 0.01, adverse)
  ENTRY COMMISSION  = 129.83 × 100 × 0.05% = 6.4915      <- commission of entry
  entry slippage    = (129.83 − 129.80) × 100 = 3.00

STOP LEVEL = 129.83 × (1 − 1.0%) = 128.5317

EXIT (bar 17, SELL at stop level):
  reference 128.5317
  raw      128.5317 × (1 − 0.02%) = 128.50599…
  exec     128.50   (SELL rounds DOWN to tick 0.01, adverse)
  EXIT COMMISSION  = 128.50 × 100 × 0.05% = 6.4250       <- commission of exit
  exit slippage    = (128.5317 − 128.50) × 100 = 3.17

gross PnL    = (128.50 − 129.83) × 100 = −133.00
total_costs  = entry_commission + exit_commission = 6.4915 + 6.4250 = 12.9165
               (slippage is NOT inside total_costs — it is already embedded in
                the execution prices and is reported separately: 3.00 / 3.17)
net PnL      = gross − total_costs = −133.00 − 12.9165 = −145.9165
             = −133.00 − 6.4915 − 6.4250
```

Real code output for the same run: `ENTRY_FILLED commission = 6.49150`,
`EXIT_FILLED commission = 6.4250`, `gross_pnl = −133.000`,
`net_pnl = −145.91650` — identical to the arithmetic above. One commission per
side, each charged once on the actual notional of that side; slippage enters
only through execution prices, never subtracted twice.

## Windows acceptance on the integrated PR #6 branch

The repository owner subsequently ran the integrated branch on Windows with Python 3.11:
- historical_backtest/tests: 178 passed.
- historical_engine/tests: 831 passed.
- virtual_position/tests: 207 passed (run separately).
- Financial-correction regressions are included in the 178-test historical_backtest suite.
- Additional protected-suite results and the combined test-collection caveat are recorded in STRATEGY_FINANCIAL_CLI_INTEGRATION_REPORT.md.

The earlier Linux-only expected count of 101 tests is superseded by this Windows acceptance. A combined invocation of virtual_position and virtual_execution had a pytest conftest import collision; both suites passed when run separately.

No live execution or strategy-threshold changes. No real market-data run has been performed.
