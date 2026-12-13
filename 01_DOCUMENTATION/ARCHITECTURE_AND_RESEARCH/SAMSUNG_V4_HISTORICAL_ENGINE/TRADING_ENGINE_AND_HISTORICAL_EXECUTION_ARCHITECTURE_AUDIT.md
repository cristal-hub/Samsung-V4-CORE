# SAMSUNG V4 CORE — TRADING ENGINE ARCHITECTURE, STRATEGY EXECUTION PATH AND HISTORICAL BACKTEST INTEGRATION AUDIT

**Task ID:** TRADING-ENGINE-ARCH-AUDIT-01
**Repository:** `cristal-hub/Samsung-V4-CORE`, branch `main`
**Verified baseline HEAD:** `7ee53947a60feb75a206cc1149bdb2a12ef01d73` ("Add files via upload", 2026-12-13 13:05:55 +0300)
**Mode:** READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION
**Files added by this task:** exactly one — this report. No existing file modified. No production code or test changes. No commit/push/PR/merge performed.

**Independence note:** this audit is independent of the HE-P16 OD-2 / OD-2b / OD-10 research task and was performed without inheriting conclusions from the master roadmap (`MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md`). That document was read in full and is reconciled in §12–§14 and §18, but every architectural statement below was re-verified directly against source at the task baseline. Where this report and the master report examine the same mechanism, the agreement or divergence is stated explicitly.

**Labeling conventions:** every important statement is labeled:
- **[FACT]** — verified in production source, executed commands, or test runs at the baseline HEAD.
- **[SPEC]** — required by an accepted normative specification (HE-P15 v1.1 §6, H.2/H.3 stage specs), not necessarily code.
- **[FIXTURE]** — present only in test harnesses/fixtures; NOT production behavior.
- **[PROPOSAL]** — recommendation of this report; requires the owner action identified.
- **[MISSING]** — not implemented anywhere in the repository.
- **[NOT_VERIFIED]** — insufficient evidence in this environment; stated as unknown rather than assumed.

---

## Table of contents

1. Executive summary
2. Baseline and methodology
3. Current architecture inventory
4. Strategy definition/runtime audit (Track A)
5. Entry pipeline audit (Track B)
6. Historical Engine audit (Track C)
7. Shared versus separate engine comparison (Track D)
8. Complete virtual position lifecycle (Track E)
9. Strategy research readiness (Track F)
10. Historical/streaming compatibility (Track G)
11. Safety audit (Track H)
12. Gap analysis and target architecture
13. Implementation roadmap
14. Parallel work analysis
15. Acceptance test plan
16. Reconciliation with the master roadmap
17. Unresolved owner decisions
18. Evidence index

---

## 1. Executive summary

### 1.1. What exists and works today

Samsung-V4-CORE is a deterministic, event-sourced, virtual-only trading research core built as a strict stack of independently delivered, independently tested packages with append-only journals, canonical SHA-256 identities and a hash-chained audit ledger [FACT: package layout, `git ls-files` = 1,017 tracked files; dependency scan §3].

The **entry-side decision loop is connected end-to-end as executable production code** [FACT]: historical CSV data (`historical_engine/data_source.py:670`) → deterministic BAR_CLOSED event plan (`historical_engine/event_driver.py:379,475` via H.5 `InMemoryBarSource`, `runtime_orchestration/bar_source.py:197-214`) → `HistoricalEventDriver.run()` singleton-batch delivery → `ExecutionCompositionRoot.run(mode="interleaved")` (`virtual_execution/composition.py:372-381,449-527`) → transactional H.3 runtime (`Samsung_V4_STAGE_H3/.../instance.py:395-471`) → trace readback (`decision_engine/decision_input.py:127-264`) → `DecisionEngine.decide` (`decision_engine/decision_engine.py:428`) → decision stream reader → signal interpreter → risk gate (`composition.py:515,806-900`) → execution engine gate (`engine.py:469-508`, disabled by default) → layer journals → `AuditLedger` RECONCILED×5 (`virtual_integration.py:898-908,976-988`) → run result collector (`results.py:1001`). This audit independently re-executed the full per-package regression at the baseline: **2,053 passed + 1 skipped, 0 failed** across the 12 accepted packages, and the focused HE-P15 contract suite **41/41** (§2.4) [FACT].

Execution is **hard-disabled at three independent layers** [FACT]: module constant `EXECUTION_DISABLED = True` (`historical_engine/virtual_integration.py:160`); `VirtualRunConfig` structurally has no `execution_enabled` field (`virtual_integration.py:206-211`); `ExecutionConfig.execution_enabled: bool = False` default with audit-only refusal record `order_not_created(EXECUTION_NOT_PERMITTED)` (`virtual_execution/models.py:77`, `engine.py:497-508`). Consequence [FACT]: `vpm.apply` is reachable only through the fill path (`composition.py:600-630`, `_execute_apply` at :607 runs `vpm.apply` only under `APPLY_OBLIGATION`); with execution disabled no orders and no fills are created, `fills_created == 0`, positions stay FLAT, and profitability metrics are `UNAVAILABLE` (`results.py:244,1068`).

### 1.2. The dominant gap — restated from independent evidence

The one dominant gap is the **exit-family computation layer**. The seven exit blocks (`initial_stop`, `fixed_target`, `atr_stop`, `trailing_stop`, `break_even`, `partial_close`, `time_exit`) exist **only as `SPECIFIED` catalog entries** [FACT: `block_catalog_initial_v1.json`, 31 entries all `SPECIFIED`; 7 in family `position_management_exit` with declarative outputs `stop_level_decl`/`target_level_decl`/`close_fraction_decl`/`exit_signal_decl`]. Registration of a SPECIFIED block into the executor registry is forbidden by the core (`blocks.py:161`, "SPECIFIED ONLY — исполнение запрещено") [FACT]. There is **no exit-family executor anywhere in the repository** — including the H.3 fixture catalog, which contains only three `entry_confirmation` fixtures (`test_const_output`, `test_linear_counter`, `test_last_price_delta`, `runtime_test_fixture_catalog_v1.json`) [FACT]. The decision layer's exit *evaluation* machinery is complete and bool-strict (`logic_evaluator.py:373-440`, `EXIT_VALUE_MISSING`/`EXIT_TYPE_MISMATCH`), but nothing computes exit conditions from position or bar history. The contract layer that would carry position context and closed-bar history into block computation (HE-P15 v1.1 §6.2–6.4) is normative text, not code [SPEC]; the closed-bar progression carrier is explicitly **NOT IMPLEMENTED — FUTURE CONTRACT REQUIREMENT** (FR-1, HE-P15 v1.1 §6.8.4) [SPEC], and the general runtime `sequence_number` is normatively banned from being used as a bar counter (§6.8.2) [SPEC].

Downstream consequences [FACT]: no position is ever opened (execution disabled ⇒ no fill ⇒ no `vpm.apply`), so no exit can ever fire on a real position in the current historical configuration; the observed end-to-end behavior of a historical run is *decision-only*, with `EXIT_CANDIDATE` reachable only when a definition's exit rules bind to bool outputs that some registered block actually produces — which today means test-injected executors only [FIXTURE].

### 1.3. The architecture recommendation (one sentence)

**Keep the existing shared semantic core (H.2 contracts → H.3 runtime → H.6–H7.2.5 decision pipeline → H7.3/H7.5 virtual position/execution → H7.4 audit) as the single authoritative strategy/decision/risk/position path, and build the historical trading engine as Option C — thin per-environment adapters (data adapter already exists as `historical_engine`; future streaming adapter added later behind the same canonical contracts) plus new side-entry modules for the Exit Family, trade results, metrics, and research orchestration — never a second, duplicated strategy/trading implementation** (§7; agreement with the master report reached independently from import-scan and composition-root evidence).

### 1.4. The exact next implementation stages

(1) Owner ratification of OD-2 (ExitResult bool semantics), OD-2b (PositionContext channel), OD-10 (stateful restore policy) — a documentation act; (2) HE-P16 = HE-P15 Stage B "Shared Contract Layer" (`PositionContext`, `HistoricalContext`, stateful document format, `ExitResult` + adapter scaffolding) as new modules with unit tests; (3) context providers (Stages C/D), stateful infrastructure (E), ExitResult adapter wiring (F); (4) first exit block `time_exit` end-to-end (G) — technical-safety order, not profitability; (5) remaining blocks (H); (6) trade results + metrics + run store (D′); (7) research orchestrator (E′) (§13). Parallel-safe now: regression runner tooling and documentation-only work (§14).

### 1.5. Research-readiness verdict

The architecture **can support scientifically valid strategy comparison** only after: trade-level results exist (per-trade records sourced read-only from RECONCILED journals — `completed_trades` is hardwired `NOT_COLLECTED` today, `results.py` §10.1); a metrics layer exists (portfolio equity/drawdown/win-rate are absent — no equity/cash model anywhere in the stack [FACT: `audit_ledger/ledger.py:925-926` defers `position_accounting_summary` by owner decision]); a run store + comparator exist; and owner decisions OD-1…OD-7 are ratified for at least one exit path — otherwise every compared run has zero completed trades and identical (empty) profitability, making comparison meaningless [FACT-based reasoning; PROPOSAL in §9].

---

## 2. Baseline and methodology

### 2.1. Baseline verification

| Item | Verified value | Evidence |
|---|---|---|
| HEAD | `7ee53947a60feb75a206cc1149bdb2a12ef01d73` | `git rev-parse HEAD` [FACT] |
| Branch | `main` | `git branch --show-current` [FACT] |
| Working tree | clean (0 modified, 0 untracked) | `git status --porcelain` [FACT] |
| Commit timestamp | 2026-12-13 13:05:55 +0300, "Add files via upload" | `git log -1` [FACT] |
| Tracked files | 1,017 | `git ls-files` count [FACT] |
| Python | 3.12.16 | `python3 --version` [FACT] |
| pytest | 9.0.2 | `pytest --version` [FACT] |
| OS | Linux 5.10.134 x86_64 | environment [FACT] |
| HE-P15 spec at baseline | v1.1 (CORRECTION-01 `56b1804` content): sha256 `7bd48c4eaf5e98c9…` | `sha256sum` [FACT] |
| HE-P15 test file at baseline | 41 tests, sha256 `320d05c53bd6ab82…` | sha256 + executed run [FACT] |
| Master roadmap at baseline | added by this commit (`aa954a5` v1 + `7ee53947` correction revision, 1,268 lines total) | `git show --stat` [FACT] |

Baseline chain verified: `bcbeb962` (HE-P14 owner consolidation) → `83ae9fa` (HE-P15 v1.0, 2026-12-12) → `56b1804` (HE-P15 CORRECTION-01 v1.1, 2026-12-13 12:26) → `aa954a5` (master report v1, 12:38) → `7ee53947` (master report CORRECTION-01 revision, 13:05 — **the task baseline**). The only delta `83ae9fa → 7ee53947` is the HE-P15 correction (2 files) and the master roadmap file (new) [FACT: `git diff --stat 83ae9fa 7ee53947` = exactly 3 files]. No production code changed anywhere in that delta [FACT].

### 2.2. Disclosure: pending MICRO-CORRECTION-02 delivery

The executor's workspace contained an uncommitted MICRO-CORRECTION-02 delivery (T7 namespace documentation + regression-evidence alignment for the HE-P15 spec/test — the prior task's accepted output, not yet committed by the owner). Because the task mandates a clean tree at exactly `7ee53947`, those two files were restored to baseline state before this audit and preserved outside the repository. **This audit therefore describes the repository WITHOUT MICRO-CORRECTION-02**; that delivery changes only HE-P15 documentation/test text (namespace evidence notes, regression-evidence metadata) and no architectural conclusion below depends on it [FACT: diff scope of the MC-02 delivery = same 2 files, documentation-level changes].

