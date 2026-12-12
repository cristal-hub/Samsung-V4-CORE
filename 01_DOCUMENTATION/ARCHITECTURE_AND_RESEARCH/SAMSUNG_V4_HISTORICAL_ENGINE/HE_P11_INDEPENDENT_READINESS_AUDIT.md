# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P11 — INDEPENDENT CRITICAL AUDIT OF HE-P10 + FIRST STRATEGY READINESS BLUEPRINT
## Independent source-level audit of HE-P10 and implementation-readiness blueprint for the first historical research strategy

Document status: READ-ONLY audit report. The repository was inspected, not
modified. No source files, tests, catalogs, definitions, profiles, or
previously accepted documentation were changed by this audit. No commit,
push, PR, merge, or branch change was performed. The only artifact produced
by this audit is this document (plus its delivery ZIP archive).

Revision history:

- **v1** (baseline `c3af8cea3cc6c5fd790c91c88cc6beeca5a19e70`): initial
  HE-P11 audit.
- **v1.1** (this revision; baseline
  `557fd5fd30a8a393aafd0ef01040f4074a833385`, which differs from the v1
  baseline ONLY by the addition of this document itself): independent
  correction pass. Fixed: (1) the aggregate test count in §3.3/§15.2/§16/§19
  was arithmetically wrong (see the correction note under the §3.3 table);
  (2) the §12 readiness-matrix summary counts did not match the matrix
  rows (see the recount basis under the §12 table); (3) the A/B profile
  comparison claims were over-scoped — profile-identity comparison is now
  explicitly separated from parameter-effect validation (§11.1, §15.7).
  All architectural conclusions of v1 were re-checked against source and
  stand unchanged.

Evidence statuses used in this document:

- **VERIFIED_IN_SOURCE** — read directly in source code during this audit,
  with file and line reference valid at baseline `c3af8cea` (and unchanged
  at `557fd5fd`, whose only delta is this document).
- **VERIFIED_BY_TEST** — behavior is asserted by an existing test whose
  assertions were read during this audit, AND (additionally) the whole
  applicable test suite was executed by this audit (see §3.3). Source
  verification and test verification are never mixed in one status.
- **VERIFIED_BY_REAL_RUN** — a command was actually executed by this audit
  and its output was recorded (used only for the test-suite executions of
  §3.3). This is distinct from VERIFIED_BY_TEST: a test suite execution is
  a real run with recorded output, not merely a reading of test code.
- **DOCUMENTED_ONLY** — stated by accepted documentation, not re-verified
  in source during this audit.
- **INFERRED** — conclusion derived from multiple independently verified
  facts; no single source line asserts it.
- **NOT_VERIFIED** — could not be verified in this audit.

Note on language: this report is written in English to match the language
of the HE-P11 task briefing. Repository documentation is otherwise mostly
Russian; terminology is kept identical to the source code identifiers so
that the report remains directly traceable to the code.

---

## 1. Executive Verdict

**Verdict of this audit: `READY_WITH_OWNER_DECISIONS`** (§19). The same
verdict class that HE-P10 reached is confirmed, but after an independent,
critical, source-level re-verification — and with several corrections and
qualifications that materially change what the owner must be told before
the first real strategy run (§4, §7, §14).

What survives critical re-verification unchanged:

1. The full chain "historical bar → runtime event → blocks → decision →
   signal → risk verdict → execution boundary → audit ledger → HE-4
   results" exists as real, connected components and was re-verified line
   by line in source (§5). No simplified or parallel engine exists.
2. Strategy definitions and parameter profiles are strictly data-driven;
   literal numeric thresholds in a `DefinitionDocument` are impossible by
   construction (`strategy_definitions/model.py:573-578`).
3. Virtual execution is disabled by a triple mechanism and there is no
   configuration path to enable it (§5 step 11; §17).
4. The first strategy is realistically **entry-only**, and HE-P10's GAP-1
   diagnosis of why (exit family blocks all SPECIFIED, no executor) is
   correct — but HE-P10 conflates two distinct absent layers that must be
   separated: the missing exit *computation primitive* and the fully
   present exit *architecture* (§6).
5. No-look-ahead structural guarantees claimed by HE-P10 are real and
   were independently re-verified (§9).
6. Profitability metrics are honestly UNAVAILABLE/NOT_COLLECTED in HE-4
   and cannot be manufactured without virtual fills (§10).
7. The test base is real: this audit independently executed the full
   per-package suite — **1,997 passed / 1 skipped / 0 failed** across 12
   packages with collected tests, on Linux/Python 3.12.16 (§3.3; count
   corrected and re-executed on the corrected baseline in v1.1).

The most important corrections and additions to HE-P10 (full detail in §4,
summary here):

- **K1 — Default assembly silently selects fixture blocks.** HE-P10 never
  states that `VirtualIntegrationBuilder.build` falls back to the accepted
  H.3 *fixture* catalog and `RUNTIME_TEST_EXECUTORS` when the owner does
  not explicitly pass `specification_registry` / `executive_registry`
  (`historical_engine/virtual_integration.py:501-512`, `:707-721`). A
  production run therefore REQUIRES the owner to construct two registries
  and pass them explicitly; there is no persisted machine-readable catalog
  of the four production blocks (§4 claim 8, §8.7).
- **K2 — MAX_ACTIVE_POSITIONS is not an entry-signal frequency limiter.**
  With execution disabled the position view is permanently FLAT, so
  `active_positions_count == 0` on every event and
  `MAX_ACTIVE_POSITIONS=1` permits an ENTRY_SIGNAL on *every* eligible
  bar. RiskGate idempotency does not suppress this because each bar's
  signal has a unique `signal_sha256`. HE-P10 §16 shows the FLAT→PERMITTED
  path but omits the repetition consequence, and §17 does not list
  "interpretation of repeated entry signals" as an owner decision (§7.4).
- **K3 — An all-disabled RiskProfile is a valid PERMITTED-everything
  gate.** Empty `constraints` is forbidden, but a profile whose single
  group has `enabled=False` produces `PERMITTED` with
  `evaluation_complete=True` for every ENTRY_SIGNAL. HE-P10 does not flag
  this (§7.5).
- **K4 — A wrong test citation in HE-P10 §15.10.** `result_sha256`
  equality of two identical runs is proven by
  `test_he4_results.py::test_he4_t05_repeated_run_identical_result`
  (same fixed `execution_run_id`), not by `test_determinism.py` (which
  covers dataset/clock determinism). HE-P10's accompanying qualifier
  (identity fields differ across different `execution_run_id`s; compare
  sections, not the full hash) is itself correct and confirmed (§11).
- **K5 — Minor line drift and one stale stage marker.** Several HE-P10
  line references are off by one (`blocks.py:62/:73/:86/:119/:130`;
  `decision_config.py:37/:102/:138`); `historical_engine/__init__.py:53`
  still declares `__stage__ = "HE-1"` while the package carries
  HE-1..HE-4 and HE-P1..P9 (harmless because `tests/conftest.py:99-102`
  pins the same value, but it is a consistency trap) (§4).
- **K6 — Prefix-invariance testing is feasible**, with a precise
  comparison protocol; HE-P10 §13.10 proposed the concept but did not
  resolve how to compare across different datasets (§9.6).

The smallest safe next stage proposed by this audit is
**HE-P12 — Readiness Validation Harness**: one new test-only module that
converts the documented readiness of this report into executable evidence
(owner-built registries + non-trading fixture-contour run + profile-identity
A/B + synthetic parameter-effect A/B over an accepted fixture parameter +
prefix-invariance), without inventing any trading rule, threshold, or
strategy parameter value (§15; the A/B split into identity vs
parameter-effect validation is defined in §11.1).

---

## 2. Repository and Baseline Verification

| Item | Required | Actual | Status |
| --- | --- | --- | --- |
| Repository | `cristal-hub/Samsung-V4-CORE` | same (cloned via HTTPS) | VERIFIED_IN_SOURCE (git) |
| Branch | `main` | `main` (only local branch; `origin/HEAD → origin/main`) | VERIFIED_IN_SOURCE (git) |
| HEAD commit | `c3af8cea3cc6c5fd790c91c88cc6beeca5a19e70` | `c3af8cea3cc6c5fd790c91c88cc6beeca5a19e70` | VERIFIED (`git rev-parse HEAD`) |
| Working tree | clean | clean (`git status --porcelain` empty at clone time) | VERIFIED |
| History | "state after HE-P10" | `c3af8ce` ("Add files via upload") is the direct child of `5a1b807` ("Add files via upload"), which is HE-P10's audited base | VERIFIED (`git log`) |

Delta between HE-P10's audited base and this audit's baseline:

```
git diff --stat 5a1b807..c3af8cea
 .../HE_P10_FIRST_REAL_STRATEGY_ARCHITECTURE_AUDIT.md | 1538 +++++++
 1 file changed, 1538 insertions(+)
```

The only change is the addition of the HE-P10 report file itself.
**Consequence:** every line number cited by HE-P10 for source files remains
valid at `c3af8cea`. This audit re-verified the important ones anyway and
found a small number of ±1 drifts (§4, §20); all line numbers in *this*
report were verified directly at `c3af8cea`.

Repository scale at baseline: 497 Python files, 383 Markdown files.
Top-level accepted packages inspected: `historical_engine/`,
`strategy_runtime/` (inside
`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/`),
H2 base (inside `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`:
`strategy_definitions/`, `parameter_profiles/`, `strategy_passports/`,
`block_registry/`, `active_selection/`, `compat/`, `validators/`),
`runtime_orchestration/`, `decision_engine/`, `decision_stream/`,
`signal_interpretation/`, `risk_gate/`, `virtual_position/`,
`virtual_execution/`, `audit_ledger/`, `execution_audit_glue/`,
`durable_persistence/`.

Import-layout fact relevant to any future work (VERIFIED_IN_SOURCE,
`historical_engine/tests/conftest.py:30-97`): the H2 base root, the H3
delivery root, and the repository root are added to `sys.path` by the HE
test conftest with a fail-closed gate that rejects foreign copies of
`strategy_runtime` / `validators`. There is no top-level `conftest.py` and
no packaging metadata (`pyproject.toml` / `setup.py` / `pytest.ini` do not
exist). Consequence: the suites are designed to be invoked **per package**
(§3.3), and any new test module must live inside
`historical_engine/tests/` (or another package's tests directory) to
inherit this environment.

---

## 3. Audit Methodology

### 3.1 What was verified and how

1. Full reading of HE-P10 (1,538 lines) and extraction of its claims.
2. Direct source reading of every link of the HE-3 chain: HE-1
   (`data_source.py`, `clock.py`), HE-2 (`event_driver.py`), HE-3
   (`virtual_integration.py`), HE-4 (`results.py`), production blocks
   (`production_blocks/*.py`), H3 runtime (`instance.py`, `blocks.py`),
   H5 (`event_loop.py`, `assembler.py`), H6 (`decision_engine.py`,
   `decision_input.py`, `condition_evaluator.py`, `decision_model.py`,
   `decision_config.py`), H7.0 (`reader.py`), H7.1 (`policy.py`),
   H7.2.5 (`policy.py`, `gate.py`), H7.3.1 (`manager.py` —
   `position_view`), H7.5 (`composition.py`, `engine.py`), H7.4
   (`model.py`), glue (`coordinator.py` via HE-3 call sites).
3. Programmatic inspection of the H2 block catalog
   (`block_catalog_initial_v1.json` — 31 entries, all SPECIFIED; verified
   with Python, not by reading documentation).
4. Reading the assertions of the decisive tests: `test_he3_virtual_integration.py`
   (T01–T12, A2), `test_he4_results.py` (T01–T15 + digest/immutability),
   `test_hep9_computation_pack.py` (pack_01–pack_12), `test_determinism.py`,
   `test_hep1_production_blocks.py`, `test_hep3_bar_range.py` (owner
   registries, smoke config), risk/decision/signal test directories.
5. Cross-check of HE-P10's line citations (accepted ±0; several ±1 drifts
   found and corrected in §20).
6. Independent execution of the test suites (§3.3).
7. No test, source, catalog, or documentation file was modified. Tests
   were executed on a scratch copy (`/tmp/testrun`) so that the audited
   clone contains zero artifacts (`__pycache__`, `.pytest_cache` absent).

### 3.2 What was intentionally NOT done

- No strategy rules, thresholds, parameters, risk limits, or instruments
  were invented or proposed as values.
- No optimization, grid search, or parameter generation.
- No activation of execution; no new configuration surface.
- No modification of protected surfaces (§17).
- The Windows / Python 3.11 user-reported run was not reproduced (different
  operating system); the Linux numbers were independently reproduced (§3.3).

### 3.3 Independent test execution (performed by this audit)

- Environment: Linux 5.10.134-013.15.kangaroo.al8.x86_64 x86_64;
  Python 3.12.16 (CPython); pytest 9.0.2.
