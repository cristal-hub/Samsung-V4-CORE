# SF-2 — F3-A READ-ONLY PARITY HARNESS — SPECIFICATION (v1.0)

**Stage:** HE-P16 Stage F, task SF-2 (F3-A).
**Protocol:** `he_p16_f3_parity_v1`; evidence bundle `he_p16_f3_evidence_v1`.
**Owner decisions ratified and implemented:** D-F3-6, D-F3-7, D-F3-8, D-F3-9,
D-F3-10, D-F3-11.
**Mode:** READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
ORDERS. Q-3 is NOT decided here; F3-B, MDU-witness (OD-RT-2), G-19 and
TC-7 functionality are explicitly out of scope.

---

## 1. Purpose and boundaries (D-F3-6, D-F3-11)

F3-A is an independent, post-hoc, READ-ONLY parity harness. It accepts
explicitly passed evidence of ONE logical run (optionally a peer
evidence set for determinism and a continuous reference for the
segmented-vs-continuous comparison) and produces a deterministic
`parity_report`. It never:

* executes strategies or provisioning pipelines;
* mutates the evidence inputs (verified at runtime by canonical
  snapshots before/after processing — see §9);
* touches the network, a broker, wall-clock, or randomness (verified
  statically by the AST gate — see §10);
* stores, searches, or selects runs (TC-7 boundary, D-F3-11);
* writes anything except the finished parity report to an explicitly
  user-passed path.

F3-B (MDU-witness strengthening, per-segment correlator reflection) is
fully deferred (OD-RT-2 pending).

## 2. Public read-only sources (A1–A10) and their real APIs

Every source below was verified against HEAD `4e07b85` before
implementation. The harness consumes JSON-able snapshots produced by
the documented public accessors; it imports NO production code.

| # | Source | Public read-only API (verified location) | Harness bundle field | Obligation (closure §6) | If absent |
|---|---|---|---|---|---|
| A1 | DeliveryReport | `historical_engine/event_driver.py:257-283` frozen dataclass (`status, dataset_sha256, bindings, execution_run_id, stream_epoch, prepared_event_count, delivered_count, stop_error, rejected_event_id, rejected_reason_codes, events[DeliveryRecord]`) | `delivery_report` | **required** for identity/order/acceptance/payload/progression gates | sections → `UNAVAILABLE` (`SOURCE_REPORT_NOT_DELIVERED`) |
| A2 | execution_trace | `strategy_runtime/instance.py:773-788` deep-frozen tuple; event records carry `kind/event_id/event_type/sequence_number/event_time/source/stream_epoch/state_version_after/block_outputs`; reset records `kind:"reset"` | `execution_traces` | required for acceptance; identity volume | sections → `UNAVAILABLE` |
| A3 | certification_log | `carrier_integration.py:936-942`; `CertifiedAcceptedEvent` (`bar_progression.py:199-263`): `event_id, event_type, sequence_number, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, acceptance_status` | `certification_logs` | required for payload/progression | `NOT_COLLECTED` (Q-3 honest) |
| A4 | parity_log | `AcceptedBarParity.as_dict()` (`carrier_integration.py:585-593`): `schema_version` + 6 provenance + 5 OHLCV + `integrity_sha256` | `parity_logs` | required for payload | `NOT_COLLECTED` (Q-3 honest) |
| A5 | progression_view / state_payload | `carrier_integration.py:961-982`; `BarProgressionState.as_jsonable()` (`bar_progression.py:347-358`); `state_payload()` keys `runtime_state_v2` | `progression_views`, `carrier_state_payloads` | required for progression | `NOT_COLLECTED` |
| A6 | VPM watermark + PositionJournal | `virtual_position/manager.py:1735-1745` (watermarks), `state_snapshot()`; `virtual_position/journal.py:40-53` (six-field identity, `record_sha256`, `processing_timestamp` excluded) | `vpm` | cursor-mirror evidence for restore/restart | `UNAVAILABLE` (only when a cursor check is otherwise due) |
| A7 | instance witness | `instance.py:790-794` `state_payload()["last_bar"/"last_event"/"events_processed"]` | `instance_state_payloads` | payload witness (tail-only) | payload → `PARTIAL` (explicit unchecked list) |
| A8 | AuditLedger | `audit_ledger/ledger.py` (`reconcile` → `ReconciliationReport{layer, source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count, source_count, checked_at_audit_index}`), `audit_records()`, `audit_summary()`, `last_audit_sha256()`; per-layer digest composition `audit_ledger/reconcile.py:61-97` | `audit_ledger` | required for audit section | `UNAVAILABLE` (`SOURCE_LEDGER_NOT_RECONCILED`) |
| A9 | TC-1/TC-2 envelopes | TC-1: SF-1 outcome channel `record["position_context"]` (`virtual_execution/composition.py:710-722`; provenance + `bootstrap_window` + `PositionContext.as_jsonable()` or None; reset → `RESET_EVENT_NO_PROVISIONING` NOT_APPLICABLE record). TC-2: `exit_contracts/historical_context.py` envelope + self-hash | `composition_event_records`, `historical_contexts` | optional | `NOT_COLLECTED` |
| A10 | HistoricalRunResultsCollector | `historical_engine/results.py:994+` (`HistoricalRunResult.as_dict()`, `result_sha256`) | `collector_result` | optional; cross-checked when present | ignored (no section penalty) |
| — | VirtualRunConfig + dataset manifest | `historical_engine/virtual_integration.py:205-270` (frozen fields); `data_source.py:572-595` manifest (`dataset_sha256`) | `run.config_identity` | **required** (config identity) | comparison sections → `BLOCKED` |