### 2.3. Method

1. Read-only verification of baseline, branch, tree, environment (§2.1).
2. **Independent re-execution** (not copied from any report): focused HE-P15 suite + full 12-package regression protocol at the baseline (§2.4).
3. Source-level audit: every production package's key modules opened; contract fields, guard ladders, call graphs and line references extracted directly from source with `sed`/`grep -n`; inter-package dependency direction verified by import scan; AST inventory of all 14 packages generated mechanically (class/method/function maps).
4. Normative-document audit: HE-P15 v1.1 (current spec state at baseline), master roadmap v1.1 (read in full), H.2/H.3 stage specs referenced by code, README_CORE_BASELINE.
5. Synthesis: tracks A–H answered from verified evidence; gaps, target architecture, roadmap, parallel work, and test plan derived; every claim labeled; owner-controlled items left unresolved (§17).

### 2.4. Independent regression evidence (executed by this audit at `7ee53947`)

| Package | Result (exit=0) |
|---|---|
| `historical_engine/tests` | 553 passed |
| `decision_engine/tests` | 180 passed |
| `decision_stream/tests` | 62 passed |
| `signal_interpretation/tests` | 53 passed |
| `risk_gate/tests` | 93 passed |
| `virtual_position/tests` | 207 passed |
| `virtual_execution/tests` | 312 passed |
| `audit_ledger/tests` | 145 passed |
| `execution_audit_glue/tests` | 54 passed, 3 warnings (pre-existing) |
| `runtime_orchestration/tests` | 85 passed |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed |
| **Total** | **2,053 passed, 1 skipped, 0 failed** |
| Focused HE-P15 suite | **41 passed** |

Commands: `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider`; per-package `python3 -B -m pytest <pkg>/tests -q` invocations (the repository mandates per-package invocation — merged sessions fail on conftest/basename collisions [FACT: HE-P11 §3.3 lineage; conftest structure]). The 553/2053 figures match the HE-P15 v1.1 §11 record exactly [FACT].

---

## 3. Current architecture inventory

### 3.1. Package layout and dependency direction

[FACT, verified by import scan] Dependency direction is strictly layered and acyclic:

```
Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED   (H.2 contract layer; imported by all newer packages as validators.*/strategy_definitions.*/parameter_profiles.*/block_registry.*)
Samsung_V4_STAGE_H3/.../strategy_runtime  (H.3 runtime; imports H.2)
runtime_orchestration                     (H.5; stdlib-only, bootstraps H.2/H.3 onto sys.path)
decision_engine                           (H.6)
decision_stream → signal_interpretation → risk_gate
virtual_position → virtual_execution → execution_audit_glue → audit_ledger (standalone validator of all layer journals)
durable_persistence                       (H7.6; Windows/NTFS write-once; imports H.2 validators, audit_ledger, glue, virtual_position)
historical_engine                         (HE-1…HE-P15; imports 9 siblings + H.2 + H.3)
candidate/                                (frozen legacy; imported by NOTHING as a package)
verification/                             (external harnesses: H7.5 GATE-2 TOBL + H7.6 R2…R8)
```

