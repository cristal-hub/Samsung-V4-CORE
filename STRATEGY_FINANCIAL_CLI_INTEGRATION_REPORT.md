> **CURRENT STATUS UPDATE — 2026-12-20.** This report's original PR/Draft status is historical and has been superseded. The integrated strategy selector, financial corrections and CLI are present on `main`; PR #7 was subsequently merged as `b047ab4c8f5957d01d9907a49cd3678460bc18c6`. The owner then ran `py -3.11 -m pytest -q historical_backtest/tests` on updated main: **180 passed in 41.89s**. The SHA-256 manifest was also verified by the owner (38 entries, ALL OK). A two-year real SBER 5m run has since been completed; see [CURRENT_BACKTESTER_STATUS_2026-12-20.md](CURRENT_BACKTESTER_STATUS_2026-12-20.md) for its measured results. This file remains as an implementation/integration history; earlier branch and PR status statements below are snapshots from their original dates.
>
> ---
>
# Unified Strategy + Financial + CLI Integration

Status: Windows owner acceptance executed on the integration branch; SHA256 manifest regenerated and verified on the final local checkout. PR remains open as Draft pending final code review and owner merge decision.

Base: current main at integration branch creation (2026-12-18).
Source work:
- PR #5: explicit strategy catalog/registry/profile selection and strategy identity in run artifacts.
- PR #3: financial correctness correction (tick-aware execution rounding, commission/slippage accounting, net-based profit factor, initial-capital drawdown, fail-closed missing marks).
- PR #4: CLI console representation of NOT_AVAILABLE and full CLI end-to-end regression suite.

## Windows acceptance (Python 3.11)

Executed by repository owner on branch `integration/strategy-financial-cli-2026-12-18`, code HEAD `f8d2dfb13012263688421ac0fcbf591fbbbd6937`:

- `historical_backtest\tests`: 178 passed.
- `historical_engine\tests`: 831 passed.
- H3: 150 passed.
- H7.5/H7.6 selected verification suites: 1039 passed, 25 skipped.
- `exit_contracts\tests`, `exit_glue\tests`, `risk_gate\tests`, `virtual_execution\tests`: 935 passed.
- `virtual_position\tests`: 207 passed.
- Strategy CLI: exactly one registered strategy (`sma_cross`), marked `AVAILABLE_TECHNICAL_DEMO`; explicit selection required; unknown strategy rejected with `CONFIG ERROR`, no fallback.
- H2 was reported green by the owner; exact test count was not captured in the conversation.

The above counted suites total 3340 passed and 25 skipped, excluding H2 because its exact count was not recorded.

### Test collection caveat

A combined invocation of `exit_contracts\tests exit_glue\tests risk_gate\tests virtual_position\tests virtual_execution\tests` failed during collection because `virtual_position/tests/test_group_b_policy.py` imports `RIDI` and `INSTRUMENT` from a generic `conftest` module, while pytest resolved `virtual_execution/tests/conftest.py`. Running the suites separately succeeded: 935 passed for the other four suites and 207 passed for `virtual_position`. This is a test-import isolation issue that remains documented; it is not counted as a passing combined invocation.

## Integrated code
- Strategy selector modules, default SMA profile, registry/selection tests and CLI commands were ported from the reviewed PR #5 branch.
- PR #3 financial code hunks were ported into config.py, cost_model.py, portfolio.py, report.py, runner.py and trade_journal.py.
- PR #3 regression expectations were ported into test_backtest_report.py, test_risk_management.py and test_trading_costs.py; test_owner_correction_01.py and its report were added.
- PR #4 console_metric behavior was adapted to the strategy-aware CLI; test_cli_end_to_end.py was added.

## Important limits
- No real market CSV is included; no real-data backtest has been run.
- The production catalog currently exposes sma_cross as AVAILABLE_TECHNICAL_DEMO only. It is not claimed profitable or recommended.
- No strategy thresholds, SL/TS/BE/TP settings, commission/slippage assumptions or protected engine stages were intentionally optimized.
- No live orders or real-money execution are enabled.

## Hash manifests
`historical_backtest/SHA256SUMS.txt` was regenerated from all tracked files under `historical_backtest/` (excluding the manifest itself) on the final local checkout. The owner verified every listed SHA256 entry: `SHA256 VERIFICATION: ALL OK`. The final manifest refresh, after the acceptance-report update, was committed and pushed as `5bb21e6` (`Refresh SHA256 after acceptance report update`).

## Final status
Owner Windows acceptance is substantially green for the listed suites. The combined test-collection import collision remains documented; the affected suites passed when run separately. The manifest is regenerated and verified. PR remains open as Draft, main is unchanged, and no merge is authorized by this report; a final code review and explicit owner decision are still required.