**SF-1 note:** the position_context section NEVER auto-declares
`NOT_COLLECTED` when the SF-1 channel evidence IS provided — the
channel (`record["position_context"]`) is verified in full (provenance
anchors, envelope self-hash, context_id derivation). In a full
`VirtualHistoryRunner.run()` the per-event composition records are
ephemeral (one `run()` call per singleton batch), so post-hoc bundles
honestly carry no channel → `NOT_COLLECTED`; capturing the channel
requires an explicit recording pass (the test suite demonstrates the
VERIFIED path this way). HistoricalContext is verified SEPARATELY from
PositionContext.

## 3. Evidence bundle contract (`he_p16_f3_evidence_v1`)

Top-level keys: `bundle_schema`, `run`, `delivery_report`,
`execution_traces`, `instance_state_payloads`, `certification_logs`,
`parity_logs`, `carrier_state_payloads`, `progression_views`, `vpm`,
`audit_ledger`, `composition_event_records`, `historical_contexts`,
`collector_result`, `segments`, `correlation_verdicts`.
`run` requires: `execution_run_id` (str), `stream_epoch` (int ≥ 1),
`runtime_instance_ids` (unique non-empty strings),
`config_identity` (mapping with `virtual_run_config` canonical fields
+ `dataset_manifest` containing `dataset_sha256`).

Validation is fail-closed: malformed evidence → every section `ERROR`
with `SOURCE_READ_FAILED` (T-17); the report is still produced.

## 4. Status system and transitions (D-F3-7)

Exactly eight statuses: `VERIFIED`, `MISMATCH`, `PARTIAL`,
`UNAVAILABLE`, `NOT_COLLECTED`, `NOT_APPLICABLE`, `BLOCKED`, `ERROR`.