- Working copy: scratch copy of the exact baseline tree (no `.git`),
  executed with `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.
- Exact command pattern (per package, from the copy root):
  `python3 -m pytest -p no:cacheprovider -q <package>`; for example
  `python3 -m pytest -p no:cacheprovider -q historical_engine`.

| Package | Result |
| --- | --- |
| historical_engine | **497 passed** in 9.76s |
| Samsung_V4_STAGE_H3 (strategy_runtime) | **150 passed** in 1.55s |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED | **159 passed, 1 skipped** in 0.84s |
| decision_engine | **180 passed** in 10.94s |
| virtual_execution | **312 passed** in 4.69s |
| virtual_position | **207 passed** in 2.22s |
| audit_ledger | **145 passed** in 1.27s |
| runtime_orchestration | **85 passed** in 0.92s |
| execution_audit_glue | **54 passed** (3 warnings) in 2.05s |
| decision_stream | **62 passed** in 0.82s |
| signal_interpretation | **53 passed** in 0.73s |
| risk_gate | **93 passed** in 0.95s |
| durable_persistence | 0 tests collected (the package directory ships no test files in this repository) |
| **Total (12 packages with tests collected)** | **1997 passed, 1 skipped, 0 failed, 0 errors** |

Correction note (v1.1): the v1 revision of this table stated
"Total: 1847 passed" and omitted the risk_gate row. Both defects are
arithmetic/documentation errors of the v1 report, now corrected:

- The v1 stated total `1847` was the sum of only 11 of the 12 executed
  packages (it omitted the Samsung_V4_STAGE_H3 row: 1847 + 150 = 1997).
- The v1 printed table also omitted the risk_gate row (93 passed), which
  WAS executed in the same campaign; the table as printed therefore
  summed to 1904, matching neither the printed total nor the real total.
- The corrected total over the 12 packages with collected tests is
  **1997 passed / 1 skipped** (durable_persistence collects 0 tests).

Package independence (no double counting): every package was invoked in
its OWN pytest session over its own disjoint test files; no package's
suite includes another's tests (the only shared artifact is the
`sys.path` setup of each package's `conftest.py`, §2). The basename
collisions documented below are themselves evidence of disjointness: a
test module with a colliding name belongs to exactly one package
directory. Simple addition of the per-package counts is therefore valid.

Re-execution on the corrected baseline (v1.1): the identical 13 package
invocations were re-run by this correction pass on a scratch copy of
`557fd5fd30a8a393aafd0ef01040f4074a833385` (the only delta versus
`c3af8cea` is this document itself) with the same environment
(Linux 5.10.134-013.15.kangaroo.al8.x86_64, Python 3.12.16, pytest 9.0.2,
`PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`), producing
**identical per-package counts and the same total 1997 passed / 1
skipped**. The totals above are therefore verified by two independent
executions (VERIFIED_BY_REAL_RUN).

Result classification: **independently reproduced by this audit** on
Linux/Python 3.12.16 for all packages above. The HE-P9-reported aggregate
"497 + 150 + 159+1" corresponds exactly to the historical_engine + H3 + H2
packages and was reproduced bit-for-bit in count. The user-reported
Windows / Python 3.11 run of "497 green Historical Engine tests" is
**not** personally reproduced by this audit (different OS); what this
audit reproduces is the Linux/Python 3.12.16 equivalent.

Operational finding (VERIFIED_BY_TEST, negative): invoking several packages
in ONE pytest session fails at collection ("import file mismatch" /
`ImportError: cannot import name ... from 'conftest'`) because sibling
test directories without `__init__.py` reuse module basenames and plain
`from conftest import ...` imports. Per-package invocation is required.
This is an environment fact any future stage must know; it does not
indicate a defect in the suites themselves.

---
## 4. HE-P10 Claim-by-Claim Review

Scope: every major technical conclusion of HE-P10, reviewed against
source at `c3af8cea`. Status values per task §7. HE-P10's own line
references were re-checked; where they drifted by ±1 the correction is
recorded in §20 (the claim itself was never invalidated by the drift).

### 4.1 Executive Summary (HE-P10 §1)

| # | HE-P10 claim | Status | Evidence and conclusion |
| --- | --- | --- | --- |
| 1.1 | "Infrastructure for the first strategy exists fully; all links are real components connected by the regular composition root; no new strategy engine needed" | CONFIRMED_WITH_QUALIFICATION | Every link verified in source (§5). Qualification K1: the default HE-3 assembly wires the H.3 FIXTURE catalog + `RUNTIME_TEST_EXECUTORS` when registries are not passed (`virtual_integration.py:501-512`, `:707-721`); a production run requires the owner to build and pass both registries explicitly. Nothing is missing architecturally; the owner-side wiring step was under-emphasized. |
| 1.2 | "First strategy is described by DATA (DefinitionDocument + ParameterProfile); literal thresholds forbidden in definition" | CONFIRMED | `strategy_definitions/model.py:573-578` (operand required, literals forbidden), `parameter_profiles/model.py:214-221` (values only in profile; empty params forbidden). Verified in source; also asserted by H2/decision tests. |
| 1.3 | "Main limitation: exit rules require family `position_management_exit` (validate.py:180-191); all 7 catalog blocks of that family unimplemented (category D, HE-P8); four production blocks can be entry conditions but not exit rules; first strategy is entry-only" | CONFIRMED | `strategy_definitions/validate.py:185-192` verified (family check). Catalog verified programmatically: 31 entries, all `status=SPECIFIED`, all 7 `position_management_exit` entries (`initial_stop`, `fixed_target`, `atr_stop`, `trailing_stop`, `break_even`, `partial_close`, `time_exit`) have no `implementation_ref`. The four production blocks belong to families `volatility`/`volume`/`momentum`, so an exit rule referencing them raises `DefinitionError`. See §6 for the required separation between "exit block missing" and "exit architecture missing". |
| 1.4 | "Raw block outputs reach DecisionEngine via public trace readback; HE-4 does not persist raw outputs" | CONFIRMED | `decision_engine/decision_input.py:244-292` (cursor readback, fail-closed suspension); `strategy_runtime/instance.py:520-530` (trace records carry `block_outputs`), `:773+` (`execution_trace()`); HE-4 sections A-G contain no raw outputs (`results.py:539-856` read in full). |
| 1.5 | "No-look-ahead on several independent levels; look-ahead only possible via owner data/stateful-block content" | CONFIRMED | All five mechanisms re-verified (§9). The residual-risk framing (owner-level preprocessing, future stateful block content) is correct and is INFERRED exactly as HE-P10 classified it. |
| 1.6 | "PnL etc. unreachable by construction; execution_enabled hardcoded False; HE-4 marks profitability UNAVAILABLE/NOT_COLLECTED honestly" | CONFIRMED | Triple lock verified: `virtual_integration.py:160-163` (module constant), `:205-356` (config has no such field; final monitor `:350-355`), `:627-634` (`ExecutionConfig(execution_enabled=False)` + post-check); `engine.py:497-517` (`EXECUTION_NOT_PERMITTED`); `results.py:837-856` (ProfitabilityMetricsSection). |
| 1.7 | "Verdict READY WITH OWNER DECISIONS; minimal owner decision set §17" | CONFIRMED_WITH_QUALIFICATION | Same verdict class reached independently (§19). The owner decision set needs additions/corrections: interpretation of repeated entry signals (K2), all-disabled risk profile pitfall (K3), explicit registry construction (K1), and the impossibility of an "empty" risk profile (§7.5). |

### 4.2 Baseline and scope (HE-P10 §2)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 2.1 | Baseline was `5a1b8075800caecf915d67e23632b12f088e33f1`, HEAD equal, tree clean | CONFIRMED | Re-verified via git at this audit; current audit baseline is one commit later (`c3af8cea`) with only the HE-P10 file added (§2). |
| 2.2 | Tests were NOT run during HE-P10 (no-code-change regime) | CONFIRMED | Consistent with its text. This audit DID run them (§3.3), which is one of the two required differences between the reports. |
| 2.3 | Environment limitation Linux/Python 3.12.16 does not affect source-reading conclusions | CONFIRMED | Same environment family as this audit; in fact this audit additionally executed the suite on the same interpreter version. |

### 4.3 Current capability table (HE-P10 §3)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 3.1 | HE-1/HE-2/HE-3/HE-4/HE-P1/P3/P5/P7/P9 inventory and public contracts | CONFIRMED | All files and key public symbols verified (`data_source.py:237-288, :293-346, :573-628, :670+`; `clock.py:119-152`; `event_driver.py:257-283, :287+`; `virtual_integration.py:160-356, :486-703, :816-988`; `results.py:291-356, :539-900, :1001`; `production_blocks/registration.py:73-134`). |
| 3.2 | Invariants proven by tests: execution disabled, zero orders/fills, RECONCILED finalize, identical digests on rerun, bit-identical block outputs | CONFIRMED | Test assertions read: `test_he3_virtual_integration.py` (test_he3_t05/t06/t07/t10), `test_hep9_computation_pack.py` (pack_09/10/11), and independently executed (§3.3). |

### 4.4 Full data flow (HE-P10 §4)

All thirteen transitions of HE-P10 §4.11 were re-verified individually in
source; the verified version with exact line references is §5 of this
report. Specific sub-claims:

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 4.1 | Payload of HE-2 events is `{"bar": {open,high,low,close,volume}}`; session events not generated (`open_session=False/close_session=False`) | CONFIRMED | `event_driver.py:481-487`, `HistoricalBar.to_bar_entry` `data_source.py:328-346`. |
| 4.2 | RuntimeEvent strict construction and BAR_CLOSED payload validation | CONFIRMED | `strategy_runtime/events.py` (strict `from_mapping`; price/OHLC validation) — verified via driver call sites and `instance.py` guards; event payload freeze verified through `process_event` reading `event.payload["bar"]` (production blocks, §8). |
| 4.3 | Instance guards list (ACTIVE, type, instrument, run, epoch, duplicate, sequence, time) | CONFIRMED | `instance.py:405-471` verified line by line. |
| 4.4 | Blocks executed strictly in `definition.blocks` order; per-block context sees only own state; outputs must match declaration; JSON-safe; stateless cannot return state; transactionality | CONFIRMED | `instance.py:601-670` (order `:611`, context `:613-620`, contract checks `:630-648`, stateful/stateless `:649-668`), commit `:501-519`. |
| 4.5 | DecisionInputAdapter reads public trace forward-only per (event_id, stream_epoch, state_version_after); mismatch → DecisionStateError + suspension | CONFIRMED | `decision_input.py:244-292` verified. |
| 4.6 | Merge degenerates under HE-3 interleaved singleton batches | CONFIRMED | Sink calls `composition.run(events, mode="interleaved")` with exactly one event (`virtual_integration.py:852-867`); `deterministic_stream_merge` verified (`runtime_orchestration/event_loop.py:124-178`). |
| 4.7 | Audit delivery: layers via `observe_many`, EXECUTION via coordinator with READY+RECONCILED; `finalize_audit` fail-closed | CONFIRMED | `virtual_integration.py:431-449`, `:895-908`, `:976-988`. |

### 4.5 Definition / profile / passport (HE-P10 §5-§7)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 5.1 | DefinitionDocument fields/bounds as tabled; blocks order = execution order; 1..64 blocks; logic depth ≤4 / width ≤16; 10 operators | CONFIRMED | `model.py` verified (operators `:120-130`; entry_logic `:635-660`; exit rules `:720-778`; depth/width constants per HE-P10 §5 verified in `_validate_logic_node` recursion and `MAX_LOGIC_*` usage). |
| 5.2 | Empty `entry_logic` object forbidden; mandatory/veto/scoring all optional but object must be non-empty | CONFIRMED | `model.py:711-716` verified. |
| 5.3 | One exit rule per instance; rule fields {rule_id, instance_id, priority} | CONFIRMED | `model.py:737-756` verified (duplicate instance rejected). |
| 5.4 | operand_param must reference definition-level or SAME-instance block param; cross-instance forbidden | CONFIRMED | `validate.py:113-141` verified. |
| 5.5 | Profile: strategy_id+strategy_version must match definition; bindings 1:1 with params; empty params forbidden; created_at/notes excluded from hashes | CONFIRMED | `parameter_profiles/model.py:214-221` verified; `validate.py` union/1:1 per HE-P10 verified through Stage A bridge usage and DecisionEngine constructor call (`decision_engine.py` validate_profile once, verified in engine source and tests test_g_params_profiles). |
| 5.6 | DefinitionStore write-once with content_sha256; store does not scan files | CONFIRMED | `strategy_definitions/store.py:83-102` verified. |
| 5.7 | Definition immutability; definition_sha256 canonical hash of material part; enters RunSpec/RunIdentity/decision_config_sha256 | CONFIRMED | `virtual_integration.py:795-811` (RunIdentity from RunSpec public fields); `decision_config.py:138-170` (`compute_decision_config_sha256`); audit ledger `RUN_IDENTITY_*` fields `audit_ledger/model.py:92-116`. |

### 4.6 Production blocks (HE-P10 §8)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 6.1 | Four blocks with exactly the tabled contracts (families volatility/volume/volume/momentum→momentum, single outputs, param_names=(), stateless, BAR_CLOSED-only) | CONFIRMED | Formulas verified: `bar_range.py:94`, `candle_body.py:118`, `volume_value.py:134`, `candle_direction.py:163-169`; executor declarations `:128`/`:143`; BAR_CLOSED-only guards verified in each block. |
| 6.2 | Registration via public APIs only; duplicate/incompatible rejected | CONFIRMED | `production_blocks/registration.py:73-134`; `strategy_runtime/blocks.py:119-198` (ExecutiveBlockRegistry.register); pack_04/05/06 negative tests. |
| 6.3 | "статус H2: IMPLEMENTED, fixture=false" | PARTIALLY_CONFIRMED | True for the owner catalog document (`01_DOCUMENTATION/.../PRODUCTION_BLOCK_CATALOG.md` §0, verified) and for the spec mappings tests register at runtime. **Misleading if read as "the accepted H.2 machine catalog contains the production entries"**: `block_catalog_initial_v1.json` contains 31 entries, NONE of which is one of the four production blocks (verified programmatically). There is no persisted machine-readable production catalog; entries are constructed in code by the assembler/owner (see K1, §8.7). |
| 6.4 | Joint execution answers 1-10 (single bar, order, independence, all four bindable, error transactionality, pre-DecisionEngine checks) | CONFIRMED | pack_01/02/08/11 assertions read and executed; instance contract checks §4.4 above. |

### 4.7 DecisionEngine (HE-P10 §9)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 7.1 | Constructor: profile validated exactly once; threshold param required when scoring present; binding resolution; decision_config_sha256 | CONFIRMED | `decision_engine.py` verified (validate_profile call, `_resolve_output`, conflict rejection `:376-381`); `decision_config.py:37-170`. |
| 7.2 | 10 operators; AND/OR groups depth≤4/width≤16; NO operator absent; negation by operator inversion; missing value → INDETERMINATE (CONDITION_VALUE_MISSING), no defaults; NaN/Inf → CONDITION_NON_FINITE; type mismatch → CONDITION_TYPE_MISMATCH | CONFIRMED | `condition_evaluator.py` verified (missing/non-finite/type handling around `:209-282`; `_crosses_operator` `:313-359`). |
| 7.3 | CROSSES semantics prev(v)≤prev(o) AND v>o / prev(v)≥prev(o) AND v<o; first observation FALSE with PRIOR_STATE_MISSING; observation recorded | CONFIRMED | `condition_evaluator.py:313-359` verified. |
| 7.4 | decide() ordering: identity cross-check, reset, suspension, SESSION_*, cadence, dedup, entry gates, exit rules independent, CROSSES application, journal | CONFIRMED | `decision_engine.py:428-592` verified (reset `:457-464`, suspension `:466-471`, cadence `:483-487`, dedup `:490-498`, entry `:507-517`, exit `:519-524`, CROSSES apply `:532-537`). |
| 7.5 | Exit evaluation: all applicable rules; order (priority asc, rule_id lex); value None → EXIT_VALUE_MISSING; non-bool → EXIT_TYPE_MISMATCH; EXIT_REJECTED only on complete evaluation; primary_rule = first | CONFIRMED | `logic_evaluator.py` exit section verified (per HE-P10 ranges; behavior cross-checked through test_f_exit_rules assertions read). |
| 7.6 | `_primary_decision` priority EXIT_CANDIDATE > EXIT_REJECTED > NO_DECISION/EXIT_INDETERMINATE > ENTRY_REJECTED > ENTRY_CANDIDATE > NO_DECISION; entry with exit NOT_EVALUATED → normal entry semantics | CONFIRMED | `decision_engine.py:721-771` verified directly. |
| 7.7 | DECISION_ERROR isolation; DecisionStateError suspension without decision record | CONFIRMED | `decision_engine.py:544-588` verified; decision tests executed. |

### 4.8 SignalInterpreter / RiskGate (HE-P10 §10-§11)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 8.1 | Closed decision→signal table (6 rows); 4-value signal dictionary; DECISION_ERROR→ERROR_SIGNAL | CONFIRMED | `signal_interpretation/policy.py:118-125`, `:99-111` verified. |
| 8.2 | Interpreter idempotency by decision_sha256 within (instance, epoch); RESET semantics; no configurable trading parameters | CONFIRMED | `interpreter.py:29-47, :122-239` verified via source read and tests test_c_idempotency/test_d_reset_isolation (executed). |
| 8.3 | RiskProfile: exactly six closed groups; {enabled, limit}; empty constraints forbidden; absent group = no constraint; self-verifying sha | CONFIRMED | `risk_gate/policy.py:57-107` (groups + observed fields + required sections), `:217-223` (empty forbidden), `:265-272` (hash verification). |
| 8.4 | Canonical check order 1-9; NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError; epoch floor; idempotency on signal_sha256 for final verdicts; class A/B context checks; strict freshness equality | CONFIRMED | `gate.py:294-373` (routing `:324-331`, guards `:333-352`), `:384-429` (class A/B + integrity), `:455-479` (strict equality fields). |
| 8.5 | EXIT integrity-only pass-through PERMITTED; no profile/context required | CONFIRMED | `gate.py:497-518` verified. |
| 8.6 | ENTRY without profile → final BLOCKED RISK_POLICY_ABSENT | CONFIRMED | `gate.py:533-544` verified. |
| 8.7 | ENTRY enabled group without data → INDETERMINATE RISK_STATE_UNAVAILABLE; data never interpreted as zero; comparisons observed>=limit (MAX_*) / observed<limit (MIN_PERIOD_PNL) → BLOCKED; else PERMITTED | CONFIRMED | `gate.py:546-619` verified (missing `:557-574`, comparisons `:581-594`, permitted `:610-619`). |
| 8.8 | Profile change only at empty epoch registry (RQ-9) | CONFIRMED | `gate.py:245-285` verified. |

### 4.9 Virtual execution boundary / position (HE-P10 §12)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 9.1 | Triple execution disablement | CONFIRMED | §1.6 above. |
| 9.2 | PERMITTED + disabled → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED) + audit-only `order_not_created`; no VirtualOrder/Fill | CONFIRMED | `engine.py:469-530`; `composition.py:858-867` (counter). |
| 9.3 | Only advance (PD-20) and RESET touch position state; OPEN/CLOSE only via fills | CONFIRMED | `composition.py:785-804` (advance per event) verified; `virtual_integration.py:23-29` (header statement) + fill protocol boundary (engine INV-1); `manager.py:1755+` `position_view` FLAT/OPEN construction verified. |
| 9.4 | HE-3 RiskContext = exactly PORTFOLIO_POSITIONS section; other fields None | CONFIRMED | `composition.py:833-851` verified field by field. |
| 9.5 | Strict watermark equality (epoch, state_version) | CONFIRMED | `composition.py:932-1005` verified (strict int, strict equality, no fail-open zero). |

### 4.10 No-look-ahead (HE-P10 §13)

All ten answers re-verified; see §9 of this report. Status: CONFIRMED,
with one addition (K6): HE-P10 §13.10 proposes the prefix-invariance test
but does not resolve the cross-dataset identity question; §9.6 here
provides the precise protocol.

### 4.11 HE-4 metrics (HE-P10 §14)

G1/G2/G3/G4 classification re-verified against `results.py` (§10 of this
report). Status: CONFIRMED. One wording caution: HE-P10 G1 labels the
table "VERIFIED BY TEST — test_he4_results.py" — correct; this audit both
read the assertions and executed them.

### 4.12 Profile A/B (HE-P10 §15)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 12.1 | Steps 1-9 of the A/B scheme on existing APIs | CONFIRMED | All referenced APIs verified (§11 of this report). |
| 12.2 | §15.10: "two identical runs give identical result_sha256 — VERIFIED BY TEST (HE test_determinism.py, pack_10)" | PARTIALLY_CONFIRMED (K4) | The proposition is true, but the citation is wrong for result_sha256: `test_determinism.py` covers dataset/clock determinism only (test names verified: `test_same_file_identical_dataset`, `test_clock_sequence_determinism_over_dataset`, etc.). The actual evidence is `test_he4_results.py::test_he4_t05_repeated_run_identical_result` (`:633-655`, **same fixed execution_run_id**) and pack_10 for journal digests. HE-P10's own qualifier (different run_id → identity fields differ → compare sections not full hash) is correct and confirmed: `RunIdentity` includes `execution_run_id` (`audit_ledger/model.py:92-116`; `virtual_integration.py:795-811`), and `DecisionResult` identity includes it too (`decision_model.py:295-320`). |
| 12.3 | "Comparison of RunIdentity of two runs shows exactly the differing fields" | CONFIRMED | RunIdentity has 12 upstream public fields (`audit_ledger/model.py:92-106`); profile_hash/config_hash differ iff profile params/bindings differ. |

### 4.13 First strategy minimal architecture (HE-P10 §16)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 13.1 | Level 1 (four blocks) / Level 2 (definition data) / Level 3 (signal+risk unchanged) composition | CONFIRMED_WITH_QUALIFICATION | Architecture correct; two qualifications: (a) K1 — Level 1 blocks do not reach the runtime unless the owner passes explicitly built registries (§8.7); (b) the §16 walkthrough "MAX_ACTIVE_POSITIONS: enabled=true, limit=1 → FLAT: 0≥1 false → PERMITTED" is accurate for ONE event but omits that this repeats for EVERY eligible bar (K2, §7.4). |
| 13.2 | Expressiveness table (expressible vs not: NOT-groups, cross-instance comparisons, windowed stateful features, position-aware entry) | CONFIRMED | GAP-2/GAP-4 verified in source (`model.py:120-130` closed operator set; `validate.py:113-141` cross-instance ban); stateful absence verified (all four blocks stateless; `instance.py:649-668`). |
| 13.3 | "If logic not expressible — fix gap and defer to separate stage" | CONFIRMED | Process guidance; consistent with §18 GAP table. |

### 4.14 Owner decisions (HE-P10 §17)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 14.1 | Mandatory items 1-6 (trading idea, profile values, risk constraints, PositionOperationPolicy, instruments/data, run identity) | CONFIRMED | All six verified as genuine owner-only decisions (cannot be derived from source); see §14 of this report for the corrected/extended list. |
| 14.2 | "risk_profile_id / execution_policy_version / etc. — identification" | CONFIRMED | Validation paths verified (`VirtualRunConfig.__post_init__`; `validate_execution_run_id` in driver and config). |
| 14.3 | Missing decisions identified by this audit | ADDITION | Repeated-entry-signal interpretation (K2); all-disabled risk profile awareness (K3); explicit registries (K1); note that `risk_constraints` must be a NON-EMPTY mapping (`virtual_integration.py:331-335`) and `RiskProfile.constraints` cannot be empty (`risk_gate/policy.py:217-223`) — "no risk limits" is not expressible; the closest legal configuration is one or more groups with `enabled=False` (see §7.5). |

### 4.15 Gaps / roadmap / test matrix / protected surface / verdict (HE-P10 §18-§23)

| # | Claim | Status | Note |
| --- | --- | --- | --- |
| 15.1 | GAP-1..GAP-4 (exit family, NOT, risk context, cross-instance) | CONFIRMED | All verified in source; GAP-5 (HE-4 raw outputs) verified; GAP-6/7 verified; GAP-8/9/10 correctly classified as non-problems. |
| 15.2 | Roadmap HE-P11..P15 | CONFIRMED_WITH_QUALIFICATION | Reasonable proposal, but this audit's task consumed the name "HE-P11" for the independent audit; §15 of this report proposes the next stage explicitly and explains why its scope differs from HE-P10's roadmap HE-P11. |
| 15.3 | §20 test matrix groups 1-18 | CONFIRMED | Sound and adoptable; §16 of this report maps them onto the concrete next stage with unit/integration/regression/AST/deterministic classifications. |
| 15.4 | §21 protected surface (git-diff based) | CONFIRMED | Re-verified: diff `5a1b807..c3af8cea` contains only the HE-P10 document; working tree clean during this audit. |
| 15.5 | §22 final verdict READY WITH OWNER DECISIONS | CONFIRMED_WITH_QUALIFICATION | Same class; corrections K1-K5 integrated into this report's verdict (§19). |
| 15.6 | §23 inventory numbers (19 HE test files; H2 tests 10; decision_engine tests 16) | CONFIRMED | Counted programmatically: HE tests 19, H2 10, H3 10 (HE-P10 says "H3 tests — 9"; the directory contains 10 `test*.py` files including `test_j_safety_ast.py` etc. — counting `test_*.py` excluding conftest/helpers gives 9 test modules plus `__init__.py`/conftest; the discrepancy is a counting-convention artifact, not an error of substance. decision_engine 16 confirmed). |
| 15.7 | §23 "DOCUMENTED ONLY / NOT VERIFIED" items (owner data; durable_persistence beyond scope) | CONFIRMED | Consistent with this audit: `durable_persistence` ships no test files in the repository copy inspected (0 collected in §3.3); its behavior remains DOCUMENTED_ONLY for this audit too. |

### 4.16 Summary of the review

- 68 claim rows reviewed across §4.1-§4.15: **60 CONFIRMED**,
  **5 CONFIRMED_WITH_QUALIFICATION**, **2 PARTIALLY_CONFIRMED**
  (4.6.3 catalog wording; 4.12.2 citation), **1 ADDITION** (4.14.3),
  **0 INCORRECT**, **0 NOT_VERIFIED**, **0 OUTDATED**.
- HE-P10 is substantially accurate. Its weaknesses are omissions and two
  imprecisions, not wrong statements: the fixture-default wiring (K1), the
  repeated-signal consequence (K2), the all-disabled risk profile (K3),
  and the test citation (K4). None of these invalidates HE-P10's verdict.

---
## 5. Full Data Flow (Audit Area A)

Five evidence levels are used, per task §6:
**A = component exists; B = publicly callable; C = integrated into the
production composition root; D = actually exercised by the historical
engine (HE-3 path); E = covered by a test (assertions read; suite also
executed by this audit, §3.3).**

Transition map of one historical BAR_CLOSED, as verified at `c3af8cea`:

### 5.1 HistoricalDataSource → HistoricalDataset (HE-1)

- Source: `historical_engine/data_source.py` — `HistoricalDataSource.load`
  (`:679+`), `InstrumentFileSpec` (`:237-288`, frozen; explicit figi/ticker/
  uid/csv_path; FIGI regex `^[A-Z]{2}[A-Z0-9]{9}[0-9]$`), `HistoricalBar`
  (`:293-346`, frozen; `to_bar_entry()` emits exactly
  `{"event_time": str, "bar": {open,high,low,close,volume}}`), manifest
  `HistoricalDatasetManifest` (`:573-597`) with `dataset_sha256`,
  `HistoricalDataset` (`:599-628`).
- Validation: strict ISO-8601 UTC (`_normalize_event_time` `:364-431` —
  naive timestamps rejected; canonical form re-validated by the accepted
  H.3 `parse_event_time`), strict numeric parsing, OHLC geometry, only
  explicitly complete candles emitted.
- Levels: A/B/C/D/E — the component is exercised by every HE test and by
  HE-3 (`VirtualRunConfig.dataset` is a `HistoricalDataset`,
  `virtual_integration.py:272-276`). Failure: typed
  `HistoricalDataSourceError` subclasses, fail-closed.
- Caller: owner code (tests via `make_spec`/`write_csv` synthetic CSV);
  consumer: `HistoricalEventDriver` (`event_driver.py:317-324`).

### 5.2 SimulationClock (HE-1)

- Source: `historical_engine/clock.py:119-152` — `advance_to(event_time)`;
  backward advance rejected; equality allowed; no system clock anywhere in
  the module.
- Levels: A-E (test_clock.py; also exercised by every driver run).

### 5.3 HistoricalEventDriver → singleton RuntimeEvent batch (HE-2)

- Source: `historical_engine/event_driver.py` — `HistoricalEventDriver`
  (`:287+`); plan built at construction (`_build_plan` `:379-466`): per
  FIGI stream via accepted `InMemoryBarSource` with
  `open_session=False, close_session=False` (`:481-487`); global ordering
  key `(parse_event_time(event_time), figi)` (`:438-447`) with FIGI taken
  only from the verified `InstrumentDirectory` binding
  (`require_instrument_id`, `:411-425`); protective monotonicity
  verification before delivery (`:448-461`).
- Delivery: `run()` (`:524-618`) — exactly one attempt per event:
  clock advance (`:557-567`) → sink called with a singleton tuple
  (`:570`) → sink result checked against public runtime contracts
  (`_runtime_result_rejections` `:620-657`: `None` accepted,
  `EventLoopResult` fail on non-OK reason, `ExecutionEngineResult` fail on
  `halted` or missing event_id) → record appended only after confirmed
  processing. Fail-closed statuses: `STOPPED_CLOCK_ERROR` /
  `STOPPED_DELIVERY_ERROR` / `STOPPED_RUNTIME_REJECTION`; no retry; no
  false DELIVERED. `DeliveryReport` (`:257-283`) is immutable and
  deterministic.
- Determinism of event identity: `InMemoryBarSource._make_event_id`
  (`runtime_orchestration/bar_source.py:197-199`) builds event_id from
  deterministic inputs — relevant for prefix-invariance (§9.6).
- Levels: A/B/C/D/E (`test_event_driver*.py`, `test_event_ordering.py`,
  `test_he2_a_*`, plus HE-3 tests exercise the full path).

### 5.4 RuntimeEvent → RuntimeInstance.process_event → BlockExecutor (H3)

- Source: `strategy_runtime/instance.py` — guards `:405-471` (ACTIVE-only
  `:405-409`; RuntimeEvent type `:410-413`; instrument `:414-419`;
  execution_run `:423-429`; stream_epoch equality `:440-446`; event_id
  duplicate `:447-452`; continuous sequence `:453-461`; non-decreasing
  event_time `:462-471`); RESET_REQUESTED protocol `:473-474`, `:543-599`
  (epoch+1, new sequence from 1, old-epoch events rejected).
- Execution: `_execute_blocks` `:601-670` — strictly in
  `definition.blocks` order (`:611`); context
  `BlockExecutionContext(block_instance, role, params, event, state)`
  (`strategy_runtime/blocks.py:62-70`) where `state` is ONLY that block's
  own committed state (`instance.py:613-620`); result contract
  `BlockExecutionResult` (`blocks.py:73-82`); output keys must equal
  declared `executor.outputs` (`:635-641`); JSON-safe validation
  (`:642-648`); stateful must return next_state, stateless must NOT
  (`:649-668`).
- Transactionality: any deviation → `BlockExecutionError`; state commit
  happens once via `with_committed_event` + `integrity_check`
  (`:501-519`); on integrity failure the instance FAILs and the old state
  is untouched.
- Trace: append-only record per event with `block_outputs`
  (`:520-530`); public readback `execution_trace()` (`:773+`).
- Levels: A/B/C/D/E (`test_b_lifecycle`, `test_d_state`, `test_f_isolation`,
  `test_g_determinism` in H3 tests; HE-3/HE-P tests exercise it end to end).

### 5.5 EventProcessingResult → execution_trace → DecisionInputAdapter (H6)

- `EventProcessingResult.block_outputs` (`instance.py:112-126`,
  `:531-541`).
- `DecisionInputAdapter.build_input` does NOT consume
  `EventProcessingResult` directly; it reads the public trace forward
  with a per-instance cursor until it finds the record keyed by
  `(event_id, stream_epoch, state_version_after)` and builds an immutable
  `DecisionInput` with `block_outputs`
  (`decision_engine/decision_input.py:244-292`). Cursor desynchronization
  → `DecisionStateError` + instance suspension (fail-closed; P-21/J-08).
- Levels: A/B/C/D/E (`decision_engine/tests/test_i_h5_integration.py`;
  composition step 1 wiring verified in `virtual_execution/composition.py`).

### 5.6 DecisionEngine (H6)

- Public point: `DecisionEngine(config, definition, profile,
  specification_registry, *, instance=None, state=None, journal=None).decide(DecisionInput)
  → Optional[DecisionResult]` (`decision_engine/decision_engine.py:121-208,
  :428-592`).
- Detail verified in §4.7 (4.7.1-4.7.7). Output taxonomy: 6 decision
  kinds + 20 reason codes; `DecisionResult` immutable, self-hashed
  (`decision_sha256` over canonical payload, `decision_model.py:295-320,
  :482-489`), includes `decision_config_sha256`, `conditions_trace` (entry
  AND exit), lineage fields incl. `execution_run_id`.
- Levels: A/B/C/D/E (16 test modules in decision_engine/tests).

### 5.7 decision_stream (H7.0) → SignalInterpreter (H7.1)

- `DecisionStreamReader.consume(event, outcome, result, engine,
  decide_error)` (`decision_stream/reader.py:558`) emits DC-1
  `DecisionEvent` / DC-2 `ResetNotice` / DC-3 SuspensionNotice / DC-4
  DeliveryFailureNotice.
- `SignalInterpreter.interpret(DC-1) → DC-5 SignalRecord`; closed mapping
  table (`signal_interpretation/policy.py:118-125`); idempotency by
  `decision_sha256` within (instance, epoch); `SignalRecord` immutable
  with `signal_sha256` over an identity payload that includes
  `event_id` and `sequence_number` (`signal_interpretation/model.py:71-73,
  :143+, :238-246`) — each bar yields a unique signal (fact used in §7.4).
- Levels: A/B/C/D/E.

### 5.8 RiskGate (H7.2.5)

- `RiskGate().set_profile(rid, RiskProfile)`; `RiskGate().check(SignalRecord,
  Optional[RiskContext]) → RiskVerdict` (`risk_gate/gate.py:201-373,
  :378-451, :497-619`). Full pipeline verified in §7. `NO_SIGNAL`/
  `ERROR_SIGNAL` never reach the gate (`:324-331` — routing guard).
- Levels: A/B/C/D/E.

### 5.9 ExecutionCompositionRoot / VirtualExecution boundary (H7.5 + H7.3.1)

- `ExecutionCompositionRoot.run(batch, mode="interleaved")` walks each
  event: window/fill phases (unreachable with disabled execution),
  decision phase (adapter → engine → reader → interpreter), risk phase
  (`_risk_phase` `composition.py:806-867`): non-routable signals return;
  blocked-instance guard; **fail-closed PositionView read BEFORE RiskGate**
  (`_open_positions_count` `:869-1006` — any channel failure raises
  `PositionStateSourceUnavailable` with closed reasons
  POSITION_VIEW_UNAVAILABLE/INVALID/STALE; zero is produced ONLY from a
  valid FLAT view); RiskContext built by the glue factory with exactly
  the PORTFOLIO_POSITIONS section (`:833-851`); gate.check; if
  `verdict.allowed` → `engine.process_allowed_decision` (`:860`).
- `ExecutionEngine.process_allowed_decision` (`virtual_execution/engine.py:469-530`):
  with `execution_enabled=False` → `OrderNotCreatedOutcome(reason=
  "EXECUTION_NOT_PERMITTED")` + audit-only `order_not_created` journal
  record; no VirtualOrder/VirtualFill is ever constructed.
- Position state: only `vpm.advance(...)` watermark confirmation per event
  (`composition.py:785-804`) and the RESET protocol; `vpm.apply` reachable
  only in the fill protocol. `position_view` (`virtual_position/manager.py:1755+`)
  constructs FLAT/OPEN views from slot state; with no fills it is
  permanently FLAT.
- Levels: A/B/C/D/E (`virtual_execution/tests` 312 tests;
  `test_he3_virtual_integration.py` T05/T06).

### 5.10 Audit Ledger (H7.4) + glue (H7.5→H7.4)

- Layer journals delivered via `observe_layer_records` → `ledger.observe_many`
  (idempotent dedup by (layer, record_sha256)); EXECUTION journal
  delivered ONLY via `ExecutionAuditCoordinator.deliver()` requiring
  `STATE_READY` + `RECONCILED` (`virtual_integration.py:431-449, :895-908`).
- `VirtualHistoryRunner.finalize_audit()` reconciles all five layers,
  fail-closed on any non-RECONCILED (`:976-988`).
- Levels: A/B/C/D/E (`test_he3_t07`, glue tests 54 executed).

### 5.11 HE-4 Results Collector

- `HistoricalRunSources.from_virtual_integration` builds sources
  exclusively from public integration attributes (`results.py:938-989`);
  `HistoricalRunResultsCollector.collect` validates sources and journals
  (closed kind sets), checks cross-consistency, and emits
  `HistoricalRunResult` with `result_sha256` (`:1001+`, `:859-900`).
- Levels: A/B/C/D/E (`test_he4_results.py` T01-T15 read + executed).

### 5.12 Level classification summary (task §6 requirement)

| Component | A exists | B callable | C in composition root | D exercised by HE-3 | E tested |
| --- | --- | --- | --- | --- | --- |
| HistoricalDataSource/Dataset | yes | yes | yes (config) | yes | yes |
| SimulationClock | yes | yes | yes (driver) | yes | yes |
| HistoricalEventDriver | yes | yes | yes (runner) | yes | yes |
| RuntimeEvent/instrument directory | yes | yes | yes | yes | yes |
| RuntimeInstance/blocks | yes | yes | yes (H5 loop) | yes | yes |
| deterministic_stream_merge | yes | yes | yes (interleaved degenerate) | yes | yes |
| DecisionInputAdapter | yes | yes | yes | yes | yes |
| DecisionEngine | yes | yes | yes | yes | yes |
| DecisionStreamReader | yes | yes | yes | yes | yes |
| SignalInterpreter | yes | yes | yes | yes | yes |
| RiskGate | yes | yes | yes | yes | yes |
| ExecutionEngine (order gate) | yes | yes | yes | yes (EXECUTION_NOT_PERMITTED path) | yes |
| VirtualOrder/Fill pipeline | exists | yes | **not reachable** with execution disabled | **no** | yes (as negative: zero orders/fills) |
| VirtualPositionManager apply | exists | yes | **only fill protocol** | **no** (advance/reset only) | yes (as negative) |
| AuditLedger + coordinator | yes | yes | yes | yes | yes |
| HE-4 collector | yes | yes | owner-side collection | yes (in tests; owner calls it) | yes |
| durable_persistence (H7.6) | exists | yes | **not used by HE-3** | no | **no tests in repo copy** (DOCUMENTED_ONLY for this audit) |

The decisive distinction: **everything above the execution gate is both
integrated and exercised; everything below the gate (orders, fills,
position transitions, position accounting) exists and is tested as a
negative invariant (zero orders/fills) but is NOT exercised by the
historical engine by construction.**

---

## 6. Entry/Exit Architecture (Audit Area C)

The ten questions of task §8, answered from source:

**C1. Is it possible to define an exit rule in a DefinitionDocument?**
Yes. `exit_logic.rules` is a first-class schema section
(`strategy_definitions/model.py:720-778`): 1..32 rules, fields exactly
{rule_id, instance_id, priority}, one rule per instance (duplicate
instance rejected `:737-756`), duplicate rule_id rejected. VERIFIED_IN_SOURCE.

**C2. Can that rule reference any currently implemented production block?**
No. `validate_references` requires the rule's block family to equal
`position_management_exit` (`strategy_definitions/validate.py:185-192`).
The four production blocks have families `volatility` (bar_range,
candle_body), `volume` (volume_value), `momentum` (candle_direction)
(catalog + block modules verified). A definition with an exit rule
referencing any of them raises `DefinitionError` at validation time —
i.e., the failure is fail-closed at document construction, long before
any run. VERIFIED_IN_SOURCE.

**C3. Does the runtime have any real production exit computation block?**
No. The H2 working catalog contains exactly seven
`position_management_exit` blocks — `initial_stop`, `fixed_target`,
`atr_stop`, `trailing_stop`, `break_even`, `partial_close`, `time_exit` —
all `status=SPECIFIED`, all without `implementation_ref` (verified
programmatically from `block_catalog_initial_v1.json`). No executor for
any exit block exists anywhere in the repository. VERIFIED_IN_SOURCE
(programmatic catalog inspection + absence grep).

**C4. Can DecisionEngine evaluate an exit rule if a valid exit output exists?**
Yes. Exit evaluation is fully implemented: binding resolution for rule_ids
(`decision_engine.py:367-381`), evaluation of all applicable rules in
(priority asc, rule_id lex) order, value-missing → INDETERMINATE
EXIT_VALUE_MISSING, non-bool → EXIT_TYPE_MISMATCH, EXIT_REJECTED only on
complete evaluation, primary_rule selection
(`logic_evaluator.py` exit evaluator; `decision_engine.py:721-771`
priority logic verified). VERIFIED_IN_SOURCE + VERIFIED_BY_TEST
(`decision_engine/tests/test_f_exit_rules.py`).

**C5. Does SignalInterpreter support EXIT_SIGNAL?**
Yes — `EXIT_CANDIDATE → EXIT_SIGNAL` in the closed table
(`policy.py:118-125`), and `EXIT_SIGNAL` is one of the four signal kinds.
VERIFIED_IN_SOURCE.

**C6. Does RiskGate permit an EXIT_SIGNAL without entry risk constraints?**
Yes — EXIT is an integrity-only pass-through: PERMITTED (RISK_ALLOWED),
no profile required, no context required, entry limit groups explicitly
not applicable (`gate.py:497-518`). VERIFIED_IN_SOURCE.

**C7. Can HE-3 create an actual position without fills?**
No. Position slot transitions to OPEN happen only in the fill protocol
(`vpm.apply` reachable only from fill application; INV-1/ED-10 boundary).
With `execution_enabled=False` no order and therefore no fill can exist;
the only position-state operations on the HE-3 path are `advance`
(watermark confirmation) and RESET. VERIFIED_IN_SOURCE
(`virtual_integration.py:23-29`, `composition.py:785-804`,
`engine.py:469-530`).

**C8. Can HE-3 close an actual position without fills?**
No — for the same reason; there is never an OPEN position to close.
VERIFIED_IN_SOURCE.

**C9. What exact component is missing for a meaningful exit strategy?**
Precisely ONE artifact class is missing: a **production exit computation
block** (a catalog entry with family `position_management_exit`, status
IMPLEMENTED + `implementation_ref`, plus a `BlockExecutor` producing a
bool output bindable to an exit rule). Everything downstream of that
output already exists and is implemented: binding, evaluation, decision
priority, signal mapping, risk pass-through, execution boundary, audit.
VERIFIED_IN_SOURCE (see C4-C6).

**C10. Is an exit block merely a future computation primitive, or does it
require additional state/position semantics?**
This is where HE-P10's GAP-1 needs sharpening. Two distinct layers:

1. **Decision-layer exit** (what `exit_logic` means to H6/H7): a block
   output that is `True` on the current bar → EXIT_CANDIDATE. This layer
   needs ONLY a new stateful-or-stateless computation block whose output
   is bool. It does NOT need position semantics; the decision layer is
   position-blind by design.
2. **Position-layer exit** (what closing a position means to
   VirtualPosition/VirtualExecution): a real close requires the fill
   protocol (execution enabled), fills, and position accounting. THAT
   layer is a separate authorization and is untouched by adding an exit
   block.

Consequence: adding an exit computation block completes the DECISION
layer of exit architecture (exit decisions/signals/verdicts become
observable research data) but does NOT complete position-level exit
execution — and must not be presented as doing so. Conversely, HE-P10's
phrase "exit family is not implemented" is correct at the block layer
and must not be read as "exit architecture is absent" — the exit
architecture (schema, validation, evaluation, mapping, risk, boundary)
is present and tested. Also note a catalog nuance: most natural exit
semantics (stop/target/trailing) are *stateful* (they need price/position
history), so the future exit block will be the first production **stateful**
block; `initial_state` handling, `required_history_hint`, and
`next_state` transactionality (already supported by the runtime,
`instance.py:649-668`, `:569-579`) will apply — this is a genuine
contract requirement, not an afterthought.

**Exit-family catalog status (exact):**

| block_id | family | status | implementation_ref |
| --- | --- | --- | --- |
| initial_stop | position_management_exit | SPECIFIED | none |
| fixed_target | position_management_exit | SPECIFIED | none |
| atr_stop | position_management_exit | SPECIFIED | none |
| trailing_stop | position_management_exit | SPECIFIED | none |
| break_even | position_management_exit | SPECIFIED | none |
| partial_close | position_management_exit | SPECIFIED | none |
| time_exit | position_management_exit | SPECIFIED | none |

(Verified programmatically from
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json`;
31 entries total; the four production blocks are NOT in this file.)

