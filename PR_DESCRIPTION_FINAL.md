# PR: Correction 01 — historical_backtest (implementation + test-expectation fix)

**Title:** Historical backtester owner correction 01 (+ fix of 4 outdated test expectations)

**Base:** `main` (e61dd9d0131681510517d58661711bbc5900a0cc)
**Compare:** `correction/owner-01-fixed` (a594262…)
**URL:** https://github.com/cristal-hub/Samsung-V4-CORE/compare/main...correction/owner-01-fixed

---

## What this PR contains

Scope strictly limited to `historical_backtest/` — **12 files, +222/−73 lines**.
Protected stages (H2, H3, H4, H5, H7 + H7.5, SF-0/SF-1/SF-2), the trading
strategy, its thresholds and the real execution rules are **not touched**.

### 1. Correction 01 implementation (commits 441e4fe…67f9585)

- `runner.py` — BAR_CLOSED: fail-closed payload validation (`bar_close_missing`)
  and `update_mark` moved BEFORE composition/Risk Gate; the late mark update in
  `_after_event` removed; §5.6 step order otherwise preserved.
- `cost_model.py` — `round_price` rounds to the real `tick_size` grid:
  BUY → ROUND_CEILING, SELL → ROUND_FLOOR (adverse); tick validated finite > 0;
  precision fallback kept.
- `config.py` — instrument `tick_size` is mandatory (`_require_positive_number`).
- `trade_journal.py` — `total_costs = entry_commission + exit_commission`
  (slippage excluded: it is already inside execution prices; no double count).
- `report.py` — Profit Factor from net results; `_max_drawdown(curve,
  initial_capital)` measures drawdown from initial capital, abs/pct maxima
  tracked independently.
- `portfolio.py` — `unrealized_total()` fails closed on an open position
  without a mark (no silent skip).
- `tests/test_owner_correction_01.py` — 6 new tests (tick rounding, bad tick
  rejection, drawdown from initial capital, total_costs composition,
  mandatory tick_size, fail-closed portfolio).

### 2. Test-expectation correction (commit a594262)

Four existing tests encoded pre-Correction behaviour. Production code was NOT
changed to satisfy them; no assertion was removed or weakened; no skip/xfail;
all Decimal manual-arithmetic checks preserved:

| Test | Old | New | Cause |
|---|---|---|---|
| test_backtest_report::test_max_drawdown_computed_from_equity_curve | `_max_drawdown(points)` | `_max_drawdown(points, Decimal("100000"))` | New signature requires initial capital; expected values unchanged |
| test_risk_management::test_stop_loss_integration_closes_position | exec 128.51; gross −132.00; comm 6.4255; net −144.917 | exec 128.50; gross −133.00; comm 6.4250; net −145.9165 | SELL rounds DOWN to tick 0.01 (adverse): 128.5317×(1−0.02%) = 128.50599… → 128.50 |
| test_trading_costs::test_sell_slippage_and_commission_manual_arithmetic | exec 100.9798 | exec 100.97 | 100.9798 is not a multiple of tick 0.01 — unachievable price |
| test_trading_costs::test_gross_net_no_double_counting | gross 95.98; net 85.93001 | gross 95.00; net 84.9505 | Follows from corrected SELL price |

`OWNER_CORRECTION_01_REPORT.md` now shows the full cost breakdown of the
losing trade with **both commissions explicitly** (entry 6.4915, exit 6.4250,
total 12.9165, net −145.9165) — arithmetic verified against the real pipeline
output (ENTRY_FILLED commission 6.49150, EXIT_FILLED commission 6.4250,
net_pnl −145.91650).

### 3. SHA256SUMS.txt

Manifest recomputed for the changed files; **31/31 entries verified** against
actual content (no stale hashes, no duplicates, format-valid).

## Verification results (Linux sandbox, Python 3.11.18, pytest 9.2.0,
`pytest -q -W error::FutureWarning`)

| Suite | Result |
|---|---|
| historical_backtest/tests | **101 passed, 0 failed** |
| historical_engine/tests | **831 passed** |
| virtual_position/tests | **207 passed** |

Safety checks: no network calls, no broker clients, no real orders, sandbox
isolation intact, global `EXECUTION_DISABLED` untouched (identical to main),
no changes outside `historical_backtest/`, no look-ahead, no double counting.

## Notes

- **Windows acceptance is pending** — the owner's Windows runs
  (`py -3.11 -m pytest -q -W error::FutureWarning …`) have not been executed on
  the corrected version yet. Expected: 101 / 831 / 207 passed.
- The 4 artifacts uploaded to main root
  (`CORRECTION_01_VERIFICATION_REPORT.md.markdown`,
  `PR_DESCRIPTION_PREPARED.md.markdown`, `correction01_main_vs_correction.diff`,
  `proposed_minimal_test_fix.patch`) are additions on main only; this PR does
  not modify or delete them.
- Merge relation: branch is based on `d9c1353` (pre-artifacts main); the
  added root files do not conflict; merge is clean.

**Do not merge without separate owner approval.**