`candidate/strategy_api.py` is loaded by file path with a pinned SHA-256 by the H.2 compat bridge (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/compat/stage_a_bridge.py:52,93`) — the only contact point between the legacy zone and the core [FACT].

### 3.2. Component status table

| Component | Path | Status | Key evidence |
|---|---|---|---|
| H.2 strategy definitions | `strategy_definitions/model.py`, `validate.py` | Implemented (protected) | DOCUMENT_KEYS incl. exit_logic (:92-97); literal thresholds forbidden (:573-578); exit family enforcement (validate.py:179-195) |
| H.2 parameter profiles | `parameter_profiles/` | Implemented (protected) | dot-name params, fail-closed `validate_profile`; values ONLY in profiles |
| H.2 block catalog | `block_registry/data/block_catalog_initial_v1.json` | Implemented (protected, immutable file) | 31 entries, all SPECIFIED, 8 families; 7 exit entries |
| H.2 block registry | `block_registry/registry.py` | Implemented | monotone promote with bitwise contract match (:70-82) |
| H.2 validators | `validators/` | Implemented | `canonical_json`/`canonical_sha256` used repo-wide |
| H.3 runtime events | `strategy_runtime/events.py` | Implemented | 5 types (:75-79); closed payload schemas (:86-89); BAR_KEYS |
| H.3 runtime instance | `strategy_runtime/instance.py` | Implemented | transactional process_event (:395-471); dedup/gapless/epoch |
| H.3 runtime state | `strategy_runtime/state.py` | Implemented | `runtime_state_v2` frozen (:101,124); snapshot envelope v2 (:356,431) |
| H.3 block contract | `strategy_runtime/blocks.py` | Implemented | BlockExecutionContext (:62-70); SPECIFIED-only ban (:161); stateful match (:170-175) |
| H.3 lifecycle | `strategy_runtime/lifecycle.py` | Implemented | 7 statuses (:92-98); restore gates |
| H.3 runtime manager | `strategy_runtime/manager.py` | Implemented | 5-stage fail-closed create_instance (:80-120) |
| H.3 test executors | `runtime_test_blocks/` | **FIXTURE** | 3 entry_confirmation fixtures; fixture catalog JSON |
| H.5 run identity | `runtime_orchestration/run_registry.py` | Implemented | RunSpec 12 identity fields + sha; `metadata_now_utc` sole clock point (:407-417) |
| H.5 dispatcher/loop/merge | `dispatcher.py`, `event_loop.py` | Implemented | 5 reason codes; per-stream (seq,event_id) order + min-head merge with canonical_json fallback (:100-178) |
| H.5 bar source | `bar_source.py` | Implemented | deterministic ids `bar_closed-{seq:06d}-{sha16}` (:197-214) |
| H.6 decision engine | `decision_engine/` | Implemented | 6-kind taxonomy (decision_model.py:42-47); decide (:428); entry eval (:508) + exit eval every decision (:520); bool-only exit (logic_evaluator.py:419-432) |
| H7.0 decision stream | `decision_stream/` | Implemented | reader modes INLINE/JOURNAL (:262,558); triple dedup by fingerprint (:1175-1254) |
| H7.1 signal interpretation | `signal_interpretation/` | Implemented | closed mapping table incl. V-12=A (policy.py:16-26) |
| H7.2.5 risk gate | `risk_gate/` | Implemented | entry fail-closed groups; EXIT integrity-only pass-through (:495-537) |
| H7.3 virtual position | `virtual_position/` | Implemented | apply sole write point (manager.py:594); advance (:458); position_view (:1755); FSM 3 transitions; PnL at close |
| H7.5 virtual execution | `virtual_execution/` | Implemented (disabled) | execution_enabled=False default (models.py:77); guard ladder (engine.py:469+); 2 composition modes (composition.py:372-381) |
| H7.4 audit ledger | `audit_ledger/` | Implemented | observe/observe_many (:389,406); hash chain (:187-254); reconcile (:567) |
| H7.4↔H7.5 glue | `execution_audit_glue/` | Implemented | verbatim delivery; in-memory watermark (:96-121); RECONCILED-only; terminal quarantine |
| H7.6 durable persistence | `durable_persistence/` | Implemented (Windows-only) | CreateFileW/WriteFile/FlushFileBuffers (:11-37); tests live in `verification/h7_6_r2..r8` |
| HE-1 data source | `historical_engine/data_source.py` | Implemented | fail-closed CSV; manifest v1 (:136,573-588); load (:670-679) |
| HE-2 clock/driver | `historical_engine/clock.py`, `event_driver.py` | Implemented | advance_to only (:119-145); plan build (:379); sort (event_time,FIGI) (:439); 4 delivery statuses (:264-266) |
| HE-P1…P9 production blocks | `historical_engine/production_blocks/` | Implemented (4 of catalog) | bar_range, candle_body, volume_value, candle_direction; `register_production_executors` (registration.py:73) |
| HE-3 virtual integration | `historical_engine/virtual_integration.py` | Implemented | EXECUTION_DISABLED (:160); builder (:488-703); sink (:816-921); runner (:926-967); finalize_audit (:976-988) |
| HE-4 results | `historical_engine/results.py` | Implemented (run-level) | historical_run_result_v1 (:159); MetricValue 4-state (:291); profitability gates (:244,250,1068) |
| **Exit Family (7 blocks)** | catalog only | **Specified only** | 0 executors anywhere [FACT]; HE-P15 v1.1 §6 contracts [SPEC]; OD-1…OD-10 open |
| Trade results / metrics / run store / orchestrator | — | **Missing** | §12 gap matrix |
| Streaming adapter | — | **Missing** | §10 |

### 3.3. What the accepted catalogs contain

[FACT] Main catalog `block_catalog_initial_v1`: 31 entries, **all SPECIFIED**, families: breakout_price_structure 2, entry_confirmation 5, momentum 4, position_management_exit **7**, risk_declaration 2, trend 5, volatility 3, volume 3. Exit entries declare: `initial_stop`/`atr_stop`/`trailing_stop`/`break_even → stop_level_decl`, `fixed_target → target_level_decl`, `partial_close → close_fraction_decl`, `time_exit → exit_signal_decl`; `atr_stop`/`trailing_stop` declare `inputs: ["candles_ohlcv_closed"]` (no consumer exists — dead metadata [FACT: grep across runtime/pipeline shows zero consumers]).

[FACT] The 4 implemented production blocks are NOT in this immutable JSON; they are registered at runtime via `register_production_executors` and tracked in `PRODUCTION_BLOCK_CATALOG.md`. [FACT] The H.3 fixture catalog (`runtime_test_fixture_catalog_v1.json`) has exactly 3 REGISTERED fixture=True executors, all `entry_confirmation`, producing float outputs (`value`, `count`+`linear_value`, `delta`).

### 3.4. Scale

[FACT] 1,017 tracked files; 191,254 Python LOC (all packages incl. candidate/ and verification/); 12 accepted test packages = 2,054 tests green at baseline; documentation tree under `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/` with 23 stage doc-trees.

---

## 4. Strategy definition/runtime audit (Track A)

### 4.1. How a strategy is represented

[FACT] A strategy is **data, not code**: a `DefinitionDocument` (`strategy_definition_v1`) declaring block instances (`BLOCK_KEYS = {instance_id, block_id, block_version, role}`, `model.py:98`), parameters, entry logic (mandatory/veto/scoring condition trees), optional exit rules, constraints and data requirements (DOCUMENT_KEYS `model.py:92-97`); plus a `ParameterProfile` (`parameter_profile_v1`) carrying ALL numeric values under dot-names `<instance_id>.<param>`; plus a passport binding definition↔profile identities. Literal thresholds are structurally forbidden in definitions: operators requiring an operand must reference `operand_param` and validation states explicitly "литеральные значения в definition запрещены — значения параметров хранятся ТОЛЬКО в профилях" (`model.py:573-578`) [FACT].

[FACT] Exit rules in a definition are optional at the H.2 layer (`validate.py:179-195` validates rules **if present**, enforcing that every rule's block belongs to family `position_management_exit`); the decision layer treats a present-but-empty `exit_logic.rules` as a schema violation (`logic_evaluator.py:381-385` "схема H.2 требует 1..N правил") while an absent `exit_logic` yields `NOT_EVALUATED`. Entry-only definitions are therefore legal [FACT].

### 4.2. Definition → executable profile → runtime instance

1. `DefinitionDocument.from_mapping` / `ParameterProfile.from_mapping` validate the artifacts (`virtual_integration.py:514-516`).
2. `RuntimeManager.create_instance` runs 5 fail-closed stages before registration: artifact types/identifiers → passport verification vs definition+registry → profile match (`strategy_id`/`strategy_version` + full `validate_profile`) → **executability: every block of the definition must have a compatible registered executor** → identity validity/uniqueness (`manager.py:80-120` docstring + guards) [FACT].
3. `RuntimeAssembler.assemble` produces `(instance, RunSpec)`; activation is EXPLICIT via `RuntimeLifecycleController.activate` — no hidden activation (`virtual_integration.py:561-566`) [FACT].
4. Lifecycle FSM has exactly 7 statuses CREATED/INITIALIZED/ACTIVE/PAUSED/COMPLETED/FAILED/RESET (`lifecycle.py:92-98`); `process_event` is legal only in ACTIVE (`instance.py:404-408`) [FACT].

### 4.3. Blocks: selection, ordering, binding, inputs, outputs, state

- **Selection/ordering**: blocks come from the definition's `blocks` list (ordered); executors resolved by `(block_id, block_version)` through the specification registry + executive registry. Registration guards [FACT]: SPECIFIED-only forbidden (`blocks.py:158-165`, message at :161); REGISTERED without `fixture`/`implementation_ref` forbidden; `stateful` mismatch executor-vs-spec forbidden (:170-175); unknown outputs forbidden.
- **Binding**: numeric inputs bind by param dot-name from the profile at runtime (params delivered in `BlockExecutionContext.params`); condition operands bind via `DecisionOutputBinding.condition_bindings` into `DecisionInput` (H.6). Exit rules resolve their output via `resolved_rule_outputs[rule_id]` → `block_outputs[instance_id][output_name]` (`logic_evaluator.py:390-411`) [FACT].
- **Inputs/outputs**: `BlockExecutionContext` is exactly `(block_instance, role, params, event, state)` — **no position data, no bar history** (`blocks.py:62-70`) — the GAP-1/GAP-2 root [FACT]. `BlockExecutionResult = (outputs, next_state?)`; outputs must equal declared keys; stateless executors returning `next_state` are rejected (`instance.py:664-667`) [FACT].
- **State**: block state lives in `RuntimeState.block_states[instance_id]` (`runtime_state_v2`, frozen, `state.py:101,124`); stateful executors must provide `initial_state` factory with JSON-safe validation (`blocks.py:96-118`) [FACT].

### 4.4. Runtime event handling: order, dedup, epochs, transactions

[FACT] `RuntimeInstance.process_event` (`instance.py:395-471`) enforces, in order: ACTIVE status → RuntimeEvent type → instrument match → execution_run match → `stream_epoch` equality (stale/future epoch → `OutOfOrderEvent`, :441) → duplicate `event_id` from `processed_event_ids` → `DuplicateEvent` (:448) → gapless `sequence_number == last+1` → `OutOfOrderEvent` (:456) → non-decreasing `event_time` with equality legal (:466). Rejected events never mutate state (transactional: `RuntimeState.with_committed_event` applied only after ALL blocks succeed) [FACT].

[FACT] Events: exactly 5 types (`events.py:75-79`): MARKET_DATA_UPDATE (payload `{price}`), BAR_CLOSED (`{bar}` with BAR_KEYS = open/high/low/close/volume), SESSION_STARTED/ENDED (∅), RESET_REQUESTED (∅); payload key sets closed (:86-89); unknown keys → `InvalidEvent`. RESET ends the stream (epoch+1, sequence restarts at 1, state cleared; journals never cleared) [FACT].

### 4.5. Duplicate events, stop, restore

[FACT] Duplicate delivery is rejected protocol-level upstream and idempotency-guarded downstream (decision stream fingerprint dedup :1175-1254; per-layer content-hash dedup in interpreter/gate/VPM). Snapshot restore: `runtime_snapshot_v2` envelope build/validate/rebuild (`state.py:356,431`); restore only into prepared INITIALIZED instance; foreign/tampered state → `StateIntegrityError`; v1 snapshots → version mismatch [FACT].

### 4.6. Can the production runtime execute a real definition without test-only helpers?

**Partially — entry-only, with the four production computation blocks; no exit path at runtime level.** [FACT] A real definition whose blocks are the 4 production computation blocks (`bar_range`, `candle_body`, `volume_value`, `candle_direction` — stateless, param-less, BAR_CLOSED-only, single float outputs) runs end-to-end through the production runtime (HE-P9 computation pack + HE-P12 harness prove it). [FACT] Any definition referencing one of the 7 exit-family blocks FAILS `create_instance` stage 4 (executability) — no executor exists. [FIXTURE] Definitions referencing H.3 fixture blocks (`test_*`) run only because those are REGISTERED fixture records in the fixture catalog — they are test artifacts, not production logic. [FIXTURE] Every H.6/H7.5 exit-path test that reaches `EXIT_CANDIDATE` does so by injecting block outputs directly into `DecisionInput.block_outputs` or by test-defined executors — the decision layer is thereby proven, the runtime-level exit path is NOT [FACT: fixture catalog contents; test construction].

### 4.7. Entry vs exit implementation readiness

| Layer | Entry side | Exit side |
|---|---|---|
| Contract (H.2 definition) | complete | complete for rule declarations; family enforcement live |
| Computation blocks | 4 production executors [FACT] | **0 executors** (catalog SPECIFIED; fixture catalog has none) [FACT] |
| Decision evaluation | `EntryLogicEvaluator` (mandatory→veto→scoring, Kleene 3VL) [FACT] | `ExitLogicEvaluator` bool-true, priority order `(priority asc, rule_id lex asc)`, Q-7 exit-first primary priority [FACT] — but nothing produces its inputs |
| Position context channel | not needed | **missing** (OD-2b / PositionContext) [MISSING] |
| Closed-bar history channel | not needed | **missing** (OD-4 / HistoricalContext) [MISSING] |
| Downstream pipeline | fully connected to VPM/execution | same pipeline (integrity-only risk, `EXIT_REMAINING_POSITION` quantity basis) — reachable only with a firing exit signal |

**Verdict**: entry and exit blocks do NOT have the same implementation readiness. The exit side is decision-layer-complete and computation-layer-absent [FACT].

### 4.8. Strategy → runtime output data-flow (source-backed)

```
DefinitionDocument + ParameterProfile + passport (H.2, owner data)
  └─ RuntimeManager.create_instance (5-stage validation; manager.py:80)
       └─ RuntimeAssembler.assemble → RuntimeInstance + RunSpec(12 identity fields)
            └─ LifecycleController.activate → ACTIVE
per event:
  RuntimeEvent(5 types; closed payloads; events.py:75-89)
  └─ process_event: epoch/dedup/gapless/time guards (instance.py:395-471)
       └─ BlockExecutors (BlockExecutionContext=(instance,role,params,event,state))
            outputs → RuntimeState commit (transactional)
       └─ execution_trace
  └─ DecisionInputAdapter.build_input (trace readback; cursor (event_id,epoch,state_version_after))
       └─ DecisionEngine.decide (entry eval + exit eval every decision; decision_engine.py:508,520)
            └─ DecisionResult(6 kinds; decision_sha256) → DecisionJournal
```

**Explicit separation** [FACT]: *production computation blocks* = 4 registered executors (entry-side primitives, catalog NOT_TRADING_LOGIC markers); *strategy-level conditions* = definition condition trees over block outputs; *decision conditions* = H.6 evaluators (generic engine, owner-owned semantics); *signal interpretation* = H7.1 closed mapping; *Exit Family contracts* = HE-P15 v1.1 §6.2–6.5 [SPEC, no code]; *test-only executors* = `runtime_test_blocks` fixtures + test-defined executors [FIXTURE].

---

## 5. Entry pipeline audit (Track B)

### 5.1. The per-event protocol (actual source trace)

[FACT] `ExecutionCompositionRoot._walk_event` (`composition.py:449-527`) executes, per event, in interleaved mode (the mode the historical sink uses):

1. **H.3 runtime**: `SequentialEventLoop.run([event])` → dispatcher (5 closed reason codes; `AmbiguousDispatchError` first) → `process_event` (transactional) → `DispatchOutcome` (accepted + `state_version_after` or rejection reason).
2. **H.6**: if accepted: `DecisionInputAdapter.build_input` (trace readback, cursor forward per instance) → `decision_engine.decide(DecisionInput)` → `DecisionResult` or None (reset). Not-accepted → `append_delivery_failure` audit record; halt-classified rejections stop the run (`delivery_stopped`).
3. **Window fill phase BEFORE advance** (`_window_phase`, :560-600): `engine.fill_outstanding_orders(rid, BarEvidence|WindowEventAnchors, price_provider)` — non-qualifying event cancels orders (`EXECUTION_WINDOW_EXPIRED`); qualifying later bar → full fill (ED-5) → `APPLY_OBLIGATION`.
4. **Two-journal apply**: `APPLY_OBLIGATION` → `_execute_apply` (:600-630): `vpm.apply(ORIGINAL signal, ORIGINAL verdict, ExecutionPrice, view?)` → `PositionTransition`; then `engine.confirm_fill_applied` (9 anchor checks); `vpm.apply` rejection after successful pre-flight → halt [FACT].
5. **H7.0/H7.1**: `reader.consume(event, outcome, result, engine)` → DC-1/DC-2/DC-3/DC-4 items → `_downstream_items` (:636-684): `SignalInterpreter.interpret(DC-1)` → `SignalRecord` (closed mapping: ENTRY_CANDIDATE→ENTRY_SIGNAL, EXIT_CANDIDATE→EXIT_SIGNAL, NO_DECISION/ENTRY_REJECTED/EXIT_REJECTED→NO_SIGNAL, DECISION_ERROR→ERROR_SIGNAL per V-12=A; `policy.py:16-26`); ResetNotice → full RESET protocol with quarantine skip (CORRECTION E semantics, :686-785).
6. **advance** (`_advance_event`, :785+): `vpm.advance()` — the SOLE watermark confirmation channel (PD-20), journaled.
7. **Risk Gate + order creation** (`_risk_phase`, :806-900): only `ROUTABLE_SIGNAL_KINDS` proceed; fail-closed PositionView read FIRST (view error ≠ zero exposure: `POSITION_VIEW_UNAVAILABLE/INVALID/STALE` typed refusal, no gate call); `RiskContext` built with confirmed `active_positions_count` (0 ONLY from valid FLAT view); `gate.check(signal, context)` → verdict; not allowed → stop; allowed → `engine.process_allowed_decision(signal, verdict)` → `VirtualOrder` (counters["orders_created"]) or `OrderNotCreatedOutcome` (audit-only; disabled path).

### 5.2. Boundary contract hand-off table

| # | Boundary | Input contract | Output contract | Identity fields | Validation | Idempotency | State ownership | Next consumes production output? |
|---|---|---|---|---|---|---|---|---|
| 1 | H.3 → H.6 | `DecisionInput` (block_outputs first-class; `state_version_after` ONLY from DispatchOutcome) | `Optional[DecisionResult]` (6 kinds; `decision_sha256` over 18 identity fields) | decision_sha256, stream_epoch, state_version_after | identity cross-check P-17; consistency check; suspension gate | DecisionState keyed (instance, epoch, condition_key) | H.3 owns runtime state; H.6 owns decision state | YES (reader consumes DecisionJournal) |
| 2 | H.6 → H7.0 | DecisionJournal records | `DecisionEvent` DC-1 (11-field envelope cross-check) + notices | record fingerprint; decision_sha256 | envelope cross-check vs `result.as_dict()` | triple dedup + cross-mode fingerprint | reader journal (7 kinds) | YES (interpreter consumes DC-1) |
| 3 | H7.0 → H7.1 | DC-1 | `SignalRecord` (4 kinds; `signal_sha256` incl. policy version) | signal_sha256 | fail-closed status-consistency mirror | dedup by signal identity | interpreter state | YES (gate consumes SignalRecord) |
| 4 | H7.1 → H7.2.5 | SignalRecord + RiskContext (built by composition glue) | `RiskVerdict` (4 statuses, 7 reason codes; `verdict_sha256`) | verdict_sha256; context sha | ENTRY fail-closed (absent profile → BLOCKED/RISK_POLICY_ABSENT; missing context → INDETERMINATE never read-as-zero); EXIT integrity-only (status ∈ {PERMITTED, ERROR}) | idempotency by signal_sha256 on final verdicts | gate profile registry | YES (engine consumes verdict) |
| 5 | H7.2.5 → H7.5 | SignalRecord + RiskVerdict | `VirtualOrder` (18 identity fields) or `OrderNotCreatedOutcome` | order_sha256 (state excluded) | guard ladder engine.py:469-675 (enabled gate first-class) | dedup with idempotent-vs-CONFLICTING | engine order registry | YES (fill path) |
| 6 | H7.5 fill → H7.3 | BarEvidence + NextBarOpenPriceProvider | `VirtualFill` (quantity == order quantity, ED-5) + ExecutionPrice | fill_sha256; execution_price_sha256 (14 fields) | window gate before advance (EXECUTION_WINDOW_ALREADY_CLOSED fail-closed); no fabricated OHLC | fill FSM CREATED→APPLIED/VOIDED | engine fill registry | YES (`vpm.apply`) |
| 7 | H7.5 glue → H7.3 | original SignalRecord + verdict + ExecutionPrice | `PositionTransition` (29-field sha) | transition_sha256 | pair binding 12 fields; price causality (6 rejection classes); prefix-confirmed watermark | dedup (epoch, decision_sha256) | **VPM — sole position/PnL owner** | YES (advance/confirm) |
| 8 | journals → H7.4 | layer journal records (verbatim) | `AuditRecord` (14 fields, chain via prev_audit_sha256) | audit_sha256 | per-layer record_sha256 recompute; RECONCILED-only delivery | dedup (layer, record_sha256) | ledger chain | YES (finalize gate) |

### 5.3. Answers to the ten Track B questions

1. **Is the entry decision path actually connected end-to-end?** YES for decisions [FACT]: runtime → decision → stream → signal → risk → execution gate → journals → ledger → results, all consuming the previous component's real production output — the composition root wires exactly these instances (`virtual_integration.py:643-660`); no test-only adapter is required on this path.
2. **Can a strategy produce an entry decision from market data?** YES [FACT]: BAR_CLOSED events carry bars; production computation blocks compute from the bar payload; entry conditions evaluate against block outputs; `ENTRY_CANDIDATE` results are produced in real runs (HE-P12 P5: 7/8 bars reclassified per score threshold).
3. **Can the decision reach virtual position creation?** **NO in the current historical configuration** [FACT]: execution disabled ⇒ no order ⇒ no fill ⇒ `vpm.apply` never invoked (`composition.py:607` is under APPLY_OBLIGATION only) ⇒ positions stay FLAT. Position *creation code* is fully implemented and tested (207 VPM tests) but unreachable without OD-9 activation.
4. **Is the risk gate genuinely applied before position creation?** YES structurally [FACT]: `gate.check` runs in `_risk_phase` BEFORE `process_allowed_decision` (order creation), and VPM apply requires `verdict.allowed is True` plus 12-field pair binding. Note the sequencing nuance [FACT]: with fills, `vpm.apply` happens in the WINDOW phase (step 4) for a decision whose verdict was checked in the PREVIOUS event's risk phase (fill-before-advance semantics); the gate always precedes order creation, and fill evidence is strictly later than the signal anchor.
5. **Does virtual execution consume the correct virtual-position state?** YES [FACT]: `VpmPositionStateSource` exposes `position_view(rid)`; every read is fail-closed-typed; two consecutive view failures → per-run quarantine (CORRECTION C); `confirm_fill_applied` verifies 9 transition anchors post-apply.
6. **Is the resulting activity represented in the audit ledger?** YES [FACT]: DECISION_STREAM/SIGNAL/RISK/POSITION layer records observed per event (`virtual_integration.py:898-899`); ExecutionJournal delivered verbatim via coordinator with RECONCILED-only acceptance; `finalize_audit()` requires 5×RECONCILED (:976-988).
7. **Can the entire path be reproduced deterministically?** YES [FACT]: canonical sha256 identities excluding `processing_timestamp` everywhere; deterministic merge (`event_loop.py:100-178`); no wall clock in the path (single sanctioned `metadata_now_utc` metadata point, excluded from identity, `run_registry.py:407-417`); byte-identical repeat tests (HE-P12 D1/t05) + prefix-replay invariance (D2).
8. **Production-ready for historical research?** The decision/signal/risk/audit/results layers and the H.3 runtime: YES. Position creation: code-ready, gated by OD-9. Exit computation: absent.
9. **Missing links?** Exit computation layer; context channels; fills (by disablement); trade/metrics layers (§12).
10. **Fixture-only links?** Any observed EXIT_CANDIDATE flow at runtime level (fixture executors or injected outputs); H.6 exit-suite evaluations are unit-level with bound outputs [FIXTURE].

---

## 6. Historical Engine audit (Track C)

### 6.1. What starts a historical run and how data flows

[FACT] `VirtualHistoryRunner.run()` (`virtual_integration.py:947-967`) constructs a `HistoricalEventDriver` over `integration.config.dataset` + `SimulationClock` + `integration.sink` and calls `driver.run()` once (second `run()` on the same instance is forbidden). `VirtualIntegrationBuilder.build()` (:488-703) assembles the entire stack deterministically (per-FIGI sorted assembly; unified RunSpec sha across instruments fail-closed :574-581).

[FACT] Data loading: `HistoricalDataSource.load(specs)` — owner-passed CSVs only; whole-file byte SHA-256; strict UTF-8; ISO-8601-with-offset → UTC canonical; number-shape guards incl. float-underflow; `is_complete` closed set; duplicate/strictly-increasing per-instrument times enforced (checked, never sorted); one bad row refuses the whole dataset; `HistoricalDatasetManifest` (`samsung_v4_he1_dataset_manifest_v1`, per-file sha256, order/path-independent `dataset_sha256`, completeness status) (:136,573-588,670-679). No trading-calendar checks — gaps are not errors by owner spec [FACT].

### 6.2. Timestamps, ordering, events, strategy invocation

[FACT] `SimulationClock.advance_to(event_time)` is the only time progression; backward advance → `ClockBackwardAdvanceError` (`clock.py:119-145`); no wall clock (AST-tested). The driver builds a global plan: per-instrument streams via H.5 `InMemoryBarSource` (deterministic ids `bar_closed-{seq:06d}-{sha16}`, sequence 1..N, session events disabled by default) merged deterministically with sort key `(event_time, FIGI)` (`event_driver.py:379-462,475`) and protective monotonicity re-check before delivery; singleton batches to the sink; `DeliveryReport` statuses `DELIVERED | STOPPED_CLOCK_ERROR | STOPPED_DELIVERY_ERROR | STOPPED_RUNTIME_REJECTION` (:264-266).

[FACT] Strategy invocation: per event the runtime processes blocks (updating state/trace), then the composition root reads the trace into `DecisionInput` (cursor keyed `(event_id, stream_epoch, state_version_after)`, forward-only per instance) and calls `decide` — BAR_ONLY cadence drops MARKET_DATA_UPDATE events with a journal record (unused in historical mode: the driver emits BAR_CLOSED only).

### 6.3. Are risk checks applied, positions opened, execution/audit invoked?

[FACT] Yes in code order — risk gate every routable signal (`_risk_phase`), orders requested through `process_allowed_decision`, audit ingested per event — but with execution disabled the position/order/fill branches terminate at audit-only `order_not_created` records. `finalize_audit()` (`:976-988`) requires RECONCILED for every observed layer; any non-RECONCILED raises.

### 6.4. Position management across bars; exits; finalization; results

- **Positions across bars**: `advance()` per accepted event is the sole watermark confirmation; with no positions open (disabled execution) advance-confirmations still journal (FLAT views) [FACT].
- **Exits closing positions**: not reachable — no exit computation layer AND no open positions [FACT].
- **Run finalization**: `finalize_audit()` then `HistoricalRunResultsCollector.collect(HistoricalRunSources.from_virtual_integration(integration))` (`results.py:906-1001`) → frozen `HistoricalRunResult` (`historical_run_result_v1`, `result_sha256`) with 9 sections: identity (RunSpec 12 fields + dataset_sha256 + stream_epoch), dataset provenance, event processing, decisions, signals, risk, execution (incl. `order_not_created_by_reason`), positions, profitability [FACT].
- **Determinism**: same inputs → byte-identical result (`test_he4_t05`, HE-P12 D1); prefix-replay invariance (D2); repeated-run collection purity AST-tested [FACT].

### 6.5. What is NOT in the Historical Engine (independent confirmation)

1. **Exit computation + context channels** — GAP-1/2/3 (§4.7, §12).
2. **Trade-level results** — `completed_trades` hardwired `NOT_COLLECTED`; profitability `UNAVAILABLE` when `fills_created==0` (`results.py:244,250,1068`) — **structural**, not incidental [FACT].
3. **Portfolio metrics** — no equity/cash model anywhere (`audit_ledger/ledger.py:925-926` defers `position_accounting_summary` by owner decision OD-13=B; grep `equity` = 0 hits across the execution stack) [FACT].
4. **Research orchestration** — single-run primitives only [FACT].
5. **Streaming** — contracts adapter-agnostic; no adapter [FACT].

### 6.6. The exact last fully working production boundary

**`BAR_CLOSED event → decision → signal → risk verdict → execution-disabled audit record → journals → RECONCILED ledger → run result`** — everything after "risk verdict" that requires a fill or an exit computation is *implemented but disabled or missing*, not broken [FACT]. End-to-end trace (one historical event, actual source path):

```
CSV → HistoricalDataSource.load → HistoricalDataset (+manifest, dataset_sha256)
  → HistoricalEventDriver._build_plan (InMemoryBarSource events; sort (event_time, FIGI))
  → run(): SimulationClock.advance_to → sink((event,))                       # singleton
  → HistoricalExecutionSink.__call__ (singleton check :857; delivery-failure delta check :880)
  → ExecutionCompositionRoot.run([e], mode="interleaved")
      → SequentialEventLoop → EventDispatcher → RuntimeInstance.process_event
      → DecisionInputAdapter.build_input → DecisionEngine.decide → DecisionJournal
      → _window_phase (no outstanding orders → no-op)
      → reader.consume → SignalInterpreter.interpret → SignalRecord
      → _advance_event → vpm.advance (watermark, journaled)
      → _risk_phase → RiskGate.check → RiskVerdict
      → engine.process_allowed_decision → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)
  → observe_layer_records (4 stage journals) → coordinator.deliver (EJ verbatim → RECONCILED)
  → delivered check → return ExecutionEngineResult → driver continues