| Status | Criterion |
|---|---|
| `VERIFIED` | comparison actually performed on the full declared volume; 0 divergences; compared_count > 0 (B-8: zero comparisons can NEVER be VERIFIED) |
| `MISMATCH` | comparison performed; divergence found in the declared volume; always with reason_code + minimal reproducible detail |
| `PARTIAL` | comparison on a subset with an EXPLICIT `unchecked_volume` list and reason (PARTIAL without the list is structurally impossible) |
| `UNAVAILABLE` | source exists in the run topology but its precondition is not met (not DELIVERED, not RECONCILED, segment evidence missing despite resets) |
| `NOT_COLLECTED` | source constructively not collected by this run (contour not wired — Q-3; no peer bundle for determinism; no TC-2 envelopes) |
| `NOT_APPLICABLE` | inapplicability PROVEN by the run's own data (continuous run without reset records; bootstrap-MISSING channel records; reset-event channel records) |
| `BLOCKED` | comparison cannot start due to a dependency refusal (identity MISMATCH; zero consistent volume — `EMPTY_PARITY_SET_REFUSED`; config identity BLOCKED) |
| `ERROR` | malformed evidence or internal harness failure; never masked |

Dependency blocking: `event_identity` MISMATCH → `payload_ohlcv` /
`progression` `BLOCKED` (closure §2.2). Config identity BLOCKED →
`restore_restart` / `determinism` `BLOCKED` (D-F3-8).

Final status: `PASS` ⇔ every section VERIFIED or provably
NOT_APPLICABLE; `FAIL` if any MISMATCH or ERROR (and always when a
`HARNESS_MUTATION_ATTEMPTED` defect fires); otherwise `INCOMPLETE`
(UNAVAILABLE/NOT_COLLECTED/PARTIAL/BLOCKED never look like full
certification). T-19': production build without the contour →
payload/progression `NOT_COLLECTED` (if no channel evidence:
position_context `NOT_COLLECTED`) → INCOMPLETE. T-19'': PASS only with
the full evidence set actually verified.

## 5. Config identity and run binding (D-F3-8)

