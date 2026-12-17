# SF-2 — F3-A IMPLEMENTATION REPORT (delivery)

**Stage:** HE-P16 Stage F, task SF-2 (F3-A Read-Only Parity Harness).
**Baseline HEAD:** `4e07b852192bad107bf9ab827b9cae9baebed356` (origin/main,
clean tree, 28/28 protected files bit-identical before the work).
**Harness version:** `sf2-f3a-1.1.0` (Correction F3-A-C1); protocol
`he_p16_f3_parity_v1`.
**Python:** C1 baseline was verified on CPython 3.11.18 and CPython 3.12.16.
C2 owner verification: CPython 3.11 on Windows, 59 passed in 21.73 s
(command: `py -3.11 -m pytest -q -W error::FutureWarning verification/he_p16_stage_f3/tests`).
Python 3.12 was not available in the owner's environment; no C2 result is claimed for 3.12.

---

## 0. Correction F3-A-C1 (owner BLOCKER: claimed O(N) not observed)

**Blocker (owner review of commit `9c4d42b`, the initial delivery
`SF2_F3A_DELIVERY.zip` / harness `sf2-f3a-1.0.0`):** the payload parity
section called `_find_report_event()` — a linear scan over the report
BAR_CLOSED events — INSIDE the per-observation parity loop. The scan
was NOT reflected in the operation counters, so the counters reported
linear growth (~17 ops/record) while the real work was O(P×R) ≈ O(N²).
Measured on the initial delivery (single instrument, n events):

| n | counted_ops (old) | ops ratio | wall-clock (old) | clock ratio |
|---|---|---|---|---|
| 1000 | 17 007 | — | 0.112 s | — |
| 2000 | 34 007 | 2.00 | 0.299 s | 2.67 |
| 4000 | 68 007 | 2.00 | 0.953 s | 3.19 |

The counter said "linear" precisely because it skipped the actual
passes — the exact failure mode the owner correction forbids.

**Correction (v1.1), scope strictly limited to
`verification/he_p16_stage_f3/`:**

1. **Single O(N) instrument-scoped index** (`payload_ohlcv.py` +
   `base.py::build_report_bar_index`): ONE counted pass over the
   report events builds `bar_index`
   `(instrument_id, event_id, sequence_number) -> [events]` (D-F3-10)
   plus per-instrument BAR_CLOSED coverage counts; every parity
   observation resolves via an O(1)-expected lookup
   (`lookup_report_event`, no per-observation scanning). The old
   `_find_report_event` linear scan is removed. Duplicate report
   identities are now detected (`IDENTITY_DUPLICATE`) instead of being
   silently first-matched.
2. **All analogous nested linear searches removed**:
   * `event_identity.py` — `events_by_instrument(report, BAR_CLOSED)`
     was re-computed PER INSTRUMENT inside the A1↔A3 loop (O(I×N) →
     computed once, O(N));
   * `progression.py` — the zero-certificate branch rescanned ALL
     report events per rid (O(I×N) → one counted index);
   * `audit_provenance.py` — `_reconciliation_for()` scanned the
     reconciliations list per layer (O(L×R) → one-pass O(R) dict,
     first-report-wins semantics preserved).
3. **Full operation-counter coverage (statically enforced)** —
   every indexing/search/comparison/transformation pass is counted;
   the new static gate `tests/test_f3_counting_audit.py` makes an
   uncounted traversal impossible to introduce silently:
   R1 every for/while body contains `count_ops`; R2 every comprehension
   is covered by the reviewed `ALLOWED_COMPREHENSIONS` table (36
   entries with per-pass accounting justifications); R3 every
   loop-bearing function calls `count_ops`.