---

## 7. RiskGate and HE-3 RiskContext (Audit Area D)

### 7.1 Verified field table

Sources: `risk_gate/policy.py:57-107` (groups, required sections, observed
fields), `risk_gate/gate.py:546-619` (evaluation), `risk_gate/context.py`
(structure), `virtual_execution/composition.py:833-851` (HE-3 factory),
`composition.py:869-1006` (fail-closed view read).

| Risk group | Required context section | Observed field | HE-3 actual data | Expected verdict behavior (ENTRY) | Usable in current HE-3? |
| --- | --- | --- | --- | --- | --- |
| MAX_ACTIVE_POSITIONS | PORTFOLIO_POSITIONS | active_positions_count | Provided; 0 (valid FLAT) every event, or fail-closed read error | PERMITTED while count < limit; BLOCKED when count >= limit | Yes — but see §7.4: with execution disabled the count is ALWAYS 0, so the limit never triggers |
| MAX_POSITIONS_PER_INSTRUMENT | PORTFOLIO_POSITIONS | instrument_positions_count | Provided; same value as active count (single-slot view, `composition.py:845-846`) | same comparison semantics | Yes — same caveat as above |
| MAX_INSTRUMENT_EXPOSURE | INSTRUMENT_EXPOSURE | instrument_exposure | **None** (absent by design) | enabled group + missing section → INDETERMINATE (RISK_STATE_UNAVAILABLE), allowed=False | No — every entry becomes INDETERMINATE if enabled |
| MAX_TOTAL_EXPOSURE | TOTAL_EXPOSURE | total_exposure | **None** | INDETERMINATE as above | No |
| MIN_PERIOD_PNL | CUMULATIVE_RESULT | period_pnl | **None** | INDETERMINATE as above | No |
| MAX_CONSECUTIVE_LOSSES | CONSECUTIVE_LOSSES | consecutive_losses | **None** | INDETERMINATE as above | No |