after last event:
  → DeliveryReport(DELIVERED) → finalize_audit() (5×RECONCILED)
  → HistoricalRunResultsCollector.collect → historical_run_result_v1
```

### 6.7. "VirtualHistoryRunner exists" ≠ "end-to-end backtest exists"

[FACT] The runner is real and executes the full chain — but the chain it executes is decision-only: every position-related outcome in a disabled run is an audit record, not a position. Any claim that "the backtest works" must therefore be qualified: **the pipeline works; the trading cycle (entry→position→exit→closed trade) does not exist yet at runtime level** (missing exit computation; fills disabled by design). This qualification is the single most important honesty boundary for downstream planning.

---

## 7. Shared versus separate engine comparison (Track D)

### 7.1. The four options assessed against the actual code

**Option A — Historical engine reimplements strategy/trading logic separately.** Rejected [PROPOSAL with FACT basis]: the repository's entire correctness model rests on content-addressed identity, transactional state, and journal reconciliation — a second implementation would fork the decision/risk/position semantics, break audit integrity (the ledger verifies `record_sha256` of canonical record shapes; a parallel engine would need its own parallel ledger), and duplicate ~10,000 LOC of already-tested semantics. Deterministic replay guarantees (D1/D2 lineage) would not transfer.

**Option B — Historical engine directly invokes the existing CORE runtime and downstream components.** This is essentially what `historical_engine` already does [FACT: `VirtualIntegrationBuilder.build` wires real `RuntimeManager`, `DecisionEngine`, `DecisionStreamReader`, `SignalInterpreter`, `RiskGate`, `VPM`, `ExecutionEngine`, `AuditLedger`, coordinator with explicit DI, no wrappers, no reimplementation]. It works and is verified. Its weakness: nothing *formalizes* the adapter boundary — the integration module knows about all 9 siblings (acceptable: it is the composition layer), and a future streaming adapter would have to re-derive the assembly from scratch or import the historical package wholesale (wrong direction: streaming must not depend on the CSV layer).

**Option C — Shared semantic core with different adapters.** The canonical contracts (RuntimeEvent, decision pipeline types, VPM/execution/audit contracts) are already adapter-blind [FACT: import scan — no H.6/H7.x/virtual_* module imports a data-source module; `ExecutionCompositionRoot` consumes only canonical types]. Adapters needed: event production (exists: dataset + bar source + driver), historical clock (exists), future streaming adapter (missing), context provisioning per HE-P15 §6.3 variants [SPEC]. Option C requires no contract changes — it formalizes what exists.

**Option D — Hybrid.** In effect C with the observation that Option B's *assembly* logic is reusable and should be factored so that both adapters compose the same stack from the same parts [PROPOSAL: extract the builder's stack-wiring into a shared composition module over time; NOT required before the exit-family work; do not refactor protected files].

### 7.2. Option scoring (evidence-anchored)

| Criterion | A (duplicate) | B (direct) | C (shared+adapters) |
|---|---|---|---|
| Code duplication | catastrophic (full semantic fork) | none | none |
| Semantic drift risk | extreme | low (single path) | low (single path; parity gate for adapters) |
| Determinism | must be re-proven | proven | proven; adapter must deliver canonical stream |
| Testability | double suites | proven | proven; parity tests added (T-2) |
| Historical replay | n/a | proven | proven |
| Streaming compatibility | none | assembly coupled to historical pkg | designed-in |
| Runtime state mgmt | forked | single | single |
| Position lifecycle | forked (second PnL owner — forbidden) | single (VPM) | single (VPM) |
| Execution pricing | forked | single | single |
| Audit integrity | broken (two ledgers) | single chain | single chain |
| Failure recovery | forked | proven | proven |
| Performance | n/a | in-memory OK for research scale | same |
| Complexity | high | lowest today | low (formalization only) |
| Protected contract impact | none (new island) | none | none (adapters are new modules) |
| Long-term maintenance | worst | medium (implicit boundary) | best (explicit boundary) |

### 7.3. Recommendation

**Option C (shared semantic core + per-environment adapters), reached independently from import-scan and composition-root evidence — which converges with the master report's direction.** Non-negotiable invariants preserved [PROPOSAL→constraint]: one authoritative strategy semantic path (H.2+H.3), one decision path (H.6–H7.2.5), one risk path (H7.2.5), one position/PnL owner (H7.3 VPM), virtual-only execution (OD-9), no duplicated accounting, no strategy-specific hidden behavior in any adapter (adapters normalize events; they never compute strategy semantics).

---

## 8. Complete virtual position lifecycle (Track E)

### 8.1. Lifecycle map (implementation vs future)

| Stage | Status | Owner/mechanism | Evidence |
|---|---|---|---|
| Entry signal | Implemented | H7.1 SignalRecord (ENTRY_SIGNAL) | policy.py:16-26 [FACT] |
| Risk approval | Implemented | RiskGate entry groups, fail-closed; verdict.allowed required downstream | gate.py:294,495 [FACT] |
| Order intent | Implemented, gated | VirtualOrder via process_allowed_decision; disabled → audit-only record | engine.py:469-508 [FACT] |
| Virtual fill | Implemented, gated | VirtualFill exact quantity (ED-5); next-bar-open price, no rounding; window gate before advance | engine/pricing [FACT] |
| Position creation | Implemented (unreachable disabled) | `vpm.apply` sole write point; pair binding 12 fields; dedup (epoch, decision_sha256); FSM OPENED | manager.py:594 [FACT] |
| Position identity | Implemented | `position_id = canonical_sha256({rid, run, instrument, definition, profile, epoch, position_seq})` — 28-field VirtualPosition | model.py:148-180 [FACT] |
| Initial state | Implemented | opened_qty, avg_entry_price (ExecutionPrice), accrued_entry_fee=entry_fee, realized_pnl=0, opened_event_anchor (event_time=None preserved, E-77/V-9=B) | state_machine.py:193-218 [FACT] |
| Position updates | Implemented | advance() sole confirmation; watermark gap detection suspends layer | manager.py:458 [FACT] |
| Execution price ownership | Implemented | ExecutionPrice basis OWNER_EXPLICIT only; mark→execution substitution structurally impossible; causality validated in VPM (6 rejection classes) | pricing.py [FACT] |
| Stop/target/exit handling | **Missing** | exit computation blocks + PositionContext/HistoricalContext + ExitResult adapter [MISSING]; decision-layer exit gate implemented | §4.7 |
| Position closure | Implemented | CLOSED transition requires remaining_qty==0; full remaining quantity via EXIT_REMAINING_POSITION; realized PnL exactly once at close: `gross = (execution_price − avg_entry_price) × opened_qty × sign`; `realized_delta = gross − accrued_entry_fee − exit_fee` | state_machine.py [FACT] |
| Journal writes | Implemented | PositionJournal 7 kinds, append-only, RESET never clears | journal.py [FACT] |
| Audit reconciliation | Implemented | 6-layer hash chain; RECONCILED-only; finalize gate | ledger.py [FACT] |
| Historical results (trades) | **Missing** | completed_trades NOT_COLLECTED; trade records absent | results.py [FACT] |

### 8.2. What a complete full-trade historical cycle requires

1. Execution enabled (OD-9) OR a research decision to open positions through the existing fill path — without it, no position ever exists [FACT].
2. At least one executable exit block, which requires: PositionContext channel (OD-2b), ratified ExitResult bool semantics (OD-2), for stateful blocks the stateful format + restore policy (OD-10), and per-block parameter semantics (OD-3/4/5/6) [SPEC HE-P15].
3. `time_exit` additionally requires the closed-bar progression carrier (FR-1 — FUTURE CONTRACT REQUIREMENT; counting conventions OD-3; §6.8.2 bans sequence-difference derivation) [SPEC].
4. Trade-result extraction (TC-5) to turn CLOSED transitions + fills into per-trade records [MISSING].

### 8.3. Boundaries that must NOT be crossed

- VPM remains the authoritative position lifecycle and PnL owner — no second accounting implementation [FACT doctrine; PROPOSAL: trade records transport PnL verbatim, never recompute].
- Virtual execution contracts are not bypassed: strategy output never reaches VPM except through signal→risk→order→fill→apply [FACT structure].
- No shortcut from strategy output to a closed trade [PROPOSAL: rejected by construction — 3+ interfaces between computation and VPM].
- Partial close remains blocked by OD-7 and protected PD-5/ED-5 (FSM has no partial transitions; fill quantity == order quantity; `UNSUPPORTED_OPERATION` unreachable through apply v1) [FACT].
- Exit Family implementation remains governed by HE-P15 v1.1 and the owner-decision process [SPEC].

---

## 9. Strategy research readiness (Track F)

### 9.1. Identity and provenance audit

| Readiness item | Status | Evidence |
|---|---|---|
| Strategy definition identity | READY | definition_sha256, canonical JSON, immutability [FACT] |
| Profile identity | READY | profile_id/version/hash [FACT] |
| Parameter identity | READY | dot-names; values only in profiles; A/B runs differ exactly in {profile_hash, config_hash} (HE-P12 P5) [FACT] |
| Strategy versioning | READY | strategy_version + schema_version [FACT] |
| Run identity | READY | RunSpec 12 fields + run_spec_sha256 + RunIdentity(AL-1) [FACT] |
| Dataset identity | READY | dataset_sha256 (per-file sha256, order-independent) [FACT] |
| Instrument identity | READY | FIGI regex + 1:1 directory, no derivation [FACT] |
| Time-range identity | PARTIAL | declared interval in manifest; no explicit "research window" contract beyond the dataset itself [FACT] |
| Data completeness | READY | is_complete closed set; completeness_field_status in manifest [FACT] |
| Warm-up periods | **MISSING** | min_history_candles declared in definitions but no warm-up enforcement in the historical pipeline; HistoricalContext (future) has INSUFFICIENT_HISTORY semantics [SPEC] [MISSING] |
| Deterministic event ordering | READY | plan sort + merge + re-check [FACT] |
| Entry/exit traceability | PARTIAL | decisions/signals/verdicts fully traced; exit *computation* provenance will arrive with ExitResult payload (ATD-6 event_binding) [SPEC] |
| Position and trade extraction | **MISSING** | completed_trades NOT_COLLECTED [FACT] |
| Metrics | **MISSING** | profitability UNAVAILABLE/NOT_COLLECTED; no equity model [FACT] |
| Run comparison | **MISSING** | documented procedure only (compare sections; sha equality only for same-identity repeats) [FACT] |
| Experiment persistence | **MISSING** | no run store; H.2 write_document_once primitives exist as carriers [FACT] |
| Reproducibility | READY | byte-identical repeats; prefix invariance; content-addressed identity [FACT] |
| Train/eval leakage controls | **MISSING** | no leakage-prevention mechanism (by design out of current scope) — must be a research-orchestrator contract [MISSING→PROPOSAL] |
| Lookahead bias | CONTAINED today | sequence/window invariants; price causality; provider reads frozen N-1 state [FACT]; future HistoricalContext invariant `sequence ≤ current` [SPEC] |
| Survivorship/data-selection risks | NOT_VERIFIED | no universe-selection layer exists; dataset is owner-passed files [FACT] |
| Transaction cost/slippage modeling | PARTIAL | fees mandatory-explicit in VPM policy (missing ≠ 0, PD-8); slippage model absent [MISSING]; price = next-bar open, no rounding (PD-7) [FACT] |
| Price/fill assumptions | DOCUMENTED | full fill only (ED-5); next-bar-open basis; window-before-advance; no fabricated OHLC [FACT] |
| Failed-run handling | PARTIAL | fail-closed stop statuses; no failed-run record persistence yet [PROPOSAL: orchestrator must persist failed-run records] |

### 9.2. Staged research-readiness checklist (what must exist before fair comparison)

**R-0 — Regression floor** (now): executable per-package regression runner; green baseline statement bound to a commit [PROPOSAL].
**R-1 — Identity & data integrity** (now/parallel): dataset manifests; identity A/B proof; determinism/replay proofs — ALREADY green [FACT], keep as per-stage gates.
**R-2 — Trade existence**: ≥1 exit path end-to-end (OD-2/2b/10 ratified; PositionContext; first block; execution still disabled in HE-3 configuration unless owner opens a virtual-only enablement lane for research — owner decision required on how fills may exist in research runs, since today enablement is OD-9 and research runs are hard-disabled) [PROPOSAL: flag as the central owner question of research readiness — see §17].
**R-3 — Trade results & metrics**: TC-5 trade records from RECONCILED journals (verbatim PnL); TC-6 metrics (technical formulas; owner-gated definitions for exposure/turnover/return-base); reconciliation assertion (Σ trade PnL == position accounting totals) [PROPOSAL].
**R-4 — Run store & comparator**: write-once persistence of result documents; section-wise comparison with identity equality enforcement [PROPOSAL].
**R-5 — Research orchestrator**: multi-run experiments; failed-run records; experiment identity = run ids + comparison spec hash [PROPOSAL].
**R-6 — Leakage controls**: explicit train/evaluation window contract; no metric computed across the boundary; documented data-selection policy [PROPOSAL; owner visibility].
**No profitability claims** in any stage — the task and repo doctrine forbid claims without valid historical experiment evidence [FACT constraint].

---

## 10. Historical/streaming compatibility (Track G)

### 10.1. Shared (must remain single-owner)

[FACT] `RuntimeEvent` 5-type model + payload schemas + identity triple `(stream_epoch, sequence_number, event_id)`; BAR_CLOSED semantics (bar payload, closed bars); MARKET_DATA_UPDATE semantics (price; BAR_ONLY cadence filter exists at H.6); decision pipeline contracts; VPM/execution/audit contracts; HE-P15 §6.2–6.5 Exit Family contracts [SPEC]. PositionContext/HistoricalContext (future) shared by both adapters [SPEC §6.7].

### 10.2. Adapter-specific (must remain separate)

Event production (CSV dataset vs feed normalization incl. epoch management on reconnect, late-data policy — protocol rejects `OutOfOrderEvent`, so the adapter must pre-normalize or drop with typed notice); historical-context provisioning (dataset window variant A vs rolling variant C — same contract, different providers); transport (singleton batches vs streaming producer); durability wiring (H7.6 Windows-only; glue watermark explicitly restart-not-promised in memory); timing (SimulationClock vs feed clock implementing the same `advance_to` discipline); execution authorization (OD-9 covers both modes) [FACT/SPEC].

### 10.3. Sequence rules respected

[FACT] The corrected HE-P15 rule is honored in code and contracts: nothing equates `sequence_number` to a bar index; `bars_in_position` is not stored or derived anywhere; the closed-bar progression carrier is FR-1 FUTURE CONTRACT REQUIREMENT with variant-3 recommendation (stateful counter incremented ONLY by accepted qualifying BAR_CLOSED), counting conventions = OD-3. This audit does not resolve OD-3 [FACT: spec §6.8; no counter code exists — grep confirms].

### 10.4. Parity requirement

[SPEC HE-P15 §6.7] "ExitBlock не знает происхождения событий; одинаковое событие + контексты → одинаковый результат." Parity gate for the future streaming adapter: identical normalized streams → identical DC-1/DC-5/DC-6 streams, identical VPM transitions, identical audit digests (modulo processing_timestamp), identical result documents [PROPOSAL: test T-2, §15]. Run identity vs streaming session identity: RunSpec binds a *run*; a streaming session spans runs/epochs — session identity must be adapter-local, never merged into RunSpec identity [PROPOSAL].

---

## 11. Safety audit (Track H)

### 11.1. Execution-disabled mechanisms (verified)

| Layer | Mechanism | Evidence |
|---|---|---|
| 1 | `EXECUTION_DISABLED = True` module constant — "не настройка" | virtual_integration.py:160; guards :352, sink :844-846, runner :938-940 [FACT] |
| 2 | `VirtualRunConfig` has NO `execution_enabled` field — request structurally inexpressible | :206-211 docstring [FACT] |
| 3 | `ExecutionConfig.execution_enabled: bool = False` default; gate first-class in the guard ladder; refusal = audit-only `order_not_created(EXECUTION_NOT_PERMITTED)` | models.py:77; engine.py:497-508 [FACT] |
| 4 | Post-build assertion `execution_config.execution_enabled is not False → error` | virtual_integration.py:631-634 [FACT] |
| 5 | Results layer documents enabled-mode records but collection purity is test-pinned: `"execution_enabled=True" not in source_text` of results.py | test_he4_results.py:1095 [FACT] |

**Can the historical runner enable real execution?** NO [FACT]: the runner constructs the engine from a hard-wired disabled `ExecutionConfig` and re-checks in sink/runner constructors; no code path from historical run configuration to a live/broker API exists (§11.2). Execution authorization remains a separate owner-controlled act (OD-9) [FACT doctrine].

### 11.2. Network/broker isolation

[FACT] Grep of all 12 production packages for network/broker imports (`socket, ssl, requests, urllib, http, ftplib, smtplib, websocket, aiohttp, ccxt, grpc, tinkoff, t_tech`): **zero occurrences** in production code (candidate/ excluded as the frozen legacy zone by design — the broker imports there are the documented legacy boundary). Per-package AST import-allowlist security tests exist (e.g., `historical_engine/tests/test_safety.py`, `test_event_driver_safety.py`, `test_j_errors_safety.py`; analogous suites in sibling packages) [FACT].

### 11.3. Legacy candidate boundary

[FACT] `candidate/` is imported by nothing as a package; the only contact is the H.2 compat bridge loading `candidate/strategy_api.py` **by file path with pinned SHA-256** (`stage_a_bridge.py:52,93`). `README_CORE_BASELINE.md:55` bans FORCE_TRADE; the only occurrence is frozen `candidate/config.py:76` — a documented frozen snapshot contradiction, not core behavior. No path from historical run configuration to candidate execution exists [FACT].

### 11.4. Wall clock, randomness, silent substitution

[FACT] No `datetime.now`/`time.time`/`utcnow` in production packages except the single sanctioned `metadata_now_utc` (H.5 RunSpec metadata, excluded from identity; `run_registry.py:407-417`). Fail-closed everywhere: absence is a typed status (`None`/`NOT_COLLECTED`/`UNAVAILABLE`/`INDETERMINATE`), never zero-substitution [FACT].

### 11.5. Safety confirmations required by the task

- Historical research does not require broker connectivity — CONFIRMED [FACT].
- The historical runner cannot enable real execution — CONFIRMED [FACT].
- Strategy evaluation does not create live orders — CONFIRMED (virtual orders only, disabled by default) [FACT].
- Virtual orders/fills remain internal research objects — CONFIRMED [FACT].
- Execution authorization remains a separate owner-controlled act — CONFIRMED (OD-9) [FACT].

**Concerns to report (no code change proposed here):** (1) `virtual_execution` can be constructed directly with `execution_enabled=True` in *tests* (he4/hep12 tests do construct enabled engines as fixtures) — production research assemblies cannot, but any future research tool must route through the HE-3 assembly, not construct engines ad hoc [FACT observation; PROPOSAL: orchestrator contract must forbid direct engine construction]. (2) `durable_persistence` is Windows/NTFS-only with owner-held blockers — irrelevant to in-memory research runs today [FACT]. (3) No CI — regression protocol is manual [FACT].

---

## 12. Gap analysis and target architecture

### 12.1. Gap matrix

Severity: BLOCKER (blocks the next mandated stage) / CRITICAL (blocks a gate) / HIGH / MEDIUM / LOW. IDs are this report's (TE-xx); overlap with the master roadmap's G-xx is noted in §16.

| ID | Component | Current state (evidence) | Required target state | Missing contract/component | Dependencies | Protected-file implications | Test requirements | Risk | Stage | Owner decision |
|---|---|---|---|---|---|---|---|---|---|---|
| TE-01 | Exit block executors | 7 SPECIFIED catalog entries; 0 executors (catalog JSON; blocks.py:161 ban) | executable exit blocks per ratified contracts | BlockExecutor per block + `implementation_ref` | TE-02, TE-03, TE-05, OD-1…OD-7 | none (new modules; promote via public API) | per-block matrices (HE-P15 §7) | false exits → wrong research | Stage G/H | YES (OD-2/3/4/5/6/7) |
| TE-02 | Position context channel | `BlockExecutionContext` has no position fields (blocks.py:62-70) | PositionContext envelope + provider over VPM read-only API | TC-1 module (ATD-2 envelope) | OD-2b, OD-11 default | none | frozen/sha/anchor/FLAT=None tests | stale context → wrong exits | Stage B/C | YES (OD-2b) |
| TE-03 | Closed-bar history channel | `candles_ohlcv_closed` dead metadata (0 consumers) | HistoricalContext provider (closed bars only, `sequence ≤ current`) | TC-2 module (ATD-4) | OD-4 | none | window/INSUFFICIENT_HISTORY/dual-count tests | lookahead bias | Stage B/D | YES (OD-4) |
| TE-04 | Closed-bar progression carrier | absent; §6.8.2 bans sequence-difference; FR-1 FUTURE CONTRACT REQUIREMENT | stateful BAR_CLOSED-only counter (variant-3 recommendation) | ATD-5 carrier | OD-3 (conventions), OD-10 | none | non-bar-does-not-count; duplicate-no-double-count; replay | premature time_exit | Stage B/C/E | YES (OD-3 + scope) |
| TE-05 | ExitResult + bool adapter | evaluator bool-only; decl outputs unmapped (logic_evaluator.py:419-432) | ExitResult envelope (ATD-6) + adapter with ratified bool rules; BLOCKED_EVALUATION until OD-1 | TC-4 module | OD-2, OD-1 | none (decision layer untouched) | T6-style semantics on real evaluator | false/lost exits | Stage F | YES (OD-2, OD-1) |
| TE-06 | Stateful block format infra | runtime mechanics exist+tested; no production stateful block precedent; catalog `stateful:false` | state document format (ATD-5) + catalog entry versions | TC-3 module | OD-10 | none (state.py untouched) | T5-style identity/version/restore/replay/corruption | state leakage | Stage E | YES (OD-10) |
| TE-07 | Partial close | designed-out (PD-5/ED-5 protected; UNSUPPORTED unreachable) | separate owner TZ: FSM status, partial fill, quantity_basis, avg-price, chain idempotency, glue multi-transition | separate contracts | OD-7 | **YES — touches protected contracts** | full behavioral matrix after TZ | highest-risk change | separate task | YES (OD-7, hard) |
| TE-08 | Trade-level results | completed_trades NOT_COLLECTED (results.py) | TradeResult records from RECONCILED journals; PnL verbatim | TC-5 | none (execution-disabled-safe to build) | none | join/reconciliation/PnL-verbatim tests | double counting | Stage D′ | NO |
| TE-09 | Portfolio metrics | profitability UNAVAILABLE/NOT_COLLECTED; no equity model (ledger.py:925-926) | MetricsEngine over result+trade documents | TC-6 | TE-08 | none | formula tests on frozen fixtures; reconciliation-vs-accounting assertion | wrong comparisons | Stage D′ | PARTIAL (definitions) |
| TE-10 | Run store + comparator | absent; documented procedure only | write-once persistence + section diff | TC-7 | none | none | identity-equality/compatibility checks | lost provenance | Stage D′/E′ | NO |
| TE-11 | Research orchestrator | single-run runner only | multi-run experiments, failed-run records, experiment persistence | new package | TE-08..TE-10 | none | orchestration/failure-record tests | silent experiment loss | Stage E′ | NO |
| TE-12 | Regression tooling | no CI; per-package invocation manual | executable regression runner script | scripts only | none | none | runner self-test | regression erosion | T-0 (now) | NO |
| TE-13 | Streaming adapter | absent | Gate F adapter + parity suites | new module | TE-01..TE-05 done | none | T-2 parity suites | semantic divergence | Gate F | NO (technical) |
| TE-14 | Stale metadata | `__stage__="HE-1"` vs conftest pin (K5/R13 trap) | refresh in authorized micro-stage | docs only | none | conftest pin must move in same stage | conftest self-check | session breakage | T-0 | owner-visible |
| TE-15 | Warm-up/leakage contracts | absent | research-window + warm-up contracts | orchestrator contracts | TE-11 | none | window-boundary tests | invalid comparisons | Stage E′/F-era | YES (policy) |

### 12.2. Target architecture (one coherent blueprint)

```
                    ┌──────────────────── Accepted protected basis ────────────────────┐
                    │  H.2 contracts (definitions/profiles/passports/catalog/validators)│
                    │  H.3 runtime (RuntimeEvent/Instance/State/Blocks/Lifecycle)       │
                    └──────────────┬───────────────────────────────────────────────────┘
                                   ▼
        H.5 runtime_orchestration (RunSpec/Dispatcher/SequentialEventLoop/merge/BarSource)
                                   ▼
   Decision pipeline: H.6 decision_engine → H7.0 decision_stream → H7.1 signal_interpretation
                                   ▼
                     H7.2.5 risk_gate (entry groups; exit integrity-only)
                                   ▼
        H7.3 virtual_position (VPM — sole position/PnL owner) ⇄ H7.5 virtual_execution
                                   ▼
              execution_audit_glue → H7.4 audit_ledger (6-layer hash chain)
                                   ▼
   historical_engine: data_source → clock → event_driver → virtual_integration (assembly)
                      → results collector (HE-4) ── NEW: trade results TC-5, metrics TC-6
                                   ▼
              NEW research_orchestration: Backtest orchestrator (TC-7) → run store/comparator
  SIDE-ENTRY (new modules, no layer insertion):
      Exit Family per HE-P15 §6: PositionContext provider (TC-1) ─┐
                                  HistoricalContext provider (TC-2) ─┤→ Exit blocks →
                                  stateful format (TC-3) ─┘          ExitResult+adapter (TC-4)
                                          → existing bool path (ExitLogicEvaluator, unchanged)
  FUTURE: streaming adapter (Gate F) → same RuntimeEvent contracts → same composition root