* **config_digest** = canonical SHA-256 of
  `{config_digest_version, dataset_sha256, virtual_run_config}` where
  `virtual_run_config` covers exactly the behaviorally significant
  frozen VirtualRunConfig fields (bindings, definition_mapping,
  profile_mapping, data_source_id, execution_policy_version,
  risk_constraints, risk_profile_id, risk_policy_version,
  decision_condition_bindings, decision_scoring_threshold_param,
  position_policy, price_source_label, source_label) and EXCLUDES
  `execution_run_id`, `instance_id_prefix`, `stream_epoch` (run-specific
  identity; runtime_instance_ids derive from the prefix) and the
  dataset OBJECT (replaced by the immutable manifest's dataset_sha256).
* **run_binding_digest** = canonical SHA-256 of
  `{run_binding_digest_version, config_digest, execution_run_id,
  stream_epoch, runtime_instance_ids (sorted)}`.
* Canonicalization is explicit and versioned (H.2 convention: sort_keys,
  compact separators, ensure_ascii, allow_nan=False). `repr()`, pickle
  and memory addresses are never used; significant fields are never
  silently dropped. If a significant field or registry cannot be
  safely canonicalized (`specification_registry`/`executive_registry`
  non-None; non-finite or non-JSON values) the digest is NOT issued:
  `BLOCKED` + `CONFIG_FIELD_UNCANONICALIZABLE` — no fabricated digest.
* Segments of one logical run require exact run-binding equality;
  independent determinism runs require equal config_digest and dataset
  identity; run-specific IDs are normalized to canonical tokens
  (`{RUN}`, `{RTI:<sorted index>}`) and checked separately inside each
  run.

## 6. Comparison algorithm (D-F3-9)

One-pass O(N) hash indexes on identity keys
(`(event_id, sequence_number[+instrument_id])`); positional merge
passes over ленты ordered by construction; missing/unexpected/
duplicate/reordered detection through the indexes (O(1) per lookup);
memory O(N) by reference. All diagnostic lists are sorted by fixed
keys; no set/dict iteration order ever reaches the output. OHLCV and
payload comparisons are bit-level (no tolerance, no rounding, no
normalization; bool-vs-number distinguished). Duplicates are findings
(`IDENTITY_DUPLICATE`), never silent merges. Linearity is proven with
operation counters (F3-T19/T20); wall-clock is never a mandatory test
criterion.

## 7. Multi-instrument (D-F3-10)

Every instrument-scoped section (identity, order, acceptance counters,
payload, progression, position_context, historical_context) produces
per-instrument slices (`per_instrument` in the report); `instrument_id`
is part of every identity key; cross-instrument substitution is caught
by the identity gate. Aggregation: VERIFIED iff all applicable slices
VERIFIED; one MISMATCH slice → section MISMATCH (never hidden);
incompleteness aggregates honestly (UNAVAILABLE/NOT_COLLECTED/PARTIAL
precedence). Global checks (audit_provenance, determinism,
restore_restart) are explicitly `scope: "run_level"`; no artificial
per-instrument copies of global sections are created.

## 8. Reason-code taxonomy (closed dictionary)

See `REASON_CODES.md`: draft §8 base + project code reuse
(`CORRELATION_PROGRESSION_MISMATCH`, `PARITY_RESTORE_SHAPE_INVALID`)
+ SF-2 additive codes (`CONFIG_MISMATCH`,
`CONFIG_FIELD_UNCANONICALIZABLE`, `HARNESS_INTERNAL_ERROR`). Codes
produced by the live `correlate_delivery_report` path are passed
through verbatim from the protected closed dictionary
`CARRIER_INTEGRATION_REASON_CODES`.

## 9. Input immutability and read-only guarantees

The orchestrator takes a canonical JSON snapshot of ALL input bundles
before and after processing; any divergence → `ERROR`-class finding
`HARNESS_MUTATION_ATTEMPTED` → final FAIL (`inputs_mutation_check`).
The static AST gate (`tests/test_f3_static_gate.py`) proves the
harness modules contain no network/broker imports or calls, no
wall-clock/random reads, no `eval`/`exec`/`open` (file writing is
allowed ONLY in `f3a/report.py::write_parity_report` — layer 6), no
subprocess. Core comparisons are pure functions of their inputs.

## 10. Parity-report schema

See `REPORT_SCHEMA.md` (schema v1, `he_p16_f3_parity_v1`): run meta +
`config_digest` + `run_binding_digest` + ten sections in fixed order +
deterministically sorted findings + accepted limitations
(`L-1, L-2, L-3, L-5, GAP-AUD-01`) + `final_status` +
`wall_clock_used:false / random_used:false / network_used:false` +
`inputs_mutation_check`. Serialization is canonical JSON (sort_keys) —
two identical evidence sets produce byte-identical reports.

## 11. Known limitations (honest boundaries)

1. **Q-3:** the F1 contour is not wired into the HE-3 composition.
   A single real production run therefore cannot provide contour ленты
   AND audit ledger simultaneously; payload/progression stay honestly
   `NOT_COLLECTED` in production bundles. The PASS structure (T-19'')
   is demonstrated on internally-consistent synthetic evidence.
2. **Non-BAR records** are outside the payload parity volume
   (GAP-AUD-01 accepted limitation; MDU witness strengthening is
   OD-RT-2 / F3-B). The count is reported
   (`non_bar_closed_records_skipped`).
3. **Witness is tail-only** (A7 = last committed bar). Missing witness
   → payload `PARTIAL` with the explicit unchecked item.
4. **Per-event composition records are ephemeral** in full runner runs
   (one `run()` per singleton batch); capturing the SF-1 channel
   post-hoc requires an explicit recording pass.
5. **Ordering rule check** verifies pairwise non-decreasing
   (event_time, figi) consistency over canonical UTC ISO-8601 strings
   (lexicographic == chronological for the accepted dataset format);
   the report's own `ordering_rule` string is recorded verbatim as
   provenance, not re-parsed.
6. **Segment evidence** must be explicitly provided; cursor mirror
   requires restore markers, otherwise `PARTIAL` with the explicit
   unchecked item.
7. **processing_timestamp** is excluded from determinism comparison
   per master-roadmap §12.4 (recorded as INFO finding).
