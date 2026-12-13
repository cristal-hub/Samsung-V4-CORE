# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P16 IMPLEMENTATION SPECIFICATION
# COMPLETE HE-P16 IMPLEMENTATION SPECIFICATION — EXIT FAMILY, CONTEXT CONTRACTS, STATE INFRASTRUCTURE AND HISTORICAL EXECUTION INTEGRATION

Document: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_IMPLEMENTATION_SPECIFICATION.md`
Task: HE-P16-SPEC-01 — Complete HE-P16 Implementation Specification
Repository: `cristal-hub/Samsung-V4-CORE`, branch `main`
Mandatory baseline: `d511faa5d811fc1afff3603b80ce09e0b3834c90`
Mode: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION.
Deliverable status: **PROPOSED IMPLEMENTATION SPECIFICATION — awaiting independent review.** This document implements nothing, ratifies nothing, and changes no repository file other than itself.

## 0. Absolute authority and labeling conventions

### 0.1. Authority sources

| Rank | Source | Role for this document |
|---|---|---|
| 1 | `HE_P16_OWNER_DECISION_RATIFICATION_OD2_OD2B_OD10.md` (commit `d511faa`, sha256 `21b030f8…`) | **Controlling document.** Ratifies OD-2 structural Variant B, OD-2b Variant B, OD-10 strict restore, with explicit non-decisions (§2.2/§3.2/§4.2 of that document). This specification follows it exactly and never exceeds its scope. |
| 2 | `HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md` v1.1 (sha256 `7bd48c4e…`, unchanged since `56b1804`) | Normative contract specification: ATD-1…ATD-12, §6.1–§6.8 contracts, FR-1…FR-5, block cards B-1…B-7, OD register, Stage A–J roadmap, protected-file method. |
| 3 | `HE_P16_PRE_IMPLEMENTATION_OD2_OD2B_OD10_DEEP_RESEARCH.md` (sha256 `72feb62f…`, byte-identical to the delivered ZIP of the same hash) | Deep pre-implementation research: production call graphs, alternative matrices, decision cards. Evidence re-anchored to this baseline. |
| 4 | `TRADING_ENGINE_AND_HISTORICAL_EXECUTION_ARCHITECTURE_AUDIT.md` (sha256 `9057f7cf…`) | Independent trading-engine audit: gap matrix TE-01…TE-15, staged research readiness R-0…R-6, research-fill owner question. |
| 5 | `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md` v1.1 (sha256 `3f404bd3…`) | Master roadmap: gates A/A2/B…F/G, stages T-0…J, §16 sequencing, §17 register. |
| 6 | Repository source, tests, and Git history at `d511faa5` | Ground truth for every [FACT]. |

All five normative documents were read in full (the master roadmap: all sections listed in task §1.4). No OD status in any repository document is changed by this specification.

### 0.2. Labeling convention

Every material statement carries exactly one label:

- **[FACT]** — verified against repository source/tests/Git at `d511faa5` (path + line numbers; production code is byte-identical to the prior evidence baselines `bcbeb962`…`7ee5394`, proven in §3.3, so line references verified there remain valid here and were additionally spot-re-verified at this baseline).
- **[NORMATIVE REQUIREMENT]** — content of an accepted normative source (rank 1–5 above). The ratification (rank 1) outranks everything; where HE-P15 says PROPOSAL-until-OD and the OD is now ratified, this document upgrades the label explicitly.
- **[PROPOSAL]** — this specification's own technical proposal (API signatures, module names, file layouts, version-string constants, test names). Not ratified; not implementation. Every proposed API remains PROPOSAL until an implementation task delivers and verifies it.
- **[OWNER DECISION REQUIRED]** — a decision reserved to the repository owner; this specification prepares it, never takes it.
- **[FUTURE REQUIREMENT]** — a normative future-implementation requirement (HE-P15 FUTURE CONTRACT REQUIREMENT / FR-n); nothing at the baseline implements it.
- **[NOT VERIFIED]** — could not be verified at this baseline; no guess offered.

### 0.3. Standing prohibitions (inherited verbatim from the ratification §5)

READ ONLY DATA; RESEARCH ONLY; VIRTUAL EXECUTION ONLY; NO LIVE ORDERS; NO REAL MONEY; NO BROKER EXECUTION; NO AUTOMATIC EXECUTION ACTIVATION; no network/broker execution path added or enabled; no strategy logic/threshold/filter/parameter changes; protected previous-stage files byte-identical unless a later explicit owner authorization names the exact exception; fail-closed behavior, deterministic provenance, reproducibility mandatory; VPM sole owner of position lifecycle and PnL accounting; research-only virtual fills NOT granted by the ratification (separate owner decision, §13 of this document).

---

## 1. Table of contents

- 0. Absolute authority and labeling conventions
- 1. Table of contents
- 2. Executive summary (direct answers to the fourteen purpose questions)
- 3. Baseline verification
- 4. Accepted owner decisions — exact scope and non-decisions
- 5. Complete current-state revalidation (evidence inventory and component classification)
- 6. Target architecture — the contract layer TC-1…TC-4
  - 6.1 TC-1 PositionContext; 6.2 TC-2 HistoricalContext; 6.3 TC-3 State Document; 6.4 TC-4 ExitResult
- 7. ExitResult adapter — exact design without unratified trading rules
- 8. PositionContext provider — exact integration design
- 9. HistoricalContext provider — exact integration design
- 10. Stateful block infrastructure
- 11. Seven exit blocks — individual implementation readiness
- 12. Remaining owner decisions — complete blocker register
- 13. Research-only virtual fill question
- 14. Shared core — historical and future streaming
- 15. Exact package and module design
- 16. Protected surface and change allowlist
- 17. Implementation roadmap — dependency-correct
- 18. Test architecture — complete acceptance matrix
- 19. Determinism, lookahead, and accounting invariants
- 20. First implementable slice — recommendation
- 21. Implementation quality gates
- 22. Traceability matrix
- 23. Risks, rollback, and explicit non-goals
- 24. Final self-audit
- 25. Delivery report

---

## 2. Executive summary

### 2.1. What this document is

One implementation-grade specification for HE-P16: the Exit Family contract layer (TC-1…TC-4), the two context providers, the strict state-document infrastructure, the ExitResult adapter boundary, the wiring plan, the test architecture, the invariant register, the stage plan, and the first-slice recommendation. It synthesizes — and where reports diverge, reconciles — the ratification, HE-P15, the deep research, the independent trading audit, and the master roadmap into **one coherent implementation plan** that a separate implementation agent can execute without inventing architecture. It does not implement anything.

### 2.2. Direct answers to the fourteen purpose questions (task §2)

| # | Question | Answer (detail in referenced section) |
|---|---|---|
| 1 | What exactly is already implemented? | The complete entry-side decision loop (data → events → runtime → decision → signal → risk → audit → results), the four production computation blocks, VPM/execution/audit machinery, and the strict snapshot/restore mechanics. Exit blocks: 0 of 7 (§5). |
| 2 | What is specified but not implemented? | All seven exit executors; TC-1…TC-4 contracts; both providers; the state-document format; the adapter; the FR-1 closed-bar progression carrier; trade results/metrics/run store (§5.4). |
| 3 | What must be created? | The `exit_contracts` package (Stage B), provider glue (C/D), state infrastructure (E), adapter scaffolding+wiring (F), executors (G/H) — exact file allowlists in §17. |
| 4 | Which existing public APIs must be reused? | VPM `position_view` (read-only), H.2 `canonical_sha256`/`deep_freeze`/`jsonable_copy`, H.3 event identity and snapshot/restore, the unchanged ExitLogicEvaluator bool path, the block contract v1 (§6–§9, §15). |
| 5 | Which protected files must remain unchanged? | The full manifest of §16 — all production packages, catalogs, schemas, and previous-stage tests; any exception requires a separate explicit owner act. |
| 6 | What are the exact contracts and their responsibilities? | §6: TC-1 PositionContext (immutable self-verifying pinned N-1 position snapshot), TC-2 HistoricalContext (closed-bar window, no lookahead), TC-3 State Document (strict versioned identity-bound block state format), TC-4 ExitResult (structured evaluation result). |
| 7 | What is the correct dependency graph? | §15.4 — `exit_contracts` → {H.2 validators, H.3 read-only types, VPM public read API}; glue → contracts; nothing imports contracts except new glue/executors/tests; graph proven acyclic. |
| 8 | Which implementation stages can safely proceed? | Stage B (four contracts + adapter scaffolding) is the first isolated implementation stage. Only after B is completed, reviewed, accepted, and committed may C (PositionContext provider), D (HistoricalContext provider), and E (state infrastructure) begin; C/D/E may then proceed in parallel where their file allowlists remain disjoint. D′ is an independent branch (§17, §20). |
| 9 | Which owner decisions still block implementation? | Stage B–F: none. Stage G (`time_exit` executor): OD-3 (values + counting conventions) and the final OD-2 bool mapping. Price-based executors: additionally OD-1. atr/trailing: OD-4/OD-5. break_even: OD-6. partial_close: OD-7. Research fills: the research-fill decision (§13). Full register in §12. |
| 10 | What is the smallest safe first implementation stage? | **Recommended first slice (§20): Stage B only — TC-1…TC-4 + fail-closed adapter scaffolding with an empty mapping table, as new files only. Stage C is a dependent follow-up and cannot start until Stage B is accepted and committed.** |
| 11 | What tests prove each contract? | §18 — per-contract unit matrices, provider matrices, adapter matrices, state matrices, integration matrix, all labeled (existing production / new unit / integration / contract simulation / future-required / non-trading fixture). |
| 12 | How do we prove historical execution remains deterministic and isolated? | Invariants I-1…I-20 (§19), commit-bound regression (12 packages, 2,053+1 record; focused 41 executed by this task at `d511faa5`), byte-identical protected manifests, determinism/prefix-replay suites, execution-disabled triple proof (§18.7). |
| 13 | How do we prevent lookahead, state leakage, incorrect exits, and unauthorized execution? | Structural: frozen N-1 anchoring + exact anchor equality; `sequence ≤ current` window; protocol dedup/epoch/transactions; BAR_CLOSED-only progression with the sequence-number ban; fail-closed adapter with empty pre-ratification mapping; three-layer execution disable (§19). |
| 14 | How will future streaming use the same trading semantics without a second trading engine? | One shared semantic core + per-environment adapters (event production, context provisioning, transport, clock, persistence, authorization). Contracts TC-1…TC-4 are adapter-blind by construction (§14). |

### 2.3. The single most important honesty boundary

The historical pipeline works **decision-only** [FACT]: with execution disabled, no orders, no fills, no positions and no exits-on-positions exist; `completed_trades` is `NOT_COLLECTED`. "The backtest works" must always be qualified this way (trading audit §6.7). HE-P16 builds the exit *computation and contract* layer; it does not — and must not — create any path by which a computation reaches a position. That path continues to be exactly: exit decision → signal → risk → (only if execution enabled by a separate owner act) order → fill → VPM.apply.

### 2.4. What changed since the deep research (delta of this task)

1. The owner ratified OD-2/OD-2b/OD-10 (new controlling document). Consequence: Stage B entry criteria (Gate A) are satisfied; the freshness question OD-11 is **absorbed** by the ratified exact-anchor rule for the PositionContext channel (§12.11); strict restore is decided (no migration, ever).
2. The final OD-2 **bool mapping** is explicitly NOT ratified — the adapter is specified so that every signal-creating mapping waits for it; pre-mapping behavior is uniformly fail-closed (no bool).
3. `EXIT_CANDIDATE_PARTIAL` production is frozen out until OD-7; `PROTECTIVE_LEVEL_UPDATED` is structurally incapable of becoming True; `NO_POSITION` and `NO_EXIT` remain distinct (a dedicated NO_POSITION evaluation status is proposed in §6.4 with justification — its final vocabulary confirmation belongs to the owner's mapping decision).
4. The trading audit's research-fill owner question is carried into §13 as a distinct, unratified decision (never conflated with OD-9).

---

## 3. Baseline verification

### 3.1. Verification record (first action, all [FACT])

| Item | Verified value | Method |
|---|---|---|
| HEAD | `d511faa5d811fc1afff3603b80ce09e0b3834c90` | `git rev-parse HEAD` |
| Branch | `main` | `git rev-parse --abbrev-ref HEAD` |
| Working tree | clean — 0 modified, 0 untracked (before this task's own new file) | `git status --porcelain` → 0 lines |
| Latest commit | `d511faa` "Document HE-P16 owner ratification for OD-2, OD-2b, and OD-10", 2026-12-13 19:41:45 +0300 | `git log -1` |
| Tracked files | 1,020 | `git ls-files \| wc -l` |
| Python / pytest | 3.12.16 / 9.0.2, Linux | `python3 --version`, `pytest --version` |
| Baseline match | HEAD **equals** the mandated `d511faa5…` exactly — no STOP condition triggered; no silent substitution | direct comparison |

Commit chronology verified from Git (linear chain, each commit the direct parent of the next) [FACT]:

```
7ee5394  2026-12-13 13:05:55 +0300  master report CORRECTION-01 revision (prior task's mandatory baseline)
f45e64e  2026-12-13 19:32:46 +0300  + HE_P16_PRE_IMPLEMENTATION_OD2_OD2B_OD10_DEEP_RESEARCH.md (1,139 lines)
a210c2d  2026-12-13 19:33:20 +0300  + TRADING_ENGINE_AND_HISTORICAL_EXECUTION_ARCHITECTURE_AUDIT.md (766 lines)
d511faa  2026-12-13 19:41:45 +0300  + HE_P16_OWNER_DECISION_RATIFICATION_OD2_OD2B_OD10.md  ← MANDATORY BASELINE
```

The deep research report committed at `f45e64e` is byte-identical to the previously delivered ZIP (sha256 `72feb62f67b16fa17a886cc6879a5c04b824da306c76e3c0a14999c40151f0a8` — matches the prior delivery manifest record). [FACT]

### 3.2. Delta audit against the previous evidence baseline

`git diff --name-status 7ee5394..d511faa` = **exactly 3 files, all ADDED documents** in `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/`. [FACT]

Consequences:
1. **All production code, all tests, all schemas, all catalogs are byte-identical** between `7ee5394` (the deep-research and trading-audit evidence baseline) and `d511faa5` (this baseline). Every [FACT] line reference recorded at `7ee5394` remains valid verbatim at this baseline.
2. HE-P15 spec sha256 unchanged (`7bd48c4e…`), master roadmap sha256 unchanged (`3f404bd3…`) — the same revisions audited by prior tasks.
3. Independent spot re-verification was nevertheless performed by this task at `d511faa5` (not trusted from reports): `BlockExecutionContext` frozen 5-field set (`strategy_runtime/blocks.py:61-69`); SPECIFIED-only execution ban (`blocks.py:159-166`); evaluator None→`EXIT_VALUE_MISSING` / non-bool→`EXIT_TYPE_MISMATCH` / only `value is True` fires (`decision_engine/logic_evaluator.py:415-440`); `EXECUTION_DISABLED = True` (`historical_engine/virtual_integration.py:160`); `ExecutionConfig.execution_enabled: bool = False` (`virtual_execution/models.py:77`); VPM `apply` sole write point (`virtual_position/manager.py:594`) and `position_view` (`manager.py:1755`); catalog dump — 31 entries, 7 exit blocks all `SPECIFIED`/`stateful=false`; fixture catalog — exactly 3 `entry_confirmation` fixtures; the only `virtual_position` textual hit in `decision_engine/signal_interpretation/risk_gate` non-test files is the `risk_gate/__init__.py:28-30` dependency-direction comment (no import).

### 3.3. Test evidence executed by THIS task (commit-bound)

| Command (exact) | Result |
|---|---|
| `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider` at `d511faa5` | **41 passed / 0 failed / 0 skipped** (exit 0, 0.94 s) |

Environment: Python 3.12.16, pytest 9.0.2, Linux; `__pycache__` removed after the run; `git status --porcelain` returned to 0 lines (clean). [FACT]

Inspected but NOT executed by this task (records belong to their own commits; counts are never transferred across commits) [FACT]: the full 12-package per-package regression record **2,053 passed + 1 skipped** at `7ee5394` (independently executed and recorded by the trading audit §2.4; matches HE-P15 §11 record); per-package counts (historical_engine 553, decision_engine 180, decision_stream 62, signal_interpretation 53, risk_gate 93, virtual_position 207, virtual_execution 312, audit_ledger 145, execution_audit_glue 54, runtime_orchestration 85, H.2 159+1 skipped, H.3 150).

---

## 4. Accepted owner decisions — exact scope and non-decisions

This section restates the ratification precisely, because every design below is bounded by it. Nothing here extends the ratification.

### 4.1. OD-2 — Variant B accepted (ratification §2.1) [NORMATIVE REQUIREMENT]

Accepted: Exit Blocks produce structured, versioned ExitResult objects; a **separate adapter** translates into the existing decision boundary; the protected Decision Engine, `DecisionInput` and `DecisionResult` remain unchanged; no hidden bool conversion inside Exit Blocks; no truthiness conversion, implicit coercion, or default-to-false; `NO_POSITION` ≠ `NO_EXIT` (absence of a position is not evidence that an evaluated exit condition returned false); `PROTECTIVE_LEVEL_UPDATED` must never become an exit signal; non-EVALUATED results must not become an ordinary False; partial-close outcomes remain unavailable until OD-7 — no workaround.

**Explicitly NOT ratified (ratification §2.2, binding):** the final trading-semantic mapping from every ExitResult status/outcome to True/False/indeterminate — including full-exit candidates, partial-exit candidates, and any other outcome. Also outside: exit-block algorithms/thresholds/triggers; intrabar ordering (OD-1); partial close (OD-7); any change to protected Decision Engine contracts. **This specification therefore specifies the adapter as fail-closed scaffolding with an empty mapping table and presents the mapping table itself as an owner decision (§7.6, §12.1).**

### 4.2. OD-2b — Variant B accepted (ratification §3.1) [NORMATIVE REQUIREMENT]

Accepted: position data flows to Exit Blocks through a **separate `PositionContext` channel**; the context is immutable, read-only, versioned, self-verifying; the provider reads a pinned prior state through **VPM public APIs** (views); VPM remains the single source of truth; Exit Blocks cannot mutate VPM through the context; the identity/freshness anchor covers exactly **`runtime_instance_id`, `execution_run_id`, `instrument_id`, `stream_epoch`, `state_version`, `state_sha256`**; **exact anchor equality is required** — stale/mismatched context fails closed; FLAT / OPEN / INVALID / MISSING remain distinguishable; missing fields are never replaced with numeric zero; `BlockExecutionContext` v1 remains unchanged — no contract-v2 migration, no fixture rollover.

**Explicitly NOT ratified (§3.2):** a new or parallel Exit Engine execution path; any second source of truth for position lifecycle/PnL; direct VPM mutation by Exit Blocks; changes to protected BlockExecutionContext v1 files; a broader block-executor redesign. Note: the ratified exact-anchor rule **decides the previously-PROPOSED OD-11 variant (a) for the PositionContext channel** (reconciliation in §12.11).

### 4.3. OD-10 — strict restore accepted (ratification §4.1) [NORMATIVE REQUIREMENT]

Accepted: stateful Exit Block restoration uses a strict, versioned, identity-bound, self-verifying state contract; **no automatic migration, no compatibility guessing, no silent repair, no implicit reset**; fail closed on unsupported older/newer versions, corrupted/mismatched integrity hashes, identity mismatch, missing required fields, and partial/unknown/structurally-invalid state where the schema requires rejection; any reset is explicit and controlled with provenance — never a silent restore fallback; progression respects established event semantics and BAR_CLOSED-only requirements; `sequence_number` is causal ordering metadata, not a closed-bar counter.

**Explicitly NOT ratified (§4.2):** OD-3 counting conventions; changes to event-order/bar-count semantics; changes to any protected runtime-state contract. A future migration utility, if ever required, is a separate owner-authorized delivery (deep research §6 alternative б).

### 4.4. Cross-cutting ratified invariants (ratification §5–§6) [NORMATIVE REQUIREMENT]

Protected previous-stage files byte-identical unless a later explicit owner authorization names the exact exception; fail-closed behavior, deterministic provenance, reproducibility mandatory; VPM sole owner of position lifecycle and PnL; research-only virtual fills not granted. Ratification §6 fixes the sequencing: ratification → **a separate HE-P16 implementation specification (this document)** → resolve remaining hard blockers of the proposed slice → implement only the approved slice with exact allowlists and evidence → review diff+tests before dependent work. Dependent tasks must not run in parallel before their inputs are completed, reviewed, and committed (§17.3 of this document implements this rule).

---

## 5. Complete current-state revalidation

Do-not-trust-prior-reports discipline was applied: the tree was re-verified at the new baseline (§3.1–§3.2), and the load-bearing facts were re-opened. The full call-graph and E-code evidence of the deep research (its §3–§6, §15.2) remains valid verbatim because of the byte-identity proven in §3.2. This section is the consolidated current-state inventory with the classification the task requires.

### 5.1. Component classification (task §4 required classes)

| Component | Path | Classification | Key evidence |
|---|---|---|---|
| H.2 strategy definitions/profiles/validators | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/{strategy_definitions,parameter_profiles,validators,block_registry,compat}` | **IMPLEMENTED AND TESTED; PROTECTED / MUST NOT CHANGE** | audit §3.2 rows; document keys incl. exit_logic, literal thresholds forbidden (`validate.py:179-195`) |
| H.2 block catalog (31 entries, 7 exit) | `block_registry/data/block_catalog_initial_v1.json` | **IMPLEMENTED AND TESTED; PROTECTED immutable file; the 7 exit entries remain `SPECIFIED` (execution forbidden), `stateful=false`** | programmatic dump at this baseline [FACT] |
| H.3 runtime (events/instance/state/blocks/lifecycle/manager) | `…/strategy_runtime/*` | **IMPLEMENTED AND TESTED; PROTECTED / MUST NOT CHANGE** | `blocks.py:61-69` (5-field context), `blocks.py:159-166` (SPECIFIED ban), `instance.py:395-471` (transaction/dedup/epoch), `state.py:101-104,356,431` (v2 envelopes), `identity.py:92-130` |
| H.5 runtime_orchestration | `runtime_orchestration/*` | **IMPLEMENTED AND TESTED; PROTECTED** | RunSpec identity, dispatcher, min-head merge, `bar_source.py:197-214` deterministic ids |
| H.6 decision_engine | `decision_engine/*` | **IMPLEMENTED AND TESTED; PROTECTED / MUST NOT CHANGE** (bool-only exit evaluation) | `logic_evaluator.py:415-440`; `decision_engine.py:428,519-524` (exit gate every decision) |
| H7.0 decision_stream / H7.1 signal_interpretation | `decision_stream/*`, `signal_interpretation/*` | **IMPLEMENTED AND TESTED; PROTECTED** | reader dedup; closed signal policy |
| H7.2.5 risk_gate | `risk_gate/*` | **IMPLEMENTED AND TESTED; PROTECTED** (EXIT integrity-only pass-through) | `gate.py:495-537` |
| H7.3 virtual_position (VPM) | `virtual_position/*` | **IMPLEMENTED AND TESTED; PROTECTED** — sole position/PnL owner; public read-only views; `apply` sole write point | `manager.py:594,1755`; `model.py:617-624` (FLAT=None); `state_machine.py:118-218` |
| H7.5 virtual_execution | `virtual_execution/*` | **IMPLEMENTED AND TESTED; PROTECTED; execution disabled by default** | `models.py:77`; `engine.py:469-508` guard ladder |
| H7.4 audit_ledger + glue | `audit_ledger/*`, `execution_audit_glue/*` | **IMPLEMENTED AND TESTED; PROTECTED** | hash chain; verbatim delivery; RECONCILED-only |
| H7.6 durable_persistence | `durable_persistence/*` | **IMPLEMENTED (Windows-only); PROTECTED; H7.6 track has separate owner blockers (OD-H1)** | audit §3.2 |
| HE-1..HE-4 historical_engine core | `historical_engine/{data_source,clock,event_driver,virtual_integration,results}.py` | **IMPLEMENTED AND TESTED; PROTECTED** (results layer is run-level only) | `virtual_integration.py:160` (EXECUTION_DISABLED), `results.py:810-822` (completed_trades NOT_COLLECTED) |
| Production computation blocks | `historical_engine/production_blocks/*` | **IMPLEMENTED AND TESTED (4 blocks: bar_range, candle_body, candle_direction, volume_value)** | `registration.py:73` |
| **Exit Family executors (7)** | — | **NOT IMPLEMENTED** (0 of 7 anywhere, including fixtures) | catalog dump; fixture catalog = 3 entry_confirmation only [FACT] |
| **TC-1…TC-4 contract modules** | — | **NOT IMPLEMENTED** (`exit_contracts` does not exist; zero references anywhere) | `ls exit_contracts` → absent [FACT] |
| **FR-1 closed-bar progression carrier** | — | **FUTURE REQUIREMENT — NOT IMPLEMENTED** (normatively banned to derive from `sequence_number`) | HE-P15 §6.8.2/§6.8.4 |
| Trade results / metrics / run store / orchestrator | — | **NOT IMPLEMENTED** (TC-5/6/7 — later stages D′/E′; out of HE-P16 scope except roadmap placement) | `results.py` MetricValue 4-state; `ledger.py:925-926` (accounting summary deferred, OD-L1) |
| Streaming adapter | — | **NOT IMPLEMENTED** (Stage J; parity contract in §14) | audit §10 |
| Protected previous-stage tests | 12 test packages + `historical_engine/tests/test_hep15_contract_architecture.py` | **PROTECTED — byte-identical unless separately authorized** (extending the HE-P15 suite's AST package list is an owner-visible test change) | §16 below |

### 5.2. Direct answers to the twelve special-attention questions (task §4)

1. **Catalog has seven exit blocks — how many production executors exist?** Zero. All 7 are `SPECIFIED` (`stateful=false`), registration of a SPECIFIED block is refused (`blocks.py:159-166`), and even the fixture catalog contains only 3 `entry_confirmation` executors — no exit executor exists at any level. [FACT]
2. **Which current APIs expose position information?** Only VPM's public read-only projections: `VirtualPositionManager.position_view(rid)` (`manager.py:1755`) returning `PositionView` (FLAT ⇒ None fields enforced, `model.py:617-624`), `portfolio_view`, and the frozen `VirtualPosition` fields; plus the composition-root provisioning pattern (`virtual_execution/composition.py:820-901`). [FACT]
3. **Exact current VPM public read API?** `position_view(rid) -> Optional[PositionView]`, `portfolio_view(...)`, `VirtualPositionManager.advance(...)` (confirmation), state/version accessors used by the composition root; `PositionView` fields mirror the frozen `VirtualPosition` subset (position_id, direction, avg_entry_price, opened_qty, remaining_qty, fees_paid_total, realized_pnl, status, stream_epoch, position_seq, opened_event_anchor, accrued_entry_fee). [FACT]
4. **Exact state snapshot/restore API?** `build_snapshot_envelope` / `validate_snapshot_envelope` / `restore_snapshot` over `runtime_snapshot_v2` with content stamps (`state.py:356-374,431-527`); tamper → `StateIntegrityError`; version mismatch → `StateVersionMismatch`; restore identity equality incl. definition/profile (`identity.py:92-130`). [FACT]
5. **Exact event identity and event-order model?** Identity triple `(stream_epoch, sequence_number, event_id)`; acceptance order: instrument match → run match → epoch equality → duplicate `event_id` rejection → gapless `sequence == last+1` → non-decreasing `event_time` (equality legal) (`instance.py:440-471`). Five event types, closed payload schemas, BAR_KEYS exactly OHLCV (`events.py:72-92`). [FACT]
6. **How are duplicate events rejected?** By `event_id` against `processed_event_ids` before any block executes → `DuplicateEvent`; the rejected event leaves state untouched (transactional purity). [FACT]
7. **What happens on RESET?** `RESET_REQUESTED` ends the stream: `stream_epoch+1`, accumulated state zeroed, sequence numbering restarts, append-only journals preserved; FSM `RESET_CLEARING` with `pnl_unresolved=True` in VPM; conflicting-reset detection across layers. [FACT]
8. **Exact current historical event flow?** CSV → `HistoricalDataSource.load` → `HistoricalDataset` (+manifest, dataset_sha256) → `InMemoryBarSource` → `HistoricalEventDriver` plan (sort `(event_time, FIGI)`, singleton batches) → `HistoricalExecutionSink` → `ExecutionCompositionRoot.run(mode="interleaved")` → runtime → decision → reader/interpreter → `vpm.advance` → risk → execution gate (disabled) → journals → 5×RECONCILED → `historical_run_result_v1` (audit §6.6 trace). [FACT]
9. **Where is the execution-disabled boundary?** Three independent layers: `EXECUTION_DISABLED = True` module constant (`virtual_integration.py:160`); `VirtualRunConfig` structurally has no `execution_enabled` field; `ExecutionConfig.execution_enabled=False` default with `order_not_created(EXECUTION_NOT_PERMITTED)` audit-only outcome (`models.py:77`, `engine.py:497-508`). `vpm.apply` is reachable only through the fill path under `APPLY_OBLIGATION` (`composition.py:607`). [FACT]
10. **Which test packages are the protected regression set?** The 12 accepted packages (§3.3 list; 2,053+1 record at `7ee5394`) plus the focused HE-P15 suite (41; executed at this baseline). All are protected deliverables. [FACT]
11. **Which production packages can safely import a new contract package?** None needs to in Stage B. Stage C/F wiring glue (new files outside protected packages) and Stage G+ executor modules may import it; `historical_engine` may gain new sibling modules that import it. [NORMATIVE REQUIREMENT: no protected package changes; PROPOSAL: importers limited to new glue/executors/tests]
12. **Which packages must never import the new package?** `decision_engine`, `signal_interpretation`, `risk_gate`, `virtual_execution`, `virtual_position`, `audit_ledger`, `execution_audit_glue`, `strategy_runtime` (H.3), `runtime_orchestration`, `candidate/*`, any broker/network namespace, and H.2 — the dependency direction is strictly one-way (new modules → existing public surfaces; §15.4). [NORMATIVE REQUIREMENT from the ratified no-second-owner and unchanged-DE constraints; PROPOSAL for the enforcement test]

### 5.3. Contradiction reconciliation between the reports

| Topic | Master roadmap | Trading audit | Deep research | Resolution in this document |
|---|---|---|---|---|
| Gate A meaning | corrected: ratification only, no code (§16.0) | agrees | agrees | Gate A = ratification (satisfied at `d511faa5`); acceptance of contracts = Gate A2 **after** Stage B (§21) |
| T-0 scope | regression runner only; run store owned by TC-7/D′ (§16.1 T-0) | runner + doc refresh (TE-12/TE-14) | — | T-0 = runner only; no run-store scaffolding (de-overlap rule §23.2) |
| Stage B content | TC-1..TC-4 + adapter scaffolding + FR-1 carrier format | TC-1..TC-4 modules | same | adopted; adapter scaffolding specified fail-closed with empty mapping (§7) |
| First exit block | `time_exit` (Stage G) | `time_exit` (Stage G) | same | confirmed as first candidate BUT blocked by OD-3 + final OD-2 mapping — not assumed implementable (§11.8, §17 Stage G) |
| Research fills | treated as out of scope (OD-9) | surfaced as a distinct owner question (§17 NEW row) | — | carried as a separate unratified decision (§13); never conflated with OD-9 |
| OD-11 | PROPOSED default (a) | PROPOSED | PROPOSED default (a) | **absorbed by ratified OD-2b exact-anchor rule** for the PositionContext channel (§12.11) |
| `bars_in_position` derivation | banned from sequence difference; carrier FR-1 variant 3 recommended | agrees (TE-04) | agrees | TC-1 carries it CONDITIONALLY only via the future FR-1 carrier; never computed from events (§6.1) |
| Line numbers | cited at their own baselines | verified at `7ee5394` | verified at `7ee5394` | valid here by byte-identity (§3.2); spot re-verified |

No unresolved contradiction remains. [FACT-checked reconciliation]

---

## 6. Target architecture — the contract layer TC-1…TC-4

The four contracts are the central HE-P16 Stage B deliverables. For each: exact schema, version, identity rules, validation, typed errors, public API (PROPOSAL signatures), permitted and forbidden imports. Field **sets** marked [NORMATIVE REQUIREMENT] come from HE-P15 ATD tables and §6.2–§6.5 as upgraded by the ratification; concrete Python class/method/constant names and version-string literals are [PROPOSAL].

Common construction discipline (applies to all four) [NORMATIVE REQUIREMENT, precedents are FACT]:

- Frozen dataclasses (precedents: `DecisionResult`, `RiskContext`, `RuntimeEvent`, `BlockExecutionContext`).
- JSON-safety at every boundary (`jsonable_copy`; no system time, no randomness — E-03 discipline).
- Canonical serialization via H.2 `canonical_sha256` for every self-verification hash (ATD-9).
- Constructed only through validating factories — a partially-valid envelope cannot exist (fail-closed; class A structural validation at construction, class B freshness/binding validation at reception — the two-class RiskContext pattern, `risk_gate/context.py:322-326` docstring precedent).
- Version constants per envelope (ATD-8); unsupported version → controlled typed failure; material changes = new version; no in-place edits.
- Absence is a typed status — never zero (master roadmap §4.3 policy row).

### 6.1. TC-1 — PositionContext

**Purpose [NORMATIVE REQUIREMENT, ratified OD-2b]:** a separate, immutable, read-only, versioned, self-verifying snapshot of the pinned prior (N-1) position state, delivered to exit-block computation by a parallel channel without touching `BlockExecutionContext` v1. The provider reads pinned prior state through VPM public APIs; blocks cannot mutate VPM through it.

**Normative basis:** ratification §3.1 (channel, immutability, anchor fields, exact equality, FLAT/OPEN/INVALID/MISSING distinguishable, no zero-substitution); HE-P15 ATD-2 (envelope), §6.2 (field table), ATD-3 (field classification); deep research §5.

#### 6.1.1. Exact schema

Header (all fields required; [NORMATIVE REQUIREMENT] field set from ATD-2, reconciled 1:1 with the ratified anchor):

| Field | Type | Maps to ratified anchor field | Notes |
|---|---|---|---|
| `position_context_version` | str constant `"position_context_v1"` [PROPOSAL literal] | — | ATD-8 version gate |
| `context_id` | str (deterministic id, see 6.1.4) | — | trace reference; ATD-2 |
| `runtime_instance_id` | str | `runtime_instance_id` | H.3 instance identity |
| `execution_run_id` | str | `execution_run_id` | run identity |
| `instrument_id` | str | `instrument_id` | FIGI |
| `stream_epoch` | int | `stream_epoch` | epoch of the pinned state |
| `state_version` | int | `state_version` | VPM state version at pin time |
| `position_state_sha256` | str (canonical sha256 hex) | `state_sha256` | self-verification hash (6.1.4); **this field is the ratified `state_sha256` anchor member** |
| `has_position` | bool | — | FLAT/OPEN discriminator |

Naming reconciliation note [PROPOSAL]: the ratification names the sixth anchor member generically `state_sha256`; ATD-2's header names it `position_state_sha256`. They are the same member (sha256 of the pinned position state). The implementation keeps the ATD-2 header name; the provider's freshness check compares it with the expected pinned hash. This is a naming detail within the ratified semantic, not a contract change.

Position section (present if and only if `has_position=True`; [NORMATIVE REQUIREMENT] field table HE-P15 §6.2 with ATD-3 classification — every field maps to an existing VPM public source; nothing invented):

| Field | Classification | Source (VPM public surface) | Requirement |
|---|---|---|---|
| `position_id` | IMMUTABLE_OPEN_FACT | `VirtualPosition.position_id` via `PositionView` | required when open |
| `position_side` | IMMUTABLE_OPEN_FACT | `direction` ∈ `POSITION_DIRECTION_VALUES` | required when open |
| `entry_price` | IMMUTABLE_OPEN_FACT | `avg_entry_price` (float > 0) | required when open |
| `opened_event_anchor` | IMMUTABLE_OPEN_FACT | `opened_event_anchor` (E-77 six-field composition, `event_time=None` preserved verbatim) | required when open |
| `opened_qty` | IMMUTABLE_OPEN_FACT | `opened_qty` (float > 0) | required when open |
| `accrued_entry_fee` | IMMUTABLE_OPEN_FACT | `accrued_entry_fee` (float ≥ 0) | required when open |
| `stream_epoch` (position) | IMMUTABLE_OPEN_FACT | position's own `stream_epoch` | required when open |
| `position_seq` | IMMUTABLE_OPEN_FACT | `position_seq` | required when open |
| `remaining_qty` | MUTABLE_POSITION_STATE | `remaining_qty` (float > 0) | required when open |
| `fees_paid_total` | MUTABLE_POSITION_STATE | `fees_paid_total` (float ≥ 0) | required when open |
| `realized_pnl` | MUTABLE_POSITION_STATE | `realized_pnl` (float) | required when open |
| `status` | MUTABLE_POSITION_STATE | `status` ∈ `POSITION_STATUS_VALUES` | required when open |
| `bars_in_position` | DERIVED — **CONDITIONAL, DEFERRED** | **FUTURE REQUIREMENT** (FR-1 carrier only, HE-P15 §6.8.3; counting conventions OD-3) | MUST NOT be invented, computed from general `sequence_number`, or substituted; absent in v1 envelopes until the FR-1 carrier is ratified and implemented |
| `entry_timestamp` | TBD | does not exist (`anchor.event_time=None` verbatim, E-77; possible streaming supply = OD-13) | absent; never zero-substituted |
| `previous_stop_level` | TBD | no carrier (M-3); candidate = block state (OD-5) | absent |
| `previous_exit_events` | TBD | no carrier (M-4); OD-6/OD-7 | absent |
| `partial_close_history` | TBD | no carrier (M-5/M-10); only after OD-7 | absent |

#### 6.1.2. State representations (FLAT / OPEN / INVALID / MISSING) [NORMATIVE REQUIREMENT ratified; encoding PROPOSAL]

| State | Representation | Distinguishability rule |
|---|---|---|
| **FLAT** (confirmed absence of a position) | A valid envelope with `has_position=False`; the position section is absent; **all position fields are None — never zeros** (PositionView FLAT=None precedent `model.py:617-624`) | FLAT is a determinate, truthful state — an envelope exists and self-verifies |
| **OPEN** | A valid envelope with `has_position=True` and the complete position section (every required field present, validated) | partial position sections are unconstructible (factory rejects) |
| **INVALID** (view failed validation, tampered/inconsistent anchor, ambiguous slot) | **No envelope exists.** The provider returns a typed `PositionContextResult` status `INVALID` with a typed reason. An invalid context is never encoded as an envelope with degraded fields | INVALID ≠ FLAT: FLAT says "truthfully none"; INVALID says "cannot trust what was read" |
| **MISSING** (VPM view unavailable — layer suspended, view None for a technical reason, provider could not read) | **No envelope exists.** Provider status `MISSING` with typed reason | MISSING ≠ FLAT: MISSING is "cannot determine"; never converted to FLAT, never zero-filled |

#### 6.1.3. Validation rules (class A at construction; class B at reception) [PROPOSAL mechanics over NORMATIVE REQUIREMENT substance]

Class A (factory): version gate; header completeness; type/range checks (floats finite, `entry_price>0`, `opened_qty>0`, fees ≥ 0, epoch/version ints); if `has_position=True` the position section must be complete — any missing required field aborts construction; if False, no position fields may be present; unknown fields rejected; then hash computation and freezing.

Class B (reception, performed by the consuming glue before an executor runs): **exact anchor equality** — all six anchor members (`runtime_instance_id`, `execution_run_id`, `instrument_id`, `stream_epoch`, `state_version`, `position_state_sha256`) must equal the expected pinned values supplied by the composition root for the current event; any mismatch → `INVALID_CONTEXT` (fail-closed); hash re-verification (recompute `position_state_sha256` over the received envelope — mismatch → tamper → INVALID_CONTEXT); event binding consistency (the envelope must have been built for the current event's provisioning moment).

#### 6.1.4. Hash and canonical serialization [PROPOSAL mechanics; ATD-9 NORMATIVE REQUIREMENT]

Canonical JSON serialization (H.2 `canonical_sha256` primitive) of the envelope **excluding `position_state_sha256` itself** → `position_state_sha256`. `context_id` [PROPOSAL]: deterministic derivation `"posctx-v1-" + position_state_sha256[:16]` — no randomness, reproducible, traceable. The hash covers header + position section, so any field mutation (including zero-substitution attempts) is detectable.

#### 6.1.5. Public API [PROPOSAL]

```python
# exit_contracts/position_context.py
POSITION_CONTEXT_V1 = "position_context_v1"

@dataclass(frozen=True)
class PositionContext:            # the envelope (header + position section as above)
    ...

class PositionContextError(ExitContractError): ...        # base (see error taxonomy 6.5)
class PositionContextInvalidError(PositionContextError): ...   # construction/validation failure
class PositionContextStaleError(PositionContextError): ...     # exact-anchor mismatch at reception

class PositionContextFactory:
    @staticmethod
    def build_open(section: PositionSection, *, runtime_instance_id: str,
                   execution_run_id: str, instrument_id: str, stream_epoch: int,
                   state_version: int) -> PositionContext: ...
    @staticmethod
    def build_flat(*, runtime_instance_id: str, execution_run_id: str,
                   instrument_id: str, stream_epoch: int, state_version: int) -> PositionContext: ...
    @staticmethod
    def verify_fresh(ctx: PositionContext, *, expected_runtime_instance_id: str,
                     expected_execution_run_id: str, expected_instrument_id: str,
                     expected_stream_epoch: int, expected_state_version: int,
                     expected_state_sha256: str) -> None:
        """Exact anchor equality; raises PositionContextStaleError on any mismatch."""
```

Permitted imports: `validators.canonical.canonical_sha256`, `validators.immutability.{deep_freeze, jsonable_copy}` (H.2, read-only). Forbidden: everything else (§15.4) — in particular no `decision_engine`, no `virtual_position` import inside the **envelope module** (the envelope is engine-independent; only the **provider** (Stage C) imports the VPM public API), no broker/network/candidate modules.

#### 6.1.6. N-1 pinning without lookahead [NORMATIVE REQUIREMENT; mechanism FACT]

The runtime's transactional model guarantees that during `process_event`, block execution sees the **committed state of all prior events** — the current event's effects commit only after all blocks succeed (`instance.py:501-519`, `with_committed_event` applied after block success). VPM mutations occur only in the composition root's fill path (`composition.py:607`), never during block execution. Therefore "pinned N-1 state" = the VPM state as of the last committed event, which the provider snapshots once per event at context-provisioning time (Stage C glue, before executor invocation) and freezes into the envelope. No future state can leak: VPM cannot change between the snapshot and the executor call within the same single-threaded event transaction (sequential event loop; no reentrancy).

### 6.2. TC-2 — HistoricalContext

**Purpose [NORMATIVE REQUIREMENT HE-P15 §6.3/ATD-4]:** the series of qualifying closed bars of the current instrument available at the current event — strictly PRIOR closed bars, oldest→newest, relative-offset access, no future data, current event never duplicated, deterministic reconstruction — as one adapter-blind contract consumed identically by historical and future streaming providers.

#### 6.2.1. Exact schema [PROPOSAL encoding over NORMATIVE REQUIREMENT field content]

| Field | Type / content | Notes |
|---|---|---|
| `historical_context_version` | `"historical_context_v1"` [PROPOSAL literal] | ATD-8 |
| `runtime_instance_id`, `execution_run_id`, `instrument_id`, `stream_epoch` | str/str/str/int | identity binding |
| `bound_event` | `{event_id: str, sequence_number: int}` | the current event the window is bound to (order/causality — never a bar count) |
| `bars` | tuple of bar records, oldest→newest | each record exactly `{open, high, low, close, volume, sequence_number, event_time}` — actual repository field names of `BAR_CLOSED` payloads + event identity [FACT: `events.py:92` BAR_KEYS, ATD-4 composition] |
| `oldest_sequence`, `newest_sequence` | int | window bounds for fail-fast checks |
| `status` | enum `COMPLETE` / `INSUFFICIENT_HISTORY` [PROPOSAL literals] | INSUFFICIENT_HISTORY is an explicit state, never a silently truncated window |
| `historical_context_sha256` | str | canonical self-verification (ATD-9), computed excluding itself |

#### 6.2.2. Rules [NORMATIVE REQUIREMENT HE-P15 §6.3 (1)-(9); restated as testable requirements]

1. **Membership:** only qualifying closed bars — bars whose `BAR_CLOSED` events were **accepted by the runtime protocol** (passed epoch/dedup/sequence checks). Non-bar events never contribute bars.
2. **Ordering:** oldest → newest; access by relative offset from the current event (`bar(-1)` = most recent closed bar before the current event); no absolute indices exposed.
3. **No future:** window bound invariant `element.sequence_number ≤ bound_event.sequence_number`; **membership is strictly `<`** — the current event's own bar is never in the series (current event delivered separately via `BlockExecutionContext.event`).
4. **`sequence_number` of an element is the order of its own BAR_CLOSED event** (window/identity metadata) — **never interpreted as a bar counter or bar index** (HE-P15 §6.8.2 ban extends here).
5. **Insufficient history:** if the series is shorter than the consumer's declared minimum requirement, the factory emits `status=INSUFFICIENT_HISTORY` (typed; consumers must translate to `ExitResult` status `INSUFFICIENT_DATA` — never a signal, E-47 path). The provider **must not** silently return a partial window. The minimum-threshold **values** are per-block owner semantics (OD-4 unresolved; see §9.3/§12.3) — the contract carries the status mechanism, not the thresholds.
6. **Determinism:** identical accepted event streams → identical series; replay-identical (E-12/E-49, dataset chronology E-A0).
7. **Parity:** one contract for both engines; provisioning mechanism differs per adapter (dataset window vs rolling feed) — HE-P15 §6.7.
8. **Gaps:** bars absent from the source (dataset/feed) are absent from the series; the provider never synthesizes, interpolates, or zero-fills a bar. Gap *policies* for live feeds are adapter-specific normalization concerns (§14) — the historical dataset variant simply reflects the dataset.
9. **provenance:** `historical_context_sha256` in every envelope; referenced from block trace.

#### 6.2.3. Public API [PROPOSAL]

```python
# exit_contracts/historical_context.py
HISTORICAL_CONTEXT_V1 = "historical_context_v1"

@dataclass(frozen=True)
class ClosedBarRecord:            # {open, high, low, close, volume, sequence_number, event_time}
    ...

class HistoricalContextStatus(enum.Enum):   # COMPLETE / INSUFFICIENT_HISTORY

@dataclass(frozen=True)
class HistoricalContext:
    def bar(self, offset: int) -> ClosedBarRecord:   # -1 = newest prior closed bar; bounds-checked
        ...
    # no absolute indexing exposed; no mutation methods (frozen)

class HistoricalContextError(ExitContractError): ...
class HistoricalContextLookaheadError(HistoricalContextError): ...   # element sequence > bound event
class HistoricalContextInsufficientError(HistoricalContextError): ... # contract-level typed status carrier

class HistoricalContextFactory:
    @staticmethod
    def build(bars: Sequence[ClosedBarRecord], *, bound_event_id: str,
              bound_event_sequence: int, runtime_instance_id: str,
              execution_run_id: str, instrument_id: str, stream_epoch: int,
              min_bars_required: int | None) -> HistoricalContext:
        """Rejects any bar with sequence >= bound_event_sequence (lookahead),
        orders oldest->newest, sets INSUFFICIENT_HISTORY when
        min_bars_required is declared and unmet. min_bars_required values
        are owner semantics (OD-4); None = no threshold declared yet."""
```

Permitted imports: H.2 canonical/immutability primitives; nothing else in the envelope module. The **provider** (Stage D) additionally reads the dataset/event flow (§9).

### 6.3. TC-3 — State Document

**Purpose [NORMATIVE REQUIREMENT ratified OD-10]:** the strict, versioned, identity-bound, self-verifying format for stateful exit-block state — with restore that fails closed and never migrates, resets, repairs, or guesses.

#### 6.3.1. Layer separation (task §5 TC-3 requirement) — which layer owns what

| Layer | Owner | Responsibility | Modification status |
|---|---|---|---|
| 1. RuntimeState storage & transaction | H.3 `strategy_runtime` (`state.py`, `instance.py`) — **PROTECTED** | stores per-block state under `RuntimeState.blocks[block_instance_id]`; transactional commit/rollback; snapshot envelope v2 (stamping, tamper → `StateIntegrityError`, version → `StateVersionMismatch`); RESET (epoch+1, zeroing) | **never modified by HE-P16** |
| 2. Future `ExitState` (payload semantics) | each stateful exit block | decides WHAT it stores (e.g. trailing level + last-update anchor; FR-1 counter) and WHEN it updates it | created in Stage G/H per block |
| 3. State document envelope + validation library | new `exit_contracts/state_document.py` | format/version gate/strict schema/identity binding validation — the format of layer 2 payloads | new module, Stage B (format) / E (lifecycle) |
| 4. Restore validation | the same library + the existing runtime restore path | strict checks at restore: version gate, identity equality, schema completeness; refuses via typed errors; **no second runtime state engine** | new module only |

This mapping is the technical interpretation of the ratified "self-verifying state contract": **integrity verification is enforced by the existing, proven snapshot-envelope machinery** (stamped documents, tamper detection E-C3/E-C4) which covers the whole RuntimeState including block payloads; the document library adds format-level strictness (version gate, schema, identity binding). A second hash inside each payload was considered and rejected [PROPOSAL-REJECTED]: it would duplicate the envelope's integrity mechanism inside every block update transaction and create a second state engine — contrary to the ratified "no second runtime state engine" doctrine and OD-10's "no silent repair" posture (a mismatched inner hash would demand exactly the kind of in-payload repair logic the ratification forbids).

#### 6.3.2. Exact schema [NORMATIVE REQUIREMENT ATD-5 field set; literals PROPOSAL]

| Field | Type | Rule |
|---|---|---|
| `state_schema_version` | str, per block family, e.g. `"time_exit_state_v1"` | version gate: **only** the exact supported constant accepted; older AND newer → typed refusal (strict policy, ratified OD-10) |
| `block_instance_id` | str | identity binding: must equal the restoring block instance's id; mismatch → typed refusal |
| `scope` | str constant `"runtime_instance"` | state is instance-scoped; no cross-instance documents |
| `payload` | Mapping, JSON-safe, trade-neutral | block-owned semantics (layer 2); strict schema per block family: unknown keys rejected, missing required keys rejected, types validated; **no schema-tolerant merging** |

#### 6.3.3. Strict restore policy (ratified) — behavior table [NORMATIVE REQUIREMENT; exact error classes PROPOSAL]

| Restore-time condition | Behavior (all fail-closed, none silent) |
|---|---|
| Unsupported older `state_schema_version` | typed refusal `StateDocumentVersionError` — **no automatic migration, ever** |
| Unsupported newer version | typed refusal `StateDocumentVersionError` |
| Identity mismatch (block instance / runtime instance / run / definition / profile / instrument) | typed refusal `StateDocumentIdentityError` |
| Integrity failure of the containing snapshot envelope | existing `StateIntegrityError` (H.3, unchanged) |
| Missing required field | typed refusal `StateDocumentInvalidError` |
| Unknown/extraneous field | typed refusal `StateDocumentInvalidError` (no tolerance, no discard-and-continue) |
| Structurally invalid / partial state | typed refusal `StateDocumentInvalidError` |
| Duplicate event re-delivery | protocol `DuplicateEvent` rejection **before** blocks — state never touched (existing, E-12) |
| RESET | explicit protocol reset: epoch+1, state zeroed, journal preserved — never invoked as a restore fallback |
| Explicit controlled reset (operator/documented conditions) | allowed only as a separate, provenance-bearing act (reset record); never embedded in restore |

A future migration utility, if ever required, is a separate owner-authorized delivery (ratification §4.1; deep research §6.3 alternative б). [NORMATIVE REQUIREMENT]

#### 6.3.4. Public API [PROPOSAL]

```python
# exit_contracts/state_document.py
STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE = "runtime_instance"

class StateDocumentError(ExitContractError): ...
class StateDocumentVersionError(StateDocumentError): ...    # unsupported version (strict, no migration)
class StateDocumentIdentityError(StateDocumentError): ...   # binding mismatch
class StateDocumentInvalidError(StateDocumentError): ...    # schema: missing/unknown/invalid fields

@dataclass(frozen=True)
class StateDocument:
    state_schema_version: str
    block_instance_id: str
    scope: str
    payload: Mapping[str, Any]      # frozen deep mapping

class StateDocumentCodec:
    @staticmethod
    def encode(document: StateDocument) -> Mapping[str, Any]:   # canonical JSON-safe mapping
    @staticmethod
    def decode(raw: Mapping[str, Any], *, expected_schema_version: str,
               expected_block_instance_id: str) -> StateDocument:
        """Strict decode: version gate -> identity check -> schema validation.
        Any deviation raises the typed error above. Never repairs, never migrates,
        never drops fields, never substitutes defaults."""
```

Permitted imports: H.2 canonical/immutability only. **No `strategy_runtime` import** — the document format is a pure library consumed by blocks and (later) by wiring glue; restore flows through the existing runtime snapshot/restore unchanged.

### 6.4. TC-4 — ExitResult

**Purpose [NORMATIVE REQUIREMENT HE-P15 §6.5/ATD-6 + ratified OD-2 structure]:** the structured, versioned, provenance-bearing result of one exit block's evaluation for one event — separating technical processing (`evaluation_status`) from trading meaning (`trading_outcome`, only when evaluation actually happened).

#### 6.4.1. Exact schema [NORMATIVE REQUIREMENT ATD-6; literals PROPOSAL]

| Field | Type / content |
|---|---|
| `exit_result_version` | `"exit_result_v1"` [PROPOSAL literal] |
| `block_instance_id` | str |
| `event_binding` | `{event_id: str, sequence_number: int, stream_epoch: int, state_version_after: int}` — event **order/causality** for provenance and idempotency; **never a bar count** (§6.8 ban restated) |
| `evaluation_status` | enum (below) |
| `trading_outcome` | enum (below) — **present if and only if `evaluation_status == EVALUATED`** |
| `payload` | Mapping, JSON-safe — provenance data (e.g. computed level, the context hashes used); never a signal by itself |
| `exit_result_sha256` | canonical sha256 excluding itself (ATD-9) |

#### 6.4.2. Status and outcome vocabulary — with the one justified addition [PROPOSAL for the addition; HE-P15 §6.5 table otherwise NORMATIVE REQUIREMENT draft]

`evaluation_status` (technical processing):

| Status | Meaning | `trading_outcome` |
|---|---|---|
| `EVALUATED` | evaluation completed on sufficient, valid data | present: one of the outcomes below |
| `INSUFFICIENT_DATA` | history/context insufficient (E-47 path) | **absent** |
| `INVALID_CONTEXT` | context failed anchor/validation checks | **absent** |
| `NO_POSITION` | **determinate FLAT context** — the block could not evaluate an exit because there is no position | **absent** |
| `DUPLICATE_EVENT` | defensive status (protocol rejects earlier, E-12) | **absent** |
| `BLOCKED_EVALUATION` | owner decision required (ATD-7 SEMANTIC_OWNER; e.g. IntrabarPolicy until OD-1) | **absent** |
| `ERROR` | internal computation error (BlockExecutionError path; transaction) | **absent** |

Justification for adding `NO_POSITION` to the HE-P15 §6.5 draft list [PROPOSAL — flagged for the owner's mapping decision]: the ratified OD-2 §2.1(6) requires `NO_POSITION` to remain semantically distinct from `NO_EXIT` ("absence of a position is not evidence that an evaluated exit condition returned false"). Encoding a determinate FLAT context as `INSUFFICIENT_DATA` would conflate "cannot determine" with "truthfully no position" and would leave the distinction enforceable only by payload inspection; a dedicated status makes the distinction structural, testable, and audit-visible. The ratification requires the distinction without prescribing its encoding; the final vocabulary (including this addition) is presented for the owner's mapping decision (§7.6, §12.1). Until that decision, the adapter treats `NO_POSITION` like every other non-EVALUATED status: no bool.

`trading_outcome` (only at `EVALUATED`; the list is HE-P15's draft vocabulary — not ratified trading semantics):

| Outcome | Structural adapter rule (fail-closed half — implementable now) | Signal-creating mapping (OWNER DECISION REQUIRED) |
|---|---|---|
| `NO_EXIT` | never invents anything; mapping **not ratified** → no bool until the owner's table lands | does `NO_EXIT` map to `False` (EXIT_REJECTED) or to no-bool? — owner |
| `EXIT_CANDIDATE_FULL` | mapping **not ratified** → no bool | does FULL map to `True`? — owner |
| `EXIT_CANDIDATE_PARTIAL` | **frozen out**: executors must not emit it until OD-7; if encountered anyway → unmapped → no bool (fail-closed) | mapping explicitly unavailable until OD-7 + owner |
| `PROTECTIVE_LEVEL_UPDATED` | **structurally never True** (ratification §2.1(4); HE-P15 §6.5); mapping not ratified → no bool | whether any downstream non-signal representation is wanted — owner |

**Answer to the task's explicit question:** *must `trading_outcome` be absent for every non-EVALUATED status?* — **Yes [NORMATIVE REQUIREMENT]** (HE-P15 §6.5 table: outcome exists only at EVALUATED). Construction validation enforces the iff-condition in both directions: outcome present with non-EVALUATED status → construction error; EVALUATED without outcome → construction error.

#### 6.4.3. Allowed status/outcome combination matrix (construction gate)

`EVALUATED` + {NO_EXIT, EXIT_CANDIDATE_FULL, EXIT_CANDIDATE_PARTIAL, PROTECTIVE_LEVEL_UPDATED} — permitted combinations; every other pairing (any other status with an outcome, EVALUATED without outcome, unknown status, unknown outcome) → `ExitResultInvalidError`. The vocabulary is closed; expansion requires a new `exit_result_version` and justification (task §5: "Do not expand the vocabulary without justification" — the single justified addition is `NO_POSITION` above).

#### 6.4.4. Event binding verification

The producing block/glue verifies that `event_binding` matches the event actually being processed (`event_id`, `sequence_number`, `stream_epoch` equality with `BlockExecutionContext.event`; `state_version_after` equal to the committed state version at commit time — supplied by the runtime transaction context). A mismatch → `ExitResultInvalidError` at reception. The binding exists for provenance and duplicate-protection analysis — it is never a duration measure.

#### 6.4.5. Public API [PROPOSAL]

```python
# exit_contracts/exit_result.py
EXIT_RESULT_V1 = "exit_result_v1"

class EvaluationStatus(enum.Enum):     # EVALUATED, INSUFFICIENT_DATA, INVALID_CONTEXT,
    ...                                # NO_POSITION, DUPLICATE_EVENT, BLOCKED_EVALUATION, ERROR
class TradingOutcome(enum.Enum):       # NO_EXIT, EXIT_CANDIDATE_FULL, EXIT_CANDIDATE_PARTIAL,
    ...                                # PROTECTIVE_LEVEL_UPDATED

@dataclass(frozen=True)
class ExitResult:
    ...

class ExitResultError(ExitContractError): ...
class ExitResultInvalidError(ExitResultError): ...

class ExitResultFactory:
    @staticmethod
    def evaluated(block_instance_id: str, event_binding: EventBinding,
                  outcome: TradingOutcome, payload: Mapping[str, Any]) -> ExitResult: ...
    @staticmethod
    def not_evaluated(block_instance_id: str, event_binding: EventBinding,
                      status: EvaluationStatus, payload: Mapping[str, Any]) -> ExitResult:
        """For every status except EVALUATED; rejects any attempt to attach an outcome."""
```

Relationships (task §5 TC-4 requirement): `evaluation_status` governs whether a bool may exist at all; `trading_outcome` is the owner-ratified meaning of a completed evaluation; `payload` is provenance, never a signal; `event_binding` ties the result to exactly one event; the **adapter** is the only component that may translate a ratified outcome into the decision boundary — and it never manufactures an outcome.

### 6.5. Shared error taxonomy for the new package [PROPOSAL class names over ATD-7 NORMATIVE REQUIREMENT]

ATD-7 classes: `TECHNICAL` (contract violation → exception/journal, state unchanged), `DATA_INSUFFICIENT` (→ non-signal, INSUFFICIENT_DATA / INSUFFICIENT_HISTORY; E-47 path), `SEMANTIC_OWNER` (→ BLOCKED_EVALUATION). Concrete base + classes (pinnable by tests):

```python
# exit_contracts/errors.py
class ExitContractError(Exception): ...            # TECHNICAL base
# per-contract classes as declared in 6.1.5 / 6.2.3 / 6.3.4 / 6.4.5
class ExitContractIndeterminateError(ExitContractError): ...  # DATA_INSUFFICIENT carrier
class ExitContractOwnerBlockedError(ExitContractError): ...   # SEMANTIC_OWNER carrier
```

Every error message carries: contract version, block_instance_id (when known), and the failing field/reason — no data loss, no suggestion of repair.

---

## 7. ExitResult adapter — exact design without unratified trading rules

The adapter is the component the ratification structurally accepted (OD-2 §2.1(2)-(3)) while explicitly withholding the final trading-semantic mapping (§2.2). The design below therefore separates the adapter into two parts: the **fail-closed scaffolding** (implementable now, no mapping needed) and the **mapping table** (empty until the owner ratifies it).

### 7.1. Component contract

- Separate component — never inside, and never implemented by modifying, the protected Decision Engine. [NORMATIVE REQUIREMENT]
- Deterministic and pure: a pure function of `(ExitResult, MappingRules, PolicyBinding)`. No VPM reads or writes; no strategy-parameter decisions; no outcome invention; no truthiness; no missing→False conversion; no bypass of the Decision Engine; no order or fill creation; no clock; no randomness. [NORMATIVE REQUIREMENT ratified posture; mechanics PROPOSAL]
- The adapter consumes `ExitResult` envelopes; it never consumes raw block outputs as booleans.
- Provenance preservation: the adaptation result carries `exit_result_sha256` + `event_binding` + mapping-table version, so every downstream bool is traceable to its exact source result and rule set.

### 7.2. Typed adaptation result (four-way distinction — task §6 requirement) [PROPOSAL]

```python
# exit_contracts/exit_result_adapter.py
MAPPING_TABLE_VERSION_UNRATIFIED = "exit_bool_mapping_v0_empty"   # ships empty

class AdaptedExitKind(enum.Enum):
    MAPPED_TRUE      # determinate True — ONLY after the owner's mapping ratification
    MAPPED_FALSE     # determinate False — ONLY after the owner's mapping ratification
    NO_BOOL          # indeterminate: no boolean value exists for this result
    ADAPTATION_ERROR # typed transaction failure (contract violation)

@dataclass(frozen=True)
class AdaptedExitDecision:
    kind: AdaptedExitKind
    reason: str                       # stable machine-readable reason code
    exit_result_sha256: str
    event_binding: EventBinding
    mapping_table_version: str

class ExitResultAdapter:
    def __init__(self, mapping_rules: MappingRules, policy_binding: PolicyBinding | None): ...
    def adapt(self, result: ExitResult) -> AdaptedExitDecision: ...
```

Semantics of the four kinds against the **existing, unchanged evaluator** (`logic_evaluator.py:415-440` [FACT]):

| AdaptedExitKind | What the wiring glue places into `block_outputs[output_name]` | Existing evaluator behavior (verified) | Decision-layer outcome |
|---|---|---|---|
| `MAPPED_TRUE` | `True` | `value is True` → `FiredRule` | `EXIT_CANDIDATE` (primary exit over any entry, Q-7) |
| `MAPPED_FALSE` | `False` | bool False → `NOT_FIRED` | `EXIT_REJECTED` |
| `NO_BOOL` | **the value is omitted entirely** (key absent) | None/missing → `EXIT_VALUE_MISSING` trace, `INDETERMINATE` | `NO_DECISION` + `EXIT_INDETERMINATE` — **priority over any entry outcome (Q-7)** |
| `ADAPTATION_ERROR` | the value is omitted; the error is journaled in the adapter's provenance record | missing → `EXIT_VALUE_MISSING` (fail-closed) | `NO_DECISION` + `EXIT_INDETERMINATE`; the TECHNICAL error is separately visible in provenance |

The distinction between `NO_BOOL` and `ADAPTATION_ERROR` matters for audit: NO_BOOL is a *normal* indeterminate (data/context/status-driven), ADAPTATION_ERROR is a *contract violation* that must surface in error reporting — but neither may ever become a bool. Existing evaluator semantics for non-bool values: if anything other than a bool or absent value reached the evaluator it would be `EXIT_TYPE_MISMATCH`/INDETERMINATE — the adapter never produces such a value (it either places a bool or omits the key).

### 7.3. Structural safety rules (the fail-closed half — implementable before mapping ratification) [NORMATIVE REQUIREMENT ratified constraints; behavior PROPOSAL]

1. Non-EVALUATED status → `NO_BOOL`, always. No non-EVALUATED status can become an ordinary False (ratification §2.1(5)-(6); task §6).
2. `NO_POSITION` ≠ `NO_EXIT`: `NO_POSITION` → `NO_BOOL` (never False; absence of a position is not evidence that an exit condition evaluated to false).
3. `PROTECTIVE_LEVEL_UPDATED` → `NO_BOOL` under the structural rule "never True" (ratification §2.1(4)); its signal-creating or non-signal representation remains owner-owned.
4. `EXIT_CANDIDATE_PARTIAL` → unmapped → `NO_BOOL`; production of the outcome by executors is frozen out until OD-7 (task §6; ratification §2.1(7)).
5. Unknown/unrecognized outcome or status → `ADAPTATION_ERROR`, never a bool (fail-closed; the vocabulary is closed, so such a value is reachable only via reception of an invalid envelope — §6.4.3 construction and §7.1 reception both refuse it).
6. `ERROR` status → `NO_BOOL`; the underlying transaction failure must preserve transaction integrity (the runtime's block-transaction already guarantees state unchanged on block exception, E-11; the adapter adds no new transaction semantics).
7. Tampered/invalid envelope (hash mismatch at reception) → `ADAPTATION_ERROR` (never adapted).
8. Every `MAPPED_TRUE`/`MAPPED_FALSE` requires an explicit ratified mapping-table entry — no defaults, no inference, no "convenience" mapping (ratification §2.2).

### 7.4. Mapping table design (the owner-owned half) [OWNER DECISION REQUIRED]

```python
@dataclass(frozen=True)
class MappingRules:
    table_version: str                     # "exit_bool_mapping_v0_empty" until ratified
    outcome_to_bool: Mapping[TradingOutcome, bool]   # EXPLICIT entries only; no wildcards

@dataclass(frozen=True)
class PolicyBinding:
    intrabar_policy_version: str           # OD-12 shape; OD-1 rule unresolved
    ambiguous_bar_status: EvaluationStatus = EvaluationStatus.BLOCKED_EVALUATION  # ratified default until OD-1
```

Until the owner ratifies the bool rule table, `MappingRules` ships as the **empty v0 table**: every `EVALUATED` outcome → unmapped → `NO_BOOL`. The adapter's behavior is then uniformly fail-closed and fully testable. The final mapping table is injected **only** as a ratified document-constant in a later authorized stage (precedent: ratified policy constants E-53 `POLICY_V1_RULES`). The exact remaining mapping questions are consolidated in §12.1.

### 7.5. What is implementable before the final mapping vs what stays blocked (task §6 requirement)

| Item | Status before mapping ratification |
|---|---|
| Adapter scaffolding: envelope reception, hash verification, status gating, structural rules (§7.3), empty-table behavior, provenance records, typed errors | **implementable now** (no trading rule involved) |
| Wiring glue mechanics: extract ExitResult-valued outputs, call adapter, place bool or omit key | implementable now — but with the empty table it can only ever omit keys; harmless and testable |
| Adapter tests: non-EVALUATED→no bool; protective→no bool; partial→no bool; unknown→no bool; empty table→no bool; tamper→error; NO_POSITION≠NO_EXIT; determinism; purity (no VPM import — AST check) | **runnable now** |
| Adapter tests asserting `MAPPED_TRUE`/`MAPPED_FALSE` for any specific outcome | **blocked** until the owner's mapping table lands (specified now as future-required tests, §18.5) |
| Any end-to-end exit-fires path | blocked (also blocked by OD-3/OD-1 for the blocks themselves) |

### 7.6. The remaining OD-2 mapping questions to present to the owner (exact)

1. The final bool rule table over `EVALUATED` outcomes: does `EXIT_CANDIDATE_FULL` → `True`? does `NO_EXIT` → `False` or no-bool? is any non-signal representation wanted for `PROTECTIVE_LEVEL_UPDATED`? (ratification §2.2 explicitly reserves these).
2. Confirmation (or amendment) of the `evaluation_status` vocabulary including the proposed `NO_POSITION` addition (§6.4.2).
3. Interpretation of level/share payloads downstream — provenance-only until a consumer is separately authorized (partial execution remains OD-7-gated).

None of these is decided by this document. [OWNER DECISION REQUIRED]

---

## 8. PositionContext provider — exact integration design

The provider is the read-only bridge between VPM public state and the TC-1 envelope. It exists because OD-2b ratified the parallel-channel architecture; it must never become a second position authority.

### 8.1. The fourteen required design points (task §7)

1. **Exact source API.** `VirtualPositionManager.position_view(rid)` (`manager.py:1755` [FACT]) → `PositionView` (frozen; FLAT=None semantics enforced at `model.py:617-624`); plus the VPM public state/version accessors used by the composition root, and `portfolio_view` where slot disambiguation needs it. No private/internals access; no `VirtualPosition` mutation surface. [FACT sources; PROPOSAL usage]
2. **Exact snapshot/view object.** The provider reads the `PositionView` for the bound `rid` (run+instrument+definition+profile keying as practiced by the composition root), converts it field-by-field into the TC-1 position section (§6.1.1 mapping — every field from an existing source), and freezes the envelope. The view object itself is never embedded (decoupling: the envelope is engine-independent).
3. **Exact identity fields.** `runtime_instance_id`, `execution_run_id`, `instrument_id` from the current runtime context (instance identity `identity.py:92-130` composition); `stream_epoch`, `state_version` from VPM public state at read time.
4. **Exact freshness comparison.** Exact equality of all six anchor members against the expected pinned values supplied by the composition root for the current event. **Zero-tolerance**: no tolerance windows, no "close enough", no ordering assumptions. Any mismatch → `PositionContextStaleError` → consuming block sees `INVALID_CONTEXT`. [NORMATIVE REQUIREMENT ratified exact-anchor rule]
5. **Exact N-1 read timing.** Once per event, inside the Stage C provisioning glue, after the runtime has begun processing event N (so the committed state is N-1) and before executors run. Within the single-threaded event transaction no interleaving is possible (§6.1.6).
6. **Concurrent state changes.** Structurally excluded: VPM writes happen only via `vpm.apply` in the composition root's fill path (`composition.py:607` [FACT]), never during block execution; the event loop is sequential. The provider additionally re-verifies the hash at reception (class B), making any unexpected mutation detectable.
7. **FLAT handling.** `PositionView` indicates no position → `PositionContextFactory.build_flat(...)` with the same anchor; all position fields None; `has_position=False`. Never zeros. The consuming block returns `ExitResult(evaluation_status=NO_POSITION)`.
8. **MISSING handling.** View unavailable (None for a technical reason, layer suspended, watermark gap) → provider result status `MISSING` (typed), **no envelope**; consuming block returns `ExitResult(INSUFFICIENT_DATA)`; never conflated with FLAT. [ratified distinguishability]
9. **INVALID handling.** View fails internal consistency (e.g. required fields absent on an open position, hash/anchor tamper) → provider status `INVALID` (typed) → block returns `ExitResult(INVALID_CONTEXT)`.
10. **Multiple/ambiguous positions.** If slot resolution yields more than one candidate for the binding (defensive check mirroring the composition root's `POSITION_VIEW_AMBIGUOUS` precedent `composition.py:820-901` [FACT]) → provider status `INVALID` with reason `AMBIGUOUS_POSITION_SLOT` → fail-closed. Today's VPM keys one position per rid; the check is defensive for future multi-slot evolution.
11. **Deep immutability.** `deep_freeze` + `jsonable_copy` at the boundary; frozen dataclasses; tuples not lists; mappings frozen. The envelope cannot be mutated by any consumer.
12. **Hashing/serialization.** As §6.1.4 — canonical sha256 over the envelope minus the hash; `context_id` derived deterministically.
13. **Error propagation.** Provider outcomes are typed statuses (`OPEN`/`FLAT`/`MISSING`/`INVALID`), never exceptions across the block boundary; exceptions are contained in the provider glue and converted to statuses (TECHNICAL errors journaled in the glue provenance).
14. **Integration point.** A **new glue module outside protected packages** (Stage C; exact path §15.2), invoked at context-provisioning time in the block-execution preparation path; `BlockExecutionContext` v1 remains byte-identical (the context travels by the parallel channel, per ratified OD-2b).

### 8.2. Hard prohibitions (restated as testable invariants)

No provider may mutate VPM (AST test: no reference to `apply`/mutation surfaces); no block may obtain direct mutable access to VPM internals (the envelope is the only channel); no second position source of truth (the provider derives exclusively from VPM public reads). [NORMATIVE REQUIREMENT ratified; enforcement tests §18.3]

### 8.3. Public API [PROPOSAL]

```python
# exit_contracts/providers/position_context_provider.py
class ProviderStatus(enum.Enum):   # OPEN / FLAT / MISSING / INVALID

@dataclass(frozen=True)
class PositionContextResult:
    status: ProviderStatus
    context: PositionContext | None      # present iff OPEN or FLAT
    reason: str | None                   # typed reason for MISSING/INVALID

class PositionContextProvider:
    def __init__(self, vpm_read: VirtualPositionReadFacade, expected_anchor: ExpectedAnchor): ...
    def build_for_event(self, event: RuntimeEvent) -> PositionContextResult: ...
```

`VirtualPositionReadFacade` [PROPOSAL] is a narrow read-only interface implemented by the Stage C glue around the VPM public API (`position_view`, state/version accessors) — keeping the provider testable against a frozen fixture without importing VPM internals. `ExpectedAnchor` carries the six expected anchor values supplied by the composition root for the current event.

---

## 9. HistoricalContext provider — exact integration design

### 9.1. Where closed bars originate and when a bar becomes eligible

Closed bars originate from the accepted `BAR_CLOSED` event stream: `HistoricalDataset` (fail-closed CSV, dataset_sha256) → `InMemoryBarSource` → `HistoricalEventDriver` → runtime protocol acceptance (`instance.py:440-471`) [FACT]. A bar becomes eligible for the window **only after** its `BAR_CLOSED` event is accepted by the protocol (epoch/dedup/sequence checks passed). The single stored bar today is `RuntimeState.last_bar` (exactly one bar [FACT]); the window is the provider's construction over the event flow — not a new storage.

### 9.2. The nine required design points (task §8)

1. **Where bars originate:** as in 9.1; dataset chronology is file-order and fail-closed (E-A0) [FACT].
2. **Eligibility:** accepted qualifying `BAR_CLOSED` only (§6.2.2 rule 1); `MARKET_DATA_UPDATE`/session events never contribute bars.
3. **How prior bars are obtained:** **variant A (dataset window)** — the Stage D glue reads the already-loaded `HistoricalDataset`/bar source (the same object the driver consumes), filters accepted closed bars with `sequence_number < bound_event.sequence_number`, and builds the envelope. Variant C (stateful accumulation, OD-10-gated) remains a per-block alternative if the owner later chooses it in OD-4; the contract (format D) is identical for both. **Variant B (external state service) is not used** (breaks snapshot-restorability; HE-P15 §6.3 comparison) [NORMATIVE REQUIREMENT].
4. **Ordering guarantee:** oldest→newest by `sequence_number` (equivalently by event acceptance order — the protocol guarantees gapless monotone sequence); the factory re-validates strict monotonicity and rejects violations (fail-closed).
5. **Gap representation:** absent bars are absent (§6.2.2 rule 8); the provider does not synthesize or fill; a *contiguity policy* for research datasets (whether gaps are permitted in the owner-passed files) is a dataset-completeness concern already covered by manifest `is_complete` [FACT] — no new policy is introduced here.
6. **Insufficient history reporting:** `status=INSUFFICIENT_HISTORY` when the consumer's declared `min_bars_required` is unmet (§6.2.2 rule 5); threshold values are OD-4 owner semantics; until OD-4 lands, no executor may declare a threshold and the status machinery is tested with non-trading fixtures only.
7. **Current-event duplication prevention:** membership strictly `< bound_event.sequence_number` (§6.2.2 rule 3); factory rejects equality/inequality violations with `HistoricalContextLookaheadError`.
8. **Deterministic replay guarantee:** identical accepted streams → identical envelopes (dataset determinism + protocol determinism + pure factory); verified by replay-equality tests (§18.4).
9. **Lookahead avoidance:** three structural layers — (a) the dataset only contains past bars by construction; (b) the sequence invariant is enforced at factory level; (c) the runtime protocol structurally excludes future events (E-12). No provider code can reach a bar the runtime has not accepted.

### 9.3. Historical/future-streaming sharing (task §8 requirement)

The provider interface is deliberately split: the **envelope (TC-2)** is shared and adapter-blind; the **provisioning** is adapter-specific — historical: dataset window (variant A); streaming: rolling feed buffer maintained by the streaming adapter (variant C-like, with the adapter's own normalization for late/out-of-order data before canonical event creation — §14). The same contract, the same tests for invariants, different providers. No second historical engine and no second event-order system is created. [NORMATIVE REQUIREMENT HE-P15 §6.7]

### 9.4. Public API [PROPOSAL]

```python
# exit_contracts/providers/historical_context_provider.py
class HistoricalContextProvider:
    def __init__(self, bar_window_source: BarWindowSource): ...
    def build_for_event(self, event: RuntimeEvent, *,
                        runtime_instance_id: str, execution_run_id: str,
                        min_bars_required: int | None) -> HistoricalContextResult: ...

@dataclass(frozen=True)
class HistoricalContextResult:
    context: HistoricalContext | None    # None only on provider-level technical failure
    status: HistoricalContextStatus | ProviderFailureStatus
    reason: str | None
```

`BarWindowSource` [PROPOSAL] — a narrow read-only interface over the already-loaded dataset/bar plan (Stage D glue wires it); the future streaming adapter implements the same interface over its rolling buffer. Forbidden dependencies for the provider: decision layer, execution layer, VPM (it needs no position data), broker/network, candidate/*.

---

## 10. Stateful block infrastructure

### 10.1. Which exit blocks actually need state (task §9 assessment)

| Block | Statefulness | Basis |
|---|---|---|
| `initial_stop` | **stateless** | level = pure function of entry price + fraction (B-1) |
| `fixed_target` | **stateless** | level = pure function of entry price + fraction (B-2) |
| `atr_stop` | **conditionally stateful** | variant A provisioning (dataset window) → stateless + provider; variant C (accumulation) → stateful — the choice is OD-4-coupled; catalog currently `stateful=false` (a stateful executor needs a new catalog entry version, E-34/E-35) |
| `trailing_stop` | **stateful** | current level + last-update anchor must persist between events (M-3 carrier); HE-P15 B-4 REQUIRED |
| `break_even` | **conditionally stateful** | one-shot activation semantics (state vs context-fact) is an open OD-6 question (B-5 TBD) |
| `partial_close` | **stateless** | fraction declaration is pure (B-6); the *execution* of partials is OD-7-blocked entirely |
| `time_exit` | **conditionally stateful** | if the FR-1 closed-bar progression carrier is the stateful counter (variant 3 — the spec's technical recommendation, PROPOSAL), the counter is block state; if a ratified provider-based variant (variant 2) is chosen instead, the block stays stateless. Carrier variant selection is a Stage B/C/E scope decision recorded per CORRECTION-01; counting conventions stay OD-3 |

No block's state classification is invented here: all rows trace to HE-P15 block cards B-1…B-7 and §6.4. [NORMATIVE REQUIREMENT / SPEC citations]

### 10.2. Common state-document lifecycle (the ratified strict model)

| Phase | Rule | Layer |
|---|---|---|
| Initialization | a stateful block starts from its declared `initial_state` (empty/zero-payload per block schema — explicit, documented; warm-up semantics are OD-4-coupled for atr/trailing) | block + runtime (existing E-03 `initial_state` contract) |
| Event evaluation | state is read from `BlockExecutionContext.state` (frozen mapping) — the block never mutates in place | existing (E-01/E-03) |
| State update | the block returns `next_state` in `BlockExecutionResult`; JSON-safe; required for stateful, forbidden for stateless (`blocks.py:170-175` region [FACT]) — committed **transactionally only after ALL blocks succeed** (`with_committed_event`) | existing runtime transaction (E-11) |
| Snapshot | whole-RuntimeState snapshot via existing `build_snapshot_envelope` (stamped v2 envelope; per-block documents live inside `RuntimeState.blocks`) | existing (E-C3), unchanged |
| Restore | existing `restore_snapshot` + the new TC-3 strict decode (§6.3.3 behavior table) — fail-closed on version/identity/schema/integrity; no migration, no reset-as-fallback | existing + new library |
| Duplicate-event behavior | protocol rejects duplicates before blocks (E-12) — state never observed twice for one event; FR-4 bar-level dual-count guarantees additionally cover the FR-1 counter (FUTURE REQUIREMENT until E lands) | existing + future |
| Reset | explicit protocol RESET: epoch+1, block state zeroed, journal preserved (E-16) — never invoked by restore logic; any operator-level reset is a separate provenance-bearing act | existing (unchanged) |
| Error handling | block exception → transaction abort, state unchanged, `BlockExecutionError` path (E-11); ExitResult `ERROR` status for intra-block classification | existing |
| Transaction boundary | exactly the runtime's per-event transaction — no new transaction mechanism may be introduced around block state | existing (NORMATIVE REQUIREMENT: "must not introduce state mutation outside the established runtime transaction model") |
| Rollback | automatic within the transaction (no commit on failure); restore-time rollback = typed refusal leaving prior state intact | existing + new |

### 10.3. BAR_CLOSED-only progression rules (restated as binding constraints on this infrastructure)

1. Only **accepted qualifying `BAR_CLOSED` events** may advance the future FR-1 closed-bar progression carrier. [NORMATIVE REQUIREMENT §6.8]
2. `MARKET_DATA_UPDATE`, `SESSION_STARTED`, `SESSION_ENDED`, `RESET_REQUESTED` never advance it. [NORMATIVE REQUIREMENT §6.8.2/6.8.4]
3. The general `sequence_number` is never the carrier, never a bar counter, never a bar-duration measure — for any exit block, any restore/replay logic, and any future bar-progression contract. [NORMATIVE REQUIREMENT §6.8.2]
4. A duplicate `BAR_CLOSED` cannot advance progression twice (protocol dedup now; carrier-level guarantee = FR-4, FUTURE REQUIREMENT). [NORMATIVE REQUIREMENT]
5. The carrier's stored value is validated as a stored counter on restore — **never recomputed from the event sequence** (ratification §4.1(5); deep research §12.3 ratification wording). [NORMATIVE REQUIREMENT]
6. OD-10 does not decide OD-3 counting conventions (entry bar / count start / max_bars boundary / session effects). [NORMATIVE REQUIREMENT ratified §4.2]

---

## 11. Seven exit blocks — individual implementation readiness

### 11.1. Master readiness matrix (16 required attributes per block)

Legend: PC = PositionContext (Stage C), HC = HistoricalContext (Stage D), STATE = TC-3/FR-1 carrier; "blocked OD" lists decisions whose absence blocks the **executor**; infrastructure = contract/provider/state layer readiness.

| Attribute | initial_stop | fixed_target | atr_stop | trailing_stop | break_even | partial_close | time_exit |
|---|---|---|---|---|---|---|---|
| 1 Purpose (catalog) | declarative initial protective level | declarative target price | declarative ATR-based stop | declarative trailing level, updated between bars | move protective level to break-even zone at R-trigger | declarative close fraction | exit after max closed bars in position |
| 2 Catalog contract | `stop_level_decl`, v1.0.0, SPECIFIED | `target_level_decl`, v1.0.0, SPECIFIED | `stop_level_decl`, v1.0.0, SPECIFIED, inputs `candles_ohlcv_closed` (dead metadata) | `stop_level_decl`, v1.0.0, SPECIFIED, inputs `candles_ohlcv_closed` (dead) | `stop_level_decl`, v1.0.0, SPECIFIED | `close_fraction_decl`, v1.0.0, SPECIFIED | `exit_signal_decl`, v1.0.0, SPECIFIED |
| 3 Required inputs (profile) | `stop_fraction` [0;1] (OD-3 value) | `target_fraction` (OD-3 value + disable representation а/б/в/г) | `atr_period` ≥1, `stop_multiplier` >0 (OD-4/OD-3 values) | `atr_period`, `trail_multiplier` (OD-4/OD-5/OD-3 values) | `trigger_r` >0 (OD-6/OD-3 values) | `close_fraction` [0;1] (OD-3 value) | `max_bars_in_position` int ≥1 (OD-3 value + counting conventions) |
| 4 PC dependencies | REQUIRED (entry_price, side, has_position) | REQUIRED (entry_price, side) | CONDITIONAL (anchor — OD-4) | REQUIRED | REQUIRED (entry_price, fees; initial-stop carrier TBD=OD-6) | REQUIRED (remaining_qty, status) | REQUIRED (opened_event_anchor + bars_in_position via FR-1 carrier) |
| 5 HC dependencies | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED |
| 6 State requirements | none | none | CONDITIONAL (variant C) | REQUIRED (level + last-update anchor) | TBD one-shot (OD-6) | none | CONDITIONAL (FR-1 variant 3 counter; or stateless under variant 2) |
| 7 State document requirements | n/a | n/a | ATD-5 document if variant C | ATD-5 document: level, anchor event binding, monotonicity metadata (post-OD-5) | ATD-5 if stateful one-shot (post-OD-6) | n/a | ATD-5 counter document (variant 3): counter value + anchor binding; restore validates stored value, never recomputes |
| 8 Required algorithms | level arithmetic (formula = OD-3) | level arithmetic (OD-3) | ATR computation (convention/period/anchor/warm-up = OD-4) | trailing update rule + monotonicity (OD-5) | R definition incl. fees + one-shot (OD-6) | fraction declaration (bool semantics OD-2; execution OD-7) | counter comparison vs max_bars (threshold boundary + conventions = OD-3) |
| 9 Required event types | BAR_CLOSED (+ any current-event context) | BAR_CLOSED | BAR_CLOSED (window source) | BAR_CLOSED | BAR_CLOSED | BAR_CLOSED | BAR_CLOSED (progression carrier), all events for protocol |
| 10 Required owner decisions | OD-1, OD-2-mapping, OD-3 (value), OD-8 cond., OD-9 (separate) | OD-1, OD-2-mapping, OD-3 (value + disable), OD-8 cond., OD-9 | OD-4, OD-2-mapping, OD-2b cond., OD-3, OD-10 if stateful, OD-1, OD-8, OD-9 | OD-5, OD-4, OD-2b, OD-2-mapping, OD-3, OD-10, OD-1, OD-8, OD-9 | OD-6, OD-2b, OD-2-mapping, OD-3, OD-1, OD-8, OD-9 | **OD-7 (hard)**, OD-2-mapping, OD-2b, OD-3, OD-8, OD-9 | OD-2b (hard), OD-2-mapping, **OD-3 (value + conventions)**, OD-10 (carrier), OD-8, OD-9 |
| 11 Data availability today | PC fields available via VPM views [FACT] | same | HC not built (Stage D); ATR source absent until then | same as atr + no level carrier (M-3) | PC available; initial-stop carrier absent (M-3/M-4) | PC available | PC available; **progression carrier absent** (FR-1 FUTURE REQUIREMENT) |
| 12 Warm-up requirements | none | none | ATR warm-up window (OD-4: availability period) | trailing warm-up (OD-4) + monotonicity from first update (OD-5) | none beyond position existence | none | counter starts per counting conventions (OD-3: entry bar / count start) |
| 13 Intrabar dependencies | OD-1 (stop touched intrabar) | OD-1 | OD-1 (stop) | OD-1 | OD-1 (level → stop semantics) | OD-1 conditional | **none** (not price-based — GAP-5 not applicable; B-7) |
| 14 Test matrix (summary) | determinism; no-position; stale-context; param-range; JSON-safe; integration; parity (B-1) | B-1 + disable-representation tests post-OD-3 | T4 window/no-lookahead; T5 replay/restore if stateful; reset→re-warm-up; parity (B-3) | T5; monotonicity post-OD-5; reset; update-vs-warm-up conflict (B-4) | B-1 + conflicting stop-blocks (F-14) + one-shot post-OD-6 (B-5) | computation-only matrix now; behavioral partials ONLY post-OD-7 (B-6) | non-bar-no-count; duplicate-no-double-count; replay-identity; threshold boundary (parameterized); no-position; stale; RESET; parity (B-7 + CORRECTION-01 contour) |
| 15 Earliest safe implementation stage | executor: Stage H (after G) | Stage H | Stage H (after D+E) | Stage H (after atr_stop; OD-5) | Stage H (OD-6) | **separate task after OD-7 TZ** (outside main path) | **Stage G** (first candidate — fewest dependencies) |
| 16 Explicit blockers | OD-1, OD-3 value, final OD-2 mapping | OD-1, OD-3, final mapping | OD-4 (+OD-10 if stateful) | OD-5, OD-4, OD-10 | OD-6 | OD-7 hard | **OD-3 conventions, final OD-2 mapping, FR-1 carrier implementation (E/G)** |

### 11.2. The four-way implementation classification (task §10 requirement)

| Classification | Blocks |
|---|---|
| **Infrastructure implementation possible now** (no unresolved OD) | all seven — the contracts (B), providers (C/D), state library (E), adapter scaffolding (F), and the FR-1 carrier **format** (B/E) are owner-decision-free |
| **Executor implementation possible now** | **none of the seven** — every executor needs the final OD-2 bool mapping (owner) and its parameter values (OD-3) |
| **Executor implementation blocked** (with the exact unblock set) | time_exit: OD-3 + final OD-2 mapping + FR-1 carrier (E/G) → earliest Stage G. initial_stop/fixed_target: OD-1 + OD-3 + mapping → Stage H. atr_stop: OD-4 (+OD-10 if stateful) → after Stage D/E. trailing_stop: OD-5+OD-4+OD-10. break_even: OD-6. partial_close: OD-7 hard |
| **Full historical lifecycle blocked** | all seven until Stage I harness integration; and any trade-level lifecycle until the research-fill decision (§13) enables positions to exist in research runs (execution remains disabled) |

### 11.3. Do-not-invent discipline (task §10 requirement)

No formulas, no parameter values, no algorithm choices, no thresholds are specified anywhere above — all such choices are owner decisions (OD-1/3/4/5/6/7) or OD-gated stages. The matrix states *dependencies*, never *semantics*. [OWNER DECISION REQUIRED preserved]

---

## 12. Remaining owner decisions — complete blocker register

The accepted three decisions do not close the architecture. The register below reconciles HE-P15 §5/§13, the master roadmap §17, the trading audit §17, and the deep research §13 against the ratification. **This specification changes no OD status in any repository document**; it states the current blocking posture for HE-P16 planning. Recommendation ≠ owner approval.

### 12.1. OD-2 residue — final bool mapping table [OWNER DECISION REQUIRED]

- **Exact question:** which EVALUATED outcomes map to True/False (if any): `EXIT_CANDIDATE_FULL` → True? `NO_EXIT` → False or no-bool? representation of `PROTECTIVE_LEVEL_UPDATED`? treatment of `EXIT_CANDIDATE_PARTIAL` (also OD-7-gated)? confirmation of the proposed `NO_POSITION` evaluation status (§6.4.2)?
- **Why it exists:** ratification §2.2 explicitly withheld the mapping; the evaluator consumes strict bool [FACT]; adapter design ships empty-table fail-closed.
- **Source evidence:** ratification §2; HE-P15 §6.5; deep research §12.1 card.
- **Classification:** trading-semantic (owner).
- **Affected components/stages:** adapter wiring activation (Stage F completion), every executor.
- **Blocks Stage B?** No — scaffolding + empty table are decision-free. **Blocks a specific executor?** All seven.
- **Alternatives:** per-outcome mapping table (recommended — explicit, closed, testable); per-status wholesale mapping (rejected: conflates statuses with outcomes); leaving outcomes permanently unmapped (equivalent to "no exits ever fire" — a valid but degenerate owner choice that must be explicit if chosen).
- **Recommendation (not approval):** ratify an explicit per-outcome table as a versioned document-constant; keep non-EVALUATED statuses structurally no-bool forever.
- **Blocks the first slice?** No (§20).

### 12.2. OD-1 — IntrabarPolicy [OWNER DECISION REQUIRED]

- **Question:** which exit fires when multiple price-based levels are touchable within one bar; gap-through-level semantics; ordering of simultaneous price-based exit signals.
- **Why:** HE-P15 deliberately does not define intrabar ordering (GAP-5); determines exit price and losing-signal audit semantics.
- **Source evidence:** HE-P15 §5.1 OD-1 card; master roadmap §17 row.
- **Classification:** trading-semantic (owner).
- **Affected:** all price-based blocks (initial_stop, fixed_target, atr_stop, trailing_stop, break_even; partial_close conditional).
- **Blocks Stage B?** No. **Blocks executors?** Yes — those five.
- **Default until ratified:** adapter `BLOCKED_EVALUATION` on ambiguous bars (HE-P15 Stage F default; PolicyBinding default §7.4). [NORMATIVE REQUIREMENT]
- **Alternatives/recommendation:** enumerated in the HE-P15 OD-1 card; this document does not restate a preference — the choice changes trading outcomes.
- **Related:** OD-12 (contract form of the policy object — technical, PROPOSED enum/document shape; not owner-blocking for B–F).

### 12.3. OD-3 — numeric parameters, fixed_target disable representation, closed-bar counting conventions [OWNER DECISION REQUIRED]

- **Question:** all block parameter values (stop_fraction, target_fraction, atr_period, stop_multiplier, trail_multiplier, trigger_r, close_fraction, max_bars_in_position); the fixed_target disable representation (variants а/б/в/г from the owner consolidation `bcbeb96`); the closed-bar counting conventions on the FR-1 carrier: is the entry bar counted; does the count start at the entry event or the next closed bar; the exact `max_bars_in_position` threshold boundary; session-transition effects.
- **Why:** HE-P15 forbids literals in definitions; values live only in profiles; the carrier must support any convention choice without conflating event/bar sequence (§6.8.5).
- **Classification:** trading-semantic (owner). **OD-10 does not decide it; this specification does not select values.** [NORMATIVE REQUIREMENT ratified §4.2]
- **Blocks Stage B?** No. **Blocks:** every executor's values; time_exit additionally needs the counting conventions.
- **Recommendation:** ratify values per block incrementally; ratify conventions before Stage G.

### 12.4. OD-4 — ATR convention, availability period, price anchor, warm-up [OWNER DECISION REQUIRED]

- **Question:** ATR formula convention (e.g. Wilder vs simple range mean — enumerated in the HE-P15 card, not restated as preference), the availability period, the price anchor for the stop, warm-up semantics; also the HC provisioning choice per block (variant A provider vs variant C accumulation) and the INSUFFICIENT_HISTORY thresholds.
- **Affected:** atr_stop, trailing_stop; Stage D threshold semantics.
- **Blocks Stage B/D mechanics?** No (provider mechanics are threshold-free). **Blocks atr/trailing executors?** Yes.
- **Classification:** trading-semantic (owner); provisioning variant has a technical component (PROPOSAL: variant A default).

### 12.5. OD-5 — trailing algorithm and monotonicity [OWNER DECISION REQUIRED]

- **Question:** the trailing update rule and its monotonicity invariant; the level-carrier details (M-3).
- **Affected:** trailing_stop (max dependency count in the family).
- **Blocks Stage B/E?** No (state format is trade-neutral). **Blocks trailing executor?** Yes.

### 12.6. OD-6 — break-even R definition, fees, one-shot behavior [OWNER DECISION REQUIRED]

- **Question:** definition of R (incl. fee treatment), one-shot activation carrier (block state vs context fact), interaction with the initial-stop level carrier (M-3/M-4).
- **Blocks break_even executor?** Yes. Stage B? No.

### 12.7. OD-7 — partial-close protected contract changes [OWNER DECISION REQUIRED, HARD]

- **Question:** a separate owner-authorized TZ for PD-5/ED-5 new versions: FSM partial status/transition, partial fill contract, quantity_basis, avg-entry-price rule under chains, chain idempotency, glue multi-transition behavior (NOT VERIFIED today — deep research §13 item 6).
- **Source evidence:** HE-P15 B-6; ratification §2.1(7) (no partial-close workaround); master roadmap TE-07 ("highest-risk change").
- **Blocks:** partial_close entirely (computation may be exercised only as non-trading fixture math); Stage B–F unaffected.
- **Never:** no partial-close workaround may be introduced under OD-2's authority. [NORMATIVE REQUIREMENT]

### 12.8. OD-8 — first research strategy composition [OWNER DECISION REQUIRED]

- **Question:** which definition/profile/block composition constitutes research experiment #1 (Stage G/H sequencing confirmation).
- **Blocks:** Stage G acceptance criteria definition (the fixture definition is NON-TRADING regardless; OD-8 concerns the first *research* strategy).

### 12.9. OD-9 — execution authorization [OWNER DECISION REQUIRED, ALWAYS SEPARATE]

- **Question:** whether/when `execution_enabled=True` ever (sandbox first; separate act; roadmap assumes OFF).
- **Posture [NORMATIVE REQUIREMENT]:** remains OFF; nothing in HE-P16 enables it; research-scoped virtual fills are NOT OD-9 (see §13). The trading audit's warning is adopted verbatim: research-fill mode and live execution are separate questions; neither is activated by this document.

### 12.10. OD-12 / OD-13 (PROPOSED, technical) [PROPOSAL — owner visibility, not blocking]

- **OD-12** — IntrabarPolicy contract form (document+version vs profile field vs code constant). Technical; needed before Stage F activation; PROPOSED default: versioned document-constant (precedent E-53).
- **OD-13** — streaming entry-time semantics (wall-clock entry timestamp; anchor `event_time=None` today). Needed for Gate F metrics duration semantics only; PROPOSED: bars-only duration for historical; adapter-supplied time for streaming, carried without changing the E-77 anchor.

### 12.11. OD-11 — PositionContext freshness: reconciled with the accepted exact anchor [RESOLVED-BY-RATIFICATION for the PositionContext channel]

The previously-PROPOSED OD-11 asked: exact anchor equality (variant a) vs bounded staleness (variant b). The ratified OD-2b §3.1(4)-(5) **accepts the six-member anchor with exact equality and fail-closed mismatch** — i.e., variant (a) — for the PositionContext channel. Consequence: **no separate freshness decision remains for TC-1**; bounded-staleness is closed for this channel (a future bounded-freshness contract for a *different* surface would require its own explicit owner act). The formal renaming of OD-11's status in HE-P15's register is an owner documentation act; this specification cannot edit that document and does not. [NORMATIVE REQUIREMENT + disclosure]

### 12.12. OD-L1 — ledger accounting summary deferral [OWNER DECISION REQUIRED for Gate D]

`position_accounting_summary` is absent from ledger v1 by owner decision (H7.4 OD-13=B; `ledger.py:925-926` [FACT]). Gate D metrics reconciliation either needs a ledger-level summary (schema v-next — owner act) or accepts journal-derived reconciliation only. Blocks: D′ reconciliation assertions; not Stage B–G.

### 12.13. OD-H1 — H7.6 durability blockers [OWNER DECISION REQUIRED for the durability track]

B-1/B-2/B-3 whitelists + real-Windows validation. Blocks the H7.6 track only; HE-P16 historical research runs in-memory and is unaffected.

### 12.14. OD-T0 — stale metadata refresh [OWNER-VISIBLE, TECHNICAL]

`__stage__` markers vs conftest pin (the K5/R13 trap). Doc-only refresh in an authorized micro-stage; the conftest pin must move in the same stage. Blocks nothing in HE-P16; part of Stage T-0 (§17).

### 12.15. Research-fill mode [OWNER DECISION REQUIRED — raised by the trading audit]

See §13 — carried as a distinct decision; strictly distinct from OD-9.

### 12.16. Minimum complete decision set for HE-P16 Stage B–F

**None beyond what is already ratified.** Stage B (contracts + adapter scaffolding), Stage C (PC provider), Stage D (HC provider mechanics), Stage E (state infrastructure + FR-1 carrier format), and D′ (results/metrics buildable) can all start with zero further decisions. The next decision event is required **before Stage G** (`time_exit` executor): final OD-2 mapping + OD-3 values/conventions. [Derived from the register above; PROPOSAL-level sequencing per master roadmap §16.]

---

## 13. Research-only virtual fill question

### 13.1. The architectural issue (independent audit finding)

A complete trade-level historical research cycle requires virtual fills and VPM position transitions. Current historical production execution is **hard-disabled at three independent layers** [FACT §5.2(9)], so no research run can produce a position today; research comparisons are decision-only. The trading audit surfaced this as a distinct owner question (its §17 NEW row): how may research runs obtain virtual fills while production research assemblies remain hard-disabled? **This decision is not automatically authorized by OD-2/OD-2b/OD-10** (ratification §5 explicitly excludes it) and is not OD-9 (live execution). [OWNER DECISION REQUIRED]

### 13.2. Alternatives analyzed (task §12 required criteria)

| Criterion | A. Continue decision-only until separate authorization | B. Strictly isolated research-scoped virtual-fill lane | C. Other (evaluated: none superior) |
|---|---|---|---|
| Safety boundary | strongest today (zero fills anywhere) | must be a **new, separately-named lane** (e.g. research-run config constant distinct from `execution_enabled`), default-off, opt-in per run, with the same guard-ladder pattern as the existing engine gate; no broker/network path regardless | — |
| Reuse of existing virtual execution contracts | n/a | **full reuse** — the lane would call the same `VirtualExecutionEngine.process_allowed_decision` with `ExecutionConfig(execution_enabled=True)` **scoped to the research run object only**, never to the production HE-3 assembly (`VirtualRunConfig` remains field-less [FACT]) | a "research engine" fork would duplicate semantics — rejected |
| Impact on VPM | none | VPM stays sole lifecycle/PnL owner; fills flow through the existing apply path; dedup/epoch guards unchanged | — |
| Impact on Audit Ledger | none | ledger records the lane's records identically (RECONCILED pipeline); run-level provenance must distinguish lane-enabled runs (RunSpec/config identity) | — |
| Deterministic replay | preserved | preserved — virtual fills are deterministic (ED-5 full-fill, next-bar-open pricing, no rounding [FACT]) | — |
| Testability | current | strong — the disabled-mode behavior is already fully tested; the lane adds the enabled-mode contour already covered by the VE suite (312) | — |
| Risk of accidental production activation | zero | the central risk; mitigations: (i) `VirtualRunConfig` stays structurally without the flag (protected file unchanged); (ii) lane exists only in a research-run assembly type; (iii) AST/regression test asserting the HE-3 builder cannot enable; (iv) separate explicit owner act to introduce the lane at all | — |
| Future streaming compatibility | neutral | the lane's semantics are adapter-blind (same canonical contracts) | — |
| Required owner authorization | already current state | **a separate explicit owner act creating the lane** (config schema, allowed assemblies, audit-provenance rule) | — |

### 13.3. Recommendation [PROPOSAL — OWNER DECISION REQUIRED; NOT IMPLEMENTED; NOT AUTHORIZED]

**Alternative B is architecturally superior** *when* the owner wants trade-level research (it reuses the proven engine, keeps VPM/ledger ownership, preserves determinism, and is testable), while **Alternative A is the correct default today** and costs nothing to continue. The recommendation of this specification: keep A now; if the owner ratifies B, create it as a separately-specified lane with its own TZ, allowlist, and evidence package — never by flipping the existing HE-3 assembly. Research-scoped virtual fills and real/live execution remain permanently separate decisions. This document does not implement either and does not treat either as approved. [OWNER DECISION REQUIRED]

---

## 14. Shared core — historical and future streaming

### 14.1. Shared vs adapter-specific (the ratified HE-P15 §6.7 split, restated with the task's exact lists)

**Shared — ONE trading semantic core, single owner each** [NORMATIVE REQUIREMENT]:

- strategy definitions (H.2) and parameter profiles;
- strategy runtime (H.3 instance/transaction/protocol) and block contracts;
- block catalog and registry (promote discipline);
- **ExitResult (TC-4) and its adapter semantics**;
- **PositionContext semantics (TC-1)** and **HistoricalContext semantics (TC-2)**;
- decision pipeline (H.6 → H7.0 → H7.1 → H7.2.5);
- risk semantics (H7.2.5);
- VPM (H7.3 — sole position/PnL owner);
- virtual execution contracts (H7.5);
- audit semantics (glue + H7.4);
- accounting semantics (VPM-computed, transported verbatim by results — never recomputed).

**Adapter-specific — per environment** [NORMATIVE REQUIREMENT]:

- data source (CSV dataset vs live feed normalization);
- event driver (deterministic plan vs streaming producer);
- clock (`SimulationClock.advance_to` discipline vs feed clock implementing the same discipline);
- persistence (H7.6 wiring vs streaming-local durability decisions);
- run orchestration (single-run driver vs session orchestration);
- execution authorization boundary (the disabled-by-default posture applies to **both**; any enablement is the separate OD-9/research-fill acts).

### 14.2. The eight questions (task §13)

1. **How historical events enter the shared core:** as canonical `RuntimeEvent`s from `HistoricalEventDriver` singleton batches through the composition root — already the case [FACT].
2. **How streaming events enter the same core:** the future streaming adapter normalizes feed data into the same canonical `RuntimeEvent` contracts (its own `stream_epoch`/`sequence_number`/`event_time` discipline, late/out-of-order normalization **inside the adapter before canonical event creation**) and calls the same composition root. Never a second engine.
3. **How event identity is preserved:** the identity triple `(stream_epoch, sequence_number, event_id)` is produced by each adapter under the same rules (gapless, dedupable, monotone time with equality legal); the runtime protocol enforces them identically regardless of origin [FACT mechanisms].
4. **How ordering is preserved:** intra-stream `(sequence_number, event_id)` order is never time-reordered (G-1); cross-stream merge (future streaming) uses the existing min-head deterministic merge with canonical-json fallback [FACT `event_loop.py:100-178`].
5. **How duplicate detection is preserved:** `event_id` dedup at the protocol, identical for both adapters; triple dedup at the decision-stream reader for records [FACT].
6. **How state restore remains deterministic:** snapshots are content-stamped and identity-bound; restore is strict (ratified OD-10); replay of the same stream reconstructs identical state (D1/D2 precedents [FACT]); streaming epochs (reconnect) start new epochs — restore semantics unchanged.
7. **How parity will be tested:** parity suite T-2 (Gate F): identical normalized streams via both adapters → identical decision/signal/verdict streams, identical VPM transitions, identical audit digests modulo `processing_timestamp`, identical result documents (audit §15; master roadmap §12.4). The TC-1/TC-2 contracts are shared, so provider parity reduces to window-equality tests.
8. **Why a second trading engine is forbidden:** it would fork decision/risk/position semantics, break the single-ledger audit integrity model, duplicate ~10,000 tested LOC, and forfeit the determinism proofs — the audited Option-A rejection [FACT-based reasoning; NORMATIVE REQUIREMENT posture].

### 14.3. Run identity vs streaming session identity [PROPOSAL]

RunSpec binds a *run*; a streaming session spans runs/epochs. Session identity must be adapter-local and never merged into RunSpec identity (trading audit §10.4). Recorded here so the future Gate F design inherits the boundary.

---

## 15. Exact package and module design

### 15.1. Repository-convention check (task §14 requirement — do not accept the layout blindly)

Current conventions [FACT]: top-level flat packages per layer (`decision_engine/`, `risk_gate/`, `virtual_position/`, `virtual_execution/`, `audit_ledger/`, `execution_audit_glue/`, `decision_stream/`, `signal_interpretation/`, `runtime_orchestration/`, `durable_persistence/`, `historical_engine/`), with the two legacy stage trees nested (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`, `Samsung_V4_STAGE_H3/...`). Tests live in `<package>/tests/`. Import directions are strictly layered (§5.2, audit §3.1).

The deep-research layout (top-level `exit_contracts/` package with `providers/` subpackage and `tests/`) **matches the repository conventions** and is adopted with concretization below. The alternative (submodules inside `historical_engine`) was rejected: it would make the future streaming adapter depend on the CSV/historical package — the wrong direction (audit §7.1 Option B weakness) [PROPOSAL-REJECTED with rationale].

### 15.2. Module table (exact paths, responsibilities, surfaces, stages)

| Module (exact path) | Responsibility | Public surface | Dependencies (allowed) | Forbidden dependencies | Errors | Tests | Stage |
|---|---|---|---|---|---|---|---|
| `exit_contracts/__init__.py` | Stage B public API only: the four envelope classes, factories, adapter scaffolding, error classes, version constants. Provider facades are added only in their respective later provider stages. | re-exports only already-existing submodules | own submodules | everything outside the package except stdlib | — | import-surface test | B; provider exports C/D |
| `exit_contracts/versioning.py` | supported-version gates (ATD-8) + version errors | `SupportedVersions`, `UnsupportedVersionError` | stdlib | all repo packages | `UnsupportedVersionError` | version-gate unit tests | B |
| `exit_contracts/errors.py` | error taxonomy (§6.5) | `ExitContractError` + family | stdlib | all repo packages | — | error-pinning tests | B |
| `exit_contracts/position_context.py` | TC-1 envelope (§6.1) | `PositionContext`, `PositionSection`, `PositionContextFactory`, errors | `errors.py`, `versioning.py`, H.2 `validators.canonical`, `validators.immutability` | `virtual_position`, decision/execution layers, broker/network/candidate | `PositionContextInvalidError`, `PositionContextStaleError` | C-1…C-10 (§18.2) | B |
| `exit_contracts/historical_context.py` | TC-2 envelope (§6.2) | `HistoricalContext`, `ClosedBarRecord`, `HistoricalContextFactory`, errors | same as above | same | `HistoricalContextLookaheadError`, `HistoricalContextInsufficientError`, `HistoricalContextInvalidError` | HC-1…HC-8 | B |
| `exit_contracts/state_document.py` | TC-3 format library (§6.3) | `StateDocument`, `StateDocumentCodec`, errors | same as above | **`strategy_runtime`** (explicitly), everything else | `StateDocumentVersionError`, `StateDocumentIdentityError`, `StateDocumentInvalidError` | S-1…S-12 | B (format) / E (lifecycle) |
| `exit_contracts/exit_result.py` | TC-4 envelope (§6.4) | `ExitResult`, `EventBinding`, `EvaluationStatus`, `TradingOutcome`, `ExitResultFactory`, errors | same as position_context | same | `ExitResultInvalidError` | R-1…R-10 | B |
| `exit_contracts/exit_result_adapter.py` | adapter (§7) | `ExitResultAdapter`, `MappingRules`, `PolicyBinding`, `AdaptedExitDecision`, `AdaptedExitKind`, `MAPPING_TABLE_VERSION_UNRATIFIED` | `exit_result.py`, stdlib | `virtual_position`, decision_engine (imports), execution layers, broker/network/candidate | adapter typed errors | A-1…A-12 | B (scaffolding) / F (wiring activation post-mapping) |
| `exit_contracts/providers/position_context_provider.py` | provider over VPM public read API (§8) | `PositionContextProvider`, `PositionContextResult`, `ProviderStatus`, `VirtualPositionReadFacade` | `position_context.py`; **`virtual_position` public API** (PositionView, manager accessors) — read-only | decision/execution/signal/risk layers, broker/network/candidate, VPM mutation surfaces | provider typed statuses | P-1…P-12 (§18.3) | C |
| `exit_contracts/providers/historical_context_provider.py` | provider over the dataset window (§9) | `HistoricalContextProvider`, `HistoricalContextResult`, `BarWindowSource` | `historical_context.py` | decision/execution layers, `virtual_position` (not needed), broker/network/candidate | provider statuses | HC-P-1…HC-P-8 | D |
| `exit_contracts/tests/` (package-internal unit tests) | per-module matrices | — | the package | — | — | runs under the package test dir | B… |
| **Glue (OUTSIDE protected packages, new files):** `exit_glue/position_context_wiring.py` [PROPOSAL name] | Stage C provisioning call-site: builds `ExpectedAnchor` from the composition context, invokes the provider, delivers the envelope by the parallel channel; journals provenance | functions | `exit_contracts`, the composition context objects (read-only) | modifications of any protected file | — | G-1…G-6 | C |
| **Glue:** `exit_glue/exit_result_wiring.py` [PROPOSAL name] | Stage F block_outputs preparation: finds ExitResult-valued outputs, adapter, places bool or omits key | functions | `exit_contracts` | modifications of `decision_engine/decision_input.py` (protected) or any protected file | — | A-W-1…A-W-6 | F |
| Executors (Stage G/H, new files, e.g. `exit_blocks/time_exit.py`) | per-block pure executors | `TimeExitExecutor(BlockExecutorProtocol)` | `exit_contracts`, H.3 block protocol types | protected packages (read-only imports only per existing executor precedent) | `BlockExecutionError` family | per-block matrices | G/H |

Note: the exact glue package name is an implementation-level decision (deep research §13 item 2); the guarantee-relevant boundary is "no protected-package import, no protected-package modification". [PROPOSAL]

### 15.3. Dependency direction and acyclicity proof (task §14 requirement)

```
H.2 validators (canonical_sha256, deep_freeze, jsonable_copy)      [existing, protected, read-only import]
        ▲
exit_contracts core (versioning/errors/4 envelopes)                 [NEW]
        ▲                    ▲
providers (C/D) ──▶ virtual_position PUBLIC API (read-only)        [existing, protected, read-only import]
exit_result_adapter (B/F scaffolding) ──▶ exit_result.py only
glue (C/F) ──▶ exit_contracts + composition-context objects (read-only)
executors (G/H) ──▶ exit_contracts + H.3 block protocol types (read-only)
decision pipeline / VPM / execution / audit / H.3 / H.2 ── import NOTHING new  [unchanged]
```

Acyclicity argument: the new subgraph adds edges only **into** existing packages (never from them); within the new package the edges are strictly: `errors/versioning` ← envelopes ← providers/adapter ← glue/executors; no module imports a higher layer; the provider→VPM edge is one-way read-only. The existing one-way doctrine already proven by import scan (§3.2; audit §3.1) is preserved. A permanent AST import-direction test (T8 pattern) re-verifies acyclicity on every regression run. [PROPOSAL structure; FACT baseline directions]

### 15.4. Explicit import prohibitions [NORMATIVE REQUIREMENT posture; enforcement PROPOSAL]

The new package and all glue/executors must never import: broker namespaces; network execution packages; `candidate/*` (frozen legacy — only the H.2 compat bridge touches it [FACT]); protected decision-engine internals beyond nothing (the adapter consumes block_outputs mappings, not DE internals); mutable VPM internals (public read API only); `strategy_runtime` internals from the envelope modules (state_document.py: none at all). Enforcement: AST allowlist tests per package (T8 lineage) + per-stage regression.

---

## 16. Protected surface and change allowlist

### 16.1. Files that must remain byte-identical (task §15)

**All tracked files except the exact per-stage allowlist of new files.** Concretely [FACT inventory at `d511faa5`; method = HE-P15 §12 SHA-256 manifest]:

- Protected contract packages: H.2 (`strategy_definitions`, `parameter_profiles`, `block_registry` incl. the immutable catalog JSON, `validators`, `compat`), H.3 (`strategy_runtime` incl. blocks/state/events/identity/lifecycle/manager, `runtime_test_blocks` + fixture catalog);
- Protected pipeline packages: `decision_engine`, `decision_stream`, `signal_interpretation`, `risk_gate`, `virtual_position`, `virtual_execution`, `audit_ledger`, `execution_audit_glue`, `durable_persistence`, `runtime_orchestration`;
- Protected application layer: `historical_engine` core modules (data_source, clock, event_driver, virtual_integration, results, production_blocks, registration) — **new sibling modules may be ADDED by later authorized stages, existing files not modified**;
- All previous-stage tests (the 12 regression packages + the focused HE-P15 suite) — byte-identical; extending the HE-P15 suite's AST package list is itself a protected-file change requiring separate owner authorization;
- All normative documents (the five inputs of §0.1 and every other stage report);
- `candidate/*` and `verification/*` (frozen/external harnesses);
- Execution safety boundaries (the three-layer disable) are behaviorally protected by their owning files above.

### 16.2. Per-stage change allowlist (task §15; normative for every future implementation task)

| Stage | Exact new files allowed | Existing files potentially modified | Forbidden | Pre/post manifests |
|---|---|---|---|---|
| B | the 8 core `exit_contracts` modules (`__init__`, `versioning`, `errors`, `position_context`, `historical_context`, `state_document`, `exit_result`, `exit_result_adapter`) + the package-internal test suite (§15.2 rows 1–8, 10) | **none** | everything else | SHA-256 of all 1,020 tracked files before/after; only allowlisted additions may appear |
| C | `exit_contracts/providers/position_context_provider.py`, `exit_contracts/providers/__init__.py`, provider tests, `exit_glue/position_context_wiring.py` [PROPOSAL name], glue tests | **none** | everything else | same method |
| D | `exit_contracts/providers/historical_context_provider.py`, provider tests, dataset-window glue | **none** | everything else | same |
| E | state lifecycle extensions in `exit_contracts/state_document.py` (+ tests); FR-1 carrier **format** module [PROPOSAL: `exit_contracts/bar_progression.py`] | **none** (format only; counting conventions stay OD-3) | everything else | same |
| F | `exit_glue/exit_result_wiring.py` [PROPOSAL name] + wiring tests | **none** (decision_input.py untouchable) | everything else | same |
| G | `exit_blocks/time_exit.py` (or repo-agreed path) + fixture definition + matrix tests; **catalog changes only via the public `promote` API at runtime, never by editing the JSON** | **none** | catalog JSON file edit | same |
| H | per-block executor files + tests | **none** | catalog JSON file edit | same |
| D′ | results/metrics modules (TC-5/6) as new files (results-layer extension per its own TZ) | none in HE-P16 scope | accounting recompute anywhere | same |
| I/J | harness/streaming modules per their own TZs | none in HE-P16 scope | — | same |

**Stop condition (binding for every stage):** any protected hash change, any modification/deletion of a tracked file outside the allowlist, or any untracked artifact at verification time → **STOP**, report, rollback, separate owner authorization required. No blanket authorization such as "modify whatever is necessary" exists anywhere in this plan. [NORMATIVE REQUIREMENT ratification §5]

### 16.3. Test-harness extension note

The HE-P15 focused suite's AST package list does not include the new package (it cannot — the package did not exist). Making the import-direction tests cover `exit_contracts` requires editing that protected test file. Options: (a) a new package-internal AST test now, and a separate owner-authorized one-line extension of the HE-P15 suite later; (b) immediate owner authorization for that one-line change in the Stage B task. Recommended: (a) — zero protected changes in Stage B. [PROPOSAL]

---

## 17. Implementation roadmap — dependency-correct

Reconciles master roadmap §16, HE-P15 §14, trading audit §13, and the ratification §6 sequencing with the now-ratified decisions. Stage A is complete (Gate A satisfied at `d511faa5`).

### 17.1. Stage dependency graph (acyclic; task §16 requirement)

```
A-0 (ratification) ── DONE at d511faa5
        │
        ▼
      B (contracts + adapter scaffolding)  ──▶ Gate A2 acceptance
        │
        ├──────────────┬───────────────┐
        ▼              ▼               ▼
      C (PC provider)  D (HC provider)  E (state infra + FR-1 carrier format)
        │              │               │
        └──────┬───────┴───────────────┘
               ▼
        F (adapter wiring activation — needs final OD-2 mapping)   [scaffolding already in B]
               ▼
        G (first exit block time_exit — needs OD-3 + final mapping + FR-1 carrier semantics)
               ▼
        H (remaining blocks in dependency order)
               ▼
        I (integration harness over ratified subset)

      D′ (trade results + metrics) ── independent branch, parallelizable from B onward
               ▼
      E′ (run store + research orchestrator; needs D′ + G/H subset)

      J (streaming adapter + parity) ── LAST (after C..H stable)
      T-0 (regression runner) ── parallel-safe with everything
```

**Critical parallelism rule [NORMATIVE REQUIREMENT ratification §6]:** if one task depends on another task's output, it must not start until that output is complete, reviewed, and committed. Only genuinely independent tasks may run in parallel. Non-parallelizable boundaries: B→(C,D,E); (C,D,E)→F; F→G; G→H ordering inside the family; D′→E′; everything exit-block-related behind the respective OD ratifications; **F and G share the block_outputs boundary → strictly sequential**; two tasks must never modify the same contracts simultaneously. T-0 and D′ (new-file-only, disjoint areas) are parallel-safe with each other and with B.

### 17.2. Stage specifications

For every stage: purpose / prerequisites / exact deliverables / file allowlist / forbidden changes / dependencies / owner decisions required / tests / evidence / acceptance criteria / rollback / parallelism.

#### Stage A — Owner decision ratification — **COMPLETE**

- Purpose: ratify OD-2 structural B, OD-2b B, OD-10 strict restore.
- Deliverable: `HE_P16_OWNER_DECISION_RATIFICATION_OD2_OD2B_OD10.md`, committed at `d511faa5` [FACT — verified in §3].
- Acceptance: ratification recorded in the repository (done). Evidence: the commit + hash `21b030f8…`.
- No code. Rollback: n/a (documentation act).

#### Stage B — Shared contracts TC-1…TC-4 + adapter scaffolding (HE-P16 core)

- Purpose: implement the four envelopes + validators + versioning + error taxonomy + adapter scaffolding with the **empty v0 mapping table**.
- Prerequisites: Gate A (satisfied).
- Can all four be implemented in one isolated stage? **Yes** — they share the versioning/error/canonicalization infrastructure, none imports a protected package, and none requires an unresolved owner decision. The FR-1 carrier *format* (ATD-5 counter document) is included here as a state-document family; its *counting conventions* remain OD-3-blocked. [PROPOSAL scope, consistent with master roadmap §16.1 B]
- Deliverables: `exit_contracts/` package per §15.2 (8 core modules + package-internal tests, §16.2 row B) — exact file allowlist §16.2 row B.
- Forbidden: any existing-file modification; any import outside the allowlist; any behavior beyond fail-closed scaffolding (no bool can be produced — structurally impossible with the empty table).
- Dependencies: none (new files only).
- Owner decisions required: **none**.
- Tests: C-1…C-10, HC-1…HC-8, S-1…S-12, R-1…R-10, A-1…A-12, versioning/error tests (§18.2–§18.6); package-internal AST import-allowlist test.
- Evidence: commit-bound test run records (exact commands + Python/pytest versions + counts), protected-file SHA-256 manifest before/after, `git status` clean apart from the allowlist.
- Exit gate (= Gate A2, contract-layer acceptance — verification **follows** implementation per master roadmap §2.5.6): envelopes frozen + sha256 self-verification verified; absence≠zero verified; fail-closed validation verified; JSON-safe verified; version gates verified; adapter cannot emit a bool (empty table) verified; full per-package regression green; protected hashes unchanged; spec↔code traceability map updated.
- Rollback: delete the new package (nothing references it — verified: zero references today [FACT]).
- Parallelism: none (everything downstream depends on it).

#### Stage C — PositionContext provider

- Purpose: provider over the VPM public read API + Stage C wiring glue; exact anchor; FLAT/MISSING/INVALID handling.
- Prerequisites: Gate A2 (B accepted).
- Deliverables: `exit_contracts/providers/position_context_provider.py` (+ `__init__`, tests) + `exit_glue/position_context_wiring.py` [PROPOSAL name] per §16.2 row C.
- Forbidden: VPM mutation; protected-file modification; any second position authority.
- Dependencies: B. Owner decisions: **none** (anchor equality is ratified; OD-11 absorbed §12.11).
- Tests: P-1…P-12 + G-1…G-6 (§18.3) — including the no-VPM-mutation AST check and N-1 snapshot tests against the real VPM public API.
- Acceptance: provider suite green; stale-anchor → INVALID_CONTEXT verified; FLAT=None verified; regression green; hashes unchanged.
- Rollback: delete new modules. Parallelism: pairwise with D and E (disjoint files/contracts) after review-and-commit of B.

#### Stage D — HistoricalContext provider

- Purpose: deterministic closed-bar window over the dataset (variant A); INSUFFICIENT_HISTORY machinery; replay equality.
- Prerequisites: Gate A2. Dependencies: B. Owner decisions: none for mechanics (threshold values = OD-4, later; `min_bars_required=None` until then).
- Deliverables per §16.2 row D. Tests: HC-P-1…HC-P-8 (§18.4).
- Acceptance: window invariants verified (order/closed-only/no-duplication/no-future); deterministic reconstruction verified; provider suite green; regression green.
- Rollback: delete new modules. Parallelism: pairwise with C/E.

#### Stage E — Stateful infrastructure + FR-1 carrier format

- Purpose: strict state-document lifecycle wired to the existing snapshot/restore (unchanged); FR-1 carrier **format** (stateful BAR_CLOSED-only counter document) with FR-4 idempotency guarantees as contract machinery; counting conventions stay OD-3.
- Prerequisites: Gate A2. Dependencies: B. Owner decisions: none (OD-10 ratified strict).
- Deliverables per §16.2 row E. Tests: S-13…S-24 state-matrix extension (§18.4 state block).
- Acceptance: restore round-trip through the real snapshot/restore; all strict-restore refusals verified; BAR_CLOSED-only progression verified at format level; regression green.
- Rollback: delete new modules. Parallelism: pairwise with C/D.

#### Stage F — ExitResult adapter wiring

- Purpose: wire the adapter into block_outputs preparation via new glue; **activation of signal-creating mappings only after the owner's table lands**.
- Prerequisites: C (for context inputs in the wiring path) + E (for stateful wiring) — per master roadmap; the wiring *scaffolding* exists since B.
- Deliverables per §16.2 row F. Owner decisions: **final OD-2 mapping required for activation**; OD-12 (policy object form) for the PolicyBinding shape — PROPOSED default documented §12.10; OD-1 default BLOCKED_EVALUATION until ratified [NORMATIVE REQUIREMENT].
- Tests: A-W-1…A-W-6 + the blocked-for-now T6-semantics assertions (§18.5) on the real evaluator.
- Acceptance: zero bool produced pre-mapping (proven by test); wiring is pure; decision layer untouched; regression green.
- Rollback: remove the wiring glue only. Parallelism: **sequential with G** (shared boundary).

#### Stage G — First safe Exit Block (`time_exit`) — **not assumed implementable**

- Purpose: first executor end-to-end on a NON-TRADING fixture definition.
- Readiness verdict (task §16 requirement — verified, not assumed): `time_exit` is the correct first candidate (no OD-1/OD-4/OD-5/OD-6 dependencies; B-7) **but it is blocked until**: (1) the final OD-2 bool mapping is ratified and the mapping table lands; (2) OD-3 provides `max_bars_in_position` value **and** the counting conventions; (3) the FR-1 carrier (Stage B/E format) is activated with those conventions. [OWNER DECISION REQUIRED ×2]
- Prerequisites: F (wiring boundary) + E (carrier) + OD-2-mapping + OD-3.
- Deliverables: executor file + catalog promote via public API + NON-TRADING fixture definition + full B-7 matrix + end-to-end event→decision→(no order, disabled)→audit RECONCILED (HE-P12 harness precedent).
- Tests: §18.6 row time_exit. Acceptance: matrix green; zero unauthorized orders/fills; RECONCILED×5; protected hashes unchanged. Rollback: block not registered (no default execution, E-04). Parallelism: none with F/H.

#### Stage H — Remaining Exit Blocks (dependency order)

- Order by dependency (task §16): `initial_stop` → `fixed_target` (OD-1/OD-3) → `atr_stop` (Stage D/E + OD-4) → `trailing_stop` (Stage E + OD-5, after atr_stop — shared historical contour) → `break_even` (OD-6). **`partial_close` ONLY after the separate OD-7 TZ — outside the main path.** The order is dependency-driven; if OD ratifications arrive out of order, the family follows its dependency graph rather than a forced sequence.
- Per block: own matrix + promote + tests; same evidence/rollback pattern (not registered until green).

#### Stage D′ — Trade Results and Metrics (Gate D)

- Purpose: TC-5 trade records sourced read-only from RECONCILED journals (PnL verbatim, never recomputed); TC-6 metrics over result+trade documents; VPM remains the sole PnL source.
- What can be built independently now (task §16 requirement): the extraction/join/schema layer over frozen fixtures and existing journal contracts — execution-disabled-safe; trade-level *value* appears only after positions exist (research-fill decision / OD-9), but the layer is built now to be ready and proven with fixture-level transitions via the harness.
- Prerequisites: none for contract design; implementation parallel-safe with B…H (disjoint areas). Owner decisions: metric definitions partially owner-gated (OD-L1 for ledger-level reconciliation; open-position treatment).
- Tests: §18.7 D′ rows (join/reconciliation/PnL-verbatim/zero-delta buckets). Rollback: delete modules.

#### Stage E′ — Run Store and Research Orchestrator (Gate E)

- Purpose: **TC-7 run store + comparator, strictly separate from the T-0 regression runner** (master roadmap de-overlap correction §2.5.6: T-0 implements no run-store functionality, not even scaffolding); multi-run experiments; failed-run records; experiment identity = run ids + comparison spec hash.
- Prerequisites: D′ + G/H subset. Tests: §18.7 E′ rows. Rollback: delete package.

#### Stage J — Future streaming adapter and parity (Gate F) — LAST

- Purpose: streaming adapter producing canonical RuntimeEvents; parity suite T-2; durability decision separate (H7.6 track). Prerequisites: C…H stable. OD-13 considered for metrics duration semantics. OD-9 still gates any execution. Tests: §18.7 J rows.

#### T-0 — Regression & tooling floor (parallel-safe now)

- Purpose: executable per-package regression runner (12-package protocol, fail-fast, summary JSON) + self-test; optional stale-metadata refresh (OD-T0) as an owner-visible micro-stage with the conftest pin moved in the same stage. Explicitly out of scope: run store/comparison (TC-7/E′). Deliverable: `scripts/run_regression.py` [PROPOSAL] — script-only, no package changes. Acceptance: one command reproduces the commit-bound counts of the tree it runs on.

### 17.3. Non-parallelizable boundaries — explicit list (task §16 requirement)

1. B → (C, D, E): contracts must be accepted (Gate A2) before providers build on them.
2. (C, D, E) pairwise-parallel only after B is committed; they touch disjoint files.
3. C+F→G; F and G share the block_outputs boundary → sequential.
4. G → H family ordering (dependency-based).
5. D′ → E′.
6. Any OD-gated executor behind its OD ratification.
7. No two tasks modifying the same contracts simultaneously — ever.
8. Dependent tasks must not be launched in parallel before their required input deliverables are completed, reviewed, and committed [NORMATIVE REQUIREMENT ratification §6].

---

## 18. Test architecture — complete acceptance matrix

Labeling for every test (task §17 requirement): **[EXISTING]** existing production test; **[NEW-UNIT]** new contract unit test; **[INTEGRATION]** integration test; **[CONTRACT-SIM]** contract simulation (proves contract shape, never production behavior); **[FUTURE]** future-required test (specified now, activated by a later ratified stage); **[FIXTURE]** non-trading test fixture. A contract simulation is never cited as production-behavior proof (HE-P15 test-name discipline, observed [FACT]).

### 18.1. The protected regression floor

The 12 accepted per-package suites (§3.3 counts) + the focused HE-P15 suite (41). Every stage re-runs the full protocol (T-0 runner when available; per-package invocation — merged sessions fail on conftest collisions [FACT]). [EXISTING]

### 18.2. Contract tests — TC-1/TC-2/TC-3/TC-4 unit matrices [NEW-UNIT]

| Test (proposed id) | Contract | Proves |
|---|---|---|
| `test_pc_frozen_immutability` | TC-1 | envelope/section frozen; mutation attempt raises |
| `test_pc_canonical_hash_roundtrip` | TC-1 | recomputed sha256 equals stored; byte-stable |
| `test_pc_tamper_detection` | TC-1 | any field mutation → hash mismatch → INVALID_CONTEXT |
| `test_pc_json_safety` | TC-1 | jsonable round-trip; no exotic types |
| `test_pc_version_rejection` | TC-1 | unknown `position_context_version` → typed refusal |
| `test_pc_unknown_field_rejection` | TC-1 | extra field → construction error |
| `test_pc_missing_field_rejection_open` | TC-1 | OPEN with any required section field absent → construction error |
| `test_pc_identity_binding_fields` | TC-1 | all six anchor members present and compared |
| `test_pc_flat_none_semantics` | TC-1 | FLAT: has_position=False, fields None — never zeros |
| `test_pc_open_payload_validation` | TC-1 | ranges (price>0, qty>0, fees≥0), closed vocabularies |
| `test_pc_missing_distinct_from_flat` | TC-1(+provider) | MISSING is a provider status, no envelope; FLAT is an envelope |
| `test_pc_invalid_distinct_from_missing` | TC-1(+provider) | INVALID ≠ MISSING ≠ FLAT — three typed outcomes |
| `test_pc_no_numeric_zero_substitution` | TC-1 | no absent field ever becomes 0/0.0 |
| `test_pc_no_truthiness_conversion` | TC-1 | no bool coercion anywhere in validation paths |
| `test_hc_chronological_ordering` | TC-2 | oldest→newest enforced; violation rejected |
| `test_hc_closed_bars_only` | TC-2 | factory consumes only qualifying closed-bar records |
| `test_hc_current_event_not_duplicated` | TC-2 | member sequence == bound sequence → lookahead error |
| `test_hc_future_event_rejected` | TC-2 | member sequence > bound sequence → lookahead error |
| `test_hc_sequence_not_bar_counter` | TC-2 | contract text/behavior: sequence is identity metadata; no bar-index API exists |
| `test_hc_gaps_preserved_no_synthesis` | TC-2 | absent bars absent; no fill/interpolation |
| `test_hc_insufficient_history_typed` | TC-2 | declared minimum unmet → INSUFFICIENT_HISTORY, never partial window |
| `test_hc_deterministic_reconstruction` | TC-2 | identical streams → identical envelopes (sha256 equal) |
| `test_hc_replay_equality` | TC-2 | replay → same envelope hash |
| `test_sd_strict_version_gate` | TC-3 | older AND newer schema versions → typed refusal, no migration |
| `test_sd_identity_mismatch_refusal` | TC-3 | foreign block_instance_id → refusal |
| `test_sd_hash_integrity_via_runtime_envelope` | TC-3 | containing snapshot tamper → existing StateIntegrityError (unchanged H.3) |
| `test_sd_missing_required_field_refusal` | TC-3 | typed refusal |
| `test_sd_unknown_field_refusal` | TC-3 | typed refusal (no tolerance) |
| `test_sd_no_silent_reset_on_restore_failure` | TC-3 | restore failure leaves prior state intact; no reset fallback |
| `test_sd_roundtrip_through_real_snapshot_restore` | TC-3 | encode→RuntimeState.blocks→snapshot→restore→decode equal [INTEGRATION] |
| `test_er_all_statuses_construction` | TC-4 | all seven statuses constructible; outcome iff-rule enforced both directions |
| `test_er_invalid_status_outcome_combinations` | TC-4 | every forbidden pairing rejected |
| `test_er_missing_outcome_forbidden_at_evaluated` | TC-4 | EVALUATED without outcome → error |
| `test_er_hash_tampering_rejected` | TC-4 | mutation → reception failure |
| `test_er_invalid_event_binding_rejected` | TC-4 | binding mismatch → error |
| `test_er_unknown_outcome_rejected` | TC-4 | closed vocabulary |
| `test_er_error_path_preserves_payload` | TC-4 | ERROR status carries diagnostics, no outcome |

### 18.3. PositionContext provider tests [NEW-UNIT + INTEGRATION]

| Test | Proves |
|---|---|
| `test_prov_pc_exact_anchor_match_passes` | equality accepted |
| `test_prov_pc_stale_version_rejected` | state_version mismatch → INVALID_CONTEXT |
| `test_prov_pc_stale_epoch_rejected` | stream_epoch mismatch → INVALID_CONTEXT |
| `test_prov_pc_foreign_run_rejected` | execution_run_id mismatch |
| `test_prov_pc_foreign_instrument_rejected` | instrument_id mismatch |
| `test_prov_pc_foreign_instance_rejected` | runtime_instance_id mismatch |
| `test_prov_pc_hash_mismatch_rejected` | state_sha256 member mismatch |
| `test_prov_pc_missing_vpm_view_typed` | view unavailable → MISSING status, no envelope |
| `test_prov_pc_invalid_view_typed` | inconsistent view → INVALID status |
| `test_prov_pc_ambiguous_slot_fail_closed` | multiple candidates → INVALID/AMBIGUOUS |
| `test_prov_pc_n1_snapshot_no_lookahead` | envelope matches committed N-1 state, not current-event effects [INTEGRATION with real VPM public API] |
| `test_prov_pc_no_vpm_mutation` | AST + behavior: no mutation surface reachable from provider |
| `test_glue_pc_parallel_channel_no_bec_v1_change` | BlockExecutionContext v1 byte-identical; context delivered by the parallel channel [INTEGRATION] |

### 18.4. HistoricalContext provider and state lifecycle tests

Provider [NEW-UNIT + INTEGRATION]: `test_prov_hc_window_from_dataset`; `test_prov_hc_eligibility_after_acceptance_only`; `test_prov_hc_ordering_strict`; `test_prov_hc_min_bars_none_until_od4`; `test_prov_hc_insufficient_history_typed`; `test_prov_hc_no_current_event_duplication`; `test_prov_hc_deterministic_replay` (same dataset+events → same sha256); `test_prov_hc_no_lookahead_invariant`.

State [NEW-UNIT + INTEGRATION, extend §18.2 SD block]: snapshot; restore; identity mismatch; version mismatch; hash corruption; missing required field; unknown field; interrupted persistence (existing recovery semantics unchanged); duplicate event (protocol-level, existing [EXISTING] + carrier-level [FUTURE]); reset; no auto-migration; no silent reset; BAR_CLOSED-only progression; non-bar-does-not-count; duplicate-BAR_CLOSED-no-double-count [CONTRACT-SIM now, becomes runnable executor behavior at G]; restored-counter-never-recomputed [FUTURE].

### 18.5. ExitResult and adapter tests

ExitResult matrix is §18.2 ER block. Adapter [NEW-UNIT; the T6-semantics integration uses the real evaluator]:

| Test | Proves | Runs before mapping? |
|---|---|---|
| `test_ad_empty_table_produces_no_bool_for_every_outcome` | fail-closed default | yes |
| `test_ad_non_evaluated_status_no_bool` | all six non-EVALUATED statuses | yes |
| `test_ad_no_position_never_false` | NO_POSITION → NO_BOOL (≠ NO_EXIT) | yes |
| `test_ad_protective_update_never_true` | structural rule | yes |
| `test_ad_partial_candidate_blocked` | unmapped → NO_BOOL; executors must not emit (OD-7) | yes |
| `test_ad_unknown_mapping_fails_closed` | unknown outcome/status → ADAPTATION_ERROR, never a bool | yes |
| `test_ad_tampered_envelope_error` | hash verify first | yes |
| `test_ad_determinism_purity` | same input → same output; no clock/random | yes |
| `test_ad_no_forbidden_imports` | AST: no VPM/decision/execution imports | yes |
| `test_ad_mapped_true_only_after_ratification` | MAPPED_TRUE behavior | **[FUTURE] blocked** |
| `test_ad_mapped_false_only_after_ratification` | MAPPED_FALSE behavior | **[FUTURE] blocked** |
| `test_ad_real_evaluator_true_false_none_nonbool` | evaluator semantics preserved (T6 lineage): True→fired; False→not_fired; None→EXIT_VALUE_MISSING; non-bool→EXIT_TYPE_MISMATCH — **all via the real `ExitLogicEvaluator`** [INTEGRATION] | yes (exercises the no-bool path + evaluator unchanged) |
| `test_glue_er_no_order_no_fill_no_activation` | wiring produces no orders/fills; execution still disabled [INTEGRATION] | yes |
| `test_glue_er_decl_is_not_signal_without_mapping` | decl ≠ signal (P-15 lineage) | yes |

### 18.6. Full historical integration tests [INTEGRATION; specified now, runnable from Stage G onward]

`test_e2e_deterministic_event_stream`; `test_e2e_entry_decision` (fixture strategy, existing machinery); `test_e2e_exit_declaration_evaluation` (post-G); `test_e2e_vpm_state_consistency`; `test_e2e_audit_reconciliation` (5×RECONCILED); `test_e2e_result_extraction`; `test_e2e_zero_unauthorized_orders_fills`; `test_e2e_reproducibility` (byte-identical repeats); `test_e2e_prefix_invariance` (D2 lineage); `test_e2e_failure_rollback` (transaction abort leaves prior state). Per-block matrices: `test_exit_block_matrix_<block>` [FIXTURE non-trading].

### 18.7. Later-stage matrices (condensed)

D′ [FUTURE until D′]: trade-results join; PnL-verbatim (bit-exact vs CLOSED transition delta); Σ trade deltas == position accounting totals (reconciliation; OD-L1-coupled); metrics formula tests on frozen fixtures; zero-delta → BREAKEVEN bucket. E′: run-store write-once; identity-equality comparison; failed-run record persisted. J: `test_parity_identical_streams` (both adapters → identical DC/verdicts/transitions/digests modulo processing_timestamp). T-0: runner self-test; commit-bound count reproduction.

### 18.8. Anti-conflation assertions (permanent)

No SPEC/CONTRACT-SIM test asserts production behavior; no FIXTURE executor is cited as production evidence; every stage report labels its executed vs inspected tests; test counts never transferred between commits.

---

## 19. Determinism, lookahead, and accounting invariants

The dedicated invariant register (task §18). For each: owner (responsible component), enforcement layer, test, failure behavior. [FACT for existing mechanisms; NORMATIVE REQUIREMENT for ratified rules; PROPOSAL for new-enforcement tests]

| # | Invariant | Owner | Enforcement | Test | On failure |
|---|---|---|---|---|---|
| I-1 | Identical normalized event streams produce identical semantic outputs | H.3+pipeline | content-addressed identity + gapless sequence + monotone time + dedup | determinism suites (K-D1/D2, pack_10) [EXISTING]; T-2 parity [FUTURE] | fail-closed stop; investigation before any stage proceeds |
| I-2 | No future event can enter the current context | providers + protocol | protocol ordering (E-12); factory sequence invariant | `test_hc_future_event_rejected`, `test_prov_pc_n1_snapshot_no_lookahead` | typed refusal (INVALID_CONTEXT / lookahead error) |
| I-3 | PositionContext uses the correct pinned prior state | provider glue | exact six-member anchor equality | P-matrix | PositionContextStaleError → INVALID_CONTEXT |
| I-4 | `sequence_number` is causal order, not a bar counter | HE-P15 §6.8.2 normative; all modules | spec ban + no bar-index API + test | `test_hc_sequence_not_bar_counter`; spec-assertion tests [EXISTING T4/T5 lineage] | design defect — STOP; no workaround permitted |
| I-5 | Only qualifying BAR_CLOSED advances the future bar progression carrier | FR-1 carrier (Stage B/E format, G semantics) | carrier update rule + protocol | state matrix carrier rows [FUTURE→runnable at G] | counter refuses non-bar advancement (typed) |
| I-6 | Duplicate BAR_CLOSED cannot increment twice | protocol + carrier | event dedup now; carrier idempotency (FR-4) | duplicate tests | no double count (protocol); carrier-level typed anomaly |
| I-7 | Non-bar events cannot advance the counter | carrier | update rule | non-bar-does-not-count tests | typed refusal |
| I-8 | VPM is the sole source of position lifecycle | VPM | `apply` sole write point; PositionContext read-only channel | `test_prov_pc_no_vpm_mutation`; AST | any second writer = architecture violation — STOP |
| I-9 | VPM is the sole source of position PnL | VPM | PnL computed exactly once at close (`state_machine.py` [FACT]) | VPM suite [EXISTING] | STOP |
| I-10 | Trade Results copy PnL verbatim | results layer D′ | extraction read-only from RECONCILED journals | PnL-verbatim test [FUTURE] | reconciliation mismatch → Gate D fails |
| I-11 | Metrics never recalculate trade PnL | metrics D′ | layering contract | formula tests + reconciliation assertion | Gate D fails |
| I-12 | Audit records reconcile with the virtual position lifecycle | glue+ledger | hash chain + RECONCILED-only | audit suites [EXISTING]; e2e reconciliation | quarantine/stop (existing) |
| I-13 | Missing data never becomes zero | all new contracts | validating factories; FLAT=None | `test_pc_no_numeric_zero_substitution` etc. | construction/reception refusal |
| I-14 | Invalid context never becomes an exit signal | adapter + blocks | status gating | `test_ad_non_evaluated_status_no_bool` | NO_BOOL (INDETERMINATE path) |
| I-15 | No unratified mapping can create a True decision | adapter | empty v0 table; explicit entries only | `test_ad_empty_table_produces_no_bool_for_every_outcome` | NO_BOOL |
| I-16 | No partial close before OD-7 | executors + FSM | vocabulary freeze-out; FSM has no partial transitions (protected) | `test_ad_partial_candidate_blocked`; FSM suite [EXISTING] | UNSUPPORTED_OPERATION / refusal |
| I-17 | No broker/network access | whole repo | AST allowlists per package [EXISTING] | import scans | STOP |
| I-18 | No automatic execution activation | HE-3 + VE | three-layer disable [FACT §5.2(9)] | execution-disabled triple proof [EXISTING] | STOP; separate owner act required to change |
| I-19 | No strategy parameter changes by HE-P16 | H.2 profiles | values only in profiles; no literals in definitions [FACT] | H.2 suites [EXISTING] | STOP |
| I-20 | No protected contract changes without explicit authorization | every stage | §16 manifest method | per-stage SHA-256 manifest | STOP + owner authorization |

---

## 20. First implementable slice — recommendation

### 20.1. Alternatives compared (task §19 requirement)

| Criterion | A. TC-1..TC-4 only | B. TC-1..TC-4 + adapter scaffolding + PositionContext provider + wiring glue | C. All contracts + both providers + state infra + adapter scaffolding |
|---|---|---|---|
| Dependency completeness | contracts exist but TC-1 is provable only against synthetic fixtures; the provider is the natural proof of TC-1 | TC-1 fully proven against the real VPM public API; TC-2/TC-3 unit-proven (providers follow) | complete infra layer proven |
| Testability | unit-only for envelopes | unit + real-integration for TC-1 (strongest evidence per line of code) | maximum, but review surface grows |
| Risk | lowest | low (new files only; provider is read-only over public APIs; exact-anchor rule is ratified) | moderate (more new surface per single review) |
| Protected surface impact | zero | zero | zero |
| Independent deliverability | yes | yes | yes |
| Future rework risk | provider would land in a second task anyway (no rework, just delay) | none — provider design fully determined by ratified OD-2b | none |
| Blocked by remaining owner decisions? | no | **no** (mapping stays empty; provider needs no OD; anchor equality ratified) | no (D thresholds = None until OD-4; state conventions = OD-3-gated but format-only) |

### 20.2. Recommendation

**Option A — Stage B only: TC-1…TC-4 + adapter scaffolding.** This is the recommended first implementation task. It is the smallest coherent contract-layer delivery, has no dependency on a provider, requires no unresolved trading-semantic owner decision, and preserves the dependency graph in §17.1. Stage C is deliberately excluded.

- **New files (allowlist):** the eight Stage B core modules listed in §16.2 row B — exit_contracts/__init__.py, versioning.py, errors.py, position_context.py, historical_context.py, state_document.py, exit_result.py, exit_result_adapter.py — plus package-internal tests only. No providers/ package, provider facade, or exit_glue/ file is created in Stage B.
- **Exact APIs:** TC-1…TC-4 and adapter scaffolding as §6.1.5/§6.2.3/§6.3.4/§6.4.5/§7.2. All proposed signatures remain PROPOSAL; implementation may refine internals but may not change public semantics or owner-ratified boundaries.
- **Exact tests:** §18.2 C-1…C-10, HC-1…HC-8, S-1…S-12, R-1…R-10, A-1…A-12, versioning/error tests, JSON/canonical-hash/immutability tests, and a package-internal AST import-allowlist/acyclicity test. Provider tests P-1…P-12 and glue tests G-1…G-6 are explicitly deferred to Stage C.
- **Exact forbidden paths:** every existing tracked file; all production packages; all previous-stage tests; providers/*; exit_glue/*; decision_engine/*; strategy_runtime/*; virtual_position/*; catalog JSON; configuration; all existing documentation. Stage B is new-files-only.
- **Exact acceptance gates:** Gate 0 + Gate 1 + Gate 2 + Gate 4 (state-document contract correctness) + Gate 5 (empty-table adapter proof) + Gate 6 + Gate 7 + Gate 8. Gate 3 provider acceptance is deferred to C/D; Stage B must still prove that its envelopes reject invalid/stale data structurally, without claiming provider integration.
- **Rollback:** delete only the Stage B allowlisted new files. No existing file is restored or rewritten because none may change.
- **SHA protection:** generate a pre-stage SHA-256 manifest for all tracked files; post-stage every pre-existing tracked-file hash must match exactly. Only the exact Stage B additions may appear. Record the manifest and git status evidence.
- **Evidence requirements:** exact commands, environment, commit-bound test output, pre/post manifests, import graph result, and updated specification-to-code traceability in the Stage B report.

**Mandatory boundary:** Stage C MUST NOT begin in the same task, branch delivery, or parallel GLM assignment. Stage B must first be delivered, independently reviewed, accepted, and committed. Only then may Stage C be specified against the actual accepted Stage B APIs.

### 20.3. Unresolved items that do NOT block Stage B

Final OD-2 bool mapping (adapter remains empty-table/fail-closed); OD-3 values and counting conventions; OD-1/OD-4/OD-5/OD-6/OD-7 (no Exit Block executor is implemented); OD-8; research-fill decision (no fills anywhere); OD-L1/OD-H1/OD-T0. These do not authorize any signal-producing mapping, executor, order, fill, or execution activation. [PROPOSAL verified against §12]

### 20.4. Stage C entry gate — explicit sequential dependency

Stage C (PositionContext provider) may start only after all of the following are true:

1. Stage B delivery exists on main and its exact commit SHA is recorded.
2. Stage B has passed independent review against §6, §15, §16.2 row B, §18.2, and §21.
3. All Stage B tests and the required protected regression are green, with commit-bound evidence.
4. The pre/post SHA-256 manifests prove every pre-existing tracked file is byte-identical.
5. The Stage B public API is inspected and frozen as the input contract for Stage C.
6. The owner/assistant explicitly opens Stage C; no dependent work starts merely because Stage B ZIP was delivered.

Only after this gate may Stage C create providers/position_context_provider.py, provider exports, exit_glue/position_context_wiring.py, and their tests under §16.2 row C. Stage C must use the actual accepted Stage B API, not an assumed or speculative interface.
---

## 21. Implementation quality gates

Mandatory gates for every HE-P16 implementation stage (task §20). A stage that fails any gate stops and reports; gates are never waived.

| Gate | Meaning | Exact criteria |
|---|---|---|
| **Gate 0 — Baseline integrity** | the tree is what it claims to be | exact baseline commit recorded; clean working tree before start; all prior reports present at their recorded hashes (§0.1); Python/pytest versions recorded |
| **Gate 1 — Contract correctness** | the contracts are what §6 specifies | exact schemas per §6; version constants; hashing round-trips; immutability (frozen) verified; fail-closed behavior verified (all §18.2 rows green) |
| **Gate 2 — Dependency correctness** | the graph is acyclic and allowlisted | AST import scan: only allowlisted imports; no forbidden packages (§15.4); acyclicity assertion green |
| **Gate 3 — Context correctness** | no lookahead; exact anchor; deterministic history | §18.3/§18.4 provider matrices green; N-1 timing verified; replay equality verified |
| **Gate 4 — State correctness** | strict restore; no auto-migration; identity+hash checks | §18.2 SD block + §18.4 state extension green; behavior table §6.3.3 fully pinned |
| **Gate 5 — Adapter correctness** | no unratified bool; no truthiness; no missing→False | §18.5 rows marked "yes" green; the empty-table proof test green; MAPPED_* tests absent/blocked |
| **Gate 6 — Safety** | nothing executable was enabled | no orders/fills in any test run; AST: no broker/network imports; execution-disabled triple proof unchanged; no strategy/parameter change |
| **Gate 7 — Regression** | the protected floor is intact | full 12-package per-package protocol green (commit-bound counts recorded); byte-identical protected-file SHA-256 manifest; zero unintended modifications (`git status` = allowlist only) |
| **Gate 8 — Evidence** | results are reproducible and auditable | reproducible commands; exact environment; commit-bound results; test output archived in the stage report; SHA-256 manifest; source-to-spec traceability (§22) updated |

---

## 22. Traceability matrix

Every major requirement traced (task §22). "Normative source" = the accepted document+section; "current evidence" = repository fact at `d511faa5`; "target module/test" = this specification's plan; all target items are PROPOSAL until implemented.

| Requirement ID | Normative source | Current source evidence | Target module | Target test | Stage | Owner decision |
|---|---|---|---|---|---|---|
| TC-1 PositionContext | HE-P15 ATD-2/§6.2; ratification §3 | VPM public views `manager.py:1755`, `model.py:617-624`; 5-field BEC `blocks.py:61-69` | `exit_contracts/position_context.py` | §18.2 C-1…C-10 | B | OD-2b (ratified); vocabulary confirmation (§12.1) |
| TC-2 HistoricalContext | HE-P15 ATD-4/§6.3 | BAR_KEYS `events.py:92`; dataset chronology `data_source.py:474+,572+,598+` | `exit_contracts/historical_context.py` | HC-1…HC-8 | B | OD-4 (thresholds/values, later) |
| TC-3 State Document | HE-P15 ATD-5/§6.4; ratification §4 | `state.py:101-104,123-176,318-351,356-374,431-527`; `identity.py:92-130` | `exit_contracts/state_document.py` | S-1…S-12 + state matrix | B/E | OD-10 (ratified strict) |
| TC-4 ExitResult | HE-P15 ATD-6/§6.5; ratification §2 | evaluator `logic_evaluator.py:415-440`; frozen DecisionResult (`decision_model.py:39-100` region) | `exit_contracts/exit_result.py` | R-1…R-10 | B | final bool mapping (§12.1) |
| OD-2 | ratification §2 | — | adapter + glue | A-matrix, A-W | B/F | structure ratified; mapping OWNER DECISION REQUIRED |
| OD-2b | ratification §3 | composition provisioning `composition.py:820-901` [FACT] | provider + wiring | P-1…P-12, G-1…G-6 | C | ratified (incl. exact anchor; OD-11 absorbed §12.11) |
| OD-10 | ratification §4 | restore machinery `state.py:431-527`; RESET E-16 | state_document + lifecycle tests | SD matrix | B/E | ratified strict |
| FR-1 closed-bar progression carrier | HE-P15 §6.8.3 (variant 3 recommended, PROPOSAL); §6.8.4 FUTURE REQUIREMENT | no counter anywhere; ban verified (grep [FACT]) | `exit_contracts/bar_progression.py` [PROPOSAL] | carrier rows of state matrix | B/E (format), G (semantics) | OD-3 (conventions); carrier variant = scope confirmation |
| FR-2 counting conventions | HE-P15 §6.8.5 | — | — (owner card) | parameterized boundary tests | G | **OD-3** |
| FR-3 ExitState per block | HE-P15 §6.4 | runtime mechanics exist; no production stateful block [FACT] | executor state payloads (G/H) | per-block matrices | G/H | per-block ODs |
| FR-4 bar-level idempotency/dual-count guarantees | HE-P15 §6.8.4 | protocol dedup exists; carrier-level absent | carrier machinery | duplicate-no-double-count tests | E/G | — |
| FR-5 streaming adapter / shared runtime | HE-P15 §6.7 | adapter absent [FACT] | streaming adapter (J) | T-2 parity | J | — |
| Execution-disabled invariant | HE-P15 §14 rules; ratification §5 | three-layer disable [FACT §5.2(9)] | unchanged | triple proof [EXISTING] | all | OD-9 separate |
| VPM accounting ownership | master roadmap §8.1; ratification §3.2/§5 | `apply` sole write point; PnL once at close [FACT] | unchanged | VPM suites [EXISTING] | all | — |
| Seven Exit Blocks | HE-P15 §7 B-1…B-7; catalog [FACT] | 0 executors; 3 fixture entry blocks only | `exit_blocks/*` (G/H) | per-block matrices | G/H | OD-1/3/4/5/6/7 per block |
| Historical/streaming parity | HE-P15 §6.7; master roadmap §12 | composition root adapter-blind [FACT] | shared contracts + adapters | T-2 parity | J | — |
| Declaration ≠ signal | HE-P13 P-15; HE-P15 §6.5(2) | evaluator bool-only [FACT] | adapter gating | `test_glue_er_decl_is_not_signal_without_mapping` | B/F | — |
| No-lookahead invariant | HE-P15 §6.2(3)/§6.3(4) | protocol + factory | providers | lookahead tests | C/D | — |
| Fail-closed indeterminate path | HE-P15 §6.5(4); E-46/E-47 | evaluator INDETERMINATE priority Q-7 [FACT] | adapter | A-matrix | B/F | — |

---

## 23. Risks, rollback, and explicit non-goals

### 23.1. Risk register (top risks with mitigations)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Adapter mapping ratification stalls → exit layer structurally complete but inert | medium | schedule only | by design: fail-closed scaffolding is useful and testable without the mapping; no rework needed when the table lands |
| Provider/anchor mismatch discovered late (e.g. state_version semantics differ from expectation) | low-medium | Stage C rework | Stage C tests bind to the real VPM public API before any executor exists; exact-anchor rule is ratified and binary |
| FR-1 carrier variant choice revisited after Stage E | low | format rework | carrier is format-only in B/E; semantics (OD-3) land in G; variant selection recorded per CORRECTION-01 as scope confirmation |
| Protected-file drift by an implementing agent | low | critical | §16 manifest method + stop condition; Gate 7 blocks acceptance |
| Research-fill lane conflated with OD-9 or auto-enabled | low | critical (safety) | §13 keeps it a separate decision; AST/triple-proof tests permanent; ratification §5 exclusion quoted in every relevant stage |
| `bars_in_position` temptation to derive from sequence numbers | medium | correctness (premature exits) | §6.8.2 ban restated in TC-1/TC-2/§10.3; tests pin the ban; the field is DEFERRED, not computed |
| Vocabulary drift (new statuses/outcomes invented by implementers) | medium | contract integrity | closed enums; unknown-value rejection tests; expansion requires new version + justification |
| Multi-position transition per decision (M-5-adjacent glue behavior) | NOT VERIFIED today | OD-7-time analysis | explicitly carried as an OD-7-TZ item (deep research §13.6); nothing in HE-P16 depends on it |

### 23.2. Rollback procedures

Every stage's rollback is **deletion of its new files only** (nothing references them — verified per stage by the import-scan test); no data migration exists to undo (strict restore forbids migration); protected files are never touched, so no protected rollback is ever needed. A stage failing acceptance returns the tree to `git status` = allowlist-empty by deletion, re-verified by the SHA-256 manifest.

### 23.3. Explicit non-goals (task §21/§23)

This specification does NOT: implement anything; create any package/code/tests; ratify the final OD-2 bool mapping or any trading semantics; select OD-3 values or counting conventions; choose OD-1/OD-4/OD-5/OD-6 resolutions; authorize partial close (OD-7); enable execution in any form (OD-9); authorize or create a research-fill lane (§13); modify BlockExecutionContext v1; create a second Exit Engine, second position authority, second state engine, second historical engine, or second event-order system; conflate RuntimeState with ExitState, `sequence_number` with bar count, or declaration with execution; promise compatibility with the legacy Samsung bot (NOT VERIFIED, separate audit); design live broker connectivity (permanently out of scope until separate owner acts).

---

## 24. Final self-audit

Performed against task §23 checklist; every item answered with the section of this document that embodies it:

1. **Re-read the owner ratification** — done; its exact scope and non-decisions are restated in §4 and bounded throughout.
2. **No unratified trading mapping approved** — the adapter ships an empty v0 table; every signal-creating mapping is OWNER DECISION REQUIRED (§7.3-§7.6, §12.1).
3. **No live or broker execution authorized** — §0.3, I-17/I-18, §23.3; execution remains disabled at three layers [FACT].
4. **No research-fill lane treated as approved** — §13 is explicitly OWNER DECISION REQUIRED, alternatives analyzed, nothing implemented.
5. **Partial close remains blocked** — §12.7, I-16, §23.3; ratification §2.1(7) quoted.
6. **OD-3 counting conventions remain unresolved** — §12.3; FR-2 stays owner-owned; the carrier supports any convention (§10.3(6)).
7. **PositionContext does not modify BlockExecutionContext v1** — parallel channel per ratified OD-2b (§6.1, §8.1(14)); test G-1 pins it.
8. **Decision Engine remains unchanged** — adapter is external; no decision_engine import anywhere in the new design (§15.2 forbidden column); test `test_ad_no_forbidden_imports`.
9. **VPM remains the sole position/PnL owner** — §8.2 prohibitions, I-8/I-9.
10. **State restore is strict** — §6.3.3 behavior table; no migration/reset-fallback/silent repair anywhere.
11. **`sequence_number` is not a bar counter** — I-4, §6.2.2(4), §10.3(3); tests pin the ban.
12. **All stage dependencies acyclic** — §17.1 graph; parallelism rule implements ratification §6.
13. **The proposed first slice is actually unblocked** — §20.3 verifies decision-free status against §12.
14. **Package layout matches repository import conventions** — §15.1 convention check; top-level flat package; tests in-package.
15. **Every claimed current behavior is source-backed** — §3.2 spot re-verification + §5.2 twelve answers + the inherited byte-identity proof.
16. **Every proposed behavior is labeled PROPOSAL** — §0.2 convention applied throughout; §6-§9/§15-§21 carry the labels.
17. **All unresolved owner decisions preserved** — §12 register complete (OD-1, 3, 4, 5, 6, 7, 8, 9, 11-reconciled, 12, 13, L1, H1, T0, research-fill); no status changed in any repository document.
18. **No implementation files were changed** — the only repository change of this task is this document (verified in §25).

---

## 25. Delivery report

### 25.1. Delivery identification

| Item | Value |
|---|---|
| Deliverable file (repo-relative) | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_IMPLEMENTATION_SPECIFICATION.md` |
| Deliverable type | exactly ONE new Markdown file; ZIP extracts directly into the repository root (no wrapper directory) |
| Status | proposed implementation specification awaiting independent review — no acceptance claimed |
| Report SHA-256 / line count | recorded in the accompanying delivery manifest (delivered alongside the ZIP, outside the repository — the repository deliverable remains exactly the one file above; a file cannot contain its own hash) |

### 25.2. Baseline and environment

| Item | Value |
|---|---|
| Baseline HEAD (verified before research) | `d511faa5d811fc1afff3603b80ce09e0b3834c90` (branch `main`, clean tree, 1,020 tracked files) |
| Final HEAD at delivery | `d511faa5d811fc1afff3603b80ce09e0b3834c90` (unchanged — no commit created) |
| Working-tree status at delivery | exactly ONE new untracked file: this report; zero modified, zero deleted tracked files |
| Environment | Python 3.12.16; pytest 9.0.2; Linux |
| Baseline verification method | `git fetch`-equivalent fresh clone of `origin/main`; `git rev-parse HEAD`; `git status --porcelain`; `git log`; `git diff --name-status 7ee5394..d511faa` |

### 25.3. Research commands executed (all read-only)

1. `git clone https://github.com/cristal-hub/Samsung-V4-CORE.git` + baseline verification commands (§3.1).
2. `git show --stat f45e64e a210c2d`; `git diff --name-status 7ee5394..d511faa`; `git log --format` chronology.
3. `sha256sum` of the five normative documents (§0.1).
4. Full reads of the ratification, deep research (structural extraction of all sections), trading audit (full), master roadmap (all task-required sections), HE-P15 (§5/§6/§7/§12/§13/§14 and ATD register).
5. Source spot-verification at the baseline: `sed -n`/`grep -n` over `strategy_runtime/blocks.py`, `decision_engine/logic_evaluator.py`, `historical_engine/virtual_integration.py`, `virtual_execution/models.py`, `virtual_position/manager.py`, `risk_gate/__init__.py`, `historical_engine/production_blocks/`, `historical_engine/results.py`, `audit_ledger/ledger.py`.
6. Programmatic catalog dump (31 entries; 7 exit blocks; fixture catalog 3 entries).
7. Import-direction greps (`virtual_position` references in decision/signal/risk packages → only the `risk_gate/__init__.py` comment).
8. Existence check: `exit_contracts` absent (zero implementation).

### 25.4. Tests executed vs inspected

- **Executed by this task (the only execution):** `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider` at `d511faa5` → **41 passed / 0 failed / 0 skipped** (0.94 s). `__pycache__` removed afterwards; tree clean.
- **Inspected, not executed:** the 12-package per-package regression record (2,053+1 at `7ee5394`, per trading audit §2.4 and HE-P15 §11); all per-package counts (§3.3). Counts are never transferred across commits.

### 25.5. Changed-file list (exact)

| # | Path | Change |
|---|---|---|
| 1 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_IMPLEMENTATION_SPECIFICATION.md` | ADDED (new, untracked) — the only change of the entire task |

No production code changed. No test changed. No configuration changed. No existing documentation edited. No package created. No import changed. No commit, push, PR, merge, or tag.

### 25.6. Protected-file verification

Method: HE-P15 §12 (SHA-256 manifest of all tracked files, before/after; `git status --porcelain`; artifact cleanup before verification). Result: all 1,020 tracked files byte-identical except none; the single untracked file is this report. `git diff --name-status 7ee5394..d511faa` = exactly the three normative documents added by the owner (verified, not produced by this task).

### 25.7. Final expected result (task §25)

**What exactly do we build next:** Stage B only — exit_contracts (TC-1…TC-4 + versioning/errors + fail-closed adapter scaffolding with an empty mapping table) and its package-internal tests, as new files only under §16.2 row B. After Stage B is delivered, independently reviewed, accepted, and committed, Stage C (PositionContext provider) may be specified and started against the actual Stage B API. There is no B+C combined task and no parallel start of C. The later order follows §17: C/D/E become eligible only after B is accepted; F follows its prerequisites; G time_exit remains blocked until final OD-2 mapping and OD-3 values/conventions are owner-ratified; H follows its per-block decisions; D′/E′ follow their own dependency; J remains last. **In what order:** §17.1 acyclic graph. **Using which contracts and APIs:** §6-§9 (normative field sets; PROPOSAL signatures). **Under which protected boundaries:** §16 (byte-identical manifest; stop condition; per-stage allowlists). **How we prove correctness and safety:** §18 test architecture, §19 invariant register I-1…I-20, §21 gates 0-8, §22 traceability.