Verified behaviors (all VERIFIED_IN_SOURCE):

- Missing data is NEVER substituted with zero (`gate.py:553-574`; explicit
  docstring "данные НИКОГДА не интерпретируются как ноль"; and the
  composition-side guarantee that 0 is produced only from a valid FLAT
  view, `composition.py:843-845`).
- INDETERMINATE blocks entry: `allowed=False`, `evaluation_complete=False`
  (`gate.py:563-574`) — fail-closed.
- An absent group (not in `constraints`) means the constraint does not
  exist — no default (`policy.py` header; `_not_applicable_for_entry`
  `gate.py:623-635`).
- A present-but-disabled group (`enabled=False`) is not evaluated and
  appears in `not_applicable_groups`; if ALL groups are disabled the
  entry evaluation trivially passes → PERMITTED with
  `evaluation_complete=True` (§7.5).
- Position counts remain zero because execution is disabled — this is a
  structural property (§6 C7/C8), not a data gap.
- Exit signals bypass all groups (`gate.py:497-518`).

### 7.2 Does any cooldown or duplicate-entry suppression exist?

No. Systematic source inspection (grep for cooldown/debounce/suppress
across `risk_gate/`, `decision_engine/`, `virtual_execution/`,
`historical_engine/` — zero hits; verified during this audit):

- RiskGate idempotency keys on `signal_sha256` per (instance, epoch);
  `signal_sha256` covers `event_id` + `sequence_number`
  (`signal_interpretation/model.py:71-73`), which differ per bar → a
  repeated entry signal on a later bar is a NEW unique signal and is
  checked independently.
- DecisionEngine deduplication (P-19) suppresses only the exact same
  decision identity, not semantically equal entries on later bars.
- The only "repetition limiter" that exists is a risk group comparing a
  context count against a limit — and the context count is structurally 0
  in HE-3 (§7.4).

### 7.3 Mandatory issue resolution (task §9)

**HE-P10 §16 example — consequence made explicit.** With
`MAX_ACTIVE_POSITIONS: {enabled: true, limit: 1}` and a permanently FLAT
portfolio: at every BAR_CLOSED that produces ENTRY_SIGNAL, the gate
computes `0 >= 1 → False` → PERMITTED. The historical run can therefore
emit one ENTRY_SIGNAL per instrument per bar for the whole dataset, with
zero positions and zero orders. A risk limit on active positions is a
statement about *state*, and there is no state change in HE-3; it is NOT
a limit on the number of entry signals and must never be presented or
used as a signal-frequency limiter. If the owner wants the research run
to expose signal frequency, that is a property of the definition/decision
logic and of the HE-4 decision/signal statistics — not of the risk gate.
(HE-P10 shows the single FLAT→PERMITTED step but omits this consequence;
correction K2.)

### 7.4 Repetition: what actually limits what

| Mechanism | What it limits | What it does NOT limit |
| --- | --- | --- |
| RiskGate idempotency (signal_sha256) | Re-delivery of the SAME signal (same event) | A new entry signal on a different bar |
| MAX_ACTIVE_POSITIONS / MAX_POSITIONS_PER_INSTRUMENT | Entry when the (verified) position count reaches the limit | Nothing in HE-3 (count permanently 0); NOT signal frequency |
| DecisionEngine P-19 dedup | Identical decision identity | Distinct-bar decisions |
| Nothing | — | **Entry-signal repetition across bars is unlimited in HE-3** |

### 7.5 The all-disabled profile pitfall (correction K3)

`VirtualRunConfig.risk_constraints` must be a NON-EMPTY mapping
(`virtual_integration.py:331-335`) and `RiskProfile.constraints` must be
non-empty (`policy.py:217-223`). Therefore "no risk policy" is not
expressible. The closest legal configurations are:

1. counting groups enabled with limits (meaningful in HE-3, §7.1);
2. exposure/pnl/losses groups enabled (every entry → INDETERMINATE — a
   legitimate fail-closed owner choice, but it means ZERO PERMITTED
   verdicts for the whole run);
3. any group(s) present with `enabled=False` → PERMITTED for every entry
   signal with `evaluation_complete=True`, `not_applicable_groups`
   recording the disabled groups.

Configuration 3 looks "configured" while gating nothing. It is legal by
design (owner data; `not_applicable_groups` makes the choice auditable),
but the owner must make it consciously, and any research report derived
from such a run must state that the risk gate evaluated nothing.
HE-P10 does not mention this; it is an addition required by this audit.

---
## 8. Strategy Definition and ParameterProfile (Audit Area E)

All schema facts below are VERIFIED_IN_SOURCE at `c3af8cea` unless marked
otherwise. No invented fields or APIs; a neutral illustrative structure is
given at §8.8 and is explicitly NON-EXECUTABLE.

### 8.1 What must be present in a valid definition

`DefinitionDocument.from_mapping` (`strategy_definitions/model.py:259-407`)
enforces: `schema_version == "strategy_definition_v1"`; `strategy_id`
(snake_case id), `strategy_version` (SemVer), `family`, `name` ≤128,
`description` ≤512; `blocks`: 1..64 `BlockInstance{instance_id,
block_id, block_version, role}` with unique instance_ids (order in this
list = execution order, `instance.py:611`); `parameters`: 0..64
ParamSpec-shaped dicts (domains only); `entry_logic`: non-empty object,
each of `mandatory`/`veto` (1..32 nodes each) and `scoring_groups`
(1..8 groups, flat conditions 1..16, definition-level `weight_param`
float with minimum ≥ 0) optional but the object must not be empty
(`model.py:711-716`); `exit_logic` optional; when present, `rules`
1..32 with {rule_id, instance_id, priority 0..1000}, one rule per
instance (`model.py:720-778`); `constraints` {long_only, requires_calendar}
(declarative booleans); `data_requirements` {min_history_candles ≥ 1};
`display_metadata` only over declared parameters
(`validate.py:193-200`). Block roles are a closed enum
(`entry_filter`, `entry_confirmation`, `exit_rule`, `risk_declaration`,
`technical`); entry conditions may reference only instances with roles
`entry_filter`/`entry_confirmation` (`model.py:558-563`); role
`exit_rule` demands family `position_management_exit`
(`validate.py:185-192`); role `risk_declaration` demands family
`risk_declaration` (`validate.py:100-111` — per HE-P10; verified through
catalog families).

Cross-validation against the block registry
(`validate.py:30-223` `validate_references`): every
(block_id, block_version) must be registered; operand_param must be a
declared definition-level parameter or a parameter of the SAME block
instance (`validate.py:113-141`); weight_param must be definition-level
float with minimum ≥ 0 (`validate.py:149-173`).

### 8.2 What must be present in a valid profile

`ParameterProfile.from_mapping` (`parameter_profiles/model.py:114-232`):
`schema_version == "parameter_profile_v1"`; `profile_id`,
`profile_version`, `strategy_id` + `strategy_version` that must equal the
definition's (`parameter_profiles/validate.py:66-77`);
`param_spec_bindings` — explicit list of {param_name, source:{kind:
`block_instance`|`definition`, instance_id?}}; `params` — non-empty
mapping name→value (`model.py:214-221`); `created_at_utc`/`notes`
metadata excluded from `profile_hash`/`config_hash`.
`validate_profile(profile, definition, registry)` → `ValidatedProfile`
{profile, profile_hash, config_hash, normalized_params}: union-universe
from definition + registry; bindings 1:1 with params in BOTH directions;
value validation via the public Stage A API (type, minimum/maximum,
required); normalization + config_hash. VERIFIED_IN_SOURCE; asserted by
H2 test_b_profiles (executed).

### 8.3 Which values belong where

- Definition: structure, block instances and roles, operators, condition
  and group topology, parameter NAMES and domains (type/min/max/required/
  default), weights' parameter NAMES. Numeric thresholds are impossible
  here (`model.py:573-578` — operators requiring an operand demand
  `operand_param`; literal values rejected).
- Profile: parameter VALUES (and only values), plus identity metadata.
- RiskProfile: risk group set, enabled flags, limits (owner data;
  `risk_gate/policy.py:182-285`).