4. **Instrument-scoped identity keys carry `instrument_id`
   (D-F3-10)**: payload parity index, event_identity A1↔A3
   certificate/record divergence keys, SF-1 channel provenance anchors
   (`instrument_id` added to the six-field anchor — the wiring contract
   pins provenance.instrument_id to the event instrument,
   `exit_glue/position_context_wiring.py:352-383`). The A1↔A2 trace
   index remains RUN-LEVEL and is documented as such: trace records
   carry no instrument_id (H.3 contract), so the key cannot include
   one; the instrument binding is enforced on the instrument-scoped
   paths above (see SPEC §6.2 table).
5. **T19/T20 strengthened** (`tests/test_f3_complexity.py`):
   several sizes per run (T19: 625→5000, T20: 1000→8000 — three
   consecutive doublings each), per-doubling ratio < 2.05, span and
   per-record drift bounds; `wall-clock` strictly informational (no
   assertion depends on machine performance);
   `test_f3_t20_quadratic_injection_is_detected` injects the blocker
   pattern (linear scan in the parity loop, WITH honest counting) and
   proves the growth acceptance REJECTS it; a positive control accepts
   the unmodified series at the same sizes. Combined with the static
   gate, the blocker can no longer slip through counted or uncounted.

**Complexity proof of the corrected harness (real measured counters,
single instrument, n events; isolated HEAD copy, CPython 3.12.16):**

| n | counted_ops (new) | ops ratio | wall-clock (info only) | clock ratio |
|---|---|---|---|---|
| 1000 | 152 342 | — | 0.099 s | — |
| 2000 | 304 342 | 2.00 | 0.213 s | 2.16 |
| 4000 | 608 342 | 2.00 | 0.399 s | 1.87 |
| 8000 | 1 216 342 | 2.00 | 0.822 s | 2.06 |

ops(n) = 152·n + 342 exactly (verified at four sizes); per-record cost
is constant (152.3 → 152.0 ops/record across 8× data growth) — O(N).
The wall-clock ratio is 2.06 at n=8000 where the initial delivery
showed 3.80 (→ 4.0 quadratic limit). The counters now see ~9× more
real passes per record than the initial delivery (152 vs 17): the
previously skipped passes are counted. Evidence:
`download/evidence/f3a_corrected_linear_probe.log` (corrected) and
`download/evidence/f3a_blocker_demo_old_harness.log` (initial).

**Result: 55/55 tests PASS on CPython 3.11.18 and CPython 3.12.16
(0 failed, 0 skipped on both).**

---

## 0.1 Owner correction F3-A-C2 (instrument-scoped PositionContext + complete event counting)

The follow-up review identified two residual issues in C1:

1. The SF-1 `position_context` outcome index used only `(event_id, sequence_number)`. It now uses `(instrument_id, event_id, sequence_number)`. Normal TC-1 records supply the instrument through their provenance. RESET records intentionally carry only the fixed NOT_APPLICABLE marker; their instrument is resolved through the same record's `runtime_instance_id` using a first-pass runtime-to-instrument map. If no such binding exists, the RESET record is not indexed (fail-closed; no cross-instrument fallback).
2. `build_report_bar_index()` now increments the operation counter at the top of every event iteration, before the BAR_CLOSED test and non-BAR `continue`. Thus non-BAR events are included in the measured traversal.

Four focused C2 regressions were added in `tests/test_f3_owner_c2.py`: same event identity isolated across two instruments, RESET binding through runtime_instance_id, fail-closed refusal for ambiguous runtime-to-instrument bindings, and exact operation count for mixed BAR/non-BAR events (plus an AST assertion that the counter is the first loop statement).

**Execution status: PASS on the owner's Windows environment (Python 3.11).** The complete SF-2 suite, including all four C2 regressions, completed with `59 passed in 21.73s`. The run used `-W error::FutureWarning`; pytest emitted a `PytestDeprecationWarning` from pytest-asyncio because `asyncio_default_fixture_loop_scope` is not configured. This warning did not fail the run. Python 3.12 was not installed (`No suitable Python runtime found`), so C2 has no Python 3.12 execution claim. The earlier C1 55/55 results on 3.11.18 and 3.12.16 remain historical C1 evidence, not a substitute for the owner's C2 run.

