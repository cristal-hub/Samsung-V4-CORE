# SF-2 — F3-A IMPLEMENTATION REPORT (delivery)

**Stage:** HE-P16 Stage F, task SF-2 (F3-A Read-Only Parity Harness).
**Baseline HEAD:** `4e07b852192bad107bf9ab827b9cae9baebed356` (origin/main,
clean tree, 28/28 protected files bit-identical before the work).
**Harness version:** `sf2-f3a-1.0.0`; protocol `he_p16_f3_parity_v1`.
**Python:** 3.11+/3.12 compatible (developed and verified on CPython
3.12.16 in the sandbox; no version-gated syntax beyond 3.8 typing
conventions).
**Result: 49/49 tests PASS (0 failed, 0 skipped).**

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
→ **49 passed** (in the isolated copy of HEAD; see §5). Modules:
`test_f3_matrix.py` (20), `test_f3_adversarial.py` (11),
`test_f3_digests.py` (8), `test_f3_complexity.py` (3),
`test_f3_readonly_static.py` (7).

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
| F3-T19 | linear growth, N vs 2N, operation counters (primary criterion) | `test_f3_t19_linear_growth_operation_counters` | PASS |
| F3-T20 | complexity regression budget: ops(2N)/ops(N) < 2.5 | `test_f3_t20_complexity_regression_budget` | PASS |
| F3-T21 | bootstrap-MISSING channel record → per-event NOT_APPLICABLE (T-F2-BST linkage) | `test_f3_t21_bootstrap_missing_not_applicable` | PASS |
| F3-T22 | reset event → explicit NOT_APPLICABLE channel record (T-F2-RST linkage) | `test_f3_t22_reset_event_not_applicable_channel` | PASS |
| F3-T23 | read-only gate: static AST parts + runtime immutability guard | `test_f3_t23_static_ast_gate_*`, `test_input_immutability_runtime_guard`, `test_mutation_attempt_detected` | PASS |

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
| Typed-refusal scenarios green | 49/49 PASS |
| Harness read-only (AST gate: no network/broker/wall-clock/random/open outside writer) | verified (`test_f3_t23_static_ast_gate_*`) |
| Two identical runs → byte-identical reports | verified |
| Every ≠ VERIFIED status has an explicit justification | enforced structurally (PARTIAL requires unchecked_volume; findings carry reason codes) |
| No changes to trading rules, EXECUTION_DISABLED, VirtualRunConfig, BlockExecutionContext v1 | verified (zero production diffs) |