- PositionOperationPolicy: position operation policy blocks (owner-built
  via public `vp.build_policy`; required by `VirtualRunConfig`,
  `virtual_integration.py:341-346`) — even though no fills occur.

### 8.4 Operators, group structures, NOT

Operators — closed set of exactly 10 (`model.py:120-130`): `is_true`,
`is_false`, `eq`, `ne`, `gt`, `ge`, `lt`, `le`, `crosses_above`,
`crosses_below`. Logic: nested AND/OR groups to depth ≤ 4, width ≤ 16;
flat mandatory (AND) and veto (OR) lists; scoring groups (conjunctions
with weighted sum vs threshold param). **NOT is not supported** as an
operator or group type; negation is expressed by inverting comparison
operators (gt↔le etc.) or is_true↔is_false. Kleene 3-valued logic: FALSE
dominates AND, TRUE dominates OR, INDETERMINATE abstains; short-circuit
only where the result is unchanged; unevaluated leaves recorded as
NOT_EVALUATED in the trace (`condition_evaluator.py`, `logic_evaluator.py`;
VERIFIED_IN_SOURCE + tests test_a..test_e executed).

### 8.5 Bindability of the four production outputs

**Status of the blocks themselves (task §21 item 8):** the four accepted
computation blocks are single-purpose computation primitives — bar range,
candle body, raw volume, direction sign — with no thresholds, no trading
intent, no entry/exit semantics of their own. They are NOT complete
trading indicators (no windowing, no normalization, no smoothing) and
must never be presented as such; trading meaning arises only from the
owner's definition conditions and profile values on top of them.

All four outputs (`bar_range`, `candle_body`, `volume_value`,
`candle_direction`) are single-output blocks. DecisionEngine
`_resolve_output` (`decision_engine.py:305-325`): an explicit binding
must be among the subject block's declared outputs; a single-output
block MAY be used without explicit binding (P-2). Therefore all four are
bindable, explicitly or implicitly. `VirtualRunConfig.
decision_condition_bindings` nevertheless demands a NON-EMPTY mapping
(`virtual_integration.py:336-340`), so HE-3 assemblies pass at least one
explicit binding. Multi-output blocks without a binding would raise
`DecisionConfigError`. VERIFIED_IN_SOURCE.

### 8.6 Are all four production blocks accepted by the actual HE-3 assembly?

Yes — when the owner supplies the registries. Verified path (tests
`test_hep3_bar_range.py:218-230`, `test_hep9_computation_pack.py:464-533,
:660-748`, executed): build `BlockRegistry` (H2) and register each
production spec mapping via public `BlockRegistry.register` (the spec
mapping is constructed in code; there is no machine-readable production
catalog file — see §8.7), then
`register_production_executors((BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR, ...),
executive_registry=..., specification_registry=...)` and pass both into
`VirtualRunConfig(specification_registry=..., executive_registry=...)`.
The pack tests prove all four execute inside a full HE-3 run
(pack_08/pack_09) and that two identical runs produce identical digests
(pack_10).

### 8.7 K1 — the registry default and the absent machine-readable catalog

`VirtualIntegrationBuilder.build` (`virtual_integration.py:496-512`)
resolves registries as: owner-provided `specification_registry` /
`executive_registry` if not None, ELSE the accepted H.3 fixture catalog
(`_load_fixture_catalog` `:707-721` loads
`runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json` with
`allow_fixtures=True`) plus `RUNTIME_TEST_EXECUTORS`. The module header
(`:56-64`) documents this as a deliberate wiring-verification default.

Consequences (all fail-closed, verified):

- A definition referencing production block_ids CANNOT assemble against
  the fixture default — `BlockRegistry.require(block_id, version)` fails
  during reference validation/assembly → typed error. There is no silent
  substitution of blocks.
- But the default exists, and HE-P10 never mentions it. Any future stage
  must treat "registries explicitly passed" as a mandatory element of the
  first-strategy assembly checklist.
- The owner catalog of production blocks is the Markdown document
  `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
  PRODUCTION_BLOCK_CATALOG.md` (§0 lists exactly the four IMPLEMENTED
  entries; verified). The 31-entry H2 catalog `block_catalog_initial_v1.json`
  does not contain them (verified programmatically). Registration is
  therefore a per-assembly code step, exactly as the tests do it.

### 8.8 Public/stable APIs vs internal structures

Public and stable (used across accepted stages; must not be changed):

- `DefinitionDocument.from_mapping/as_dict`, `validate_references`,
  `DefinitionStore.register/save_definition/load_definition_file`
  (`store.py:83-102` write-once verified);
- `ParameterProfile.from_mapping`, `validate_profile`, `ProfileStore`;
- `build_passport` (`strategy_passports/builder.py:108-195`;
  `activation_mode="REGRESSION_ONLY"`, `passport_sha256`);
- `BlockRegistry.register/require`, catalog loaders
  (`load_catalog_document`, `load_catalog_into_registry`);
- `BlockExecutor`, `BlockExecutionContext`, `BlockExecutionResult`,
  `ExecutiveBlockRegistry.register/require` (`blocks.py:62-198`);
  `RuntimeManager`, `SequentialIdGenerator`, lifecycle controller API;
- `RuntimeAssembler.assemble`, `EventDispatcher`, `SequentialEventLoop`,
  `deterministic_stream_merge`, `InstrumentDirectory`,
  `ExecutionRunRegistry`;
- H6: `DecisionEngine`, `DecisionConfig`, `DecisionOutputBinding`,
  `DecisionInputAdapter`, `DecisionJournal`, `DecisionState`;
- H7.x: `DecisionStreamReader.consume`, `SignalInterpreter.interpret`,
  `RiskGate.set_profile/check/apply_reset`, `RiskProfile`,
  `RiskContext`, `ExecutionCompositionRoot.run`,
  `ExecutionEngine.process_allowed_decision`,
  `VirtualPositionManager.position_view/advance/register_slot_identity`,
  `AuditLedger.observe_many/reconcile`, `RunIdentity`,
  `ExecutionAuditCoordinator.deliver`;
- HE: `HistoricalDataSource.load`, `SimulationClock`,
  `HistoricalEventDriver.run`, `VirtualRunConfig`,
  `VirtualIntegrationBuilder.build`, `VirtualIntegration` (public
  properties incl. `execution_enabled`, `layer_journals`, `sink`),
  `HistoricalExecutionSink`, `VirtualHistoryRunner.run/finalize_audit`,
  `HistoricalRunSources.from_virtual_integration`,
  `HistoricalRunResultsCollector.collect`,
  `register_production_executors`, the four executor constants.

Internal implementation details (not contracts; must not be relied upon):
`DecisionInputAdapter._read_trace` cursor mechanics (public behavior is
fail-closed readback), `_primary_decision` internals, `_entry_verdict`/
`_assemble_verdict` internals, `VpmPositionStateSource` internals,
`_SequentialRunIds`, `_build_reactivator`, block-level `next_state`
dicts, journal record payload shapes beyond `as_dict()`.

### 8.9 Definition/profile mapping vs persistent storage

HE-3 consumes the definition and profile as **mappings in memory**
(`VirtualRunConfig.definition_mapping/profile_mapping`; schema_version
checked `:304-313`), registered into in-memory `DefinitionStore`/
`ProfileStore` for the assembly (`:514-520`). File persistence is
available (`store.py:83-102` write-once + content_sha256 stamp;
`ProfileStore` analog) and is the recommended owner-side practice
(HE-P10 §15.9) but is NOT required by the HE-3 code path. VERIFIED_IN_SOURCE.

### 8.10 Neutral illustrative structure (NON-EXECUTABLE / ILLUSTRATIVE)

Placeholder form only — every `<...>` is an owner decision; this snippet
carries NO trading semantics and MUST NOT be executed or treated as a
strategy proposal:

```json
{
  "schema_version": "strategy_definition_v1",
  "strategy_id": "<OWNER_DEFINED_ID>",
  "strategy_version": "<OWNER_SEMVER>",
  "family": "<OWNER_DEFINED>",
  "name": "<OWNER_DEFINED>",
  "blocks": [
    {"instance_id": "<OWNER_INSTANCE_1>", "block_id": "<ONE_OF_FOUR_PRODUCTION_BLOCKS>",
     "block_version": "1.0.0", "role": "entry_filter"}
  ],
  "parameters": [
    {"name": "<OWNER_PARAM_NAME>", "param_type": "float",
     "description": "<OWNER_SEMANTICS>", "required": true,
     "minimum": "<OWNER_DOMAIN>", "maximum": "<OWNER_DOMAIN>"}
  ],
  "entry_logic": {
    "mandatory": [
      {"condition_id": "<OWNER_ID>", "instance_id": "<OWNER_INSTANCE_1>",
       "operator": "<ONE_OF_TEN>", "operand_param": "<OWNER_PARAM_NAME>"}
    ]
  },
  "constraints": {"long_only": true, "requires_calendar": false},
  "data_requirements": {"min_history_candles": 1}
}
```

Matching profile skeleton: same `strategy_id`/`strategy_version`, non-empty
`param_spec_bindings` mirroring the parameters, non-empty `params` with
`<OWNER_DEFINED_THRESHOLD>` values. Per task §21 item 12, no concrete
thresholds are provided anywhere in this report.

---

## 9. No-Look-Ahead (Audit Area F)

Classification per task §11: **A** structural guarantees, **B**
test-demonstrated guarantees, **C** owner-data/configuration risks,
**D** future-implementation risks.

### 9.1 Structural guarantees (A) — all VERIFIED_IN_SOURCE

1. **Dataset chronology**: HE-1 enforces strictly increasing per-file
   chronology and emits only complete candles; global event plan is
   sorted by `(parse_event_time, figi)` with protective monotonicity
   verification before any delivery (`event_driver.py:438-461`).
2. **Singleton sequential delivery**: events are handed to the sink one
   at a time (`event_driver.py:570`); no component receives a look-ahead
   iterator over future bars.
3. **Runtime stream guards**: sequence continuity
   `sequence == last+1`, duplicate event_id rejection, non-decreasing
   event_time, stream_epoch equality (`instance.py:440-471`).
4. **Block isolation**: a block's context contains ONLY the current
   event and its own committed state; RuntimeState (last_bar/last_price/
   session_open) is NOT passed to blocks; neighbor outputs are not
   visible (`instance.py:611-620`); new state commits only after ALL
   blocks succeed (`:487-519`).
5. **Trace readback is forward-only and keyed**: the adapter reads
   `execution_trace()` up to the record matching the CURRENT event and
   stops at later-sequence records (`decision_input.py:253-282`).
6. **CROSSES prev-semantics**: previous values come only from the
   condition's own DecisionState, updated after evaluation
   (`condition_evaluator.py:313-359`; apply step `decision_engine.py:532-537`).
7. **Risk context freshness**: strict equality of (stream_epoch,
   state_version_after) between context anchors and the signal, plus
   strict watermark equality on the position view
   (`gate.py:455-479`; `composition.py:932-1005`).
8. **Deterministic merge without buffering** (irrelevant under HE-3
   interleaved singletons but structurally present):
   `event_loop.py:124-178`.
9. **Deterministic identity**: event_id construction
   (`bar_source.py:197-199`), `decision_sha256`/`signal_sha256`/
   `verdict_sha256` over canonical payloads without wall-clock.

Systemic conclusion (INFERRED from 1-9, same classification as HE-P10
§13.8): no channel exists by which a runtime component can observe data
from events after the current one. "Look-ahead by construction" cannot be
proven for arbitrary future code, so the claim is kept at the level of
"no systemic channel + verified per-layer guards".

### 9.2 Guarantees demonstrated by tests (B)

`test_event_ordering.py`, `test_event_driver_determinism.py`,
`test_event_driver_safety.py`, `test_he2_a_figi_tiebreaker.py`
(ordering/tie-break), H3 `test_g_determinism`/`test_f_isolation`,
`decision_engine/tests/test_e_crosses_state.py` (prev semantics),
`test_k_determinism.py`, HE `test_determinism.py` (dataset/clock),
`test_he3_t10_deterministic_rerun` + pack_10 (identical digests on
rerun), pack_11 (bit-identical block outputs on two instances). All read
and executed in this audit (§3.3).

### 9.3 Owner-data risks (C)

- A parameter value computed by the owner OUTSIDE the contour on the full
  history (e.g., a "threshold from the future" baked into a profile)
  cannot be detected by any component: profiles are owner data. Control
  is procedural (profile review), exactly as HE-P10 §13 states.
- Owner-provided CSVs: HE-1 validates shape/chronology/UTC but cannot
  detect semantically pre-computed columns — the schema has no such
  columns (only OHLCV + optional is_complete), so this risk reduces to
  the profile case above.

### 9.4 Future-implementation risks (D)

- A future stateful block with wrong `next_state` semantics could leak
  its own history forward — but only its OWN committed state, never
  future events; transactionality still holds. Content correctness of
  stateful blocks is a future-catalog concern.
- A future exit block computing on price history must declare
  `required_history_hint` honestly; the runtime does not enforce warm-up
  semantics beyond what blocks declare.

### 9.5 Repeated timestamps / deduplication

Equal `event_time` across instruments is ordered by FIGI (verified);
equal timestamps within one instrument's stream are allowed by the
instance's non-strict `event_time < previous_time` guard
(`instance.py:462-471`) but sequence continuity still applies; duplicate
event_id is rejected (`:447-452`); duplicate delivery after RESET is
rejected by stream_epoch (`:440-446`). No deduplication of *equal bar
values* exists — every delivered event is processed (this is what makes
per-bar repeated signals possible, §7.4).

### 9.6 Prefix-invariance test (task §11) — feasibility verdict

**Technically valid and feasible.** Verified prerequisites:

- event_id is deterministic from stream inputs (`bar_source.py:197-199`),
  so the same prefix events have identical event_ids in both runs;
- `decision_sha256` identity includes `runtime_instance_id`,
  `execution_run_id`, `event_id`, `sequence_number`, `stream_epoch`,
  `state_version_after`, `decision_config_sha256`, decision parts, trace
  (`decision_model.py:295-320, :482-489`) — all deterministic and
  identical across the two runs **provided the owner keeps the same
  `execution_run_id`, `instance_id_prefix`, and `data_source_id`
  convention** (instance ids are deterministic via
  `SequentialIdGenerator(prefix=...)`, `virtual_integration.py:532-534`).
- `RunIdentity` does NOT include the dataset hash
  (`audit_ledger/model.py:92-106` — 12 fields verified), so a prefix
  dataset does not by itself force different identity; whether
  `data_source_id` should differ is an owner naming decision (it changes
  RunIdentity but NOT per-decision content).

Precise comparison protocol (semantic, determinism-preserving):

1. Run A: full dataset; Run B: dataset truncated after event time t.
   Same definition, profile, bindings, `execution_run_id`,
   `instance_id_prefix`, `data_source_id` value.
2. Compare NOT `result_sha256` (totals differ by construction) but the
   DecisionJournal record streams: for every record in B (all events ≤ t)
   there must be an identical record (same `decision_sha256`, kind,
   reasons, score/threshold, conditions_trace) at the same position in
   A's journal; likewise SignalJournal and RiskJournal record streams up
   to the boundary; DeliveryReport.status of B must be DELIVERED with
   `delivered_count == expected prefix count`.
3. Do NOT weaken determinism: no field exclusions are needed because the
   identity fields are identical by construction; if a future change
   makes run-unique metadata leak into record identity, compare the
   semantic fields (`decision`, `reasons`, `score`, `threshold`,
   `conditions_trace`, `event_id`) explicitly and record the exclusion —
   never by deleting fields from the journals.

Not implemented here (per task §11 "do not implement the test"); proposed
as part of HE-P12 (§15, §16).

---

## 10. HE-4 Metrics (Audit Area G)

Classification per task §12; sources `historical_engine/results.py` (read
in full), `test_he4_results.py` (assertions read; suite executed §3.3).

### 10.1 Collected by HE-4 (group G1) — all VERIFIED_IN_SOURCE