---

## 1. What was delivered

All new files live ONLY under `verification/he_p16_stage_f3/`:

| File | Role |
|---|---|
| `SPEC.md` | normative specification (sources A1–A10, evidence contract, statuses, digests, algorithm, limitations) |
| `REPORT_SCHEMA.md` | parity-report schema v1 + invariants |
| `REASON_CODES.md` | closed reason-code taxonomy (draft §8 + documented SF-2 additions) |
| `README.md` | unpacking/running/programmatic usage |
| `IMPLEMENTATION_REPORT.md` | this file |
| `SHA256SUMS.txt` | SHA-256 of every delivered file |
| `__init__.py`, `conftest.py` | package marker; sys.path bootstrap (repo root + H2/H3 + historical_engine/tests; fail-closed) |
| `f3a/` (12 modules) | harness: `version/codes/canonical/opcount/identity/evidence/compare/classify/report/harness` + `sections/` (10 independent checkers) |
| `examples/` (3 files) | deterministic sample reports on test data |
| `tests/` (6 modules) | the F3 test suite |

**Layer separation (task §Шаг 3):** acquisition+validation
(`evidence.py`) → canonicalization/identity (`canonical.py`,
`identity.py`) → independent comparisons (`compare.py`, `sections/*`)
→ classification (`classify.py`) → deterministic report
(`report.py::assemble_report`) → separate writing of the finished
report (`report.py::write_parity_report` — the ONLY file-writing
function, to an explicitly user-passed path).

**stdlib-only harness:** `f3a/` imports no production code; every
mirror of a repository digest composition (parity integrity, layer
digests, audit chain, TC-1/TC-2 self-hashes) is verified by tests
against digests produced by REAL protected code (see §4).

## 2. Public APIs consumed (verified at HEAD `4e07b85`; nothing invented)

* A1 `DeliveryReport`/`DeliveryRecord` — `historical_engine/event_driver.py:237-283` (frozen dataclasses; `dataclasses.asdict` for the jsonable snapshot).
* A2 `execution_trace()` — `strategy_runtime/instance.py:773-788`; event + event-triggered reset records.
* A3 `certification_log` — `carrier_integration.py:936-942`; `CertifiedAcceptedEvent.as_jsonable()` (`exit_contracts/carriers/bar_progression.py:253-263`).
* A4 `parity_log` — `AcceptedBarParity.as_dict()` (`carrier_integration.py:585-593`); integrity recompute mirrors `_parity_integrity_payload/_parity_integrity_sha256` (:387-409).
* A5 `progression_view()`/`state_payload()` — `carrier_integration.py:961-982`; `BarProgressionState.as_jsonable()`.
* A6 VPM watermarks/journal — `virtual_position/manager.py:1735-1745,1837`; `virtual_position/journal.py:40-53` (six-field identity).
* A7 instance witness — `instance.py:790-794` (`last_bar`, `last_event`, `events_processed`).
* A8 AuditLedger — `audit_ledger/ledger.py` (reconcile → RECONCILED), `audit_ledger/reconcile.py:61-97` (layer digest composition), `audit_ledger/model.py` (AuditRecord, RunIdentity).
* A9 TC-1 via the SF-1 channel `record["position_context"]` (`virtual_execution/composition.py:710-722`; reset → `RESET_EVENT_NO_PROVISIONING` NOT_APPLICABLE, :575-579); TC-2 `exit_contracts/historical_context.py` (`_hash_payload`, ClosedBarRecord 7 fields, BoundEvent).
* A10 `HistoricalRunResultsCollector` — `historical_engine/results.py:994+` (`as_dict`, `result_sha256` recompute).
* VirtualRunConfig — `historical_engine/virtual_integration.py:205-270`; dataset manifest — `data_source.py:572-595`.

## 3. Test results and the F3-T01…T23 matrix