```

Dependency direction and prohibitions [PROPOSAL, consistent with verified imports]: adapters → canonical contracts (never the reverse); Exit Family modules depend on H.3 contracts + VPM **read-only** API + H.2 canonical primitives, never on decision_engine internals; results/metrics import historical_engine public APIs only; orchestrator imports results/metrics/runner public APIs only; streaming adapter imports H.5/H.3 public APIs only. **No circular dependencies** — the Exit Family is a side-entry into block computation; the disclosed cross-event dataflow cycle (position→exit→decision→execution→position) is broken at event level by the frozen-commit rule (blocks read confirmed N-1 state only) [FACT mechanism; PROPOSAL layout].

Component responsibilities (strategy definition/config = owner data; runtime = H.3; adapters = per-environment; decision pipeline = H.6–H7.2.5; risk = H7.2.5; position = H7.3; execution = H7.5; Exit Family = new TC-1..4 modules; journals/audit = packages + H7.4; trade results/metrics = results layer v2; run store = research_orchestration; orchestrator = research_orchestration; streaming adapter = future module) [PROPOSAL].

---

## 13. Implementation roadmap

### 13.1. Stage table (dependency-correct; reconciled with the master roadmap §16 — see §16.2)

| Stage | Objective | Deliverables | Source areas | New modules | Protected areas | Entry criteria | Depends on | Test matrix | Acceptance | Rollback | Parallel? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **T-0** | regression floor | runner script + self-test; optional doc refresh (TE-14) | scripts/, docs | `scripts/run_regression.py` (or equivalent) | none | none | — | runner integrity; unchanged suites | one command reproduces commit-bound counts (2053+1 at baseline) | delete script | YES — with everything |
| **A-0** | owner ratification | OD-2/OD-2b/OD-10 ratified; OD-1/3/4/5/6/7 scheduled | owner docs | decision documents | none | none | — | T1 registry consistency | ratification recorded | reversible doc | NO — sequential |
| **B (HE-P16)** | shared contract layer | TC-1..TC-4 modules + unit tests (incl. FR-1 carrier format) | new package or historical_engine subpackage | position_context, historical_context, stateful_format, exit_result | none | Gate A | A-0 | frozen+sha; JSON-safety; fail-closed; version gates | Gate A2 (acceptance AFTER implementation) | delete new modules | NO |
| **C** | position context infra | provider + wiring glue file | new module | provider | VPM read-only API only | Gate A2 | B | anchor/stale/FLAT tests | provider suite green | delete module | pairwise with D/E |
| **D** | historical context infra | provider variant A (+C option) | new module | provider | none | Gate A2 | B | window/invariants/INSUFFICIENT_HISTORY | provider suite green | delete module | pairwise |
| **E** | stateful infra | ATD-5 library + FR-1 carrier + FR-4 guarantees | new module | state lib | state.py untouched | Gate A2 | B | T5-style suites; carrier boundary tests | suites green | delete module | pairwise |
| **F** | ExitResult adapter wiring | adapter in block_outputs preparation; OD-2 rules as constants; OD-1 default BLOCKED_EVALUATION | wiring glue (new file) | adapter | decision layer untouched | C (for context inputs) | C+E | T6 semantics on real evaluator; BLOCKED scenarios | suite green | remove wiring | sequential with G (shared boundary) |
| **G** | first exit block `time_exit` | executor + promote + NON-TRADING fixture definition + matrix | historical_engine (or exit package) | block executor | none | F + OD-3 | F | full B-7 matrix incl. non-bar/duplicate/replay; end-to-end exit→no-order→audit RECONCILED | end-to-end green | block not registered | NO |
| **H** | remaining blocks | initial_stop → fixed_target → atr_stop → trailing_stop → break_even; partial_close ONLY after OD-7 TZ | same | executors | none | G + per-block ODs | G | per-block matrices | matrices green | not registered | sequential inside family |
| **D′** | results & metrics | TC-5 trades; TC-6 metrics; run store; comparator | historical_engine/results v2; new modules | trade/metrics/store/compare | none | none (buildable now) | — | join/reconciliation; formula tests; byte-identity of repeats | Gate D suites | delete modules | YES — parallel with G/H |
| **I** | integration harness | fixture strategies over ratified blocks; HE-P12-style harness extensions | historical_engine/tests | harness | none | G+H subset | G,H | full-path RECONCILED; zero orders while disabled | harness accepted | remove tests | after G/H subset |
| **E′** | research orchestrator | multi-run experiments; failed-run records; comparisons | new package | orchestrator | none | D′ + G/H subset | D′,I | orchestration/failure/comparison tests | Gate E | delete package | after D′ |
| **J (Gate F)** | streaming adapter | adapter + parity suites; durability decision separate | new module | adapter | none | C..H stable | all above | T-2 parity | parity green | delete module | last |

### 13.2. Dependency classification (task requirement)

- **Can start now:** T-0 (runner, doc refresh); D′ contract design (TC-5/6/7 schemas are execution-disabled-safe); documentation of adapter boundaries.
- **Blocked by OD-2 / OD-2b / OD-10:** Stage B (contract layer), hence C/D/E/F/G/H.
- **Blocked by OD-1 / OD-3 / OD-4 / OD-5 / OD-6 / OD-7:** individual exit blocks (OD-1 price-based; OD-3 time_exit conventions + all parameter values; OD-4 atr/trailing; OD-5 trailing; OD-6 break_even; OD-7 partial_close hard-blocked).
- **Independent of Exit Family:** T-0; trade results/metrics/run store implementation (usable with harness-level transitions even before real exits); orchestrator scaffolding.
- **Must wait for actual end-to-end entry/exit behavior:** metrics *validation* on real trades; leakage/window policies validated against real cycles; any research comparison of strategies with exits.
- No stage's entry criteria depend on its own outputs; no circular stage dependencies [PROPOSAL verified by inspection].

---

## 14. Parallel work analysis

| Workstream | Exact scope | Baseline | Output file(s) | Dependencies | Why independent | Must not touch | Integration later |
|---|---|---|---|---|---|---|---|
| W1 regression runner | script invoking 12 packages, summary JSON, self-test | any current HEAD | `scripts/run_regression.py` | none | pure tooling; no package imports | production code, tests, docs | adopted by every later stage's gate |
| W2 trade-result contract design | TC-5 schema + extraction spec (documentation) | current HEAD | design doc (new) | none | consumes only public journal contracts already shipped | protected contracts, code | implemented in D′ after ratification of its schema |
| W3 metrics formula catalog | TC-6 formula definitions + edge cases (documentation) | current HEAD | design doc (new) | none | pure math definitions on frozen fixtures | code | implemented in D′ |
| W4 streaming adapter contract survey | T-2 parity test design + adapter interface sketch (documentation) | current HEAD | design doc (new) | none | contracts already adapter-agnostic | code | consumed at Gate F |
| W5 stale-metadata refresh plan | exact file list + conftest pin move plan (documentation) | current HEAD | plan doc (new) | none | doc-only; owner-visible | the pinned files themselves (until authorized micro-stage) | executed as T-0 adjunct |

Not parallelizable: anything writing exit-family code (needs A-0 ratification first); two tasks modifying the same contracts simultaneously (e.g., F and G share the block_outputs boundary → sequential) [PROPOSAL].

---

## 15. Acceptance test plan (future; none of these exist yet unless noted)

| Proposed test | Component | Fixture | Expected result | Failure condition | Level | Proves |
|---|---|---|---|---|---|---|
| test_tc1_position_context_frozen_sha | PositionContext (TC-1) | frozen VPM view + anchor | envelope frozen; sha self-verifies; tamper → typed error | mutation accepted | unit | future requirement |
| test_tc1_provider_stale_anchor_rejected | provider (Stage C) | N-1 state, mismatched anchor | INVALID_CONTEXT | stale context accepted | unit | future requirement |
| test_tc2_window_sequence_invariant | HistoricalContext (TC-2) | bars + interleaved non-bar events | window contains only closed bars ≤ current; current event never duplicated | future bar in window; duplication | unit | future requirement (lookahead) |
| test_tc2_insufficient_history_fail_closed | provider | short history | typed INSUFFICIENT_HISTORY, never partial window | silent truncation | unit | future requirement |
| test_tc3_state_identity_restore | stateful format (TC-3) | state doc v1 | foreign identity rejected; version mismatch typed; corruption never silent | restore accepted | unit | future requirement |
| test_tc4_adapter_bool_semantics | ExitResultAdapter (Stage F) | ExitResult variants × OD-2 rules | ratified bool mapping only; non-bool → EXIT_TYPE_MISMATCH preserved | unmapped value fires | contract | future requirement (decision-layer path itself is production) |
| test_tc4_blocked_evaluation_default | adapter | ambiguous intrabar bar | BLOCKED_EVALUATION until OD-1 | arbitrary exit fired | contract | future requirement |
| test_exit_block_matrix_<block> | each exit block | NON-TRADING fixtures | per-block matrix (HE-P15 §7) | any matrix case fails | unit+integration | future requirement |
| test_e2e_exit_to_audit_reconciled | full path | fixture definition with ratified block | EXIT_SIGNAL → (no order, disabled) → RECONCILED×5 → result contains exit decision | audit mismatch | end-to-end | future requirement |
| test_trade_results_pnl_verbatim | TC-5 | harness transitions with fills | trade record PnL == CLOSED transition delta bit-exact | recomputed PnL differs | integration | future requirement |
| test_metrics_reconcile_accounting | TC-6 | frozen result docs | Σ trade deltas == position totals; zero-delta → BREAKEVEN bucket | mismatch | unit | future requirement |
| test_run_store_write_once | TC-7 | result doc | second put rejected; identity equality for same-identity repeats | overwrite accepted | unit | future requirement |
| test_failed_run_record | orchestrator | injected stop | failed run persisted with stop reason, never silently dropped | record missing | integration | future requirement |
| test_parity_identical_streams | streaming adapter (Gate F) | same normalized events via both adapters | identical DC/verdicts/transitions/digests (modulo processing_timestamp) | divergence | end-to-end | future requirement |
| test_regression_runner_reproduces_counts | runner | current tree | commit-bound counts reproduced | count drift | tooling | future (tool) |
| Existing byte-identity suite (D1/t05/D2) | results/runtime | — | byte-identical repeats; prefix invariance | drift | integration | **current production behavior** [FACT] |
| Existing execution-disabled triple proof | HE-3 assembly | — | no orders/fills; audit-only records | any enablement path | integration+AST | **current production behavior** [FACT] |
| Existing AST import allowlists | all packages | — | no network/broker imports | new import | AST | **current production behavior** [FACT] |

Fixture-only behavior is never cited as production evidence; doc-parsing tests (HE-P15 T-suite) verify documentation consistency, not runtime behavior [FACT].

---

## 16. Reconciliation with the master roadmap

### 16.1. Where this audit independently agrees

[FACT-verified agreement] Package inventory and dependency direction; the 31-entry catalog with 7 SPECIFIED exit blocks; the SPECIFIED-only execution ban (blocks.py:161); `BlockExecutionContext` field set (GAP-1); the `candles_ohlcv_closed` dead-metadata finding (GAP-2); the three-layer execution disable; `vpm.apply` reachable only via the fill path; `completed_trades` NOT_COLLECTED; no equity model anywhere; the deterministic-merge mechanics; `metadata_now_utc` as the single wall-clock point; the candidate/ frozen boundary; the "decision-only" nature of current historical runs; the Option-C architecture direction; Stage A → B sequencing with the Gate A/Stage B cycle corrected (master §2.5.6).

### 16.2. Where this audit adds or refines

1. **Exit-fixture nuance** [FACT]: the H.3 fixture catalog contains only 3 entry_confirmation executors — even *fixture-level* exit blocks do not exist in any accepted catalog; exit-path proofs at runtime level are exclusively test-injected. The master report states GAP-1..GAP-8 but does not state this fixture-catalog composition explicitly.
2. **Per-event protocol precision** [FACT]: this audit traces `_walk_event` step order (decide → window-fill → reader/interpret → advance → risk/order) and pinpoints `vpm.apply` at composition.py:607 under APPLY_OBLIGATION — the precise structural reason positions cannot exist in disabled runs.
3. **Research readiness as a staged checklist** (§9.2 R-0..R-6), including the train/evaluation leakage contract and warm-up enforcement as explicit gaps (TE-15) — beyond the master report's gap set.
4. **Owner question surfaced** (§17 item 4): research runs need fills to have trades, but the only sanctioned enablement path is OD-9 ("исполнение"), which the master report treats as out of scope; research-readiness therefore requires an owner clarification of the sanctioned mode for virtual fills in research runs (e.g., research-scoped enablement lane vs accepting decision-only comparison until then).
5. **Baseline currency** [FACT]: this audit's baseline `7ee53947` includes the master report's own correction revision; the HE-P15 state audited here is v1.1 (CORRECTION-01) — the master report's §2.5.8 "current revision" column is independently confirmed by this audit's regression execution (2053+1).

### 16.3. Divergences

None found. No statement of the master report contradicted by source evidence at this baseline; minor line-number drift where the master report cites baseline-`83ae9fa` line numbers vs current files (both correct for their respective revisions; this report's references are verified at `7ee53947`).

---

## 17. Unresolved owner decisions

This audit resolves none of them. Statuses per the HE-P15 v1.1 register and repository state at `7ee53947`:

| ID | Subject | Blocks | Status |
|---|---|---|---|
| OD-1 | IntrabarPolicy / simultaneous price-exit order | all price-based exit blocks (TE-01/05) | UNRESOLVED (default BLOCKED_EVALUATION until ratified) |
| OD-2 | ExitResult form & bool semantics | TE-05, all exit blocks | UNRESOLVED |
| OD-2b | PositionContext channel | TE-02, 6-7 of 7 blocks | UNRESOLVED |
| OD-3 | Numeric parameters + fixed_target disable representation + closed-bar counting conventions | TE-01/04; time_exit | UNRESOLVED (entry-bar/count-start/boundary/session questions enumerated in spec §6.8.5) |
| OD-4 | ATR convention, availability period, price anchor | atr_stop/trailing_stop | UNRESOLVED |
| OD-5 | Trailing algorithm | trailing_stop | UNRESOLVED |
| OD-6 | Break-even R definition/fees/one-shot | break_even | UNRESOLVED |
| OD-7 | Partial close contracts | TE-07 | UNRESOLVED (hard blocker; protected PD-5/ED-5) |
| OD-8 | First research strategy scope | Stage G/H sequencing | UNRESOLVED |
| OD-9 | Execution authorization | any fills ever | UNRESOLVED (roadmap assumes OFF) |
| OD-10 | Stateful restore policies | TE-06 | UNRESOLVED |
| OD-11 (PROPOSED) | PositionContext freshness default | Stage C | PROPOSED (default (a) exact equality) |
| OD-12 (PROPOSED) | IntrabarPolicy contract form | Stage F | PROPOSED (technical) |
| OD-13 (PROPOSED) | Entry-time availability for streaming | Gate F metrics | PROPOSED |
| OD-L1 | Ledger accounting summary (H7.4 OD-13=B deferral) | metrics reconciliation | UNRESOLVED |
| OD-H1 | H7.6 blockers B-1/B-2/B-3 + real-Windows | durability track | UNRESOLVED |
| OD-T0 | Stale metadata refresh | T-0 adjunct | owner-visible, technical |
| **NEW (this audit)** | **Research-fill mode**: how research runs may obtain virtual fills for trade-level research while production research assemblies remain hard-disabled (research-scoped enablement lane vs decision-only comparison) | R-2..R-6 of §9.2 | RAISED BY THIS AUDIT — requires owner decision; strictly distinct from OD-9 live-execution authorization [PROPOSAL] |

---

## 18. Evidence index

### 18.1. Executed commands (this audit, all at `7ee53947`)

1. `git fetch; git rev-parse HEAD origin/main; git status --porcelain; git branch --show-current; git log -1` — baseline verification.
2. `git show --stat 56b1804 / aa954a5 / 7ee53947; git diff --stat 83ae9fa 7ee53947` — commit chronology and deltas.
3. `sha256sum` of HE-P15 spec + test file at baseline (`7bd48c4e…` / `320d05c5…`).
4. `python3 --version` → 3.12.16; `pytest --version` → 9.0.2.
5. `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider` → **41 passed**.
6. Per-package regression (12 packages) → **2,053 passed + 1 skipped + 0 failed, all exit=0**.
7. Mechanical AST inventory of 14 packages (classes/methods/functions/imports) — workspace artifact, not a repo file.
8. Catalog JSON inspections (31-entry main catalog; 3-fixture H.3 fixture catalog; exit family fields).
9. Targeted source reads/greps for every [FACT] in §§4–11 (file:line references as cited).
10. Isolation greps: network/broker imports in 12 packages (0); wall-clock (1 sanctioned point); `import candidate` (0); FORCE_TRADE occurrences (1, frozen legacy).

### 18.2. Primary source references (verified at `7ee53947`)

- H.2: `strategy_definitions/model.py:92-98,573-578`; `strategy_definitions/validate.py:179-195`; `block_registry/registry.py:70-82`; `block_registry/data/block_catalog_initial_v1.json` (31 entries); `compat/stage_a_bridge.py:52-93`.
- H.3: `strategy_runtime/events.py:75-89`; `instance.py:395-471,441,448,456,466,664-667`; `state.py:101-104,124,356,431`; `blocks.py:62-70,96-118,158-175`; `lifecycle.py:92-106`; `manager.py:80-120`; `runtime_test_blocks/technical.py:19,161` + fixture catalog JSON.
- H.5: `run_registry.py:108-189,407-417`; `dispatcher.py:17-56`; `event_loop.py:100-178`; `bar_source.py:197-237`.
- H.6–H7.2.5: `decision_engine.py:428-530,640-700`; `decision_model.py:42-63`; `decision_input.py:84-96,127-264`; `logic_evaluator.py:92,373-440`; `decision_stream/reader.py:262,558,1175-1254`; `signal_interpretation/policy.py:16-62`; `risk_gate/gate.py:201,294,495-537`.
- H7.3–H7.4: `virtual_position/manager.py:458,594,1755`; `state_machine.py:118-218` (PnL/fees); `model.py:148-180`; `virtual_execution/models.py:57-111`; `engine.py:469-508`; `composition.py:269,372-381,449-527,560-630,636-684,686-785,785-900`; `audit_ledger/ledger.py:187-254,389-406,567,925-926`; `execution_audit_glue/coordinator.py:96-142`.
- HE: `data_source.py:136,573-588,670-679`; `clock.py:82-145`; `event_driver.py:264-266,287,379-462,475,524`; `virtual_integration.py:160,206-211,352,488-703,708-721,816-921,926-995`; `results.py:159-166,244-250,291,752-770,906-1001,1060-1075`; `production_blocks/registration.py:73`.
- Tests (evidence of current behavior): `historical_engine/tests/test_hep12_readiness_harness.py` (15), `test_he4_results.py:1095` (purity pin), HE-2-A fail-closed delivery pack, HE-P15 suite (41), HE-P9 computation pack, VPM/execution suites (207/312).
- Normative documents: HE-P15 v1.1 spec (§6 contracts; §6.8 FR-1..FR-5; OD register), master roadmap v1.1 (`MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md`), `PRODUCTION_BLOCK_CATALOG.md`, `README_CORE_BASELINE.md:55-63`.

### 18.3. NOT_VERIFIED items

- Real-Windows durability behavior of H7.6 (owner obligation; `REAL_WINDOWS_ONLY` skips).
- Compatibility with the legacy Samsung bot beyond the pinned strategy-api bridge (explicitly out of scope per HE-P15 §6.7).
- Data-universe selection/survivorship posture (no universe layer exists; owner-passed files only).
- Multi-environment (Python 3.11/Windows) behavior of the current tree (recorded baselines are Linux/3.12.16).

---

**END OF REPORT** — one new file added by task TRADING-ENGINE-ARCH-AUDIT-01; no existing file modified; no production/test changes; no git write operations. Scope audit at delivery: HEAD == `7ee53947a60feb75a206cc1149bdb2a12ef01d73`; working tree contains exactly this one new file.