| Metric group | Section (results.py) | Notes |
| --- | --- | --- |
| dataset provenance: dataset_sha256, schema version, declared interval, completeness status, instrument count, total input bars, first/last event time, per-instrument entries, ordering rule | A `DatasetProvenanceSection` :539-567 | verbatim from HE-1 manifest + HE-2 ordering rule |
| delivery: status, events_submitted/processed/not_processed/rejected, dispatch_failures, decision/stream delivery failures, processing_errors, first/last processed time, clock final, stop_error, rejected id/reasons | B `EventProcessingSection` :570-621 | submitted = plan; processed = delivered_count (HE-2-A semantics) |
| decisions: total/permitted/rejected/no_decision/errors; entry/exit candidates; entry/exit rejected; by_kind; non_decision_records; decision_stream totals/by_kind | C `DecisionStatisticsSection` :624-672 | permitted = ENTRY_CANDIDATE+EXIT_CANDIDATE |
| signals: total, entry/exit/no/error, by_signal_kind, reset/repeat/error records | D `SignalStatisticsSection` :675-706 | from SignalJournal |
| risk: verdicts_total, permitted/blocked/indeterminate/errors, by_verdict_status, integrity violations, reset records | E `RiskStatisticsSection` :709-741 | from RiskJournal |
| execution: execution_enabled/disabled, order_creation_permission (EXECUTION_NOT_PERMITTED / PERMITTED_BY_CONFIG_GATE), orders_created, fills_created/applied, orders_cancelled, pending, blocked instances, by_record_kind, order_not_created_by_reason, execution_not_permitted_count | F `ExecutionStatisticsSection` :744-798 | snapshot + ExecutionJournal; MEANINGFUL zeros (source present), explicitly not "loss" |
| positions: position_views_supplied, open/flat (MetricValue), by_view_status, journal kinds, transitions_by_kind, completed_trades (NOT_COLLECTED) | G `PositionStatisticsSection` :801-834 | views optional; absence → UNAVAILABLE not zero |
| profitability: realized_pnl, win_rate, profit_factor, max_drawdown, sharpe_ratio, average_trade_return | `ProfitabilityMetricsSection` :837-856 | UNAVAILABLE under HE-3 (zero fills); NOT_COLLECTED when fills exist (definitions not ratified) |
| identity + digest | `HistoricalRunResult` :859-900 | result_sha256 = canonical hash of payload without the hash |

Every scalar is a `MetricValue` with status from the closed set
MEASURED / UNAVAILABLE / NOT_APPLICABLE / NOT_COLLECTED (`:291-356`) —
zero data is never emitted as zero value. VERIFIED_BY_TEST
(test_he4_t01/t09/t10).

### 10.2 Available from journals but not collected by HE-4 (G2)

- raw per-event block outputs: `RuntimeInstance.execution_trace()`
  records carry `block_outputs` (`instance.py:520-530`, `:773+`);
  `composition.detailed_report()` carries per-event records including
  decision inputs (`composition.py:439-442` + event record assembly) —
  readable post-run by read-only post-processing; not in HE-4 sections.
- full `conditions_trace` of every decision (values/operands/outcomes):
  inside each DecisionJournal record (`decision_model.py:305-328`).
- score/threshold distributions: same records.
- chronologically ordered signals with event_time linkage: SignalJournal
  + decision records.
- watermark evolution: `detailed_report()`.

None of these require modifying HE-4 to EXPLOIT; aggregating them INTO
HE-4 would be an owner-authorized change (GAP-5, deferred).

### 10.3 Possible through read-only post-processing (G2→research)

Entry candidate count per instrument, repeated-signal sequences,
signal frequency per bar/time, condition-level block-reason breakdowns,
feature value distributions (histograms over trace outputs), decision
transition counts. All computable by a read-only script over
`layer_journals` + `execution_trace()` + `detailed_report()` without
touching protected code. This is the J1 work pool (§13).

### 10.4 Impossible without virtual fills (G3) — verified

PnL (net/gross), win rate, profit factor, max drawdown, Sharpe, average
trade return, completed trades as trades: HE-3 produces ZERO
VirtualFill by construction (§5.9); there are no entry prices, exit
prices, quantities, fees, or an equity curve. HE-4 marks all six
profitability metrics UNAVAILABLE (`results.py:837-856`; builder
`_build_profitability_metrics` `:1559+`; test_he4_t07/t08 +
`test_he4_profitability_not_collected_branch_when_fills_present`).
Any PnL-like number produced outside this contour is not a result of an
HE run. Entry signal ≠ trade; risk PERMITTED ≠ order; position view ≠
fill (task §21 items 1-4 — all hold structurally).

### 10.5 Not defined / not approved (G4 boundary)

Completed-trade interface, virtual-execution model ratification, any
profitability definition — NOT_APPROVED; out of scope until a separate
owner authorization (task rule; HE-P10 §14 G3 agrees).

---

## 11. Profile A/B Reproducibility (Audit Area H)

Verified mechanics (all VERIFIED_IN_SOURCE unless noted):

- **What may differ between A and B**: `profile_id`, `profile_version`,
  `params` values, `created_at_utc`, `notes`. What must stay identical:
  `schema_version`, `strategy_id`, `strategy_version`, bindings structure
  (changing bindings changes identity structure and may be rejected if it
  breaks the 1:1 rule), dataset, definition, block registries, decision
  config, risk/position policy, execution_run_id semantics (see below).
- **Identity capture**: `profile_hash` (canonical identity payload:
  schema/profile ids/versions/strategy ids/bindings/params;
  `parameter_profiles/validate.py:47-50, :38-132`) and Stage A
  `config_hash` (strategy ids + normalized params) — both enter
  `RunIdentity` (`virtual_integration.py:795-811`) and
  `decision_config_sha256` (`decision_config.py:138-170`), which enters
  every `DecisionResult`.
- **Which hashes identify what**: dataset → `dataset_sha256` (manifest;
  appears in HE-4 section A and DeliveryReport; NOT in RunIdentity);
  definition → `definition_sha256`; profile → `profile_hash`+
  `config_hash`; blocks → `passport_sha256` + `block_catalog_sha256`
  (both in RunIdentity); decision config → `decision_config_sha256`;
  signal policy → `interpretation_policy_version` inside
  `signal_sha256` payload; risk policy → `risk_policy_version`+
  `risk_policy_sha256` (verdicts); position policy →
  `policy_config_sha256` (VpmPositionStateSource, `composition.py:262`).
- **Safely comparable result sections**: B (event processing), C
  (decisions), D (signals), E (risk), F (execution), G (positions) —
  count distributions differ only through the profile's effect on
  decisions; A (dataset provenance) and RunIdentity differ in identity
  fields (profile_hash/config_hash/profile_id/profile_version).
- **Is `result_sha256` equality expected?** Between two runs of the SAME
  profile with the SAME `execution_run_id`: YES —
  `test_he4_t05_repeated_run_identical_result` proves bit-identical
  canonical_json and result_sha256 (VERIFIED_BY_TEST). Between profiles A
  and B with different parameter VALUES: IF the values change any
  decision, decisions differ → journals differ → result_sha256 differs;
  equality would indicate the profiles had no effect on any decision (a
  legitimate finding, not an error — check C/D/E sections to see where
  the profiles diverge, if anywhere). Note (v1.1): this sentence
  describes the EXPECTED behavior derived from source; it is NOT itself
  an executed end-to-end proof — see the evidence levels in §11.1.
- **Effect of unique `execution_run_id`**: `RunIdentity` includes
  `execution_run_id` (`audit_ledger/model.py:92-116`), and
  `DecisionResult` identity includes it too (`decision_model.py:295-320`);
  verdict/signal lineage carries it. Therefore two runs that differ ONLY
  by run_id have DIFFERENT result_sha256 and different per-record hashes,
  while their statistics sections may be identical. HE-P10 §15.10 says
  exactly this in its qualifier — CONFIRMED (with the citation fix, K4).
- **Proving "runs differ only by profile"**: diff the two RunIdentity
  payloads — exactly {profile_id, profile_version, profile_hash,
  config_hash} must differ (given fixed run_id), everything else equal;
  plus equal `definition_sha256`, `passport_sha256`,
  `block_catalog_sha256`, `dataset_sha256`. This is checkable from HE-4
  section A (run_identity section) + DeliveryReport without any new tool.
- **Comparison without modifying HE-4**: yes — both results are plain
  deterministic payloads (`as_dict()`), comparable in a read-only helper
  (J1 candidate).

Correction K4 recorded in §4.12.2. No grid search / parameter generation
is proposed anywhere (task rule §13).

### 11.1 What an A/B comparison proves — evidence levels (added in v1.1)

"Comparing profile A against profile B" is not one kind of evidence. The
following five levels are now explicitly separated; each states what is
proven TODAY and by which evidence class. Different `profile_id`s do NOT
mean different strategies, and a hash difference alone does not prove
that a parameter value influenced any computation.

| Level | What is compared / varied | What it proves | Status in this repository | Evidence |
| --- | --- | --- | --- | --- |
| 1. Profile Identity A/B | Two profiles with IDENTICAL `params`, different `profile_id`/`profile_version` | Identity plumbing: profile_id/version propagate into RunIdentity, decision_config_sha256 and result payload; sections B-G remain statistically identical for identical semantic configuration; reproducibility of identical-params runs | Mechanism fully available; NOT yet demonstrated end-to-end at HE-3 run level (no existing test performs a two-profile pair run) | plumbing VERIFIED_IN_SOURCE (§11 bullets); end-to-end pair run NOT_VERIFIED — proposed as harness case P4 (§15.7) |
| 2. Parameter Binding | Profile values bind 1:1 to declared params; `normalized_params` produced; `profile_hash`/`config_hash` change when values change | Schema-level binding and identity capture of values | Proven | VERIFIED_IN_SOURCE (`parameter_profiles/validate.py:38-132`) + VERIFIED_BY_TEST (`test_g_params_profiles.py::test_G04_two_profiles_different_config_hash`, `test_G09_threshold_name_in_config_hash`) |
| 3. Parameter Consumption | A value reaches the component that reads it: condition operands from `normalized_params` (`condition_evaluator.py` operand resolution) and scoring weights/threshold (`scoring_evaluator.py:_read_weight/_read_threshold`) | Values are not merely accepted — they are READ at evaluation time | Proven at DecisionEngine unit level | VERIFIED_IN_SOURCE (consumption sites above) + VERIFIED_BY_TEST (`test_g_params_profiles.py::test_G01_definition_level_operand` — trace operand == the profile value 4.0; `test_G02_instance_level_operand`) |
| 4. Parameter Effect | Two different VALUES of the same accepted parameter produce the decision-level difference that follows from the source semantics | The consumed value changes the decision outcome | Proven at DecisionEngine UNIT level: `test_d_scoring.py::test_D01` (score_threshold=1.5 → ENTRY_CANDIDATE, score 2.0 ≥ threshold) vs `test_D02` (score_threshold=2.5 → ENTRY_REJECTED / SCORE_BELOW_THRESHOLD) vs `test_D03` (2.0 → ENTRY_CANDIDATE via `>=` semantics) — same definition, same inputs, only the profile value differs. NOT proven at full HE-3 A/B RUN level (no existing test executes two different-value profiles through the complete HE-3 path and compares the resulting journals/results) | Unit effect VERIFIED_BY_TEST (test_D01/D02/D03 — all three values are accepted fixture data, `h6_test_fixtures.py:95-105`); run-level effect NOT_VERIFIED — proposed as harness case P5 (§15.7) with synthetic values explicitly marked NON-TRADING |
| 5. Real Strategy A/B | Two profiles of a REAL owner strategy definition (real trading idea, real thresholds) | Research evidence about real parameter sensitivity | Requires owner decisions (§14 items 1-2); MUST NOT be substituted by synthetic tests and MUST NOT be inferred from levels 1-4 | Not applicable until the owner supplies a real definition + profiles |

Explicit non-claims (v1.1): passing schema validation does not prove
consumption; consumption does not by itself prove effect (the value may
fall inside a range where outcomes are unchanged); effect at unit level
does not prove end-to-end effect through assembly/journals/HE-4; and
levels 1-4 use accepted fixture or synthetic values only — none of them
establishes anything about real trading performance.

---
## 12. First Strategy Readiness Matrix (Audit Area I)

Statuses: READY / READY_WITH_OWNER_INPUT / READY_WITH_TECHNICAL_WORK /
BLOCKED / NOT_APPLICABLE / NOT_VERIFIED. Evidence classes per §20.
"Code change" means a change to protected components; new non-protected
files (tests/artifacts) are counted as "next stage work", not "code
change".

| # | Item | Status | Evidence (VERIFIED_IN_SOURCE unless noted) | Missing requirement | Owner input? | Protected code change? | Smallest next step |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Historical dataset contract (HE-1) | READY | `data_source.py` full validation chain; tests | none — owner supplies explicit files | files needed (input, not decision) | no | owner provides CSVs per `InstrumentFileSpec` |
| 2 | Instrument mapping | READY | `InstrumentDirectory.bind/require`; `VirtualRunConfig.bindings` coverage check `:277-298` | owner bindings | yes (values) | no | include in owner run config |
| 3 | Runtime assembly (H5+H3) | READY_WITH_OWNER_INPUT | `RuntimeAssembler.assemble` (validated profile at assembly, `assembler.py:253-280`); explicit activation `virtual_integration.py:550-567` | registries must be passed explicitly (K1); definition/profile/risk/policy/id fields | yes (config values) | no | assemble via `VirtualRunConfig` with production registries |
| 4 | Production computation blocks (4) | READY | formulas + contracts verified (§4.6); pack tests executed | none for entry use — **blocks are computation primitives, not complete trading indicators** (§8.5) | no | no | register via `register_production_executors` (already proven by tests) |
| 5 | Definition schema (H2) | READY | §8.1 verified | owner definition document | yes (the definition IS the trading idea) | no | owner authors definition; validate via public API |
| 6 | Profile schema (H2) | READY | §8.2 verified | owner profile values | yes (values) | no | owner authors profile; `validate_profile` |
| 7 | DecisionEngine (H6) | READY | §4.7 verified; 180 tests | none | no | no | use as-is |
| 8 | DecisionStream (H7.0) | READY | §5.7 verified; 62 tests | none | no | no | use as-is |
| 9 | SignalInterpreter (H7.1) | READY | §5.7 verified; 53 tests | none | no | no | use as-is |
| 10 | RiskGate (H7.2.5) | READY | §7 verified; 93 tests | none | no | no | use as-is |
| 11 | RiskContext completeness for entry-only research | READY_WITH_OWNER_INPUT | §7.1 table | only counting groups usable; exposure/pnl/losses groups would force INDETERMINATE | yes (which groups, limits; awareness of §7.4/§7.5) | no | owner selects counting-only groups or consciously accepts INDETERMINATE |
| 12 | Entry signal generation | READY_WITH_OWNER_INPUT | full chain verified; per-bar repetition structural (§7.4) | owner entry conditions/thresholds | yes | no | HE-P12 harness proves the path; owner supplies rules afterwards |
| 13 | Exit signal generation | READY_WITH_TECHNICAL_WORK | decision-layer exit fully implemented (§6 C4-C6); no exit block exists (§6 C3) | one production exit block (catalog entry + executor) | yes (semantics/owner catalog authorization) | yes (new catalog entry — owner step; new module — future stage) | defer; document contract requirements (§6 C10) |
| 14 | Virtual execution disabled guarantee | READY | triple lock verified; engine gate verified; negative tests executed | none | no | no | keep untouched (protected) |
| 15 | Position state | READY (as FLAT-only) | §6 C7/C8; position_view FLAT | none for research-only | no | no | treat position sections as structural FLAT evidence |
| 16 | Audit reconciliation | READY | `finalize_audit` fail-closed RECONCILED×5; test_he3_t07 executed | none | no | no | call `finalize_audit()` in every run |
| 17 | HE-4 results | READY | §10 verified; T01-T15 executed | none for current scope | no | no | collect via `from_virtual_integration` |
| 18 | Raw feature analysis | READY_WITH_TECHNICAL_WORK | trace/detailed_report sources exist (§10.2) | a read-only extraction/report step | no (format is technical) | no | implement as next-stage test/report helper (J1) |
| 19 | A/B profile comparison | READY_WITH_TECHNICAL_WORK | §11 verified; t05 test; parameter binding/consumption and UNIT-level parameter effect proven (§11.1 levels 2-4, test_G01/G04/G09, test_D01/D02/D03) | run-level proof: identity pair run (P4) + synthetic parameter-effect pair run (P5) | no | no | HE-P12 harness includes P4 (identity) and P5 (parameter effect) |
| 20 | No-look-ahead evidence | READY_WITH_TECHNICAL_WORK | §9.1/9.2 verified | prefix-invariance test not yet implemented | no | no | HE-P12 harness includes prefix invariance (§9.6 protocol) |
| 21 | Deterministic replay | READY | pack_10/t05/t06 tests; identical digests | none | no | no | rerun inside harness |
| 22 | Reproducible experiment identity | READY | RunIdentity/RunSpec 12-field identity; per-record hashes | none | no (naming convention owner choice) | no | document run-id convention in harness |

Summary: **no item is BLOCKED or NOT_VERIFIED**; **15 READY**,
**3 READY_WITH_OWNER_INPUT** (rows 3, 11, 12), **4
READY_WITH_TECHNICAL_WORK** (rows 13, 18, 19, 20).

Recount basis (corrected in v1.1): the v1 revision stated "12 READY,
7 READY_WITH_OWNER_INPUT, 3 READY_WITH_TECHNICAL_WORK", which did not
match the matrix rows above; the corrected counts above were produced by
counting the status cell of each of the 22 rows programmatically. Row 15
counts as READY with its qualifier "(as FLAT-only)" kept in the cell.
Row 13 (Exit signal generation) is counted ONCE, under
READY_WITH_TECHNICAL_WORK, because its missing requirement is a genuine
technical artifact (a production exit-block catalog entry + executor,
§6 C3); the row simultaneously records an owner dependency (exit
semantics and owner catalog authorization in its "Owner input?" cell) —
this is a dual dependency, stated here explicitly so that it is visible
without being double-counted under READY_WITH_OWNER_INPUT. The first
REAL strategy run (entry-only) is blocked only on owner decisions (§14),
not on architecture.