Suite: `python -m pytest -q verification/he_p16_stage_f3/tests`
→ **59 passed** on the owner's Windows / Python 3.11 run (21.73 s; see §0.1).
C1's earlier isolated-copy baseline was 55 passed on CPython 3.11.18 and 3.12.16.
Modules:
`test_f3_matrix.py` (20), `test_f3_adversarial.py` (11),
`test_f3_digests.py` (8), `test_f3_complexity.py` (5, strengthened),
`test_f3_counting_audit.py` (4, new), `test_f3_readonly_static.py` (7), plus `test_f3_owner_c2.py` (4 C2 regressions).

| ID | Scenario | Test | Result |
|---|---|---|---|
| F3-T01 (T-19') | production build without contour → INCOMPLETE with honest NOT_COLLECTED | `test_f3_t01_t19_prime_production_build_incomplete` | PASS |
| F3-T02 (T-19'') | full evidence set → all sections VERIFIED / provably NOT_APPLICABLE → PASS | `test_f3_t02_t19_double_test_build_full_pass` | PASS |
| F3-T03 | exact parity on a real contour run | `test_f3_t03_exact_parity_contour` | PASS |
| F3-T04 | payload OHLCV divergence → PAYLOAD_FIELD_MISMATCH, FAIL | `test_f3_t04_payload_ohlcv_mismatch` | PASS |
| F3-T05 | missing contour sources → NOT_COLLECTED + INCOMPLETE | `test_f3_t05_missing_contour_source` | PASS |
| F3-T06 | journal not RECONCILED → UNAVAILABLE + SOURCE_LEDGER_NOT_RECONCILED | `test_f3_t06_ledger_not_reconciled` | PASS |
| F3-T07 | duplicate provenance → IDENTITY_DUPLICATE via O(N) index | `test_f3_t07_duplicate_provenance` | PASS |
| F3-T08 | reordered events → ORDER_INVERSION | `test_f3_t08_reordered_events` | PASS |
| F3-T09 | foreign execution_run_id → RUN_BINDING_MISMATCH | `test_f3_t09_wrong_execution_run_id` | PASS |
| F3-T10 | wrong stream_epoch → positional IDENTITY_MISMATCH | `test_f3_t10_wrong_stream_epoch` | PASS |
| F3-T11 | config divergence between segments → CONFIG_MISMATCH | `test_f3_t11_config_mismatch_segments` | PASS |
| F3-T12 | concat(segments) ≠ continuous reference → SEGMENT_CONCAT_MISMATCH | `test_f3_t12_segmented_vs_continuous_mismatch` | PASS |
| F3-T13 | multi-instrument: slice B MISMATCH, slice A VERIFIED (D-F3-10) | `test_f3_t13_multi_instrument_mismatch` | PASS |
| F3-T14 | restore cursor mirror divergence → CONTOUR_RESTORE_CURSOR_MISMATCH | `test_f3_t14_restore_cursor_mismatch` | PASS |
| F3-T15 | deterministic replay divergence → DETERMINISM_RUNS_DIVERGE | `test_f3_t15_determinism_replay_mismatch` | PASS |
| F3-T16 | absent/unsupported source → SECTION_NOT_COLLECTED with reason | `test_f3_t16_unsupported_source_section_not_collected` | PASS |
| F3-T17 | malformed evidence → ERROR + SOURCE_READ_FAILED (never masked) | `test_f3_t17_malformed_evidence` | PASS |
| F3-T18 | consistent empty volume → EMPTY_PARITY_SET_REFUSED, never VERIFIED | `test_f3_t18_empty_input_refused` | PASS |
| F3-T19 | linear growth over SEVERAL sizes (625→1250→2500→5000), operation counters (primary criterion); wall-clock informational | `test_f3_t19_linear_growth_operation_counters` | PASS |
| F3-T20 | complexity regression budget over 1000→2000→4000→8000 + quadratic-injection sensitivity proof + positive control | `test_f3_t20_complexity_regression_budget`, `test_f3_t20_quadratic_injection_is_detected`, `test_f3_t20_linear_series_is_accepted_by_the_same_bound` | PASS |
| F3-T21 | bootstrap-MISSING channel record → per-event NOT_APPLICABLE (T-F2-BST linkage) | `test_f3_t21_bootstrap_missing_not_applicable` | PASS |
| F3-T22 | reset event → explicit NOT_APPLICABLE channel record (T-F2-RST linkage) | `test_f3_t22_reset_event_not_applicable_channel` | PASS |
| F3-T23 | read-only gate: static AST parts + runtime immutability guard | `test_f3_t23_static_ast_gate_*`, `test_input_immutability_runtime_guard`, `test_mutation_attempt_detected` | PASS |

C2 follow-up (`test_f3_owner_c2.py`): instrument-scoped PositionContext index, RESET runtime binding, fail-closed ambiguous binding, and complete BAR/non-BAR operation counting | **PASS (4 tests; included in 59 passed)** |

Additional scenarios (task §Шаг 6):

| Scenario | Test | Result |
|---|---|---|
| F3-B4 live-correlation refusal pass-through (CORRELATION_PARITY_JOURNAL_MISMATCH) | `test_f3_b4_parity_journal_mismatch_passthrough` | PASS |
| F3-B5 RUNTIME_WITNESS_MISMATCH (tail mirror) | `test_f3_b5_runtime_witness_mismatch` | PASS |
| F3-B6 foreign genuine лента → RUN_BINDING_MISMATCH | `test_f3_b6_foreign_genuine_run_binding` | PASS |
| F3-B7 foreign certificates → CERTIFICATE_CARRIER_MISMATCH | `test_f3_b7_foreign_certificates` | PASS |
| F3-B8 empty parity set refused (section + invariant) | `test_f3_b8_empty_parity_set_refused` (+T18) | PASS |
| F3-MS foreign/reordered/duplicated/removed segments + index anomalies | `test_f3_ms_segment_*` (4) + `test_f3_ms_segment_indexes_reordered_and_removed` | PASS |
| F3-G01 non-BAR records → documented LIMITATION (INFO + skipped counter) | `test_f3_g01_non_bar_records_limitation` | PASS |
| F3-A-C1 static counting-completeness gate (R1/R2/R3 + allowlist meta-integrity) | `test_f3_counting_audit.py` (4 tests) | PASS |
| canonical digest stability / run-binding / registry BLOCKED / NaN BLOCKED | `test_f3_digests.py` (8 tests) | PASS |
| digest mirrors vs REAL repository digests (live parity integrity) | `test_parity_integrity_mirror_matches_real_repository_digest` | PASS |
| multi-instrument isolation (2-instrument real contour run) | T13 + fixtures | PASS |
| input immutability (deep-copy equality + snapshot guard + tamper injection) | `test_input_immutability_runtime_guard`, `test_mutation_attempt_detected` | PASS |
| report determinism (byte-identical canonical text) | `test_report_is_deterministic_byte_identical` | PASS |
| writer separation (only explicit path; SHA-256 of written bytes) | `test_writer_writes_only_to_explicit_path` | PASS |
| no file writes during a full harness run (open-tracking) | `test_no_repo_writes_during_full_run` | PASS |
| zero-comparisons-never-VERIFIED (structural invariant) | B8(b) + T18 + SectionResult invariant | PASS |
| no mutation of input objects | immutability tests + evidence snapshot | PASS |

## 4. Evidence provenance used by the tests (honesty statement)

* REAL runs: HE-3 production contour (`VirtualIntegrationBuilder` +
  `VirtualHistoryRunner`, execution disabled) provides A1/A2/A7/A8/A10 +
  VPM; an explicit recording-sink pass captures the SF-1 per-event
  channel (A9 TC-1); the F1 carrier contour (the accepted
  two-instrument precedent,
  `test_stage_f1_delivery_correlation.py:109-154`) provides
  A3/A4/A5 + real `correlate_delivery_report` verdicts.
* SYNTHETIC evidence: internally-consistent bundles
  (`build_full_synthetic_bundle`, `build_large_synthetic_bundle`) whose
  integrity digests are computed by the exact mirrored compositions and
  are cross-verified against REAL repository digests in
  `test_parity_integrity_mirror_matches_real_repository_digest`.
  Rationale: with Q-3 unresolved, NO single real assembly provides
  contour ленты AND an audit ledger simultaneously — the PASS structure
  (T-19'') is demonstrated on synthetic-but-consistent evidence, and
  this is documented in SPEC §11 as a known boundary, not hidden.
* Refusal scenarios (T04–T17, B4–B8, MS) use deterministic deep-copy
  surgery on bundle dictionaries — the harness validates ленты
  post-hoc and does not depend on evidence provenance.

## 5. Isolation and repository safety

* All tests ran in an ISOLATED copy of HEAD
  (`git archive HEAD` extracted + harness overlay) — the repository
  working tree was NEVER used as a staging/testing area.
* After the work: repository working tree clean (`git status --porcelain`
  → 0 entries); NO existing file modified; NO new file inside the
  repository; the ZIP is built outside the repository.
* The full SF-0 regression was NOT re-run (per the task); the suite
  exercises only the public contracts it consumes.

## 6. Limitations and honest gaps (D-F3-7 honesty rules)

1. **Q-3 boundary** — see §4: contour+audit in one real run is
   impossible today; production bundles honestly yield
   payload/progression `NOT_COLLECTED` (T-19' INCOMPLETE).
2. **Non-BAR records** (GAP-AUD-01): outside payload parity volume;
   counted and reported as LIMITATION/INFO; MDU-witness strengthening
   remains OD-RT-2 (F3-B, not implemented here).
3. **Witness is tail-only** (last committed bar); absent witness →
   payload `PARTIAL` with the explicit unchecked item.
4. **Per-event composition records are ephemeral** in full runner runs
   (one `run()` per singleton batch); post-hoc bundles without the
   channel → position_context `NOT_COLLECTED`; the VERIFIED path is
   demonstrated with an explicit recording pass.
5. **Ordering check** verifies pairwise non-decreasing
   (event_time, figi) over canonical UTC ISO-8601 strings (lexicographic
   == chronological for the accepted dataset format); the report's
   `ordering_rule` string is recorded verbatim, not re-parsed.
6. **Cursor mirror** requires explicitly provided restore markers;
   missing markers → `PARTIAL` with the explicit unchecked item.
7. **`processing_timestamp`** is excluded from determinism comparisons
   per master-roadmap §12.4 (INFO finding records the exclusion).
8. **Determinism peer and continuous reference** must be explicitly
   passed; absence → honest `NOT_COLLECTED`/`PARTIAL` (never VERIFIED
   from one run).

## 7. Acceptance-gate mapping (draft §12)

| Gate | Status |
|---|---|
| Only new files; protected files byte-identical before/after | verified (SHA-256 28/28 before and after; `git status` clean) |
| Typed-refusal scenarios green | 59/59 PASS (owner Windows / Python 3.11; C2); C1 baseline 55/55 (3.11 + 3.12) |
| O(N) complexity with FULL counter coverage | verified (multi-size counter proof + static counting gate + quadratic-injection sensitivity) |
| Harness read-only (AST gate: no network/broker/wall-clock/random/open outside writer) | verified (`test_f3_t23_static_ast_gate_*`) |
| Two identical runs → byte-identical reports | verified |
| Every ≠ VERIFIED status has an explicit justification | enforced structurally (PARTIAL requires unchecked_volume; findings carry reason codes) |
| No changes to trading rules, EXECUTION_DISABLED, VirtualRunConfig, BlockExecutionContext v1 | verified (zero production diffs) |
