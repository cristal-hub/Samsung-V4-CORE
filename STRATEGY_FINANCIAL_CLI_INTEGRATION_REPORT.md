# Unified Strategy + Financial + CLI Integration

Status: implementation assembled for review; NOT approved for merge.

Base: current main at integration branch creation (2026-12-18).
Source work:
- PR #5: explicit strategy catalog/registry/profile selection and strategy identity in run artifacts.
- PR #3: financial correctness correction (tick-aware execution rounding, commission/slippage accounting, net-based profit factor, initial-capital drawdown, fail-closed missing marks).
- PR #4: CLI console representation of NOT_AVAILABLE and full CLI end-to-end regression suite.

## Integrated code
- Strategy selector modules, default SMA profile, registry/selection tests and CLI commands were ported from the reviewed PR #5 branch.
- PR #3 financial code hunks were ported into config.py, cost_model.py, portfolio.py, report.py, runner.py and trade_journal.py.
- PR #3 regression expectations were ported into test_backtest_report.py, test_risk_management.py and test_trading_costs.py; test_owner_correction_01.py and its report were added.
- PR #4 console_metric behavior was adapted to the strategy-aware CLI; test_cli_end_to_end.py was added.

## Important limits
- The PR #3 and PR #4 tests have not yet been executed against this assembled branch.
- Windows acceptance has NOT been performed on this integration branch.
- No real market CSV is included; no real-data backtest has been run.
- The production catalog currently exposes sma_cross as AVAILABLE_TECHNICAL_DEMO only. It is not claimed profitable or recommended.
- No strategy thresholds, SL/TS/BE/TP settings, commission/slippage assumptions or protected engine stages were intentionally optimized.
- No live orders or real-money execution are enabled.

## Hash manifests
The pre-existing historical_backtest/SHA256SUMS.txt has not been regenerated for this combined tree. It must be regenerated from the final local checkout after Windows acceptance; do not treat the old manifest as verification of this integration.

## Required owner acceptance
Run on Windows with Python 3.11:
1. py -3.11 -m pytest historical_backtest\tests -q
2. py -3.11 -m pytest historical_engine\tests -q
3. py -3.11 -m historical_backtest strategies list
4. py -3.11 -m historical_backtest strategies show sma_cross
5. py -3.11 -m historical_backtest strategies show no_such_strategy (must fail closed with exit code 2)
6. Protected suites H2/H3/H7 and relevant virtual execution/risk suites.

Only after all results are reviewed should this PR be considered for merge.