---

## 13. Technical Work Available Without Owner Decisions (J1)

Selection criteria: no trading-rule/threshold/parameter invention; no
protected-file changes; independently testable; useful for the first
strategy stage. Ordered by value:

1. **HE-P12 Readiness Validation Harness (test-only module)** — the
   concrete proposal of §15. Converts documented readiness into executed
   evidence: owner-style registries, fixture-contour full path,
   profile-identity A/B (P4), run-level synthetic parameter-effect A/B
   (P5, accepted fixture values only — §11.1), prefix invariance,
   safety/AST checks. No trading content (uses the accepted fixture
   contour, the exact precedent of `test_hep3_bar_range.py:197-215`).
2. **Read-only experiment manifest format** — a deterministic JSON
   (definition/profile/risk/policy hashes + dataset hash + run ids)
   emitted from public APIs after a run; makes A/B "differ only by
   profile" machine-checkable. No HE-4 modification.
3. **Deterministic result comparison helper** — section-wise diff of two
   `HistoricalRunResult.as_dict()` payloads (B-G comparable; A/identity
   reported separately), per §11.
4. **Entry-signal research report format** — per-event sequence of
   (event_time, instrument, decision kind, reasons, score/threshold,
   signal kind, verdict status/triggered/not_evaluated groups) extracted
   read-only from `layer_journals` + `decision_engine.journal`; answers
   the repeated-signal question with data instead of assumptions (§7.4).
5. **Feature-output extraction** — histograms/distributions of the four
   block outputs from `execution_trace()` records (§10.2/10.3).
6. **Prefix-invariance test** — per §9.6 protocol (belongs to 1).
7. **Strategy artifact validation procedure** — owner-side checklist +
   validation script pattern for definition/profile/risk/position-policy
   files (write-once store usage per §8.9).
8. **Architecture documentation of the registry default (K1)** — one
   section for the HE-P12 report documenting the fixture fallback and
   the mandatory explicit registries.

Explicitly rejected as NOT useful now: any exit block implementation
(owner catalog decision required, §6 C10); any RiskContext extension
(owner decision + protected glue change); any HE-4 section extension
(owner decision; post-processing suffices); any performance/optimization
work (prohibited).

## 14. Owner Decisions (J2)

Decisions that cannot be derived from source, with the reason each is
owner-only. This list corrects and extends HE-P10 §17.

**Mandatory before the first real strategy definition can exist:**

1. **Trading idea and entry conditions** — which production-block
   outputs, which operators, which mandatory/veto/scoring structure.
   Owner-only: it IS the strategy; no derivation exists.
2. **Parameter values (Profile A, and B if A/B is wanted immediately)** —
   thresholds/weights/threshold-param values. Owner-only by the literal
   ban (`model.py:573-578`).
3. **RiskProfile groups and limits** — which of the six groups, enabled
   flags, limits. Owner-only (policy = owner data, `policy.py:11-26`).
   Decision must be made WITH awareness of §7.4 (counting groups never
   trigger under disabled execution), §7.5 (all-disabled ⇒
   PERMITTED-everything), and §7.1 (exposure/pnl groups ⇒ all entries
   INDETERMINATE). Empty profile is impossible (`policy.py:217-223`).
4. **PositionOperationPolicy configuration** — required by
   `VirtualRunConfig` even with no fills (`:341-346`); owner builds it
   via public `vp.build_policy`. Owner-only values.
5. **Instrument universe + bindings + timeframe + data files** — owner
   supplies explicit `InstrumentFileSpec`s and (figi, ticker,
   instrument_id) bindings. Owner-only (project rule: no external data
   search/download).
6. **Identity values** — strategy_id/version, profile_id/version,
   risk_profile_id, execution_run_id, data_source_id,
   execution_policy_version, instance_id_prefix, price_source_label.
   Owner-only naming (validators constrain form, not choice).

**Mandatory interpretations raised by this audit (not in HE-P10 §17):**

7. **Interpretation of repeated entry signals (K2)** — the first run may
   produce one ENTRY_SIGNAL per instrument per bar (§7.4). The owner
   must state how this should be read in research reporting (e.g., as
   "candidate frequency", explicitly NOT as trade count). This is a
   reporting-semantics decision; the architecture fixes the behavior
   either way.
8. **Acceptance of the risk-context limitation** — confirm that the
   first run uses only counting groups (or consciously accepts
   INDETERMINATE verdicts). Derived from verified code, but the CHOICE
   is policy.

**Deferred (later stages, owner authorization needed):**

9. Exit block family implementation (catalog entry + executor + semantics;
   §6 C10).
10. Raw-outputs/feature aggregation inside HE-4 (GAP-5).
11. Virtual execution enablement — separate, explicit owner authorization;
    NOT part of any current stage; the triple lock stays (task §3).
12. NOT-operator / cross-instance comparisons / windowed stateful features
    (H2 schema evolution decisions; GAP-2/GAP-4).

**Not needed for the first run** (do not ask the owner): block `promote()`
statuses; engine endorsements; profitability metrics; changes to H2-H7.5
contracts.

---
## 15. Proposed Next Engineering Stage (Area K)

HE-P10's roadmap §19 reserved the name "HE-P11" for an artifacts-readiness
stage and placed "first strategy integration" at HE-P12. This audit
consumed the HE-P11 name. Therefore the next stage is deliberately named
**HE-P12 — Readiness Validation Harness**, and its scope is NOT
automatically inherited from either HE-P10 roadmap entry: it is derived
from this audit's verified gaps (items 18-20 of the readiness matrix) and
from the constraint that no trading-rule invention is permitted.

### 15.1 Exact objective

Convert the readiness claims of HE-P10 + this audit into **executed,
repeatable evidence** inside the repository's own test suite, without
defining any trading strategy: (a) prove the owner-style registry wiring
(K1) works for all four production blocks through the REAL HE-3 path;
(b) prove profile-identity A/B mechanics end-to-end (§11.1 level 1, case
P4) AND parameter-effect A/B at run level using only accepted fixture
parameter values (§11.1 level 4 remainder, case P5); (c) prove
prefix invariance per the §9.6 protocol; (d) re-assert the safety
invariants (execution disabled, zero orders/fills, RECONCILED audit, no
fabricated profitability) in the harness itself.

### 15.2 Prerequisites

- Baseline = this audit's delivery (c3af8cea + this report, corrected in
  v1.1 at `557fd5fd`) or later owner-approved baseline; full suite green
  (1997/1 across 12 packages as of §3.3).
- No protected-file changes (§17).

### 15.3 Allowed files

- NEW: `historical_engine/tests/test_hep12_readiness_harness.py` (single
  new test module).
- NEW (optional, if the report format of J1-4/J1-2 is included as
  documentation): a single new Markdown documentation file under
  `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/`
  (e.g., `HE_P12_READINESS_HARNESS_REPORT.md`) produced AFTER
  implementation as its acceptance report.
- Nothing else.

### 15.4 Prohibited files

Everything listed in §17 (protected architecture), plus: any production
code under `historical_engine/` (including `production_blocks/`),
any catalog, any definition/profile artifact with concrete values, any
configuration file, any modification of HE-P10/HE-P11 documents.

### 15.5 APIs to reuse (no new contracts)

`BlockRegistry.register`, `load_catalog_into_registry`,
`register_production_executors`, `RUNTIME_TEST_EXECUTORS`,
`DefinitionDocument.from_mapping`, `ParameterProfile.from_mapping`,
`validate_references`, `validate_profile`, `build_passport`,
`vp.build_policy`, `RiskProfile`+`canonical.canonical_sha256`,
`HistoricalDataSource.load`, `VirtualRunConfig`,
`VirtualIntegrationBuilder.build`, `VirtualHistoryRunner.run/
finalize_audit`, `HistoricalRunSources.from_virtual_integration`,
`HistoricalRunResultsCollector.collect`, journal `.all_records()/.digest()`,
`execution_trace()`, `detailed_report()`. All are public and accepted;
the fixture-contour definition/profile precedent
(`test_hep3_bar_range.py`, `test_hep9_computation_pack.py`) supplies the
non-trading data.

### 15.6 APIs that must not change

All of §17. The harness reads only; it registers executors through the
existing public registration path exactly as accepted tests do.

### 15.7 Tests to add (one module), with positive/negative/determinism/safety cases

Positive: (P1) owner-style registries for all four production blocks +
fixture contour assemble and run DELIVERED; (P2) finalize_audit returns
RECONCILED for all five layers; (P3) HE-4 result collected;
`execution_enabled is False`; order/fill counts 0; only
`order_not_created`/EXECUTION_NOT_PERMITTED reasons.
A/B cases — two DISTINCT proofs, per the §11.1 evidence levels (v1.1
correction: the v1 revision conflated them):
- (P4) **Profile Identity A/B** (§11.1 level 1): two profiles with
  IDENTICAL params (the accepted fixture values) but different
  profile_id/profile_version → RunIdentity differs exactly in the
  profile fields; sections B-G statistically identical; result_sha256
  differs (identity fields are in the payload). This proves identity
  plumbing ONLY — it does not prove any parameter effect.
- (P5) **Parameter-effect A/B, run level** (§11.1 level 4 remainder):
  two profiles of the SAME accepted fixture-contour definition differing
  in ONE accepted fixture parameter value (e.g., `score_threshold`,
  which the accepted fixture stores as 1.5, `h6_test_fixtures.py:104`,
  and whose unit-level effect 1.5-vs-2.5 is already proven by
  `test_d_scoring.py::test_D01/D02`); identical dataset, run_id and
  assembly; assert the decision-journal difference that follows directly
  from source semantics (scoring `score >= threshold`:
  `scoring_evaluator.py`). All values are accepted fixture data or
  synthetic test values explicitly marked **NON-TRADING / no strategy
  meaning**; this case proves value consumption END-TO-END, not a real
  strategy (§11.1 level 5 stays owner-gated). If implementing P5 without
  inventing any value were found impossible, P5 must be reported
  NOT_IMPLEMENTED rather than substituted by P4.
Negative: (N1) assembly WITHOUT explicit registries using a
production-block definition fails with the catalog/registry error
(proves K1 fail-closedness); (N2) `execution_enabled` cannot be found on
`VirtualRunConfig` (field absence); (N3) profitability metrics are
UNAVAILABLE, not zero.
Determinism: (D1) two builds+runs → identical decision journal digest +
all layer journal digests (pack_10 precedent at the harness level);
(D2) prefix invariance per §9.6 (dataset prefix vs full, same run_id →
identical decision/signal/risk journal record streams up to the
boundary).
Safety/AST: (S1) module AST contains no network/broker/subprocess/
environment imports (precedent `test_safety.py`,
`test_j_safety_ast.py`); (S2) no filesystem writes outside pytest tmp;
(S3) no system time/randomness usage.

### 15.8 Acceptance criteria and expected evidence

- All new tests pass; the full existing suite remains green
  (per-package invocation, §3.3); no protected file modified
  (`git status` shows only the new test module).
- The harness output demonstrates: registries-wiring proof (P1),
  zero-execution proof (P3), profile-identity A/B (P4) AND run-level
  parameter-effect proof (P5, synthetic values only), prefix invariance
  (D2), determinism (D1).
- The stage report records exact commands, interpreter, and results —
  same standard as §3.3 of this audit.

### 15.9 Rollback boundary

Deleting the single new test module (and, if produced, the stage report)
restores the baseline bit-for-bit. No data migration, no persisted state.

### 15.10 Why this and not documentation-only or strategy integration

- Documentation-only would leave the three owner-independent
  READY_WITH_TECHNICAL_WORK matrix items (18-20) unproven, and would
  leave item 13's documented contract requirements unproven as well
  (item 13 additionally requires an owner catalog decision); the harness
  makes items 18-20 executable facts.
- A full strategy integration (HE-P10's roadmap HE-P12) is premature:
  it requires owner decisions 1-8 (§14) which do not exist yet.
- The harness is small (one module), isolated (tests only), and directly
  consumes the verified APIs, so it cannot drift into strategy
  implementation: it contains no definition with concrete conditions
  beyond the accepted fixture contour.

---

## 16. Test Matrix for the Next Stage (Area L)

Classifications: U=unit, I=integration, R=regression, S=AST/security,
D=deterministic replay, N=negative/fail-closed.

| # | Test concern | Class | Existing coverage (verified) | New in HE-P12 harness |
| --- | --- | --- | --- | --- |
| 1 | Baseline suite preservation | R | entire suite (§3.3: 1997/1 across 12 packages) | harness must not break it (run after adding) |
| 2 | Definition schema validation | U/N | H2 test_a_definitions; decision tests | reuse (no duplication) |
| 3 | Profile validation | U/N | H2 test_b_profiles | reuse |
| 4 | Four-block registration | I/N | pack_03-06; test_hep1 | P1 re-exercises through VirtualRunConfig |
| 5 | Block output correctness | U | test_hep3/5/7/9 modules; pack_01/02/11 | reuse |
| 6 | DecisionEngine mapping (mandatory/veto/scoring) | U/I | test_b/test_c/test_d/test_l | reuse |
| 7 | Entry signal mapping | I | test_a_decision_signal_mapping | reuse (in-run via P1) |
| 8 | RiskGate missing data → INDETERMINATE | U/N | risk test_b/test_e | reuse |
| 9 | RiskGate repeated entry signals | I | **no dedicated test exists** (verified by search) | D2/P4 exercise repetition; §7.4 documented |
| 10 | Disabled execution / zero orders / zero fills | I/N | test_he3_t06; pack_09; test_he4_t07/t08 | P3 re-asserts at harness level |
| 11 | No broker/network imports | S | test_he3_t12; package AST tests (test_j_safety_ast etc.) | S1 for the new module |
| 12 | No external filesystem mutations | S | test_he3_t11; test_he4_t13 | S2 |
| 13 | Audit reconciliation | I | test_he3_t07; glue tests | P2 |
| 14 | Deterministic replay | D | pack_10; test_he4_t05/t06 | D1 |
| 15 | Prefix invariance | D | **not covered anywhere** (verified by search) | D2 — NEW, highest value |
| 16 | Profile A/B comparison | I | identity/binding/consumption and UNIT-level effect covered (test_G01/G02/G04/G09, test_D01/D02/D03); **no two-profile pair RUN exists** (t05 covers same-profile repeat only — verified by search) | P4 (identity) + P5 (parameter effect, synthetic values) — NEW |
| 17 | Result provenance (result_sha256 coverage) | U | test_he4_digest_covers_full_payload | reuse |
| 18 | No fake profitability metrics | N | test_he4_t01/t08/t09/t10 | N3 re-asserts |
| 19 | Registry default fail-closedness (K1) | N | **not covered as an explicit negative** (pack tests always pass registries or use fixture contour deliberately) | N1 — NEW |
| 20 | Stale-context / integrity violations | N | risk test_g; composition corrections C/E tests | reuse |

Note on rows 9, 15, 16 and 19: the "missing coverage" statements were
verified by searching test directories for prefixes/keywords
(`prefix`, `cool`, `repeat`, `compare`) and by reading the test lists of
`test_he4_results.py`, `test_hep9_computation_pack.py`,
`test_he3_virtual_integration.py` — no existing test asserts prefix
invariance across two different datasets, and no existing test executes
a two-profile pair run (identity or parameter-effect) through the full
HE-3 path. Parameter binding/consumption/effect AT UNIT LEVEL are
covered (test_G01/G02/G04/G09, test_D01/D02/D03 — see §11.1); the
missing piece is specifically the run-level pair-run evidence.
(Statement of negative evidence, not a claim of absence beyond
this repository's tests.)

---

## 17. Protected Architecture (Area M)

Surfaces that must remain unchanged, with the reason each is protected
(all verified as accepted stages; any HE-P12 need to touch them would
require separate owner approval — none does):

| Surface | Why protected | HE-P12 impact |
| --- | --- | --- |
| `strategy_runtime/` (H3) | accepted runtime core; contracts reused by all stages | none |
| `runtime_orchestration/` (H5) | accepted orchestration/loop/dispatcher | none |
| `decision_engine/` (H6) | accepted decision core (operators/logic/state) | none |
| `decision_stream/` (H7.0) | accepted stream consumption layer | none |
| `signal_interpretation/` (H7.1) | accepted closed policy v1 | none |
| `risk_gate/` (H7.2.5) | accepted closed risk groups v1; fail-closed semantics | none |
| `virtual_execution/` (H7.5) | accepted execution boundary; INV-1/ED-18 gate | none |
| `virtual_position/` (H7.3.1) | accepted position state machine/policy | none |
| `audit_ledger/` (H7.4) | accepted ledger/identity/policy v2 | none |
| `execution_audit_glue/` | accepted coordinator | none |
| `historical_engine/` accepted HE-1..HE-4 modules | accepted data/driver/integration/results | none (new test module only) |
| `historical_engine/production_blocks/` + HE-P1..P9 tests | accepted computation primitives | none |
| H2 base (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` incl. catalog + stores + validators + compat) | accepted definition/profile/registry foundation | none |
| `durable_persistence/` (H7.6) | accepted persistence platform (beyond this audit's execution scope) | none |
| `candidate/`, strategies, prior accepted documentation | accepted historical deliverables | none |

The next stage's only new code lives in `historical_engine/tests/`,
which is the established location for stage-level integration tests
(precedents: test_hep3/5/7/9 modules) — adding a test file there does
not modify any protected module.

---

## 18. Risk Register

| # | Risk | Likelihood | Impact | Mitigation (verified facts) |
| --- | --- | --- | --- | --- |
| R1 | Owner reads a risk PERMITTED verdict as "a trade happened" | Medium | Reporting integrity | §5.9/§10: PERMITTED ≠ order; order gate returns EXECUTION_NOT_PERMITTED; HE-4 F-section records it. Report templates (J1-4) must label signals as candidates. |
| R2 | Entry-signal frequency misread as trade frequency | High (structurally guaranteed) | Reporting integrity | §7.4: one ENTRY_SIGNAL per bar possible; owner decision 7 (§14) required. |
| R3 | All-disabled RiskProfile gives silent PERMITTED-everything | Medium | False sense of risk control | §7.5; owner decision 3; `not_applicable_groups` in every verdict makes it auditable. |
| R4 | Exposure/pnl risk groups enabled in the first run → all entries INDETERMINATE, zero PERMITTED | Medium | Run yields no permitted path; owner surprise | §7.1 table; owner decision 3; fail-closed by design. |
| R5 | Owner forgets explicit registries; assembly fails against fixture default | Low | Build-time failure only (fail-closed) | K1: no silent substitution; N1 test proposed. |
| R6 | "Threshold from the future" baked into a profile (look-ahead via owner data) | Low-Medium | Invalid research conclusions | §9.3: undetectable by the contour; procedural review; document in every stage report. |
| R7 | Prefix-invariance run reuses run ids inconsistently → false mismatch | Medium (if implemented naively) | Wasted investigation | §9.6 protocol fixes the conventions; D2 test encodes them. |
| R8 | result_sha256 compared across different run_ids → false inequality | Medium | Wasted investigation | §11: identity fields include run_id; compare sections; K4 correction. |
| R9 | Exit block later implemented as decision-layer only but reported as "exit trading complete" | Medium | Overstated capability | §6 C10 separation; stage report must state decision-layer vs position-layer. |
| R10 | Future stateful block with wrong prev-semantics | Low | Subtle look-ahead-like bias | §9.4: transactionality holds; content correctness via owner catalog + tests. |
| R11 | Multi-instrument equal-timestamp expectations (atomic cross-instrument processing) | Low | Misinterpretation of ordering | §5.3: no atomicity across instruments; documented ordering rule (event_driver.py:715-724). |
| R12 | Test invocation from repo root fails (conftest shadowing) | High (operational) | Lost time; wrong "suite is broken" conclusion | §3.3: per-package invocation; document in HE-P12 report. |
| R13 | `__stage__ = "HE-1"` marker drift (K5) | Low | Conftest gate failure if someone bumps the marker unilaterally | `historical_engine/__init__.py:53` + `tests/conftest.py:99-102` coupling; note only; no action in HE-P12. |
| R14 | Pressure to compute profitability from theoretical entries | Medium | Fabricated metrics | §10.4: structurally impossible in-contour; prohibited by task §3/§4.4; HE-4 marks UNAVAILABLE. |

---

## 19. Final Acceptance Verdict

**READY_WITH_OWNER_DECISIONS**

Justification:

1. Every architectural capability required for a first ENTRY-ONLY
   historical research run is implemented, connected, and independently
   re-verified at baseline `c3af8cea` (§5 data flow; §6 entry/exit; §7
   risk; §8 schemas; §9 no-look-ahead; §10 metrics; §11 A/B).
2. The test base is real and was independently executed by this audit:
   **1997 passed / 1 skipped / 0 failed** across the 12 packages with
   collected tests (§3.3; v1.1 corrected the v1 arithmetic error and
   re-executed the identical invocations on the corrected baseline with
   identical per-package counts), including the full historical_engine
   package (497) — reproducing the HE-P9-reported Linux numbers.
3. Virtual execution is disabled by construction with no configuration
   path to enable it; the harness-level negative tests pass (zero
   orders/fills; EXECUTION_NOT_PERMITTED; RECONCILED audit).
4. What separates the owner from a first run is exactly the decision set
   of §14 — trading idea, profile values, risk group choice (with the
   §7.4/§7.5 caveats), position policy, instruments/data, identity
   values, and the two interpretation decisions this audit added
   (repeated signals; risk-context limitation). None of these can be
   derived from the repository.
5. Technical work that does NOT require owner decisions exists and is
   proposed as the next stage (§15): a test-only readiness harness
   covering the three owner-independent READY_WITH_TECHNICAL_WORK matrix
   items (rows 18-20). The fourth READY_WITH_TECHNICAL_WORK item (row 13,
   exit signal generation) additionally requires an owner catalog
   decision and stays outside the harness scope (§6 C10, §12 summary).
6. HE-P10 is confirmed in substance (68 claim rows reviewed: 60 CONFIRMED,
   5 with qualification, 2 partially, 1 addition, 0 incorrect — §4.16);
   the corrections K1-K5 of this audit are operational clarifications,
   not architectural defects.

The verdict is NOT `READY_FOR_NEXT_TECHNICAL_STAGE` alone because the
meaningful next content stage (a real strategy definition + run) is
gated on §14 decisions; it is NOT `BLOCKED_BY_ARCHITECTURE_GAPS` because
no architectural blocker exists (§12: zero BLOCKED/NOT_VERIFIED items).

---

## 20. Source Evidence Index

All references verified at baseline `c3af8cea3cc6c5fd790c91c88cc6beeca5a19e70`
(re-confirmed unchanged at `557fd5fd30a8a393aafd0ef01040f4074a833385`,
whose only delta versus `c3af8cea` is this document).
Line numbers are exact where given; HE-P10 drifts are marked (±1).

**HE-1 (historical data)**
- `historical_engine/data_source.py` — `InstrumentFileSpec` :237-288;
  `HistoricalBar` :293-346 (`to_bar_entry` :328-346);
  `_normalize_event_time` :364-431; `HistoricalDatasetManifest` :573-597;
  `HistoricalDataset` :599-628; `HistoricalDataSource.load` :679+ —
  VERIFIED_IN_SOURCE — tests: test_data_source.py, test_determinism.py.
- `historical_engine/clock.py` — `SimulationClock.advance_to` :119-152 —
  VERIFIED_IN_SOURCE — test_clock.py.

**HE-2 (event driver)**
- `historical_engine/event_driver.py` — errors :175-233;
  `DeliveryRecord` :237-254; `DeliveryReport` :257-283; driver :287+;
  plan build/ordering :379-466; stream via InMemoryBarSource :472-520
  (open_session=False :481-487); run :524-618; rejection contract check
  :620-657; ordering rule :715-724 — VERIFIED_IN_SOURCE — tests:
  test_event_driver.py, test_event_ordering.py,
  test_event_driver_determinism.py, test_event_driver_safety.py,
  test_he2_a_fail_closed_delivery.py, test_he2_a_figi_tiebreaker.py.

**HE-3 (integration)**
- `historical_engine/virtual_integration.py` — `EXECUTION_DISABLED`
  :160-163; `VirtualRunConfig` :205-356 (bindings :277-298; schema
  checks :304-313; strategy match :314-320; run id :321-326;
  risk_constraints non-empty :331-335; bindings non-empty :336-340;
  position policy :341-346; final monitor :350-355);
  `VirtualIntegration.execution_enabled` :400-404; layer_journals
  :415-427; observe_layer_records :431-449; reconcile_layers :451-466;
  builder :496-703 (fixture fallback :501-512; stores :514-520;
  assembly by FIGI :550-567; RunSpec equality :576-581; H6 :589-598;
  H7.0 :601-602; H7.1/H7.2.5 :605-609; VPM :617-624;
  ExecutionConfig :627-634; composition :643-660; ledger :663-681;
  coordinator :684-685); `_load_fixture_catalog` :707-721;
  `_build_risk_profile` :723-746; `_risk_context_factory` :762-768;
  `_run_identity_from_run_spec` :795-811; sink :816-921 (singleton
  :852-861; composition run :866-867; delivered check :874-879;
  delivery-failure check :880-893; ledger steps :895-908); runner
  :926-988 (run :947-967; finalize_audit :976-988) — VERIFIED_IN_SOURCE
  — tests: test_he3_virtual_integration.py (T01-T12, A2),
  test_hep9_computation_pack.py (pack_01-12), test_hep1/3/5/7 modules.

**HE-4 (results)**
- `historical_engine/results.py` — MetricValue :291-356; sections:
  A :539-567, B :570-621, C :624-672, D :675-706, E :709-741, F :744-798,
  G :801-834, profitability :837-856; `HistoricalRunResult` :859-900;
  `HistoricalRunSources.from_virtual_integration` :938-989;
  `collect` :1001+; profitability builder :1559+ — VERIFIED_IN_SOURCE —
  tests: test_he4_results.py T01-T15, digest/immutability/gate tests
  (incl. t05 :633-655, t07 :692, t08 :728, t09 :748, t10 :772,
  digest :1105, profitability branch :1200).

**HE-P production blocks**
- `historical_engine/production_blocks/registration.py` —
  `register_production_executors` :73-134 — VERIFIED_IN_SOURCE —
  test_hep1_production_blocks.py.
- `bar_range.py` :94 (formula), `candle_body.py` :118, `volume_value.py`
  :134, `candle_direction.py` :163-169 + executor declarations
  (candle_body.py:128, volume_value.py:143) — VERIFIED_IN_SOURCE —
  test_hep3_bar_range.py, test_hep5_candle_body.py,
  test_hep7_volume_value.py, test_hep9_candle_direction.py,
  test_hep9_computation_pack.py.

**H2 (definitions/profiles/passports/registry)**
- `strategy_definitions/model.py` — operators :120-130; roles
  :111-112; logic subject roles :139-141, :558-563; entry logic
  :635-660; empty entry_logic ban :711-716; exit rules :720-778
  (one-per-instance :746-756); literal ban :573-578 — VERIFIED_IN_SOURCE.
- `strategy_definitions/validate.py` — operand scoping :113-141; risk
  family :100-111; exit family :185-192; display metadata :193-200 —
  VERIFIED_IN_SOURCE.
- `strategy_definitions/store.py` — write-once :83-102 —
  VERIFIED_IN_SOURCE.
- `parameter_profiles/model.py` — empty params ban :214-221 —
  VERIFIED_IN_SOURCE; `parameter_profiles/validate.py` —
  strategy match :66-77, hash payload :47-50 — VERIFIED_IN_SOURCE.
- `block_registry/data/block_catalog_initial_v1.json` — 31 entries, all
  SPECIFIED; 7 exit-family entries; none of the four production blocks —
  VERIFIED programmatically.
- `block_registry/model.py` — `_ENTRY_KEYS` 16-key schema; status
  IMPLEMENTED requires implementation_ref (per HE-P10; consistent with
  catalog inspection and PRODUCTION_BLOCK_CATALOG.md §0/§1) —
  VERIFIED_IN_SOURCE (via catalog + registry usage in tests).

**H3 (runtime)**
- `strategy_runtime/instance.py` — guards :405-471; reset :543-599;
  `_execute_blocks` :601-670; commit :501-519; trace :520-530,
  :773+ — VERIFIED_IN_SOURCE.
- `strategy_runtime/blocks.py` — `BlockExecutionContext` :62 (HE-P10
  said :61, ±1); `BlockExecutionResult` :73 (±1); `BlockExecutor` :86;
  `ExecutiveBlockRegistry` :119, `register` :130 — VERIFIED_IN_SOURCE.
- `strategy_runtime/events.py` — strict RuntimeEvent construction and
  BAR_CLOSED payload validation — VERIFIED_IN_SOURCE (via driver/instance
  call paths and H3 test_c_events).

**H5 (orchestration)**
- `runtime_orchestration/event_loop.py` — `deterministic_stream_merge`
  :124-178 — VERIFIED_IN_SOURCE.
- `runtime_orchestration/bar_source.py` — `_make_event_id` :197-199 —
  VERIFIED_IN_SOURCE.
- `runtime_orchestration/assembler.py` — selection/profile validation at
  assembly :253-280 — VERIFIED_IN_SOURCE.

**H6 (decision engine)**
- `decision_engine/decision_engine.py` — exit bindings :367-381;
  decide :428-592; `_primary_decision` :721-771 — VERIFIED_IN_SOURCE.
- `decision_engine/decision_input.py` — build/readback :244-292 —
  VERIFIED_IN_SOURCE.
- `decision_engine/condition_evaluator.py` — CROSSES :313-359 —
  VERIFIED_IN_SOURCE.
- `decision_engine/decision_model.py` — DecisionResult fields
  :295-320; sha :476-489 — VERIFIED_IN_SOURCE.
- `decision_engine/decision_config.py` — `DecisionOutputBinding` :37
  (HE-P10 said :36, ±1); `DecisionConfig` :102 (±1);
  `compute_decision_config_sha256` :138-170 — VERIFIED_IN_SOURCE.
- `decision_engine/scoring_evaluator.py` — `_read_weight`/
  `_read_threshold` read weight and threshold from `normalized_params`
  (consumption sites for §11.1 levels 3-4) — VERIFIED_IN_SOURCE.

**Parameter binding/consumption/effect evidence (§11.1 levels 2-4)**
- `decision_engine/tests/test_g_params_profiles.py` —
  `test_G01_definition_level_operand` (:28-50; profile value
  `entry_value_min`=4.0 reaches the condition trace as operand and
  determines the outcome), `test_G02_instance_level_operand` (:52-73),
  `test_G04_two_profiles_different_config_hash` (:96-108; different
  param values → different config_hash),
  `test_G09_threshold_name_in_config_hash` (:218-228) — VERIFIED_BY_TEST.
- `decision_engine/tests/test_d_scoring.py` — `test_D01` (:83-94;
  score_threshold=1.5 → ENTRY_CANDIDATE, score 2.0),
  `test_D02` (:96-105; score_threshold=2.5 → ENTRY_REJECTED /
  SCORE_BELOW_THRESHOLD), `test_D03` (:107-115; 2.0 → ENTRY_CANDIDATE
  via `>=` semantics) — unit-level parameter effect, VERIFIED_BY_TEST.
- `decision_engine/tests/h6_test_fixtures.py` — `DEMO_PARAMS` :95-105
  (accepted fixture parameter values incl. `score_threshold`: 1.5,
  `entry_value_min`: 4.0) — VERIFIED_IN_SOURCE (accepted fixture data;
  used by §15.7 P5 design; NOT trading recommendations).

**H7.x**
- `decision_stream/reader.py` — `consume` :558 — VERIFIED_IN_SOURCE.
- `signal_interpretation/policy.py` — kinds :99-111; table :118-125 —
  VERIFIED_IN_SOURCE.
- `signal_interpretation/model.py` — identity fields :71-73;
  `identity_payload` :143+; sha verification :238-246 —
  VERIFIED_IN_SOURCE.
- `risk_gate/policy.py` — groups/sections/observed :57-107;
  ConstraintSpec :141-164; RiskProfile :182-285 (empty ban :217-223;
  sha verify :265-272) — VERIFIED_IN_SOURCE.
- `risk_gate/gate.py` — check :294-373 (routing :324-331; guards
  :333-352); evaluate :378-451; integrity :455-479; exit :497-518;
  entry :523-619; reset :721-777 — VERIFIED_IN_SOURCE.
- `virtual_position/manager.py` — `position_view` :1755+ —
  VERIFIED_IN_SOURCE.
- `virtual_execution/composition.py` — risk phase :806-867; context
  fields :833-851; counters :858-867; position count :869-1006;
  view failure :1008+; detailed_report :439-442; advance :785-804 —
  VERIFIED_IN_SOURCE.
- `virtual_execution/engine.py` — `process_allowed_decision` :469-530
  (EXECUTION_NOT_PERMITTED :497-517) — VERIFIED_IN_SOURCE.
- `audit_ledger/model.py` — `RUN_IDENTITY_UPSTREAM_FIELDS` :92-106;
  `RUN_IDENTITY_FIELDS` :115-116; `RunIdentity` :200+ —
  VERIFIED_IN_SOURCE.

**Environment/test evidence of this audit** — see §3.3 (commands,
interpreter, per-package results). Scratch copy used for execution;
audited clone left artifact-free.

**DOCUMENTED_ONLY / NOT_VERIFIED in this audit**
- durable_persistence (H7.6) runtime behavior — DOCUMENTED_ONLY (no
  test files shipped in the repository copy; outside HE-3 path).
- Windows/Python 3.11 user-reported run — NOT reproduced (different OS;
  Linux equivalents reproduced instead, §3.3).
- Owner data (instruments/CSVs/timeframes) — NOT_VERIFIED (not provided;
  by design).
