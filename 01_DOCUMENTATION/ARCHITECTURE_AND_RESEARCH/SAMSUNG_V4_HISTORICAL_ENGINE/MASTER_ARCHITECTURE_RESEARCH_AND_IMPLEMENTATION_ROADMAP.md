# SAMSUNG V4 CORE — MASTER ARCHITECTURE RESEARCH AND IMPLEMENTATION ROADMAP

# FULL SYSTEM INVENTORY, CONTRACT LAYER, HISTORICAL ENGINE, STRATEGY / EXIT ARCHITECTURE, RESULTS & METRICS, STREAMING COMPATIBILITY AND IMPLEMENTATION ROADMAP

**Task ID:** MASTER-ARCH-RESEARCH-01
**Repository:** `cristal-hub/Samsung-V4-CORE`, branch `main`
**Research baseline HEAD:** `83ae9fa22f5d116065282427370af4dbf1a7fa9e` ("Add files via upload", 2026-12-12)
**Mode:** READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION
**Files added by this task:** exactly one — this report. No existing file modified. No commit/push/PR/merge performed.

> **Correction revision — MASTER-ARCH-REPORT-CORRECTION-01 (2026-12-13).** Controlled post-research reconciliation of this report against the actual commit chronology (`83ae9fa` → `56b1804` → `aa954a5`) and the corrected HE-P15 state; see **§2.5 Post-Research Repository Reconciliation**. The original research baseline `83ae9fa22f5d116065282427370af4dbf1a7fa9e` and all historical evidence are preserved unchanged; history is not rewritten. Only evidence-backed corrections were applied: (1) the new §2.5 reconciliation section; (2) roadmap sequencing fix — Stage A (owner ratification) → Stage B (implementation) → Contract Layer Acceptance Gate, removing the Gate A/Stage B dependency cycle; (3) T-0 / TC-7 run-store ownership de-overlap; (4) HE-P16 recommendation re-checked against the current HE-P15 revision; (5) present-tense updates where post-research commit `56b1804` (HE-P15 CORRECTION-01) superseded statements that were true at the baseline. Documentation-only: no production code, no tests, no configuration, no other report touched; no git operations performed.

---

## Table of contents

1. Executive summary
2. Baseline and methodology
3. Repository inventory
4. Contract inventory and target contract map
5. Event architecture
6. Historical Engine audit
7. Strategy architecture
8. Position management and Exit Family architecture
9. Virtual execution and execution boundary
10. Results & Metrics Collector design
11. Backtest orchestrator and research workflow
12. Historical / streaming common architecture
13. Test architecture and quality gates
14. Gap analysis
15. Target architecture blueprint
16. Implementation roadmap
17. Owner decision register
18. Risk register
19. Evidence references
20. Final self-audit
21. Final readiness assessment
22. Direct answers to the final questions

---

## 1. Executive summary

### 1.1. What this repository actually is

Samsung-V4-CORE is a **deterministic, event-sourced, virtual-only trading research core**. It is not a broker integration and not a strategy library. The verified architecture is a strict layered stack of independently delivered, independently tested packages, each with an append-only journal, per-record SHA-256 identity, closed fail-closed error taxonomies, and hash-chained audit ingestion:

```
[accepted H.2 contract layer]      strategy definitions / parameter profiles / passports /
                                   block catalog (31 SPECIFIED entries) / validators (canonical_sha256)
[accepted H.3 strategy runtime]    RuntimeEvent (5 types) → RuntimeInstance (transactional,
                                   gapless sequence, dedup, epoch) → BlockExecutors → RuntimeState
[H.5  runtime_orchestration]       RunSpec identity, InstrumentDirectory, EventDispatcher,
                                   SequentialEventLoop, deterministic_stream_merge
[H.6  decision_engine]             DecisionInput → ConditionEvaluator (Kleene 3VL) →
                                   Entry/ExitLogicEvaluator → DecisionResult (6-kind taxonomy)
[H7.0 decision_stream]             DecisionStreamReader: DecisionEvent + Reset/Suspension/
                                   DeliveryFailure notices, INLINE + JOURNAL replay modes
[H7.1 signal_interpretation]       DecisionResult → SignalRecord (4 signal kinds, fail-closed)
[H7.2.5 risk_gate]                 ENTRY: 6 owner-defined constraint groups, fail-closed;
                                   EXIT: integrity-only pass-through, never BLOCKED
[H7.3 virtual_position]            VirtualPositionManager: OPENED/CLOSED/RESET_CLEARING FSM,
                                   realized PnL with explicit fees, PositionView freshness
[H7.5 virtual_execution]           VirtualOrder → VirtualFill (full fill only), next-bar-open
                                   price, fill-before-advance, execution_enabled=False by default
[H7.4 audit_ledger]                6-layer hash-chained AuditLedger, RECONCILED-only ingestion
[glue  execution_audit_glue]       ExecutionJournal → AuditLedger verbatim delivery, watermark,
                                   fail-closed quarantine
[H7.6 durable_persistence]         Mode N write-once Windows/NTFS persistence + recovery
                                   (tests in verification/h7_6_r2..r8; R4 blockers owner-held)
[HE historical_engine]             HistoricalDataSource (fail-closed CSV) → SimulationClock →
                                   HistoricalEventDriver (BAR_CLOSED-only stream) → VirtualIntegration
                                   (assembles the entire stack) → HistoricalRunResultsCollector (HE-4)
```

The Historical Engine chain declared in the task — `Historical Data → Validation → Normalization → Canonical Events → Strategy → Position Management → Exit Evaluation → Virtual Execution → Audit → Results → Metrics` — **already exists end-to-end as executable code** for the entry-side decision loop and audit/results path, with **execution hard-disabled** (`EXECUTION_DISABLED = True`, `historical_engine/virtual_integration.py:160`; `ExecutionConfig.execution_enabled: bool = False`, `virtual_execution/models.py:77`). Verified at the research baseline: **2047 passed + 1 skipped, 0 failed** across the 12 accepted test packages, re-executed by this research on Linux/Python 3.12.16.

### 1.2. What is missing — the single dominant fact

The system's one dominant architectural gap is the **Exit Family computation layer**: all seven position-management exit blocks (`initial_stop`, `fixed_target`, `atr_stop`, `trailing_stop`, `break_even`, `partial_close`, `time_exit`) exist **only as `SPECIFIED` catalog entries** (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json`, family `position_management_exit`, 7 entries, `stateful: false`, `fixture: false`, no `implementation_ref`). Everything downstream of an exit *decision* is implemented and tested (exit-first decision priority Q-7, `EXIT_CANDIDATE → EXIT_SIGNAL` mapping, Risk Gate exit integrity-only pass-through, VPM close transition with full remaining quantity, H7.5 exit order with `quantity_basis="EXIT_REMAINING_POSITION"`). What is missing is exactly the layer that *computes* exit conditions:

1. **No executable exit blocks** — registering a `SPECIFIED` block is forbidden by the core (`strategy_runtime/blocks.py:158-163` raises `UnsupportedBlock`).
2. **No position context channel into block computation** (HE-P13 GAP-1; `BlockExecutionContext` carries exactly `(block_instance, role, params, event, state)`, `strategy_runtime/blocks.py:61-69`).
3. **No closed-bar history channel** (GAP-2; catalog `inputs: ["candles_ohlcv_closed"]` are dead metadata with zero consumers).
4. **No stateful production block precedent** (GAP-3; runtime stateful mechanics exist and are tested, but the catalog declares the exit blocks `stateful: false`).
5. **No ExitResult contract / bool adapter** (GAP-6; catalog outputs are declarations `stop_level_decl` etc., while `ExitLogicEvaluator` accepts only verified `bool` — non-bool → `EXIT_TYPE_MISMATCH`).
6. **No intrabar policy** (GAP-5; OD-1 owner decision).
7. **Partial close is structurally designed-out** (GAP-4; PD-5/ED-5 protected contracts, `UNSUPPORTED_OPERATION` unreachable through `apply()` v1).

HE-P13, HE-P14 and the corrected HE-P15 have already converted this gap into a complete, evidence-backed contract specification with a 13-item owner decision register (OD-1…OD-10, OD-2b, OD-11…OD-13 PROPOSED) and a staged implementation roadmap (Stage A ratification → Stage B shared contract layer → Stage C/D context providers → Stage E stateful infra → Stage F ExitResult adapter → Stage G/H blocks → Stage I integration → Stage J streaming parity). **The corrected HE-P15 was delivered and verified at the research baseline** (Section 2): its T1–T10 contract tests pass 35/35 at `83ae9fa`, and the full per-package regression matches its §11 record exactly. *(Post-research note, §2.5: HE-P15 CORRECTION-01 v1.1 — commit `56b1804` — superseded the specification and test file after this research was completed: 41 focused tests, spec §6.8 normative event/bar-sequence separation, honest evidence-level labeling. The architecture conclusions of this section are unaffected; the supersession is reconciled in §2.5.4–§2.5.8.)*

### 1.3. Secondary gaps

- **Results & Metrics**: HE-4 (`historical_engine/results.py`, `historical_run_result_v1`) is a truthful, fail-closed run collector — but trade-level results (completed trades, holding duration, exit reason, partial-close history), portfolio-level metrics (equity curve, drawdown, win rate, profit factor, expectancy…) and run-comparison tooling are structurally `NOT_COLLECTED` / absent. There is **no portfolio equity/cash model anywhere in the stack** (`audit_ledger/ledger.py:925-926`: `position_accounting_summary` deferred by owner decision OD-13=B in the H7.4 scope; `grep equity` = 0 hits in the five execution packages).
- **Backtest orchestration**: a full runner exists (`VirtualHistoryRunner` + `ExecutionCompositionRoot` + `finalize_audit()`), but it is a one-shot single-integration assembly; there is no research-workflow orchestrator owning multi-run experiments, comparison, or research result storage.
- **Streaming**: all contracts are adapter-agnostic by design and the five-type event model already contains `MARKET_DATA_UPDATE`, but no streaming adapter exists; runtime loops are snapshot-per-batch; the durability story (H7.6) is Windows/NTFS-only with owner-held blockers (B-1/B-2/B-3).
- **Test infrastructure**: no CI, no single cross-package runner (per-package pytest invocation is mandatory — HE-P11 §3.3), `durable_persistence` ships zero in-package tests (all live in `verification/h7_6_r2..r8`), and real-Windows acceptance is an open owner obligation.

### 1.4. The recommended direction (one architecture, not several)

This report recommends **one** target architecture (Section 15): keep the current layered, journal-per-layer, fail-closed stack as the permanent core; implement the Exit Family exactly per the corrected HE-P15 normative contracts (PositionContext + HistoricalContext + Stateful format + ExitResult with adapter, all as new independent modules, protected surfaces untouched); extend the HE-4 result model with a trade-result layer sourced **read-only** from PositionJournal/ExecutionJournal (no second accounting path — VPM remains the single PnL owner); add a thin research Backtest Orchestrator that drives `VirtualHistoryRunner` and persists `HistoricalRunResult` documents; and defer streaming to a separate adapter behind the already-shared contracts (HE-P15 §6.7). No broker, no live execution, no parameter selection — all remain outside scope per the absolute project constraints and owner gate OD-9.

### 1.5. Single most important answer

The exact next implementation stage after HE-P15 is **HE-P16 = HE-P15 roadmap Stage B "Shared Contract Layer"** — the new immutable contract modules (`PositionContext`, `HistoricalContext`, stateful document format, `ExitResult` envelope + adapter scaffolding) with their unit tests — *entered only after* Stage A owner ratification of OD-2 (ExitResult bool semantics), OD-2b (PositionContext channel) and OD-10 (stateful restore policy), and *accepted afterwards* by the post-implementation Contract Layer Acceptance Gate (§16.0 Gate A2 — corrected sequencing, §2.5.6). Stage A is a documentation act, not code; until it completes, no exit-family code may be written by project rule (HE-P15 §14: "До ратификации R-0 код exit-блоков не пишется"). The only safe parallel workstream that touches no owner decision is test-infrastructure tooling (Section 16, stage T-0).

---
## 2. Baseline and methodology

### 2.1. Prerequisite verification — HE-P15 (task §1)

The task required verifying the HE-P15 correction before any conclusion depending on it. Verification performed at the start of this research, against `origin/main`:

| §1 requirement | Verification result | Evidence |
|---|---|---|
| 1. HE-P15 correction delivered | **YES** — the latest commit `83ae9fa` (2026-12-12, +0300) adds the complete HE-P15 specification + test package; no later commit exists *(true at research time; verified post-research: two later commits exist today — `56b1804` HE-P15 CORRECTION-01 and `aa954a5` this report's delivery commit — reconciled in §2.5, which also proves the research could not have seen them)* | `git log -1 --stat 83ae9fa`: exactly 2 files, +3351 lines |
| 2. Corrected spec + corrected tests present | **YES** — `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md` (2,708 lines) and `historical_engine/tests/test_hep15_contract_architecture.py` (643 lines, T1–T10, 35 tests) | both files present at HEAD; `git ls-files` |
| 3. Event-sequence / bar-sequence distinction corrected | **YES** — the delivered spec does not use the general event sequence as a bar counter anywhere: (a) `bars_in_position` is classified `DERIVED` from the anchor with the **counting rule explicitly deferred to owner OD-3** ("ПРАВИЛО ПОДСЧЁТА — OD-3", spec §6.2 field table), never silently equated to sequence arithmetic as a normative rule; (b) `HistoricalContext` is defined as a series of **closed bars only** (`BAR_CLOSED` payload bars) with the window invariant `sequence ≤ current event` (spec §6.3 rules 1–4); (c) the current event is delivered separately and never duplicated into the series (§6.3 rule 2); (d) tests T4 enforce the exact `BAR_CLOSED` payload schema (`BAR_KEYS`, unknown keys rejected) against real code (`test_hep15_contract_architecture.py:366-420`); (e) `opened_event_anchor.event_time = None` is preserved verbatim (E-77, V-9=B) — wall-clock entry time does not exist in historical mode | spec lines 1982, 2002-2036, 2051; test file |
| 4. Final HE-P15 correction report reviewed | **YES with a noted caveat** — no *separate* correction-report file exists in the repository; the correction record is embedded in the delivered specification itself: §9.2 records the final test run (35/35), §10.2 the contradiction sweep (19/19), §10.3 the self-repair loop journal (9 iterations: 2 SPECIFICATION_DEFECTS fixed — OD-4/partial_close matrix and OD-8 coverage in block cards; 8 TEST_DEFECTS fixed F-1…F-8; 1 ENVIRONMENT_ARTIFACT; 0 SOURCE_DEFECTS). The delivered commit is the post-correction state *(baseline-era framing: this describes the v1.0 self-repair journal; post-research CORRECTION-01 `56b1804` restructured it into `hep15_self_repair_v2_correction01` with correction iterations appended — §2.5.4)* | spec §9.2, §10.2, §10.3 |
| 5. Actual repository HEAD and changed paths | HEAD = `83ae9fa22f5d116065282427370af4dbf1a7fa9e`, branch `main`, working tree clean; the HE-P15 commit changed exactly: the spec file + `historical_engine/tests/test_hep15_contract_architecture.py` | `git rev-parse HEAD`, `git status --porcelain` (empty), `git log --stat` |
| 6. Research baseline recorded | **`83ae9fa22f5d116065282427370af4dbf1a7fa9e`** (this report's baseline throughout) | — |

Independent re-execution performed by this research (not copied from the spec):

- `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q -p no:cacheprovider` → **35 passed** (matches spec §9.2 exactly).
- Full regression per the HE-P15 §11 protocol (per-package, separate invocations):

| Package | Result at `83ae9fa` |
|---|---|
| `historical_engine/tests` | 547 passed |
| `decision_engine/tests` | 180 passed |
| `decision_stream/tests` | 62 passed |
| `signal_interpretation/tests` | 53 passed |
| `risk_gate/tests` | 93 passed |
| `virtual_position/tests` | 207 passed |
| `virtual_execution/tests` | 312 passed |
| `audit_ledger/tests` | 145 passed |
| `execution_audit_glue/tests` | 54 passed |
| `runtime_orchestration/tests` | 85 passed |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed |
| **Total** | **2047 passed, 1 skipped, 0 failed** |

This equals the HE-P15 §11 record (`total_passed: 2047, total_skipped: 1`) of the baseline revision and the HE-P11/HE-P12 lineage (1997+35 after P15 → 2047). Conclusion: **all conclusions of the HE-P15 baseline revision are accepted as normative input for this research**, per §1; the post-research CORRECTION-01 supersession (`56b1804`) is reconciled separately in §2.5 and changes no conclusion below except where explicitly listed in §2.5.6.

### 2.2. Baseline chain

Verified commit chain (all "Add files via upload" unless noted): `d2d0e13` (HE-0 baseline, 2026-12-11) → `5a1b807` (HE-P10) → `c3af8ce` (HE-P11) → `557fd5f` (HE-P11 v1.1 re-check) → `2b3aafb` (HE-P12) → `99615de` (HE-P13 v1) → `d4bc11f`, `fd61fc3` (HE-P13 corrections) → `109c721` ("Correct HE-P13 exit dependency summary") → `216c552` (HE-P14 v1) → `bcbeb96` ("HE-P14: consolidate fixed_target disable semantics into OD-3" — the owner's OD-3 consolidation) → **`83ae9fa` (HE-P15 delivered — research baseline)**. Post-research continuation (§2.5): `83ae9fa` → `56b1804` (HE-P15 CORRECTION-01 v1.1, 2026-12-13 12:26 +0300) → `aa954a5` (this report's delivery commit, 2026-12-13 12:38 +0300) → current HEAD. Earlier HE computation-block chain: `925a812` (HE-P8 audit baseline) → `e1528a5` (HE-P9 area) → `2c3edfa`/`e924d88` (HE-P9/candle_direction consolidation area) — consistent with the pre-existing stage reports (`HE_P7_IMPLEMENTATION_REPORT.md`, `HE_P9_IMPLEMENTATION_REPORT.md`, `PRODUCTION_BLOCK_CATALOG.md` §0 listing four production blocks).

### 2.3. Method

1. **Read-only clone** of `cristal-hub/Samsung-V4-CORE` into the research workspace; `git rev-parse HEAD`, `git status --porcelain` verified before analysis and re-verified before delivery (Section 20, Section 21 scope audit).
2. **Source-level audit**: every production module of the 12 accepted packages opened; class/function/constant names and file:line references extracted directly from source; inter-package imports enumerated from AST/import scans. No conclusion taken from documentation without code confirmation.
3. **Normative-document audit**: HE-0, HE-P2, HE-P4, HE-P6, HE-P8, HE-P10, HE-P11, HE-P12, HE-P13, HE-P14, HE-P15, `PRODUCTION_BLOCK_CATALOG.md`, the H.2/H.3 stage documentation trees, root implementation/correction reports (H7.5 Corr A–F, R3-B, R4).
4. **Test-level audit**: test files enumerated per package; collected counts verified with `pytest --collect-only`; the full regression re-executed (§2.1); the HE-P15 contract suite re-executed.
5. **Independent synthesis**: gap matrix, blueprint, roadmap, owner-decision register and risk register built from the verified evidence; every claim carries a source reference; proposals are labeled `PROPOSAL`; owner-controlled items are labeled and left unresolved (Section 17).

### 2.4. Labeling conventions used in this report

- **[FACT]** — verified against source code, tests, or executed commands at the research baseline.
- **[SPEC]** — normative content of an accepted specification document (HE-P15 §6 contracts; H.2 schemas; H.3 specs), not yet code.
- **[PROPOSAL]** — technical proposal of this report (or of HE-P13/P14 where cited), requiring the owner decision identified in Section 17.
- **[OD-x]** — owner decision required; unresolved here by design.
- **NOT_VERIFIED** — claimed somewhere but not verifiable in this environment (e.g., real-Windows durability).

### 2.5. Post-Research Repository Reconciliation

*Added by correction task **MASTER-ARCH-REPORT-CORRECTION-01** (2026-12-13), after the owner identified that the repository changed while the completed master report was under review. This subsection reconciles the report with the actual commit history **without rewriting the original research**. The original research baseline remains `83ae9fa22f5d116065282427370af4dbf1a7fa9e`; all historical results stay attached to it; nothing in §§1, 3–22 was re-derived from scratch. Only the evidence-backed corrections enumerated in §2.5.6 were applied to the body of the report.*

#### 2.5.1. Purpose and authority

The owner clarified that HE-P15 CORRECTION-01 (`56b1804`) was uploaded while the completed master report was already being reviewed — it was **not available** to the research when the research was performed. This section proves that chronology from Git (not from the task description), separates facts verified at the original baseline from facts verified after subsequent commits, and lists exactly which statements of the original report needed updated wording. It does **not** replace the historical baseline, does not attribute fault to the original research for a commit that did not yet exist, and does not invent any contract content: every claim below is backed by `git show`/`git diff` evidence at the named commits.

#### 2.5.2. Proven commit chronology (from Git, not assumed)

| # | Commit | Parent | Committed (author date, +0300) | Files changed | Content |
|---|---|---|---|---|---|
| 0 | `bcbeb962d001292e908def96fa4b1edad13c5cba` | `216c552` | (pre-baseline) | — | "HE-P14: consolidate fixed_target disable semantics into OD-3" — the owner's OD-3 consolidation; the pre-baseline commit |
| 1 | `83ae9fa22f5d116065282427370af4dbf1a7fa9e` | `bcbeb962…` | 2026-12-12 23:21:06 | exactly 2 files, +3,351 lines | HE-P15 original delivery: spec (2,708 lines; sha256 `50076ee5…`) + `historical_engine/tests/test_hep15_contract_architecture.py` (643 lines, 35 tests; sha256 `79483d03…`) — **research baseline of this report** |
| 2 | `56b1804c769dd2419273d90d24abf144e827d9c2` | `83ae9fa` | 2026-12-13 12:26:00 | exactly the same 2 files (+636/−103) | HE-P15 **CORRECTION-01** (spec self-declared v1.1): spec → 3,007 lines (sha256 `7bd48c4e…`), test → 877 lines, 41 tests (sha256 `320d05c5…`) |
| 3 | `aa954a5b5e783a6be70b08b06b3fe6c1d229e9e7` | `56b1804` | 2026-12-13 12:38:37 | exactly 1 file, +1,180 lines | Master report delivery (this document, revision 1; sha256 `f161db9f…`) |

Verified relations (evidence: `git log --format='%H %P'`, `git show --stat` per commit, `git diff` between commits): the chain is linear, each commit the direct parent of the next; no additional HE-P15 micro-correction commits exist between `83ae9fa` and HEAD. Repository totals: 237 commits / 1,016 tracked files at `83ae9fa`; **239 commits / 1,017 tracked files at `aa954a5`** — the only added tracked file is this report itself. The CORRECTION-01 spec (§2.3 "Baseline коррекции") independently records the same baseline hashes (`50076ee5…` spec, `79483d03…` test), confirming byte-identity of the baseline files across both records.

#### 2.5.3. Was `56b1804` available during the research? — No (proven)

- The report §2.1 documents the research start state: HEAD = `83ae9fa`, "no later commit exists" — **true at research time**.
- `56b1804` was committed 2026-12-13 12:26:00 +0300, after the research had been performed; per the owner's clarification it was uploaded while the completed master report was already under review. The report's own delivery commit (`aa954a5`, 12:38:37 +0300) postdates it.
- Binding consequences for this document: (1) `83ae9fa` remains the correct **historical research baseline**; (2) the original test counts remain valid **historical results** for that baseline; (3) the historical baseline is **not** replaced by `56b1804`; (4) the original research is **not** faulted for failing to inspect a commit that did not yet exist in the repository when the research was performed; (5) statements that were present-tense-true at the baseline but superseded by `56b1804` are corrected in §2.5.6 with an explicit baseline qualifier, never by silent substitution.

#### 2.5.4. What CORRECTION-01 (`56b1804`) substantively changed (relevance to this report)

1. **Event sequence vs closed-bar progression (new spec §6.8, normative).** The baseline spec's *proposal* to derive `bars_in_position` as an anchor-based `sequence_number` difference (M-12: "DERIVED … ПРАВИЛО ПОДСЧЁТА — OD-3") was **withdrawn and replaced by a normative ban** (§6.8.2: the general runtime `sequence_number` must never be interpreted as a closed-bar counter, bar index, or bar count; violation risk = premature `time_exit`). §6.8.1 separates four concepts (event sequence — implemented E-12/E-C2; closed-bar progression — **carrier NOT IMPLEMENTED, FUTURE CONTRACT REQUIREMENT**; position entry anchor — event-anchor implemented E-77, bar interpretation OD-3; bars-in-position — future requirement, never from the event sequence). §6.8.3 lists three carrier variants with a **technical recommendation (PROPOSAL)**: variant 3 = stateful counter incremented only by accepted qualifying `BAR_CLOSED` (ATD-5 state document; snapshot mechanics E-C3/E-C4); §6.8.4 adds the FUTURE CONTRACT REQUIREMENTS table (FR-1 carrier → Stage B/C/E, Stage G for `time_exit`; FR-2 counting conventions → OD-3; FR-3 ExitState; FR-4 bar-level idempotency/dual-count; FR-5 streaming adapter); §6.8.6 fixes the control answer: non-bar events can advance event order but never closed-bar progression. **There is still no production implementation of bar counting — the corrected spec makes the non-existence explicit** (report wording updated in §5.3, §8.2, §13.2, §16.1, §18 R-02).
2. **Honest evidence levels (spec §9.1; test renames).** T-suite tests now encode their proof level in the name: `[PRODUCTION]` (real production class executed), `[SOURCE-STATIC]` (AST/file check), `[SPEC]` (spec text check — never presented as runtime proof), `[CONTRACT-SIM]` (deterministic contract simulation on explicit fixtures — proves the contract, not an implementation), `[FUTURE-REQUIRED]`. Focused suite grew **35 → 41 tests** (T4: 5 → 8; T5: 2 → 5; evidence-level tally in spec §9.2: PRODUCTION 15, SOURCE-STATIC 3, SPEC 21, CONTRACT-SIM 2).
3. **T5 split — stateful claims separated.** Real `RuntimeState`/snapshot-envelope mechanics are proven at `[PRODUCTION]` level (new evidence entries E-C3 `build_snapshot_envelope` state.py:356-374, E-C4 `validate_snapshot_envelope` state.py:431-443: roundtrip, tamper → `StateIntegrityError`, legacy version → `StateVersionMismatch`; E-C2 sequence-continuity protocol instance.py:453-459 — explicitly "NOT a closed-bar counter, §6.8"). The **ExitState of exit blocks is explicitly NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT (FR-3)** — existing runtime snapshots do **not** prove a production ExitState (report §8 wording already said this; now pinned by test `test_t5_spec_exitstate_future_requirements_declared`).
4. **T7 broker-namespace additions (see §2.5.9).** `BANNED_TOP_MODULES` extended with `tinkoff`, `tinkoff_client`, `t_tech`, `grpc`; AST scan surface extended to ≥13 packages (now incl. `durable_persistence` and the H.2 tree); relative imports excluded; the coverage boundary (candidate/ excluded by design) is documented inside the test itself.
5. **Test-count records updated in the spec itself.** Spec §9.2: focused suite `collected: 41, passed: 41`. Spec §11: the full per-package regression protocol was **re-run by the CORRECTION-01 executor on the baseline tree with the corrected suite** — `historical_engine/tests` 553 collected/553 passed, `total_passed: 2053` (spec's own execution record). The master report's 2047+1 remains the truthful record **of the baseline revision** (§2.5.8 keeps the two columns separate).
6. **Stage G / `time_exit` dependencies expanded.** Per the FR table and block card B-7, `time_exit` now additionally requires the closed-bar progression carrier (FR-1) and its OD-3 counting conventions; its test matrix additionally includes non-bar-does-not-count, duplicate-no-double-count, replay. `time_exit`'s counter is named the **potential first stateful carrier of the family** (Stage E content).
7. **OD-3 and OD-13 cards expanded.** OD-3 counting questions are now enumerated explicitly (is the entry bar counted; does the count start at the entry event or the next closed bar; `max_bars_in_position` boundary semantics; session-transition effects) and are applied **to the closed-bar progression carrier**, never to the banned sequence difference. OD-13: `time_exit` has two independent "time" questions (wall-clock entry moment — unavailable, V-9=B; duration in closed bars — requires the FR-1 carrier).
8. **Self-repair journal v2 and integrity manifest v2.** Spec §10.3 journal restructured to `hep15_self_repair_v2_correction01` (correction iterations appended: 38/2 → 40/0 → 41/0; final tally TEST_DEFECT 7, SPECIFICATION_DEFECTS incl. the §6.8 formula self-catch); §12 integrity manifest `hep15_integrity_v2_correction01` (baseline `83ae9fa`, 1,016 tracked files checked, exactly the two allowed files modified). The baseline-era §2.1 row 4 description of the journal remains the historical record of v1.0.

#### 2.5.5. Which original conclusions remain valid

Everything not listed in §2.5.6 stands unchanged, in particular: the full repository inventory (§3), the contract inventory and target contract map (§4; TC-1..TC-8 unchanged — the FR-1 carrier is a *future requirement on top of* TC-3/TC-1, not a new contract owner), the event architecture (§5 except the §5.3 derivation bullet), the Historical Engine audit (§6), strategy architecture (§7), position/Exit Family architecture (§8 except the §8.2 `time_exit` row), virtual execution boundary (§9), Results & Metrics design (§10), orchestrator design (§11), historical/streaming common architecture (§12), test architecture (§13 except §13.2 row 4), gap analysis (§14), target blueprint (§15), risk register (§18 except R-02 prevention wording), and evidence references (§19 — baseline-qualified). The 2047+1 regression record and the 35/35 focused-suite record remain the accurate, reproducible research-snapshot values for `83ae9fa`; they are not "wrong" and are not replaced — they are historical columns in §2.5.8.

#### 2.5.6. Statements corrected in this revision (evidence-backed; complete list)

| Location | Issue found | Correction applied |
|---|---|---|
| §2.1 row 1 | "no later commit exists" was present-tense-true only at the baseline | baseline qualifier + pointer to §2.5 added (no historical value changed) |
| §2.1 row 4 | describes the v1.0 self-repair journal in present tense | baseline-era framing note added (v2 structure = §2.5.4-8) |
| §2.2 | baseline chain ended at `83ae9fa` | post-research continuation appended (56b1804, aa954a5) |
| §1.2 | "The corrected HE-P15 is delivered and verified … 35/35" ambiguous after `56b1804` | reworded to baseline-revision phrasing + post-research note |
| §1.5, §16.0, §16.1 Stage B, §16.2, §20 item 12/14, §21, §22 answers 13–15 | **Gate A/Stage B dependency cycle**: Gate A required "TC-1..TC-4 modules + tests" while Stage B (HE-P16) was their producer and its exit criterion was "Gate A reached" — invalid sequencing | Sequencing corrected: **Gate A = owner ratification only** (OD-2/OD-2b/OD-10; no code requirement); **Stage B = implementation** of TC-1..TC-4 (entered only after Gate A); **Gate A2 = Contract Layer Acceptance** — verification *following* Stage B (modules exist, schemas/immutability/identity/hash/JSON-safety/fail-closed verified, unit tests + regression green, protected-file hashes unchanged, traceability extended). All affected tables/stages/cross-references updated; no contradictory old wording remains (§10 of the correction task) |
| §16.1 T-0 | "optional: run-store scaffolding" duplicated TC-7 ownership (run store + comparator already assigned to TC-7 / Stage D' / Gates D–E) | removed from T-0; T-0 is strictly the regression/tooling floor; explicit non-ownership note added; TC-7/Gate D/E ownership unchanged elsewhere; T-0 acceptance criterion now names the commit-bound counts (2047+1 baseline / 2053 corrected revision) instead of a bare "2047+1" |
| §5.3 | `bars_in_position` derivation described per the *baseline* proposal ("anchor-based sequence difference, counting rule OD-3") | updated: baseline proposal withdrawn by CORRECTION-01; §6.8.2 normative ban; carrier = FUTURE CONTRACT REQUIREMENT; still no production implementation |
| §8.2 (`time_exit` row) | "CONDITIONAL (counter if not derived)" | carrier required (FR-1, §6.8.3), sequence-difference derivation banned; OD-3 conventions enumerated |
| §13.2 row 4 | T-suite description pre-CORRECTION-01 | CONTRACT-SIM + §6.8.2 [SPEC] tests added to the description; carrier marked future |
| §16.1 Stage E / Stage G | FR-1 carrier missing from stage scope | Stage B/C/E assignment noted (Stage B: ATD-5 format buildable; Stage E: carrier + FR-4 guarantees land; Stage G: carrier is a `time_exit` input; counting conventions stay OD-3-blocked) |
| §17 OD-3 row | counting rule described generically | conventions enumerated (entry bar / count start / threshold boundary / sessions), applied to the FR-2 carrier |
| §18 R-02 | prevention wording pre-CORRECTION-01 | §6.8.2 ban + FR-1/FR-2 added to prevention |
| §3 repo totals; §19 executed commands | present-tense totals without baseline qualifier | baseline qualifier added; current-HEAD deltas stated in §2.5.2 |
| Footer | contingency clause ("unless the repository changed…") triggered | resolution recorded: new HEAD identified, evidence reconciled in §2.5, correction task modified only this file |

#### 2.5.7. What remains unresolved (open items after reconciliation)

- **All owner decisions remain owner-owned**: OD-1…OD-10, OD-2b, OD-11…OD-13, OD-L1, OD-H1, OD-T0 statuses unchanged (§17). CORRECTION-01 introduced no new OD IDs and resolved none; it only expanded the OD-3 and OD-13 question lists (§2.5.4-7).
- **FR-1 carrier selection and FR-2 counting conventions**: the variant-3 recommendation is a technical PROPOSAL in the spec; the carrier implementation and its conventions must wait for Stage B/C/E scope confirmation and OD-3 ratification respectively. This report does not select either.
- **FR-3 ExitState**: still NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT (Stage E); runtime snapshot mechanics do not constitute it.
- **T7 coverage boundary**: the ban on broker/network namespaces is now evidence-based and explicitly *not* repo-total (candidate/ legacy zone excluded by design — §2.5.9). This is a documented boundary, not a new defect; no test or production change is permitted in this documentation-only task.
- **Full regression at the current revision**: independently re-executed by this correction task for the **focused suite only** (§2.5.8). The 2053 full-regression figure is cited exclusively from the repository's own spec §11 record; it was not re-run by this correction task, and no count is transferred between commits.

#### 2.5.8. Test evidence by exact commit (separate historical / current columns)

| Evidence item | At `83ae9fa` (research baseline) | At `56b1804`/`aa954a5` (current revision) |
|---|---|---|
| Focused HE-P15 suite (`test_hep15_contract_architecture.py`) | **35 passed** — re-executed by the master research (Linux, Python 3.12.16); matches the original spec §9.2 exactly | **41 passed** — recorded in spec §9.2 by CORRECTION-01 (3 self-repair iterations: 38/2 → 40/0 → 41/0); **independently re-executed by this correction task at `aa954a5`: 41 passed** (Linux, Python 3.12.16, `pytest -q -p no:cacheprovider`) |
| Full per-package regression (12 accepted packages) | **2047 passed, 1 skipped, 0 failed** — re-executed by the master research (§2.1 table); matches the baseline spec §11 record | **2053 passed** (553 in `historical_engine/tests`) — per the current spec §11 CORRECTION-01 record (protocol re-run by the CORRECTION-01 executor on the baseline tree with the corrected suite); **not** re-executed by this correction task; commit `aa954a5` adds only this report (a documentation file, no tests) on top of that state |

Rule reaffirmed: **no test count is transferred from one commit to another.** The 35-test result is not "wrong" — it accurately describes the baseline revision; the 41-test result describes the corrected revision and is evidenced by the spec's own record plus this correction task's focused re-execution. No rerun beyond the two focused runs listed above is claimed by this document.

#### 2.5.9. T7 broker-namespace evidence — canonical import namespaces (correction task §2.3)

- Banned top-level modules after CORRECTION-01: `socket, ssl, requests, ftplib, telnetlib, smtplib, websocket, ccxt, aiohttp, http, urllib` (network) **+ `tinkoff, tinkoff_client, t_tech, grpc`** (broker SDK namespaces).
- Repository evidence, verified by this correction task: `tinkoff_client` is a **real top-level module** (`candidate/tinkoff_client.py`, the frozen sandbox client) imported by legacy candidate tests (e.g. `candidate/test_risk_manager.py:9` `from tinkoff_client import PositionData`). The canonical top-level namespace for the t+ SDK dependency in this repository is **`t_tech`**, evidenced via `t_tech.invest` (stub injections `types.ModuleType("t_tech.invest")` + `sys.modules.setdefault` in `candidate/test_b2_*.py`, and the explicit `from t_tech.invest import OrderExecutionReportStatus` at `candidate/test_main.py:168`). The string **`t_tech_investments` appears nowhere in the repository** (0 hits across `.py/.md/.txt/.json`) — the banned namespace follows the actual import evidence (`t_tech`), not the dependency's display name.
- `tinkoff` (official SDK top-level) and `grpc`: **zero import occurrences** anywhere in the repository — preventive additions per the correction TZ (spec §6.3 evidence note), not from repo imports.
- Coverage boundary (documented inside the test itself, honest by design): the AST scan covers the 13+ package HE-execution surface (`AST_SCAN_PACKAGES`, now including `durable_persistence` and the H.2 tree); `candidate/` is **excluded** as the legacy broker zone with broker imports *by design*; relative imports (level > 0) are treated as intra-package; the ban is explicitly **not** claimed repo-total. Open finding status: none blocking — the boundary is explicit and test-pinned; any future widening of the scanned surface is a test change outside this documentation-only task.

---
## 3. Repository inventory — the actual baseline

Repo totals [FACT at research baseline `83ae9fa`; the reconciliation HEAD `aa954a5` has 239 commits / 1,017 tracked files — the only added file being this report itself, §2.5.2]: **1,016 git-tracked files**, **237 commits**, **191,058 Python LOC**, 388 `.md` files, no CI configuration, no packaging metadata (`pyproject.toml`/`setup.py` absent — suites are invoked per package by design).

### 3.1. Top-level layout

| Entry | Files | Python LOC | Category | Purpose |
|---|---:|---:|---|---|
| `01_DOCUMENTATION/` | 337 | — | Docs | 23 stage/architecture doc trees under `ARCHITECTURE_AND_RESEARCH/` (§3.5) |
| `candidate/` | 171 | 45,112 | Legacy (frozen) | Accepted Stage A "API bridge": pre-existing Tinkoff **sandbox-only** bot (`main.py` 5,738 LOC, `execution.py`, `tinkoff_client.py` "ТОЛЬКО ПЕСОЧНИЦА", `telegram_bot.py`) + Stage-A strategy API (`strategy_api.py` 1,029 LOC with `ParamSpec`/`compute_config_hash`) |
| `verification/` | 118 | 27,308 | Verification harnesses | H7.5 GATE-2 PRE (TOBL) + H7.6 R2…R8 durable-persistence harnesses — where all `durable_persistence` tests live |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` | 66 | 7,058 | Accepted H.2 contract layer | definitions/profiles/passports/block_registry/validators + JSON schemas; imported as `validators.*` by all 11 newer packages |
| `Samsung_V4_STAGE_H3/` | 40 | 7,152 | Accepted H.3 strategy runtime | wrapper containing `SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/` + `runtime_test_blocks/` + specs |
| `historical_engine/` | 48 | 20,199 | Production (HE-1…HE-P15) | data source, clock, event driver, virtual integration, results, production blocks, HE test suite |
| `decision_engine/` | 29 | 10,209 | Production (H.6.1) | decision model/evaluators/journal |
| `decision_stream/` | 16 | 5,165 | Production (H.7.0) | decision stream reader |
| `signal_interpretation/` | 14 | 3,599 | Production (H.7.1) | decision→signal policy |
| `risk_gate/` | 18 | 5,489 | Production (H.7.2.5) | entry risk constraints; exit pass-through |
| `virtual_position/` | 26 | 11,147 | Production (H.7.3) | VPM, positions, FSM, PnL, views, pricing |
| `audit_ledger/` | 21 | 8,781 | Production (H.7.4) | 6-layer hash-chained audit ledger |
| `virtual_execution/` | 32 | 16,837 | Production (H.7.5) | virtual orders/fills, composition root, recovery |
| `execution_audit_glue/` | 7 | 3,299 | Production (H7.4↔H7.5 Stage 3) | coordinator: EJ→ledger verbatim delivery |
| `runtime_orchestration/` | 23 | 6,459 | Production (H.5) | run registry, dispatcher, event loop, deterministic merge, bar source |
| `durable_persistence/` | 36 | 13,244 | Production (H7.6) | Mode N write-once storage/flush/recovery (Windows/NTFS) |
| root reports (13) | 13 | — | Reports | `README_CORE_BASELINE.md`, `IMPLEMENTATION_REPORT.md` (H7.5), `CORRECTION_A/C/D/E/F_AUDIT_REPORT.md`, `R3-B_CORRECTION_AUDIT_REPORT.md`, `R4_NORMATIVE_RECONCILIATION_REPORT.md`, `H2_INTEGRATION_VERIFICATION.txt`, `REGRESSION_REPORT_H2_H3_2026-11-30.txt`, `SHA256_MANIFEST.txt` (H7.5 GATE-9 POST), etc. |

Dependency direction [FACT, verified by import scan]: `runtime_orchestration` (stdlib-only, bootstraps H.2/H.3 onto `sys.path`) → `decision_engine` → `decision_stream` → `signal_interpretation` → `risk_gate` → `virtual_position` → `virtual_execution` → `execution_audit_glue` → `audit_ledger` (standalone; validates every layer's journals); `durable_persistence` sits on top (imports H.2 validators by full dotted name, `audit_ledger`, `execution_audit_glue`, `virtual_position`); `historical_engine` sits above all (imports 9 siblings + H.2 + H.3). `candidate/` is imported by nothing as a package — the H.2 compat bridge loads `candidate/strategy_api.py` **by file path** with a pinned SHA-256 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/compat/stage_a_bridge.py:52`). The actual dependency subgraph is acyclic (algorithmically checked by HE-P15 T8 and by this research's scan).

### 3.2. Component status table (task §3 required fields)

Status vocabulary: **Implemented** (production code + tests at HEAD) / **Partial** / **Specified only** / **Missing**.

| Component | Path | Status | Purpose / inputs / outputs (condensed) | Tests | Contracts produced/consumed | Limitations (proven) | Next action |
|---|---|---|---|---|---|---|---|
| H.2 contract layer | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` | Implemented | Owner contract basis: `strategy_definitions.DefinitionDocument` (`strategy_definition_v1`), `parameter_profiles.validate_profile` (`parameter_profile_v1`), passports (`verify_passport`), `block_registry` (catalog 31 entries + runtime `register` with promote), `validators` (canonical/immutability/ids/persistence/require/materiality/errors) | 10 test files (159+1sk) | Produces: canonical_json/canonical_sha256, definition/profile hashes; Consumed by: all 11 packages | Literal thresholds forbidden in definitions (`model.py:573-578`); catalog immutable post-acceptance | Keep (protected basis) |
| H.3 strategy runtime | `Samsung_V4_STAGE_H3/.../strategy_runtime/` | Implemented | `RuntimeInstance.process_event` (transactional), `RuntimeState` (frozen, `runtime_state_v2`), snapshot envelope (`runtime_snapshot_v2`) build/validate/rebuild, lifecycle FSM (7 statuses), `BlockExecutor` contract, `ExecutiveBlockRegistry` | 9 test files (150) | RuntimeEvent/RuntimeState/snapshot; E-10…E-22 mechanics | No `runtime_instance_id` in state payload (by design); v1 snapshots rejected (`StateVersionMismatch`) | Keep |
| Runtime orchestration | `runtime_orchestration/` | Implemented | `RunSpec`/`ExecutionRunRegistry` (write-once run identity), `InstrumentDirectory` (1:1 figi↔instrument_id), `RuntimeAssembler`, `LifecycleController` (sole start()/reinitialize() authority), `EventDispatcher` (5 reason codes), `SequentialEventLoop`, `deterministic_stream_merge`, `InMemoryBarSource` (BAR_CLOSED streams, deterministic event_ids) | 11 files (85) | RunSpec 12 identity fields; DispatchOutcome | Batch-snapshot loop; no buffering between `run()` calls (R-1); no threads/async | Keep; reuse as-is for streaming adapter transport |
| Decision engine | `decision_engine/` | Implemented | `DecisionEngine.decide(DecisionInput)` sole compute point; 6-kind `DecisionKind` taxonomy; Kleene-3VL `ConditionEvaluator` (10 operators); `EntryLogicEvaluator` (mandatory→veto→scoring); `ExitLogicEvaluator` (bool-true predicate, priority ordering Q-4, `EXIT_VALUE_MISSING`/`EXIT_TYPE_MISMATCH`); `ScoringEvaluator` (abstention on INDETERMINATE); `DecisionJournal` (4 record kinds) | 16 files (180) | DecisionResult (+`decision_sha256`), DecisionConfig (+sha), journal kinds | Exit predicate is **bool-only** — no level/fraction operators (P-15); `FiredRule` carries no price payload | Keep; exit-payload extension only via versioned contract bump [OD-2] |
| Decision stream | `decision_stream/` | Implemented | `DecisionStreamReader` Mode A INLINE / Mode B JOURNAL replay; DC-1 `DecisionEvent` (11-field envelope cross-check), DC-2 `ResetNotice`, DC-3 `SuspensionNotice`, DC-4 `DeliveryFailureNotice`; triple dedup; cross-mode dedup by record fingerprint | 8 files (62) | DecisionEvent/notices; ReaderJournal (7 kinds) | Kind-agnostic (exit needs nothing) | Keep |
| Signal interpretation | `signal_interpretation/` | Implemented | `SignalInterpreter.interpret(DC-1) → SignalRecord`; closed 4-kind signal dictionary; exact decision→signal mapping (`EXIT_CANDIDATE→EXIT_SIGNAL`, `EXIT_REJECTED→NO_SIGNAL` per owner V-11, `DECISION_ERROR→ERROR_SIGNAL` per V-12=A); fail-closed status-consistency mirror of H.6 invariants | 6 files (53) | SignalRecord (+`signal_sha256`, policy v1) | `strength_basis=None` enforced under v1 | Keep |
| Risk gate | `risk_gate/` | Implemented | `RiskGate.check(SignalRecord, RiskContext?) → RiskVerdict`; 6 closed entry constraint groups; ENTRY fail-closed (no profile→`BLOCKED/RISK_POLICY_ABSENT`); missing context→INDETERMINATE (never read-as-zero); **EXIT: integrity-only pass-through, status ∈ {PERMITTED, ERROR} only** (invariant §2.3.11); idempotency by `signal_sha256` on final verdicts | 9 files (93) | RiskVerdict, RiskContext (5 sections/6 dims), RiskProfile | Zero exit risk constraints (reserved reasons `RISK_POLICY_DENIED`/`RISK_INTERNAL_ERROR` unused); context supplied externally (no I/O) | Keep; exit-constraint registry = future versioned work [owner] |
| Virtual position | `virtual_position/` | Implemented | `VirtualPositionManager.apply(signal, verdict, execution_price, view?)` — guards g0-g9, pair binding over 12 fields, prefix-confirmed watermark, dedup `(epoch, decision_sha256)`; FSM OPENED/CLOSED/RESET_CLEARING + 5 diagnostics; realized PnL `gross − accrued_entry_fee − exit_fee` at close (both fees exactly once); `advance()` sole confirmation channel (journaled); `PositionView`/`PortfolioView` freshness; RESET_CLEARING (`pnl_unresolved=True`) | 13 files (207) | VirtualPosition (28 fields), PositionTransition, PositionView, ExecutionPrice/ReferencePrice/MarketDataView, PositionJournal (7 kinds) | Partial close **designed-out** (PD-5); single-slot views only (>1 open slot → `PositionInputError`, deferred ED-28/U-9); no unrealized-PnL accounting (diagnostic only) | Keep; partial close = separate owner-authorized TZ [OD-7] |
| Virtual execution | `virtual_execution/` | Implemented | `ExecutionEngine` + `ExecutionCompositionRoot` (batch_post_pass/interleaved); `VirtualOrder` (18 identity fields) → `VirtualFill` (exact order quantity, ED-5); fill-before-advance window gate (`EXECUTION_WINDOW_ALREADY_CLOSED` fail-closed); `NextBarOpenPriceProvider` (next BAR_CLOSED `open`, no rounding); signal/verdict reconstruction; `RecoverySession` (E1/E2/E3/E4/E6 classification, one global VPM recovery, 3-outcome resolve protocol); `execution_enabled: bool = False` default + `OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)` audit record | 19 files + `tests/stack.py` (312) | VirtualOrder/VirtualFill (+sha256), ExecutionConfig (+sha), ExecutionJournal (11 kinds) | Execution disabled in every accepted composition; no partial fills (ED-5); no network/file (N-20) | Keep; activation = OD-9, separate authorization |
| Audit ledger | `audit_ledger/` | Implemented | `AuditLedger.observe/observe_many` (per-layer recompute of source `record_sha256`; dedup `(layer, record_sha256)`); hash chain (genesis per run identity, `prev_audit_sha256`); `reconcile(source)` → count + digest equality → `RECONCILED`; `verify_chain()`; `checkpoint()`; `AuditOperationPolicy` v1/v2 gate (`ap_v2_execution` requires exactly `V2_ENABLED_LAYERS`) | 12 files (145) | AuditRecord (14 fields), RunIdentity (13 fields), ReconciliationReport | `position_accounting_summary` absent (deferred, OD-13=B in H7.4 scope); H.6 DecisionJournal is digest-only | Keep |
| Execution-audit glue | `execution_audit_glue/` | Implemented | `ExecutionAuditCoordinator.deliver()`: structural record_index continuity → verbatim suffix → `observe_many("EXECUTION", …)` → `reconcile` RECONCILED-only → watermark move; in-memory watermark (restart not promised — H7.6); quarantine terminal on any failure | 3 files (54, incl. 1,327-line E2E acceptance) | DeliveryResult, STATE_READY/QUARANTINED | PI-2 (global EJ↔PJ causal ordering) NOT COVERED (declared) | Keep |
| Runtime persistence (durability) | `durable_persistence/` | Implemented (verification external) | Mode N write-once: `durable_write_once` (CreateFileW CREATE_NEW → WriteFile → FlushFileBuffers → CloseHandle), StorageRoot (reparse-point rejection), FlushCoordinator (PRE-FLIGHT→PJ→EJ→AJ→METADATA→VERIFY-0→ACK), recovery engine N0-N4, replay, cross-layer report | 0 in-package; 63 test files in `verification/h7_6_r2..r8` (~830 test defs) | storage layout/JOURNAL_IDS; recovery state tables | **Windows/NTFS-only**; namespace durability U9 unproven; R4 blockers B-1/B-2/B-3 owner-held; real-Windows runs = owner obligation | Keep; wire-in deferred |
| Historical data source | `historical_engine/data_source.py` | Implemented | Owner-passed CSV only; strict fail-closed validation (identity, UTF-8, schema, ISO-8601-with-offset times → UTC canonical, number shape, float-underflow, `is_complete` closed set, row field counts, per-instrument strictly-increasing order — checked, never sorted); `HistoricalDatasetManifest` (`samsung_v4_he1_dataset_manifest_v1`, per-file sha256 + `dataset_sha256`); final OHLC validation delegated to H.3 `validate_bar_payload` | 81 tests (`test_data_source.py`) + 87 (`test_he1_a_underflow.py`) | HistoricalDataset/HistoricalBar/InstrumentFileSpec, manifest | No trading-calendar/session checks (gaps are not errors, by owner spec); one bad row refuses the whole dataset | Keep |
| Simulation clock | `historical_engine/clock.py` | Implemented | `SimulationClock.advance_to(event_time)` only; backward advance → `ClockBackwardAdvanceError`; no wall clock anywhere (AST-tested) | 23 tests | — | — | Keep |
| Event driver | `historical_engine/event_driver.py` | Implemented | `HistoricalEventDriver`: deterministic merge of per-instrument BAR_CLOSED streams (sort key `(event_time, FIGI)`, FIGI tie-break), singleton-batch delivery, sink-result verification (`None` accepted / EventLoopResult / ExecutionEngineResult contracts), one-shot `run()`, `DeliveryReport` (4 closed statuses) | 16+9+6+5 tests | DeliveryRecord/DeliveryReport | Session events disabled by default (historical stream = BAR_CLOSED only) | Keep |
| Production computation blocks | `historical_engine/production_blocks/` | Implemented (4 of catalog) | `bar_range` (high−low), `candle_body` (abs(close−open)), `volume_value` (float(volume)), `candle_direction` (sign(close−open) ∈ {1.0, 0.0, −1.0}, no epsilon) — all stateless, param-less, BAR_CLOSED-only, single float outputs, registered via public APIs (`register_production_executors` → `ExecutiveBlockRegistry.register`) | 21+32+39+42+45+12 tests (P1/P3/P5/P7/P9 packs) | H.2 catalog mapping via `implementation_ref`; PRODUCTION_BLOCK_CATALOG.md §0 | None of the 31 accepted H.2 catalog entries promoted in-place (owner catalog doc tracks the 4 production entries) | Keep |
| Virtual integration (HE-3) | `historical_engine/virtual_integration.py` | Implemented | `VirtualRunConfig` (no `execution_enabled` field at all), `VirtualIntegrationBuilder.build()` assembling the whole stack with real `AuditLedger(ap_v2_execution)`, `ExecutionConfig(execution_enabled=False)` hard-wired, `HistoricalExecutionSink` (single-event batches through composition root + journal observation + coordinator delivery), `VirtualHistoryRunner.run()` one-shot, `EXECUTION_DISABLED = True` module constant, `finalize_audit()` 5×RECONCILED gate | 13 tests (`test_he3_virtual_integration.py`) + packs | VirtualIntegration; layer journals | Defaults fall back to H.3 **fixture** catalog/executors if registries omitted (HE-P11 K1 — N1 harness test pins the fail-closed behavior); `_unused_guard` deliberate dead code | Keep |
| Results & metrics (HE-4) | `historical_engine/results.py` | Implemented (run-level) | `HistoricalRunResultsCollector.collect(sources)` → frozen `HistoricalRunResult` (`historical_run_result_v1`, `result_sha256`): 9 sections — identity, dataset provenance, event processing, decisions, signals, risk, execution, positions, profitability | 27 tests | historical_run_result_v1; MetricValue (4 states) | Profitability metrics + `completed_trades` structurally `NOT_COLLECTED`/`UNAVAILABLE` (no ratified definitions); no portfolio layer; no comparison tooling | Extend (Section 10) |
| **Exit Family (7 blocks)** | catalog only | **Specified only** | `initial_stop, fixed_target, atr_stop, trailing_stop, break_even, partial_close, time_exit` — family `position_management_exit`, status `SPECIFIED`, `stateful: false`, outputs are declarations (`stop_level_decl`, `target_level_decl`, `atr…`, `close_fraction_decl`, `exit_signal_decl`) | 0 (only spec-level tests) | HE-P13/14/15 specs; OD-1…OD-10 | GAP-1…GAP-8 (Section 8.4); registration of SPECIFIED blocks forbidden by core | **Build** after Stage A ratification (Section 16) |
| Backtest orchestrator (research workflow) | — | **Missing** | Multi-run experiment ownership, run persistence, comparison — only single-run primitives exist | — | — | Section 11 | Build (Section 16) |
| Streaming adapter | — | **Missing** | Feed → RuntimeEvent producer; no live connectivity permitted | — | — | Section 12 | Build in Gate F |
| Legacy candidate bot | `candidate/` | Deprecated/frozen | Sandbox bot + Stage-A bridge source; no package imports | 69 own test files (outside the 12-package regression basis) | stage_a_bridge pinned sha256 | `config.py:76 PROFILE = "FORCE_TRADE"` contradicts README rule — frozen snapshot, not maintained | Keep frozen; out of research core |

### 3.3. What the accepted H.2 block catalog contains

[FACT] `block_catalog_initial_v1` — **31 entries, all `SPECIFIED`**, across 8 families: `breakout_price_structure` (donchian, local_high_low), `entry_confirmation` (and_group, or_group, mandatory_set, entry_veto, close_candle_confirmation), `momentum` (macd, rsi, roc, stochastic), `position_management_exit` (**7 exit blocks**), `risk_declaration` (risk_per_trade, exposure_limit), `trend` (ema, sma, ma_slope, adx_regime [stateful], trend_structure), `volatility` (atr, bollinger, bb_width), `volume` (relative_volume, obv, turnover). The 4 implemented production blocks are **not** in this immutable JSON — they are registered at runtime through the public registry API and tracked in the owner document `PRODUCTION_BLOCK_CATALOG.md` §0 (status `IMPLEMENTED` with `implementation_ref` and test evidence). `sma`/`atr` catalog entries (`stateful: false`, serial semantics, unbounded `period`) currently **block** any stateful executor under those ids (HE-P8 §6 evidence: core rejects stateful executor under `stateful: false` spec, `blocks.py:170-175`; promote requires bitwise contract match, `registry.py:76`).

### 3.4. Root and package-level stage reports

Root: H7.5 Phase-2 V1 + Corrections A/C/D/E/F (GATE-9 POST manifest), H7.6 R3-B and R4 reconciliation ("WAITING FOR OWNER" → R4 implemented per `verification/h7_6_r4/R4_IMPLEMENTATION_AUDIT_REPORT.md` with owner blockers B-1/B-2/B-3). `historical_engine/`: 9 implementation/correction reports (HE1/2/3/4, P1/P3/P5/P7/P9) + `HE_P9_INDEPENDENT_AUDIT_REPORT.md`; `historical_engine/tests/`: 5 report files. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/`: 14 architecture/audit documents (HE0, HE3, HE-P2, P4, P6, P8, P10, P11, P12, P13, P14, P15, PRODUCTION_BLOCKEXECUTOR_ARCHITECTURE_AUDIT, PRODUCTION_BLOCK_CATALOG).

### 3.5. Safety boundaries [FACT]

- `historical_engine/virtual_integration.py:160` — `EXECUTION_DISABLED = True` (module constant, "not a setting"); guards at :352, :629-633, :844, :938; `VirtualRunConfig` has **no** `execution_enabled` field (:209-211).
- `virtual_execution/models.py:77` — `ExecutionConfig.execution_enabled: bool = False`; disable path appends audit-only `order_not_created` record (`engine.py:496-519`).
- Mode banners on every package header; `README_CORE_BASELINE.md:59-63` restates the regime; `FORCE_TRADE` banned (:55) — the only occurrence is frozen legacy `candidate/config.py:76`.
- Anti-regression tests: AST import allowlists per package (`test_safety.py`, `test_g_ast_security.py`, `test_f_ast_security.py`, `test_i_ast_security.py`, `test_group_g_boundaries_ast.py` ×2, `test_j_safety_ast.py`), no-network/no-wall-clock/no-IO checks, `execution_enabled=True` literal absence assertions, H.2.1.1 SHA anchors pinned in conftests (e.g. `decision_engine/tests/conftest.py:12-15`).

---
## 4. Contract inventory and target contract map

### 4.1. Existing contract inventory

Every contract below was verified in source at the research baseline. "Identity" = the fields covered by the contract's canonical SHA-256 (all identities exclude `processing_timestamp` — the global V-9=B rule).

**H.2 accepted layer (owner-owned, protected):**

| Contract | Canonical location | Schema identity | Key rules | Versioning | Immutable? |
|---|---|---|---|---|---|
| `DefinitionDocument` | `strategy_definitions/model.py` | `strategy_definition_v1` | blocks, entry/exit logic trees, mandatory/veto/scoring, exit rules `1..N` with family `position_management_exit` enforced (`validate.py:180-195`); literal thresholds forbidden (:573-578) | schema version + `definition_sha256` | YES (accepted basis) |
| `ParameterProfile` | `parameter_profiles/` | `parameter_profile_v1` | dot-name params `"<instance_id>.<param>"`; fail-closed validation (`validate_profile`) | `profile_id`/`profile_version`/`profile_hash` | YES |
| Passport | `strategy_passports/` | — | `verify_passport` + definition binding | `passport_sha256` | YES |
| Block catalog | `block_registry/data/block_catalog_initial_v1.json` | `block_catalog_initial_v1` (31 entries) | status ladder SPECIFIED→REGISTERED→IMPLEMENTED→TESTED→ENGINE_SUPPORTED; promote = bitwise contract match (`registry.py:76`); SPECIFIED not executable (`blocks.py:158-163`) | catalog version; per-entry `contract_version` | YES (file); runtime registry grows via public API |
| Validators | `validators/` (canonical, immutability, ids, persistence, require, materiality, errors) | — | `canonical_json`/`canonical_sha256` used repo-wide; `stamp_document` | — | YES |

**H.3 runtime layer:**

| Contract | Location | Identity / version | Key rules |
|---|---|---|---|
| `RuntimeEvent` | `strategy_runtime/events.py:182-219` | `event_id` (≤128), `sequence_number` ≥1 (gapless per stream), `stream_epoch` ≥1; identity triple `(stream_epoch, sequence_number, event_id)` (HE-P15 ATD-10) | exactly 5 types; payload schemas: `SESSION_PAYLOAD_KEYS=∅`, `MARKET_DATA_UPDATE_PAYLOAD_KEYS={price}`, `BAR_CLOSED_PAYLOAD_KEYS={bar}`, `RESET_PAYLOAD_KEYS=∅`; `BAR_KEYS={open,high,low,close,volume}`; unknown keys → `InvalidEvent` |
| `RuntimeState` | `state.py:123-244` | `RUNTIME_STATE_SCHEMA_VERSION="runtime_state_v2"` | frozen; `with_committed_event`/`with_reset` pure updates; `block_states` per instance; `runtime_instance_id` excluded from payload (state sha independent of random identity) |
| Snapshot envelope | `state.py:356-624` | `runtime_snapshot_v2`, `SNAPSHOT_STAGE_TAG="H.3"` | build/validate/rebuild; duplicate `processed_event_ids` rejected pre-frozenset; restore only into prepared INITIALIZED instance; identity byte-match |
| Block contract | `blocks.py:61-116` | — | `BlockExecutionContext(block_instance, role, params, event, state)`; `BlockExecutionResult(outputs, next_state?)`; stateless ⇒ `next_state` forbidden, stateful ⇒ mandatory; outputs must equal declared keys exactly |
| Lifecycle | `lifecycle.py:89-181` | — | 7 statuses; single transition table; `RESTORE_TARGET_STATUS=INITIALIZED`; restore forbidden from FAILED/COMPLETED/RESET/CREATED |

**Pipeline layer contracts (H.5 → H7.5):**

| Contract | Location | Identity fields (count) | Notes |
|---|---|---|---|
| `RunSpec` | `runtime_orchestration/run_registry.py:108-189` | 12 (`execution_run_id, strategy_id, strategy_version, definition_sha256, profile_id, profile_version, profile_hash, config_hash, passport_sha256, block_catalog_sha256, assembler_version, data_source_id`) + `run_spec_sha256` | `created_at_utc` excluded (metadata) |
| `DispatchOutcome` | `dispatcher.py:64-87` | — | reason codes closed: `OK, H3_REJECTED, NO_INSTANCE_FOR_KEY, NO_ACTIVE_TARGET, AMBIGUOUS_TARGET` |
| `DecisionInput` | `decision_engine/decision_input.py:83-124` | — | carries `block_outputs` (first-class), `state_version_after` **only** from DispatchOutcome |
| `DecisionResult` | `decision_engine/decision_model.py:281-328` | 18 incl. `decision_sha256`, `state_version_after`, `stream_epoch`, `decision_config_sha256` | 6-kind closed taxonomy + 20 reason codes; factory-enforced invariants (Q-7: INDETERMINATE never masked as EXIT_REJECTED) |
| `DecisionEvent` (DC-1) | `decision_stream/events.py:96-194` | envelope cross-checked 11 fields vs embedded `result.as_dict()` | sources INLINE/JOURNAL |
| Notices (DC-2/3/4) | `decision_stream/notices.py` | ResetNotice idempotency `(runtime_instance_id, stream_epoch_after)` | reason codes sourced from H.5 closed dict |
| `SignalRecord` (DC-5) | `signal_interpretation/model.py:154` | `signal_sha256` over `IDENTITY_PAYLOAD_FIELDS` incl. `interpretation_policy_version="signal_interpretation_policy_v1"` | 4 signal kinds; contradictory DC-1s rejected whole |
| `RiskContext` | `risk_gate/context.py:310-360` | `risk_context_sha256`, `state_version`, `provided_sections` | 5 sections / 6 numeric dimensions; None ≠ 0 |
| `RiskVerdict` | `risk_gate/verdict.py:146-422` | `verdict_sha256` | 4 statuses; 7 reason codes; §2.3.11: EXIT never BLOCKED/INDETERMINATE |
| `VirtualPosition` | `virtual_position/model.py:148-180` | `position_id = canonical_sha256({rid, run, instrument, definition, profile, epoch, position_seq})` | 28 fields; OPEN/CLOSED/CLEARED invariants |
| `PositionTransition` | `model.py:362-587` | `transition_sha256` over 29 fields (excl. processing_timestamp) | CLOSED requires `remaining_qty==0`, fee/pnl additivity |
| `PositionView` / `PortfolioView` | `model.py:590-741` | — | FLAT ⇒ None fields (never zeros); freshness via confirmed watermark |
| `ExecutionPrice` / `ReferencePrice` / `MarketDataView` | `virtual_position/pricing.py` | `execution_price_sha256` (14 fields) | basis `OWNER_EXPLICIT` only; mark→execution substitution structurally impossible |
| `VirtualOrder` / `VirtualFill` | `virtual_execution/models.py:117-389` | `order_sha256` (18 fields, state excluded), `fill_sha256` (4 fields) | order FSM PENDING→FILLED→APPLIED / CANCELLED; fill quantity == order quantity (ED-5) |
| `ExecutionConfig` | `models.py:57-111` | `execution_config_sha256 = canonical({version, enabled, kinds})` | `execution_enabled=False` default; config change with non-empty journal forbidden (ED-18 п.4) |
| `RunIdentity` (AL-1) | `audit_ledger/model.py:92-264` | 12 upstream fields + `run_identity_sha256` | bit-for-bit bound to journal at genesis |
| `AuditRecord` (AL-2) | `model.py:580+` | `audit_sha256` + `prev_audit_sha256` chain (14 fields) | constructed only by AuditLedger; genesis `canonical_sha256({genesis, run_identity_sha256, audit_policy_version})` |
| `AuditOperationPolicy` | `model.py:278-397` | `audit_config_sha256` | `ap_v2_execution` ⇔ exactly `V2_ENABLED_LAYERS` (all 6) |
| Journals (7 kinds of journals) | per-package `journal.py` | `record_sha256 = canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, payload})` | append-only; RESET never clears; digests exclude processing_timestamp |

**Historical Engine contracts:**

| Contract | Location | Version | Key rules |
|---|---|---|---|
| `HistoricalDataset` / `HistoricalDatasetManifest` | `data_source.py:572-670` | `samsung_v4_he1_dataset_manifest_v1` | canonical FIGI-sorted instruments; per-file sha256; `dataset_sha256` order/path independent; `completeness_field_status ∈ {present_all, absent_all, mixed}` |
| `HistoricalBar` | `data_source.py:293-346` | — | frozen; `raw_event_time` preserved verbatim (no time shifting); `to_bar_entry()` = exact H.5 bar-source input |
| `DeliveryRecord` / `DeliveryReport` | `event_driver.py:238-282` | — | statuses `DELIVERED | STOPPED_CLOCK_ERROR | STOPPED_DELIVERY_ERROR | STOPPED_RUNTIME_REJECTION` |
| `VirtualRunConfig` | `virtual_integration.py:206` | — | **no `execution_enabled` field** (structurally cannot request execution) |
| `HistoricalRunResult` | `results.py:859-900` | `historical_run_result_v1` | 9 sections + `result_sha256`; `MetricValue` 4-state closed set |

### 4.2. Answers to the ten contract-layer questions (task §4)

1. **Which contracts already exist?** — All of §4.1 (≈30 contracts), each with a canonical location, closed vocabularies and SHA-256 identity.
2. **Which are normative?** — The H.2 layer (definitions/profiles/passports/catalog/validators) and H.3 runtime contracts are the accepted normative basis (protected; SHA anchors pinned in test conftests). H.5–H7.6 package contracts are accepted deliveries with their own conformance matrices. HE-P15 §6 contracts (PositionContext, HistoricalContext, Stateful format, ExitResult) are **normative specifications but not yet code**.
3. **Which are implementation-specific?** — Journal record kinds (7 journal families), `DeliveryReport` statuses, HE-4 section layouts: they are public contracts of specific packages, deliberately not shared upward.
4. **Which are duplicated across modules?** — None structurally duplicated; the deliberate near-repetitions are the per-record journal envelope `{record_index, kind, source, runtime_instance_id, event_time, payload}` (identical by ratified convention across all 7 journals, not a copy-paste risk) and per-package AST security tests (test-level duplication, Section 13.6).
5. **Candidates for shared reuse** — `canonical_json`/`canonical_sha256` (already universal); the event-identity triple; the envelope/freshness/None-≠-zero conventions; the `MetricValue` 4-state pattern (should be reused by the future trade-result and metrics layers); HE-P15 ATD-2/4/6 envelope pattern (self-verifying sha256 + version).
6. **Engine-coupled contracts** — `BlockExecutionContext` (H.3-coupled), `DispatchOutcome` (H.5), journals. They stay engine-internal.
7. **Must be engine-independent** — `RuntimeEvent` payload schemas, the H.2 definition/profile/profile-hash identities, `canonical_sha256`, and the future ExitResult/PositionContext/HistoricalContext contracts (HE-P15 §6.7 "единое" list).
8. **Not yet sufficiently defined** — exit payload transport through the decision layer (Section 8.4, GAP-6/OD-2); the bars-counting rule (OD-3); PositionContext channel (OD-2b); stateful document format details (ATD-5/OD-10); trade-result contract (Section 10); portfolio accounting conventions (OD-13 ledger deferral).
9. **Must remain immutable** — H.2 accepted layer, H.3 accepted layer, all protected contracts listed in HE-P14 §18 (PD-*/ED-*/FSM/closed dictionaries), previous stage reports, the `block_catalog_initial_v1.json` file.
10. **Require explicit versioning** — everything that changes identity: `DecisionResult` payload (any exit-payload extension → new `decision_sha256` payload kind, versioned bump, P-29), catalog entries (monotone promote, new entry versions), state documents (`state_schema_version`), result schemas (`historical_run_result_v2` for trade-results), risk policy registry (v2 if exit constraints are ever added).

### 4.3. Target contract map (delta over current state)

| # | Target contract | Owner component | Canonical location (proposed) | Depends on | Status |
|---|---|---|---|---|---|
| TC-1 | `PositionContext` (+provider) | Position-context infrastructure (new module) | new `historical_engine` sibling or new package per Stage C wiring; envelope ATD-2 | VPM read-only API (`position_view`, `PositionView`), anchor E-77 | [SPEC HE-P15 §6.2] — build in Stage B/C |
| TC-2 | `HistoricalContext` (+provider) | Historical-context infrastructure | new module; envelope ATD-4 | BAR_CLOSED stream / `RuntimeState.last_bar` / state variant | [SPEC HE-P15 §6.3] — Stage B/D |
| TC-3 | Stateful block document format | Stateful infrastructure | new module (does **not** modify `strategy_runtime` state.py) | H.3 snapshot mechanics E-14/E-15 | [SPEC HE-P15 §6.4, ATD-5] — Stage E |
| TC-4 | `ExitResult` (+adapter) | Exit result layer | new module; envelope ATD-6 | `ExitLogicEvaluator` bool path (unchanged), OD-2 rules | [SPEC HE-P15 §6.5] — Stage F |
| TC-5 | Trade-result contract (per-position) | Results layer v2 | extension of `historical_engine/results.py` schema (`historical_run_result_v2` or sidecar section) sourced from PositionJournal + ExecutionJournal | PositionJournal transition records, ExecutionJournal fill records | [PROPOSAL] — Section 10 |
| TC-6 | Portfolio metrics contract | Metrics layer (new) | new module or results extension | TC-5 + open-position treatment decision | [PROPOSAL] — Section 10; definitions partially owner-gated |
| TC-7 | Run-comparison contract | research tooling | reads two `historical_run_result` documents | result_sha256, RunIdentity | [PROPOSAL] — Section 11 |
| TC-8 | Streaming adapter contracts | Gate F | adapter feeds `RuntimeEvent` stream | existing H.3 event contracts (no new canonical contracts needed) | [PROPOSAL] — Section 12 |

**Serialization/versioning policy (technical, [FACT]-anchored):** every envelope carries `*_version` + self-verifying sha256 over identity fields (ATD-8/ATD-9); incompatible version → controlled typed failure (precedents: `StateVersionMismatch`, `StateVersionMismatch` on v1 snapshots, `GlueCompatibilityError`); unknown fields rejected at parse boundaries; no silent defaults. **Failure behavior:** fail-closed everywhere — absence is a typed status (`None` / `NOT_COLLECTED` / `UNAVAILABLE` / `INDETERMINATE`), never zero-substitution. **Compatibility rule:** new contract versions must be additive; identity-payload changes require new schema-version constant + new tests; no in-place mutation of accepted payloads (precedent: decision_config_sha256 payload kind `decision_config_sha256_v1`).

### 4.4. Shared Historical↔streaming contract set

Contracts that must serve both engines without duplication [FACT/SPEC]: `RuntimeEvent` (+5-type model), event identity triple, H.2 definitions/profiles/catalog, block contract + registry, DecisionEngine pipeline contracts (DecisionInput→DC-1→DC-5→DC-6), VPM contracts, H7.5 execution contracts, audit ledger layers, HE-P15 §6.2–6.5 Exit Family contracts. Adapter-specific (must remain per-engine): event *production* (dataset vs feed), historical-context *provisioning* (dataset window vs rolling feed), transport (singleton batches vs streaming producer), durability wiring, timing/retry policy. This split is exactly HE-P15 §6.7 and is confirmed by the fact that `ExecutionCompositionRoot`, the decision pipeline, VPM and the ledger consume only canonical contracts and never touch data-source specifics.

---
## 5. Event architecture

### 5.1. Event types and payload schemas

[FACT] `RuntimeEventType` is a closed set of exactly five types (`strategy_runtime/events.py:72-79`): `MARKET_DATA_UPDATE`, `BAR_CLOSED`, `SESSION_STARTED`, `SESSION_ENDED`, `RESET_REQUESTED`. Payload schemas are closed frozensets: `SESSION_*` and `RESET_REQUESTED` carry empty payloads; `MARKET_DATA_UPDATE` carries exactly `{"price"}`; `BAR_CLOSED` carries exactly `{"bar"}` with `BAR_KEYS = {open, high, low, close, volume}`. Unknown or missing payload keys → `InvalidEvent` (fail-closed, `events.py:322-331`). Bar values: finite positive OHLC, finite ≥0 volume, OHLC geometry enforced (`high ≥ max(open,close)`, `low ≤ min(open,close)`, `high ≥ low`, `events.py:137-174`). `from_mapping` rejects unknown top-level keys, bad ids, bool-as-int, non-JSON payloads.

### 5.2. Event identity, ordering, dedup, epochs

[FACT] Event identity = `(stream_epoch, sequence_number, event_id)` (HE-P15 ATD-10; enforced identity fields exist on every event). `RuntimeInstance.process_event` (`instance.py:395-471`) enforces, in order: instrument match → run match → `stream_epoch` equality (`OutOfOrderEvent` on stale/future epoch) → duplicate `event_id` rejection from `processed_event_ids` (`DuplicateEvent`) → gapless `sequence_number == last+1` (`OutOfOrderEvent`; restarts at 1 after RESET) → non-decreasing `event_time` with **equality legal** (a `MARKET_DATA_UPDATE` and a `BAR_CLOSED` may share a timestamp). Rejected events never switch the state object (transactional purity: `RuntimeState.with_committed_event` applied only after all blocks succeed).

Epoch semantics: RESET_REQUESTED ends the current stream (`epoch+1`), clears accumulated state, restarts sequence numbering; API `reset()` does the same with `trigger:"api"`; re-delivery of an old-epoch event is structurally impossible (epoch check precedes dedup).

### 5.3. The five required sequence distinctions (task §5)

| # | Concept | Where it lives | Status |
|---|---|---|---|
| 1 | **Runtime event sequence** | `sequence_number` over ALL five event types per `(instrument, run, epoch)`; gapless; the "general event sequence" | [FACT] implemented and tested |
| 2 | **Closed-bar progression** | The `BAR_CLOSED` sub-stream; `RuntimeState.last_bar` (exactly one bar); future `HistoricalContext` series | [FACT] for single-bar; [SPEC] for series |
| 3 | Market-data update sequence | `MARKET_DATA_UPDATE` type + BAR_ONLY/BAR_AND_TICKS cadence in DecisionEngine (`decision_engine.py:482-487` — BAR_ONLY drops ticks with journal-only record) | [FACT] contract exists; **unused in historical mode** (driver emits BAR_CLOSED only, `event_driver.py` session/tick flags off) |
| 4 | Position entry anchor | `opened_event_anchor = {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time}` — `event_time=None` verbatim (E-77) | [FACT] `virtual_position/state_machine.py:153` |
| 5 | Strategy decision point / exit evaluation point | DecisionEngine per event (exit gate every decision, P-16.6); exit rules evaluated as bool predicates of bound block outputs | [FACT] |

**The corrected HE-P15 rule — "general event sequence is not a bar counter" — is respected in the delivered spec and in code, and was tightened into a formal normative ban by the post-research CORRECTION-01 (spec §6.8, `56b1804` — §2.5):**
- Nothing in the runtime equates `sequence_number` to a bar index; bar data travels only inside `BAR_CLOSED` payloads.
- `bars_in_position` (needed by `time_exit`) is **not** stored, and nothing derives it from event arithmetic. *At the research baseline* it was classified `DERIVED` with the derivation *proposed* as an anchor-based sequence difference, the counting rule explicitly deferred to owner OD-3 (spec §6.2 field table; §3.6 M-12). *Post-research (CORRECTION-01, `56b1804`)* that proposal was **withdrawn and replaced by a normative ban** (spec §6.8.2: the general runtime `sequence_number` must never be interpreted as a bar counter), and the closed-bar progression carrier is classified **NOT IMPLEMENTED — FUTURE CONTRACT REQUIREMENT** (spec §6.8.3 variants; FR-1/FR-2 table; counting conventions remain owner decision OD-3). There is **no production implementation of bar counting** — the corrected spec makes the non-existence explicit instead of deriving it from event arithmetic (§2.5.4-1).
- In the current historical mode the distinction is *latent* (every event is a BAR_CLOSED, so sequence difference happens to equal bar difference), but the contracts do not rely on that coincidence: the future `HistoricalContext` is defined as a series of closed bars only, windowed by `sequence ≤ current event`, with the current event delivered separately and never duplicated into the series (spec §6.3 rules 1–4). When streaming introduces interleaved `MARKET_DATA_UPDATE` events, the distinction becomes operational exactly along this seam.
- Tests pin the seam: T4 validates the exact BAR_CLOSED payload schema against real code, and T1/T9 pin the spec's own consistency (no stale OD references, block-card coverage). *At the corrected revision* T4 additionally carries an 8-step [CONTRACT-SIM] bar-progression simulation (non-bar events advance event order but never the bar counter; a duplicate BAR_CLOSED never double-counts) and a [SPEC] test asserting the §6.8.2 ban — 41 focused tests total (§2.5.8).

### 5.4. Historical event flow (actual, verified)

```mermaid
flowchart LR
    A[Owner CSV files] --> B[HistoricalDataSource\nfail-closed validation\ndataset_sha256]
    B --> C[HistoricalDataset]
    C --> D[InMemoryBarSource.load_bars\nre-validation + strictly increasing time]
    D --> E["events(): BAR_CLOSED per bar\nsequence 1..N\ndeterministic event_id"]
    E --> F[HistoricalEventDriver\ndeterministic merge: sort key (event_time, FIGI)\nsingleton batches]
    F --> G[VirtualIntegration.sink\n= HistoricalExecutionSink]
    G --> H[ExecutionCompositionRoot.run mode=interleaved]
    H --> H1[SequentialEventLoop + EventDispatcher]
    H1 --> I[RuntimeInstance.process_event\ntransaction, dedup, blocks]
    I --> J[DecisionInputAdapter trace readback]
    J --> K[DecisionEngine.decide]
    K --> L[DecisionStreamReader → SignalInterpreter → RiskGate]
    L --> M{execution_enabled?}
    M -- False --> N[order_not_created EXECUTION_NOT_PERMITTED\taudit-only record]
    M -- True [OD-9 only] --> O[VirtualOrder → VirtualFill → VPM.apply → confirm_fill_applied → advance]
    O --> P[PositionJournal/ExecutionJournal]
    N --> Q[Layer journals]
    P --> Q
    I --> Q
    K --> Q
    L --> Q
    Q --> R[AuditLedger observe_many + reconcile\n5 layers RECONCILED]
    R --> S[finalize_audit gate]
    S --> T[HistoricalRunResultsCollector\nhistorical_run_result_v1 + result_sha256]
```

Guarantees [FACT]: deterministic merge (intra-stream order `(sequence_number, event_id)` — never time-reordered, G-1; cross-stream merge by min-head key `(parse_event_time, instrument_id, run, epoch, seq, event_id)` with canonical-json total-order fallback, `event_loop.py:100-178`); protective monotonicity re-check before delivery; one `run()` per driver instance; sink-result verification against public runtime contracts (HE-2-A `test_he2_a_fail_closed_delivery.py`); every event yields exactly one dispatch outcome (T-2.1 exception order: `AmbiguousDispatchError` first).

### 5.5. Replay, checkpoints, recovery, reset

- **Deterministic replay** [FACT]: identical event stream → identical decisions/states/journals/result (`decision_engine/tests/test_k_determinism.py`, HE-P12 D1 byte-identical `result_sha256`, pack_10 bit-determinism). Prefix-replay invariance proven by harness D2 (whole-record comparison across six journals, only `processing_timestamp` stripped).
- **Checkpoints** [FACT]: H.3 snapshot envelopes (`runtime_snapshot_v2`, content-stamped via H.2 `stamp_document`), write-once `SnapshotStore`; H7.6 Mode N flushes pj/ej/aj to durable storage; `RecoverySession` (H7.5) replays the ExecutionJournal with joint PositionJournal evidence.
- **Reset/recovery** [FACT]: full RESET protocol across layers (epoch adjacency, conflicting-reset detection, `RESET_CLEARING` with `pnl_unresolved=True`); quarantine semantics in glue; recovery restarts from scratch on interruption (N0-N4).
- **Error handling** [FACT]: typed closed taxonomies per package; failures halt the pipeline fail-closed (`delivery_stopped`), no retry, no silent substitution.

### 5.6. Streaming-readiness of the event model

The five-type event model, identity triple, dedup/epoch protocol, cadence filter, and the adapter-agnostic composition root mean **both adapters can produce the same canonical event contracts** — the streaming adapter's job is to *normalize feed ticks/bars into RuntimeEvents* with correct `stream_epoch`/`sequence_number`/`event_time` and then reuse `deterministic_stream_merge` (or a live equivalent with explicit ordering guarantees). Adapter-specific normalization (late/out-of-order feed data, gap policy, session boundaries) belongs **in the adapter**, before canonical event creation — never inside shared logic (HE-P15 §6.7; Section 12 of this report). Determinism for repeated processing of the same logical stream is already guaranteed by content-addressed identity + gapless sequence + monotone time (equality allowed) + dedup — the same guarantees a replayed live stream must satisfy to be bit-reproducible.

---
## 6. Historical Engine audit

### 6.1. Area-by-area status (task §6 required coverage)

| Area | Status | Evidence |
|---|---|---|
| Historical data ingestion | Implemented | `HistoricalDataSource.load` — owner-passed CSV files only; whole-file bytes → SHA-256; strict UTF-8; `csv.reader(strict=True)` |
| Source data validation | Implemented (fail-closed) | full error taxonomy with stable `reason_code`s: `missing_file, not_a_file, not_utf8, csv_syntax, duplicate_column, unknown_column, missing_column, empty_file, empty_row, field_count_mismatch, naive_timestamp_not_utc, h3_time_validation_failed, non_finite_number, float_underflow, incomplete_bar_rejected, unknown_is_complete_value, duplicate_event_time, non_increasing_event_time, h3_bar_validation_failed, empty_dataset, identity errors` — one bad row refuses the entire dataset |
| Normalization | Implemented | ISO-8601 with explicit offset/Z only → UTC canonical instants; numbers shape-checked (no NaN/Inf/underscore/comma/+); underflow guard (nonzero decimal → 0.0 float = typed error, HE-1-A) |
| Instrument metadata | Implemented | `InstrumentFileSpec` (FIGI regex `^[A-Z]{2}[A-Z0-9]{9}[0-9]$`, ticker/uid ≤128); duplicate identity/figure/path → `DataSourceIdentityError`; `InstrumentDirectory` 1:1 binding (no derivation, no `.lower()`) |
| Time & timezone handling | Implemented | canonical UTC strings; `parse_event_time` (H.3) as final authority; `raw_event_time` preserved verbatim; no wall clock (AST-tested) |
| Trading calendar / session boundaries | **Not implemented (by owner spec)** | gaps between bars are explicitly not errors (`data_source.py:22-23`, `test_gap_between_bars_is_not_an_error`); session events supported by runtime but disabled in the historical stream |
| Bar construction | Implemented (pass-through) | CSV rows are already closed 5-min bars; `to_bar_entry()` → `{"event_time","bar"}`; H.3 `validate_bar_payload` final check |
| Missing/duplicate bars | Duplicate instant = typed error; missing = allowed gap (no calendar) | `data_source.py:954-970` |
| Data quality | `is_complete` column: closed set {true,false}; `false` → typed rejection (never silently dropped); manifest records `completeness_field_status` | :530-552, :763-770 |
| Event generation | Implemented | `InMemoryBarSource.events()` — deterministic ids `f"{type.lower()}-{seq:06d}-{sha256_16}"`, sequence 1..N per stream |
| Event ordering | Implemented | HE-2-A global plan sort `(event_time, FIGI)` + protective re-check |
| Historical context | **Specified only** (HE-P15 §6.3; provider missing) | GAP-2 |
| Strategy invocation | Implemented | trace readback → `DecisionInput.block_outputs` → `DecisionEngine.decide` (BAR_ONLY cadence) |
| Position lifecycle | Implemented | VPM via `apply()`; entry/exit transitions; watermark advance; RESET protocol |
| Exit evaluation | Decision-layer implemented; **exit computation blocks missing** | Section 8 |
| Virtual execution | Implemented, **hard-disabled** | `EXECUTION_DISABLED=True`; `execution_enabled=False`; audit-only `order_not_created` |
| Audit recording | Implemented | 5 layer journals observed into `AuditLedger(ap_v2_execution)`; `finalize_audit()` requires 5×RECONCILED |
| Results collection | Implemented (run-level) | HE-4 collector (Section 10) |
| Metrics calculation | **Not implemented** (profitability structurally NOT_COLLECTED) | Section 10 |
| Backtest orchestration | Partial: single-run runner implemented; research-workflow orchestrator missing | Section 11 |

### 6.2. The minimum coherent end-to-end pipeline (verified executable)

`HistoricalDataSource → HistoricalDataset → InMemoryBarSource → HistoricalEventDriver → VirtualIntegration(composition root) → [RuntimeInstance → DecisionEngine → DecisionStreamReader → SignalInterpreter → RiskGate → VPM (apply) → ExecutionEngine (disabled)] → layer journals → AuditLedger (RECONCILED×5) → HistoricalRunResultsCollector`.

Every arrow's exact interface [FACT]:

| Arrow | Interface |
|---|---|
| data → dataset | `HistoricalDataSource.load(specs) → HistoricalDataset` (+manifest) |
| dataset → events | `HistoricalBar.to_bar_entry()` → `InMemoryBarSource.load_bars(...).events()` |
| events → runtime | `HistoricalEventDriver.run()` → `sink((event,))` singleton batches → `HistoricalExecutionSink.__call__` → `ExecutionCompositionRoot.run(batch, mode="interleaved")` |
| runtime → decision | `DecisionInputAdapter.align/build_input` (trace cursor keyed `(event_id, stream_epoch, state_version_after)`) → `DecisionEngine.decide(DecisionInput) -> Optional[DecisionResult]` |
| decision → signal | `DecisionStreamReader.consume(...)` → DC-1 → `SignalInterpreter.interpret(dc1) -> SignalRecord` |
| signal → risk | `RiskGate.check(signal, context?) -> RiskVerdict` |
| signal+verdict → position | `VirtualPositionManager.apply(signal, verdict, execution_price, view?) -> PositionTransition` (verdict.allowed required; pair binding 12 fields) |
| execution | `ExecutionEngine.process_allowed_decision(...)` → order (disabled ⇒ `order_not_created` audit record); `fill_outstanding_orders`; `confirm_fill_applied`; `advance()` |
| audit | journals → `AuditLedger.observe_many(layer, records)` → `reconcile(source)` |
| results | `HistoricalRunSources.from_virtual_integration(integration)` → `HistoricalRunResultsCollector.collect(sources)` |

**Mandatory stop points** (fail-closed; no invented fallbacks) [FACT]: any dataset validation failure (whole dataset refused); any event protocol violation (`InvalidEvent`/`DuplicateEvent`/`OutOfOrderEvent`); any block failure (`BlockExecutionError` → instance FAILED, transaction rolled back); any decision-state desync (`DecisionStateError` → suspension until owner RESET); any signal/status contradiction (`InterpreterStateError`); risk integrity violation (ERROR verdict, no idempotency slot consumed); price causality rejection (`EXECUTION_PRICE_REJECTED`); audit mismatch (`MISMATCH_*` → glue quarantine); finalize gate (any layer not RECONCILED ⇒ fail). **No step silently substitutes, repairs, or drops historical data** — verified by reading every failure path in the chain.

### 6.3. What is NOT in the Historical Engine yet

1. Exit computation blocks + context channels (Section 8) — the pipeline currently reaches `EXIT_CANDIDATE` only via manually bound bool block outputs (test fixtures do exactly this).
2. Fills/PnL in runs: with execution disabled, `fills_created==0` ⇒ profitability `UNAVAILABLE`; positions stay FLAT (advance-confirmations only) — so trade-level results are structurally absent from today's runs (HE-P11 §6 C7/C8).
3. Trading calendar/session handling (owner-scoped, absent by design).
4. Research-workflow orchestration (Section 11).

### 6.4. Production blocks — the four implemented executors

[FACT] All four are stateless, parameterless, BAR_CLOSED-only, single-output float executors registered via the public path (`PRODUCTION_BLOCK_CATALOG.md` §0; owner decision record per block):

| Block | Output | Formula | Guard specifics |
|---|---|---|---|
| `bar_range` v1.0.0 (volatility) | `bar_range_value` | `float(high) − float(low)` | finiteness + `<0` guard |
| `candle_body` v1.0.0 (volatility) | `candle_body_value` | `abs(close − open)` (doji → +0.0) | BAR_CLOSED-only guard + non-negative guard |
| `volume_value` v1.0.0 (volume) | `volume_value_value` | `float(volume)` passthrough (0.0 valid, −0.0 sign preserved, subnormals preserved) | finiteness + `<0` guard (not `≤0`) |
| `candle_direction` v1.0.0 (momentum) | `candle_direction_value` | exact `close>open→1.0; close<open→−1.0; else→0.0` — **no epsilon** (owner decision, HE-P9 §0.1) | result guard `isfinite ∧ value ∈ {1.0,0.0,−1.0}`; −0.0 impossible by construction |

These are computation/addressing primitives for entry-side conditions — **not trading logic** (catalog `NOT_TRADING_LOGIC` markers, test-pinned). The four-block computation pack registers jointly and runs bit-deterministically through the full HE-3 path (`test_hep9_computation_pack.py`).

---
## 7. Strategy architecture

### 7.1. How strategy logic is represented today

[FACT] A "strategy" in this repository is **data, not code**: a `DefinitionDocument` (`strategy_definition_v1` — block composition, entry logic tree mandatory/veto/scoring, exit rules) plus a `ParameterProfile` (`parameter_profile_v1` — all numeric values, dot-name bound per block instance) plus a passport. Literal thresholds are structurally forbidden in definitions (`strategy_definitions/model.py:573-578`); values live only in profiles, so the same definition can be A/B-tested across profiles with identity plumbing that provably differs exactly in `{profile_hash, config_hash}` (HE-P12 P5 parameter-effect run). Strategy identity = the 12-field RunSpec identity (definition_sha256 + profile_hash + config_hash + passport + catalog sha + versions).

The execution logic is generic and owner-owned: `DecisionEngine` (fixed pipeline mandatory→veto→scoring→exit, Kleene 3VL, closed operator set `is_true, is_false, eq, ne, gt, ge, lt, le, crosses_above, crosses_below`), `ExitLogicEvaluator` (bool-true of bound outputs, order `(priority asc, rule_id lex asc)` Q-4, exit-first primary-decision priority Q-7), `ScoringEvaluator` (score = Σ weight×group, abstention on INDETERMINATE, threshold from profile via `scoring_threshold_param`, Q-1 no default). **No strategy parameters, thresholds, or trading rules are selected anywhere in the codebase** — the accepted fixture contour (`score_threshold` 1.5/2.5) is explicitly `NON-TRADING TEST FIXTURE — NO STRATEGY MEANING` (HE-P12 §19.4 P5).

### 7.2. Strategy lifecycle and invocation

[FACT] Lifecycle: `RuntimeManager.create_instance` (5-stage fail-closed validation incl. passport/profile/executability/identity uniqueness) → `RuntimeAssembler.assemble` → `LifecycleController.start()` (sole activation authority) → `RuntimeInstance.process_event` per event (blocks → state commit) → owner-glue hop → `DecisionEngine.decide` → stream/signal/risk → `VPM.apply`. Instance identity key: `(execution_run_id, instrument_id, definition_hash, profile_hash)`; `runtime_instance_id` unique per instance. State ownership: block state in `RuntimeState.block_states[instance_id]`; condition history in `DecisionState` keyed `(instance_id, stream_epoch, condition_key)`; position state solely in VPM; decision idempotency in DecisionState/Reader/Interpreter/RiskGate/VPM each keyed by content hashes. RESET clears per-layer registries while journals are never cleared (audit permanence).

### 7.3. Position awareness — the decisive limitation

[FACT] Decision layer is **position-blind by design** (H.6 matrix P-15: "H.6 не вычисляет 'достиг ли цены стоп-уровень' — сравнение с рыночной ценой является НОВОЙ логикой"). `BlockExecutionContext` carries no position data (GAP-1). Position information is available read-only through `VirtualPositionManager.position_view(rid)` → `PositionView` (freshness-guaranteed, None-≠-zero FLAT semantics) — but no production component bridges it into block computation. That bridge is exactly HE-P15's `PositionContext` contract + provider (OD-2b). Risk-context freshness is the accepted precedent for anchor-bound context delivery (`RiskContext.stream_epoch == signal.stream_epoch AND state_version == signal.state_version_after`, strict equality RQ-5).

### 7.4. Common strategy interface for historical + streaming (task §7 design)

The verified architecture already satisfies the "no duplicated trading semantics" requirement — the split that exists is exactly the split that should be kept:

- **Strategy-semantic core (shared, must not be duplicated):** H.2 definitions/profiles/catalog; H.3 block contract + runtime mechanics; decision pipeline (H.6–H7.2.5); Exit Family contracts (HE-P15 §6.2–6.5); VPM/H7.5 execution semantics; audit/result contracts. None of these import any data-source module. [FACT: import scan]
- **Adapters (per-environment):** event production (dataset CSV vs live feed), historical-context provisioning (dataset window vs rolling), transport (singleton batches vs streaming producer), context freshness policy at streaming latency, durability wiring, execution authorization boundary (OD-9 covers both).
- **Entry/exit decision output contracts** already exist for both: `ENTRY_CANDIDATE/EXIT_CANDIDATE` → `ENTRY_SIGNAL/EXIT_SIGNAL` with identical mapping under either adapter; exit risk is integrity-only in both.
- **Deterministic replay** of strategy decisions is guaranteed by content-addressed identity and state versioning in both modes; streaming adds only the requirement that the adapter deliver a canonical-conforming event stream.

The one interface that must be *designed* (not yet existing) is the Exit Family's context-in/result-out contract pair — HE-P15 §6.2–6.5 is that design, pending owner ratification (OD-2, OD-2b, OD-4, OD-10; PROPOSED OD-11/12/13).

### 7.5. First-strategy readiness lineage (HE-P10 → P11 → P12)

[FACT] HE-P10 declared the architecture `READY WITH OWNER DECISIONS` (first strategy = data-only definition over the four production blocks, entry-only because of GAP-1). HE-P11 independently re-verified claim-by-claim (68 rows, 0 incorrect) and forced corrections K1–K6 — most importantly K1: default HE-3 assembly silently falls back to the H.3 **fixture** catalog/executors if registries are not passed (owner must wire production registries explicitly; harness N1 pins the fail-closed error), and K2/K3: `MAX_ACTIVE_POSITIONS` never throttles anything in a disabled-execution run (position view is permanently FLAT → constraint trivially passes on every bar) and an all-disabled RiskProfile is a legal PERMITTED-everything gate — both are owner-visibility findings, not code defects. HE-P12 converted readiness into an executed 15-test harness (`HE_P12_ACCEPTED`): P1 registry wiring, P2 audit 5×RECONCILED, P3 execution-disabled proof, P4 identity A/B, P5 parameter-effect A/B (7/8 bars reclassified per `score >= threshold`), N1–N3 negatives, D1 deterministic replay, D2 prefix invariance, S1–S3 safety (AST + full-repo SHA inventory with `.git` included, no system time/randomness).

---
## 8. Position management and Exit Family architecture

### 8.1. Position Management today (normative facts)

[FACT] `VirtualPositionManager` is the **single write point** for position state (`apply(signal, verdict, execution_price, view?)`), guarded by: pair binding over 12 fields, `verdict.allowed is True`, prefix-confirmed watermark equality `(stream_epoch, state_version_after)`, dedup `(epoch, decision_sha256)`, price causality validation (epoch match, signal match, `state_version < signal.state_version_after`, provider version, precision). The FSM has exactly three state-changing transitions — `OPENED`, `CLOSED` (requires `remaining_qty == 0.0`, fee/pnl additivity), `RESET_CLEARING` (`pnl_unresolved=True`, no price) — plus five diagnostic kinds (`ENTRY_IGNORED_POSITION_OPEN`, `EXIT_IGNORED_NO_POSITION`, `EXECUTION_PRICE_REJECTED`, `POSITION_DATA_UNAVAILABLE`, `UNSUPPORTED_OPERATION`). Realized PnL is computed exactly once, at close: `gross = (execution_price − avg_entry_price) × opened_qty × sign`; `realized_delta = gross − accrued_entry_fee − exit_fee` (both fees exactly once; fees are mandatory-explicit policy values, missing ≠ 0, PD-8). `advance()` is the sole confirmation channel and is journaled (`advance_confirmation`); gap detection suspends the layer until RESET. `avg_entry_price` is set at open and never recomputed. Period aggregates (`period_pnl`, `consecutive_losses`) are updated at close (PD-14). Views (`PositionView`, `PortfolioView`) are freshness-gated read-only projections with None-≠-zero semantics.

### 8.2. The seven exit blocks — catalog facts and per-block dependency map

[FACT] Catalog (`block_catalog_initial_v1.json`, family `position_management_exit`): all seven `SPECIFIED`, `stateful: false`, `fixture: false`, no `implementation_ref`; outputs are declarations: `initial_stop/fixed_target/atr_stop/trailing_stop/break_even → stop_level_decl` (fixed_target: `target_level_decl`), `partial_close → close_fraction_decl`, `time_exit → exit_signal_decl`; `atr_stop`/`trailing_stop` declare `inputs: ["candles_ohlcv_closed"]` (dead metadata — GAP-2).

Dependency matrix (from HE-P13 §1/§5.4 and HE-P15 §7 block cards B-1…B-7 — [SPEC]):

| Block | PositionContext | HistoricalContext | State | Owner decisions blocking |
|---|---|---|---|---|
| `initial_stop` | REQUIRED (OD-2b) | NOT_REQUIRED | stateless | OD-1 (intrabar), OD-2, OD-2b, OD-3 (stop_fraction) |
| `fixed_target` | REQUIRED | NOT_REQUIRED | stateless | OD-1, OD-2, OD-2b, OD-3 (target_fraction + disable representation) |
| `atr_stop` | CONDITIONAL (OD-4 anchor) | REQUIRED | CONDITIONAL (series aggregation) | OD-4 (ATR convention/period/anchor), OD-2, OD-2b |
| `trailing_stop` | REQUIRED | REQUIRED | REQUIRED (current level + last-update anchor, M-3) | OD-5 (algorithm), OD-4, OD-2, OD-2b, OD-10 |
| `break_even` | REQUIRED | NOT_REQUIRED | CONDITIONAL (one-shot, OD-6) | OD-6 (R definition/fees/one-shot), OD-2, OD-2b |
| `partial_close` | REQUIRED | NOT_REQUIRED | stateless | **OD-7 (hard)** + PD-5/ED-5 protected-contract extension; OD-2, OD-2b |
| `time_exit` | REQUIRED (`opened_event_anchor` + `bars_in_position`) | NOT_REQUIRED | CONDITIONAL — closed-bar progression **carrier required** (FR-1, spec §6.8.3; FUTURE CONTRACT REQUIREMENT; sequence-difference derivation **banned** by §6.8.2; variant 3 = stateful BAR_CLOSED-only counter is the spec's technical recommendation, PROPOSAL) | OD-3 (max_bars + counting conventions: entry bar / count start / threshold boundary / sessions), OD-2, OD-2b, OD-10 |

### 8.3. The eight gaps (HE-P13) and their resolution status

| GAP | Statement (verified) | Resolution path |
|---|---|---|
| GAP-1 Position context unavailable to blocks | `BlockExecutionContext = (block_instance, role, params, event, state)` — no position fields; decision layer position-blind | HE-P14 §5 variants A/B/C; **recommendation B** (separate immutable self-verifying `PositionContext` from frozen N-1 state via provider) — owner decision **OD-2b** |
| GAP-2 `candles_ohlcv_closed` channel does not exist | zero consumers of catalog inputs; only single-bar `BAR_CLOSED` payload | HE-P15 §6.3 `HistoricalContext` (variant D: single contract, provisioning A or C per block) — **OD-4** |
| GAP-3 `stateful: false` contradicts real semantics | ATR needs accumulation; trailing needs monotone level updates; runtime stateful mechanics exist (E-14…E-22) but no production stateful block | ATD-5 state document format + new catalog entry versions (monotone promote) — **OD-10** |
| GAP-4 Partial close architecturally absent | FSM has no partial transitions; CLOSED invariant `remaining_qty==0`; fill quantity == order quantity (ED-5); UNSUPPORTED unreachable | separate owner-authorized TZ after OD-7; protected contracts PD-5/ED-5 untouched until then |
| GAP-5 Intrabar ambiguity undefined | no rule for stop-and-target in one bar / gap-through-level | **OD-1** (IntrabarPolicy); until ratified the ExitResultAdapter returns `BLOCKED_EVALUATION` on ambiguous bars (HE-P15 Stage F default) |
| GAP-6 decl outputs vs bool evaluator | evaluator accepts only verified bool; declaration ≠ signal (H6 P-15) | **OD-2**: HE-P15 §6.5 ExitResult (10-status envelope, 6 evaluation statuses) + ExitResultAdapter with ratified bool rules; `PROTECTIVE_LEVEL_UPDATED` never True |
| GAP-7 (HE-P13 numbering) execution boundary for exits | exit decision must not execute | structurally solved already: 3+ interfaces between computation and VPM + `execution_enabled` barrier (Section 9) |
| GAP-8 (as summarized in HE-P13 §1: "GAP-1…GAP-8") | — | covered by the OD register (Section 17) |

### 8.4. Exit Engine composition (HE-P15 §6.1, 9 components)

[SPEC] The normative Exit Family architecture: (1) ExitBlock executors (pure functions of contexts); (2) PositionContext provider; (3) HistoricalContext provider; (4) Stateful state format; (5) ExitResult envelope; (6) ExitResultAdapter (bool adaptation per OD-2, IntrabarPolicy per OD-1 applied **before** interpreter); (7) wiring into block_outputs preparation; (8) decision-layer exit gate (existing, unchanged); (9) execution boundary (existing, unchanged). Evaluation order at decision level is already normative: rule order `(priority asc, rule_id lex asc)` (Q-4), exit gate runs every decision (P-16.6), exit outcomes dominate primary decision (Q-7). **Unresolved:** ordering of *simultaneous price-based exit signals within one bar* is OD-1 — the existing architecture deliberately does not define it, and this report does not invent it (alternatives documented in OD-1 card; consequences: which exit price applies, which level wins, audit semantics of the losing signal).

Multiple/conflicting exits, full-vs-partial, state persistence/restoration/idempotency/cross-position isolation/replay/reset/versioning: the normative model is HE-P15 §6.4 (State Identity/Version/Restore/Replay/Reset/Corruption; instance-keyed state; `state_schema_version`; restore foreign-state rejected by identity; JSON-safe; RESET ends stream epoch+1; corruption never silent) — all mapped onto existing, tested H.3 mechanics (E-11/E-13…E-22) without modifying them. Cross-position isolation is structural: block state knows nothing of positions; position arrives only via PositionContext.

### 8.5. Separation of concerns (verified boundary table)

| Concern | Owner | Evidence |
|---|---|---|
| Trading semantics (entry/exit rules, parameters) | Strategy data (H.2 definition+profile) + owner decisions | definitions forbid literals |
| Position lifecycle & position state | VPM (single write point) | `manager.py:594-874` guards; sole mutation in `_apply_opened/_apply_closed` |
| Exit rule *evaluation* | Exit Blocks → ExitResult → DecisionEngine (bool path unchanged) | HE-P15 §6.6 boundary 1-2 |
| Permitted virtual execution | ExecutionEngine (order/fill) | H7.5; `execution_enabled` barrier |
| What happened | AuditLedger (hash chain, RECONCILED) | H7.4 |
| Final outcome & derived measurements | Results layer (Section 10) — reads, never recomputes accounting | HE-4 precedent |

Trailing-stop ownership deserves the task's special attention: the *level update lifecycle* belongs to the block (stateful, OD-5 algorithm), the *level carrier between events* is block state (ATD-5 format; catalog M-3 has no `previous_stop_level` carrier today), the *enforcement* (level → bool trigger) is the block's computation, and the *position consequence* flows through the existing decision→signal→VPM path. No other component may update a trailing level (single-writer rule consistent with VPM's single-write-point doctrine).

---
## 9. Virtual execution and execution boundary

### 9.1. Existing virtual execution contracts (verified)

- `ExecutionConfig` (`virtual_execution/models.py:57-111`): `execution_policy_version` (required), **`execution_enabled: bool = False`** (default fail-closed), `price_event_kinds` must equal `ELIGIBLE_PRICE_EVENT_KINDS=("BAR_CLOSED",)` exactly; `execution_config_sha256` identity; config change with a non-empty journal is forbidden (ED-18 п.4, `engine.py:2913-2921`).
- `VirtualOrder` (18 identity fields, `order_sha256` excludes mutable state; bindings `{event_id, stream_epoch, state_version_after}` + eligible-bar binding); `VirtualFill` (quantity **exactly** `order.quantity` — ED-5, no partial fills; `fill_sha256`); order FSM `PENDING→FILLED|CANCELLED→APPLIED` (terminal), fill FSM `CREATED→APPLIED|VOIDED`; illegal transitions raise loudly (`lifecycle.py:71-131`).
- `ExecutionEngine.process_allowed_decision` guard ladder: allowed-verdict requirement → 12-field pair validation → **execution-enabled gate first-class** (`OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)` + audit-only `order_not_created` record — observable diagnostic, no exception) → quarantine refusal → policy binding → dedup with idempotent-vs-CONFLICTING semantics → one instrument per run (ED-28) → ≤1 outstanding order per run → position-snapshot acquisition (failures `POSITION_VIEW_UNAVAILABLE/STALE/AMBIGUOUS/INVALID`; two consecutive view failures → per-run quarantine, CORRECTION C) → mirror of PD-2/PD-18 position guards → direction/quantity resolution (`EXIT_REMAINING_POSITION` for exits) → frozen order, append-before-state.
- Fill phase: window gate **before advance** (`confirmed watermark == S-anchor` else `EXECUTION_WINDOW_ALREADY_CLOSED`, fail-closed); non-qualifying event → `EXECUTION_WINDOW_EXPIRED` cancel; missing bar evidence → cancel, **no fabricated OHLC**; provider invoked exactly once, zero retries; pre-flight then `fill_created`.
- Price: `NextBarOpenPriceProvider` — execution price is exactly the `open` of the qualifying later `BAR_CLOSED`, raw value, no rounding (PD-7); `price_basis=OWNER_EXPLICIT`, `price_time=None` + `EVENT_TIME_ABSENT_DECLARED` (ED-24), deterministic `causality_token`; evidence re-validated structurally. `ExecutionPrice` causality validation lives in VPM (`validate_execution_price_causality`: 6 rejection classes incl. precision mismatch).
- Handoff: glue runs `vpm.apply(original signal, original verdict, price)` then `engine.confirm_fill_applied` (verifies 9 transition anchors + `applied_watermark == S-anchor`).
- `ExecutionCompositionRoot`: pure explicit DI; two ratified driver modes (`batch_post_pass` verifying align order == merge order; `interleaved` singleton per event); RESET protocol (quarantine → audit-only skip; else ordered on_reset across engine/interpreter/gate/vpm + `verify_reset_consistency` → halt on mismatch); fail-closed halt (`delivery_stopped`).
- `RecoverySession`: 12-step boundary; joint evidence from registries + PositionJournal (`verify_continuity()` mandatory); six-state classification E1/E2/E3/E4/E6; **max one global `vpm.recover()` per session, only for E2**; per-fill 3-outcome resolution (APPLIED / VOIDED / EXECUTION_BLOCKED).

### 9.2. The boundary (task §9) — decision → intent → fill → state → audit

| Boundary | Owner | Enforced by |
|---|---|---|
| exit decision | DecisionEngine (bool gate over ExitResult-adapted outputs) | closed DecisionKind taxonomy; Q-7 |
| virtual order intent | ExecutionEngine | `process_allowed_decision` ladder; config gate |
| virtual fill | ExecutionEngine | ED-5 full fill; window gate; single provider call |
| position state update | VPM.apply | sole write point; pair binding; causality |
| audit record | AuditLedger via glue | verbatim delivery; RECONCILED-only; quarantine |

**Historical Engine vs reusable execution component:** the reusable execution component is `virtual_execution` + `ExecutionCompositionRoot` + `execution_audit_glue` — they are adapter-agnostic (no data-source imports). The Historical Engine contributes the *adapter-side glue*: `VirtualRunConfig`/`VirtualIntegrationBuilder` assembly, `HistoricalExecutionSink` (batch discipline + journal observation), `VirtualHistoryRunner`, `EXECUTION_DISABLED` constant, `finalize_audit()`. Nothing in the execution core belongs to the Historical Engine; nothing in the Historical Engine duplicates execution logic. [FACT: import scan + composition root DI]

### 9.3. Safety posture [FACT]

Execution is disabled at three independent layers: (1) module constant `EXECUTION_DISABLED=True` (not a setting); (2) `VirtualRunConfig` has no `execution_enabled` field (structurally inexpressible); (3) `ExecutionConfig.execution_enabled=False` default with audit-only refusal record. Activation is owner decision OD-9 ("отдельная авторизация исполнения") and is outside every current task. No broker adapter, no real order APIs, no network imports (AST-tested per package). Anti-lookahead on the execution side: price evidence must be strictly later than the signal anchor and in the same epoch; window closes on advance; no fabricated evidence.

---
## 10. Results & Metrics Collector design

### 10.1. What exists today (verified)

`historical_engine/results.py` (1,574 LOC) — `HistoricalRunResultsCollector` producing frozen `HistoricalRunResult` (`historical_run_result_v1`, self-hashed `result_sha256` over all sections) from **accepted public APIs only**: dataset+manifest, DeliveryReport, the five layer journals, DecisionJournal, `ExecutionEngine.snapshot()`, VPM position views, `RunIdentity`. Nine sections:

1. **Identity** — the 12 RunSpec identity fields + `dataset_sha256`, `stream_epoch`, `source_label`.
2. **Dataset provenance** — schema version, declared interval, completeness status, instrument count, total bars, first/last event time, per-instrument `{figi, ticker, uid, source_name, file_sha256, bar_count, first/last_event_time, is_complete_provided}`, ordering rule.
3. **Event processing** — delivery status, submitted/processed/not-processed/rejected counts, dispatch failures, decision/stream delivery failures, processing errors, first/last processed event time, clock final time, stop error, rejected ids + reason codes.
4. **Decisions** — totals by kind, permitted/rejected/no-decision/error, entry/exit candidate/rejected splits, non-decision records, reader journal counts.
5. **Signals** — totals by 4 kinds, reset/reset-repeat/evaluation-error records.
6. **Risk** — verdict totals by status, integrity violations, resets, evaluation errors.
7. **Execution** — `execution_enabled/disabled`, `order_creation_permission` (`EXECUTION_NOT_PERMITTED` / `PERMITTED_BY_CONFIG_GATE` — Correction B), orders/fills/pending/cancelled, blocked instances, `order_not_created_by_reason`.
8. **Positions** — views supplied, open/flat positions as `MetricValue`, by-view status, journal counts, transitions by kind, `completed_trades` (hardwired `NOT_COLLECTED`).
9. **Profitability** — `PROFITABILITY_METRIC_NAMES = (realized_pnl, win_rate, profit_factor, max_drawdown, sharpe_ratio, average_trade_return)`: all `UNAVAILABLE` when `fills_created==0`, all `NOT_COLLECTED` otherwise — **never computed, never invented** (definitions unratified).

`MetricValue` semantics (Correction A HE-4-A): closed 4-state set `MEASURED / UNAVAILABLE / NOT_APPLICABLE / NOT_COLLECTED`; MEASURED requires finite non-bool value; other states require `value=None` — zero and missing are structurally distinguishable. Cross-consistency validations (dataset sha, run id, `prepared == manifest.total_bar_count`, snapshot journal count). Fail-closed reason codes throughout; AST-tested read-only purity; repeated-run byte-identity proven (`test_he4_t05`).

**What does not exist:** trade-level result records (per-position entry/exit/partial history/duration/exit reason); portfolio-level metrics (equity curve, drawdown, win rate, PF, expectancy, exposure, turnover, distribution); comparison tooling; research-result persistence. There is **no portfolio equity/cash model anywhere** (`audit_ledger/ledger.py:925-926` explicitly defers `position_accounting_summary`; owner decision OD-13=B in the H7.4 scope; `grep equity` = 0 hits across the execution stack).

### 10.2. Layered target architecture (task §10 A–E)

**A. Trade-level results.** [PROPOSAL] New `TradeResult` records derived **read-only** from the append-only journals at result-collection time: `position_id`, instrument, strategy identity (RunSpec fields), entry `{event anchor, execution price, qty, fee, signal_sha256}`, exit `{event anchor, execution price, qty, fee, signal_sha256, exit reason}` (exit reason = the closing signal's rule lineage — available via `closed_signal_sha256`/`closed_verdict_sha256` on `VirtualPosition`), direction, quantity, partial-close history (empty until OD-7), realized P&L (copied from the CLOSED transition — **never recomputed**), holding duration **in bars** (anchor-based, wall-clock duration requires OD-13/entry-time resolution), provenance hashes. Sourcing: `PositionJournal.transition` records (OPENED/CLOSED) joined with `ExecutionJournal.fill_created/fill_applied` by `fill_sha256`/anchors — both journals are RECONCILED into the ledger before collection, which makes the join auditable. Schema: `historical_run_result_v2` (additive: new `trades` section) or sidecar contract with its own version constant; `MetricValue`/None-≠-zero conventions reused.

**B. Run-level results.** Already implemented (Section 10.1 sections 1–8). Missing: warnings digest (currently only counted, not itemized for replay), data-quality summary beyond completeness status (documented gap), explicit "deterministic run metadata" — already covered by `result_sha256` + identity section.

**C. Portfolio-level metrics.** Per metric, definition status ([PROPOSAL] unless noted):

| Metric | Source data | Definition status | Notes / edge cases |
|---|---|---|---|
| total return / cumulative P&L | sum of `realized_pnl_delta` over CLOSED transitions (+ RESET_CLEARING handling) | technical (sum), owner-gated for RESET_CLEARING treatment (unresolved PnL excluded vs flagged) | fees already inside deltas |
| win rate | count CLOSED with delta>0 / count CLOSED | technical | zero-delta = BREAKEVEN bucket (PD-14 already distinguishes) |
| profit factor | Σ wins / |Σ losses| | technical, division-by-zero convention needed (owner-visible default: None) | |
| average win / loss, expectancy | per-trade deltas | technical | |
| average holding time | anchor-based bar difference per trade | technical (bars); wall-clock needs OD-13 | |
| trade frequency | trades / bar count | technical | per-instrument vs run-level choice needed |
| exposure | needs mark-based position intervals | **unresolved** — requires mark convention (ReferencePrice availability in runs is diagnostic-only today) | owner-gated |
| turnover | not derivable without quantity-time series semantics | **unresolved** | owner-gated |
| equity curve | cumulative realized PnL over event stream | technical for realized-only; mark-to-market variant owner-gated | RESET_CLEARING points flagged |
| max drawdown | on the equity curve | technical once equity defined | realized-only default [PROPOSAL] |
| return distribution | per-trade returns | needs return-base convention (capital base) — **owner-gated** | |

Partial closes: absent until OD-7; contract reserves the field. Open positions at end of run: appear as open positions with `UNAVAILABLE` realized metrics and flagged unrealized (diagnostic formula exists in `views.py:184-189`; not accounting). Missing-data behavior: `NOT_COLLECTED`/`UNAVAILABLE`, never zero.

**D. Reproducibility and comparison.** [FACT base + PROPOSAL delta] Existing: `run_identity_sha256`, `dataset_sha256`, `definition/profile/config/passport/catalog` hashes, `result_sha256`, byte-identical repeats (t05/D1), prefix invariance (D2). Missing: a **run store** (write-once persistence of `HistoricalRunResult` documents keyed by run id — the H.2 `write_document_once`/`stamp_document` primitives are the natural carriers), a **comparison operator** (section-wise diff with identity-section equality enforcement; HE-P10 §15 / HE-P11 K4 already define the procedure: compare sections, expect sha equality only for same-identity repeats), and a **contract-version compatibility check** across runs. Comparison must never lose provenance: every diff record carries both `result_sha256`s.

**E. Architecture boundaries — options compared.**

| Option | Description | Assessment |
|---|---|---|
| E1: Collector consumes Audit Ledger records | re-derive everything from the ledger | Rejected: the ledger stores ingested copies, not the join keys needed for trade assembly; would duplicate accounting views |
| E2: Collector consumes execution/position lifecycle events directly (journals) | HE-4 precedent extended | **Recommended**: journals are the RECONCILED sources of truth; collection stays read-only; no second accounting path (VPM remains the single PnL owner) |
| E3: dedicated canonical trade-result contract | TC-5 | Adopted *as the output schema* of E2 (not as an alternative collection path) |
| E4: collector calculates metrics itself | metrics inside results.py | Rejected for portfolio layer: bloats a frozen schema; metrics need iteration |
| E5: separate Metrics Engine consuming `HistoricalRunResult` (incl. TC-5 trades) | pure functions over frozen documents | **Recommended** — keeps results immutable/collected-once, metrics recomputable and versioned independently |

Avoiding duplicate accounting/double-counting — rules [PROPOSAL]: (1) PnL is computed only in VPM (`state_machine.py:237-294`) and *transported verbatim* into trade records; (2) every metric names its source section; (3) journal-derived counts remain the single source for counters (already cross-validated by HE-4 consistency checks); (4) metrics over trades must sum exactly to the run's position-accounting totals where both exist — a built-in reconciliation assertion; (5) no metric silently excludes RESET_CLEARING trades — flag or owner choice.

---
## 11. Backtest orchestrator and research workflow

### 11.1. Lifecycle mapping — what exists vs what must be built

Task §11's 14-step lifecycle, mapped to verified reality:

| Step | Exists? | Component |
|---|---|---|
| 1. Create a backtest run | YES (single-run primitive) | `RunSpecBuilder` + `ExecutionRunRegistry` (write-once identity) |
| 2. Validate configuration | YES | `RuntimeManager.create_instance` 5-stage validation; H.2 profile validation; `VirtualRunConfig` guards; glue compatibility gates |
| 3. Identify source data | YES | `InstrumentFileSpec`s + `HistoricalDatasetManifest` (sha256 identity) |
| 4. Prepare historical events | YES | `InMemoryBarSource` + `HistoricalEventDriver` (deterministic plan) |
| 5. Initialize strategy and state | YES | `RuntimeAssembler` + `LifecycleController.start()`; VPM slot registration; RiskGate profile registration |
| 6. Process events deterministically | YES | composition root interleaved mode + runtime |
| 7. Evaluate positions and exits | PARTIAL | decision-layer exits yes; exit computation blocks missing (Section 8) |
| 8. Perform virtual execution | YES (disabled) | H7.5; activation = OD-9 |
| 9. Record audit information | YES | 6-layer ledger; `finalize_audit()` 5×RECONCILED |
| 10. Collect trade results | PARTIAL | run statistics yes; trade records missing (Section 10-A) |
| 11. Calculate metrics | NO | metrics engine missing (Section 10-C/E) |
| 12. Finalize run | PARTIAL | audit finalize yes; run document persistence missing |
| 13. Produce reproducible report | PARTIAL | `historical_run_result_v1` yes; persisted run store missing |
| 14. Enable comparison with other runs | NO | documented procedure only (HE-P10 §15; HE-P11 K4) |

### 11.2. Design (PROPOSAL)

A **thin research orchestrator** above the existing primitives — it must not absorb strategy logic or execution logic; it only *sequences* public APIs and *persists* immutable outputs:

```
BacktestOrchestrator
  run_experiment(spec) -> ExperimentRecord
    for each run in spec.runs:            # identity-expanded RunSpecs
      run_id = ExecutionRunRegistry.register(...)
      result = VirtualHistoryRunner(...).run()      # existing one-shot path
      assert finalize_audit() == 5×RECONCILED        # existing gate
      result_doc = HistoricalRunResultsCollector.collect(...)   # existing
      trades = TradeResultExtractor(result_doc sources)         # TC-5 (new)
      metrics = MetricsEngine(result_doc, trades)               # TC-6 (new)
      run_store.put(run_id, {result_doc, trades, metrics})      # write-once, stamped
    comparison = RunComparator(run_store, spec.comparisons)     # TC-7 (new)
```

Constraints: the orchestrator is a **new package** (e.g. `research_orchestration/`) importing only public APIs of `historical_engine` + new layers; no protected-file edits; no execution enablement (OD-9 untouched); every persisted artifact uses `write_document_once` + `stamp_document` (H.2 precedent); experiment identity = set of run ids + comparison spec hash.

### 11.3. Failure handling (task §11) — the verified answer

| Failure | Existing behavior | Rule |
|---|---|---|
| Incomplete data | dataset refused whole (`empty_dataset`/row errors); manifest completeness recorded | no partial acceptance |
| Invalid configuration | typed construction/config errors before any event flows (`DecisionConfigError`, `AssemblyError`, `GlueCompatibilityError`, `PositionConfigError`) | fail before run |
| Processing exception | per-block isolation → `BlockExecutionError` + transaction rollback + instance FAILED; driver stops with `STOPPED_DELIVERY_ERROR`/`STOPPED_RUNTIME_REJECTION`; decision isolation → `DECISION_ERROR` result | no retry, no silent recovery |
| Duplicate event | protocol-level rejection (`DuplicateEvent`) upstream; downstream layers dedup by content hashes | idempotent-safe |
| Interrupted run | state: H.3 snapshots; durability: H7.6 Mode N flush + N0-N4 recovery; execution: `RecoverySession` | interrupted recovery restarts from scratch (no resume) |
| Checkpoint recovery | snapshot/restore with identity byte-match + version gates; glue watermark restart-not-promised (documented) | no invented auto-recovery |
| Unfinished position at end | remains OPEN; RESET path → `RESET_CLEARING` with `pnl_unresolved=True` (never priced silently) | owner-visible |
| Incomplete result collection | collector fail-closed (`journal_count_mismatch`, `layer_journals_incomplete`, cross-consistency) | no partial result document |

The orchestrator must add exactly one policy on top: a failed run produces a **failed-run record** (identity + stop reason + delivery report) persisted like any run — never a silently dropped experiment.

---

## 12. Historical / streaming common architecture

### 12.1. What is already shared (verified, zero duplication)

[FACT] The entire semantic stack is adapter-blind: H.2 contracts, H.3 runtime + block contract, decision pipeline (H.6→H7.2.5), VPM, H7.5 execution core, glue, ledger, HE-P15 §6 Exit Family contracts. None of these import a data-source module; `ExecutionCompositionRoot` accepts any event source that yields canonical `RuntimeEvent`s through `SequentialEventLoop`. `ExecutionEngine` is driven by explicit evidence binding, not by data-source knowledge.

### 12.2. Adapter boundary (target)

| Responsibility | Historical adapter (exists) | Streaming adapter (Gate F, future) |
|---|---|---|
| Event production | CSV → BAR_CLOSED-only streams (deterministic ids, seq 1..N) | feed → normalized `RuntimeEvent`s incl. `MARKET_DATA_UPDATE`; epoch management on reconnect |
| Ordering | global sort `(event_time, FIGI)` | preserve feed order per stream; `deterministic_stream_merge` for multi-stream; late data policy = owner decision (rejected `OutOfOrderEvent` by protocol — adapter must pre-normalize or drop with typed notice) |
| Bar closure | every event is a bar closure | explicit BAR_CLOSED emission at close boundary; ticks as MARKET_DATA_UPDATE; cadence filter already exists (BAR_ONLY default) |
| Historical context provisioning | dataset window per block (OD-4 variant A) | rolling window maintained by adapter or stateful block (OD-4 variant C) — same `HistoricalContext` contract |
| Timing | simulated clock (`SimulationClock.advance_to`) | feed timestamps; wall-clock entry time only if OD-13 ratified (anchor.event_time=None today) |
| Durability | none needed (in-memory run) | H7.6 Mode N (Windows/NTFS) or equivalent; watermark persistence across restarts (glue explicitly does not promise it — H7.6 is the designed answer) |
| Execution authorization | disabled (OD-9) | disabled until separately authorized (OD-9 covers both modes) |

Timing characteristics are explicitly NOT assumed identical (task §12): the runtime's monotonicity/equality rules already tolerate equal-timestamp tick+bar pairs; session boundaries are runtime-supported (SESSION_STARTED/ENDED + `SESSION_BOUNDARY` decision reason) though unused historically.

### 12.3. Reuse verdicts

- **Reusable directly (zero changes):** H.2 layer; H.3 runtime; decision pipeline; VPM; H7.5 core + composition root; glue + ledger; Exit Family contracts once built; HE-4-style collectors.
- **Reusable with a thin adapter:** event transport (new `StreamingEventSource` implementing the batch/sink protocol), historical-context provider variant C, `SimulationClock` → feed-clock equivalent implementing the same `advance_to` discipline.
- **New, adapter-specific only:** connectivity, reconnection/epoch policy, late-data policy, heartbeat/liveness, watermark persistence wiring.
- **Compatibility with the legacy Samsung bot:** NOT_VERIFIED by HE-P15 §6.7 (separate future audit; integration point = external adapter emitting RuntimeEvents; no change to the bot's repository).

### 12.4. Parity requirement (normative)

[SPEC HE-P15 §6.7 / test T-2 design] "ExitBlock не знает происхождения событий; одинаковое событие + контексты → одинаковый результат и одинаковые решения." The parity gate belongs in Gate F acceptance: identical normalized event streams through both adapters must produce identical DC-1/DC-5/DC-6 streams, identical VPM transitions, identical audit digests (modulo processing_timestamp), identical result documents.

---
## 13. Test architecture and quality gates

### 13.1. Current test landscape (verified numbers)

Executed at the research baseline (per-package invocations — the only supported mode, HE-P11 §3.3): **2,047 passed + 1 skipped** across 12 accepted packages. Plus external harnesses: `verification/h7_5_gate2_pre` (TOBL, 89 executed per its report) and `verification/h7_6_r2..r8` (≈830 test definitions: r2=96, r3=212, r4=184, r5=135, r6=108, r7=83, r8=14 defs). Legacy `candidate/` corpus (69 files) is outside the modern regression basis.

### 13.2. Mapping the task's 19 test layers to existing coverage

| # | Layer (task §13) | Existing coverage | Status |
|---|---|---|---|
| 1 | Contract schema tests | H.2 schema tests; `from_mapping` fail-closed suites; glue compatibility gates; catalog registry rules | Present |
| 2 | Serialization/version tests | snapshot envelope v2 (+v1 rejection); state schema constants; `decision_config_sha256` payload kind; `test_group_k_policy_v2.py` incl. `ap_v3_future_attempt` rejection | Present |
| 3 | Event ordering tests | `test_event_ordering.py`, `test_k_ordering_ambiguity.py`, deterministic-merge suites, HE-2-A protocol tests | Present |
| 4 | **Event/bar sequence separation** | BAR_CLOSED exact-schema tests (T4); cadence tests (H-11); anchor tests; spec-level OD-3 deferral pinned by T1/T9; at the corrected revision (`56b1804`) also the T4 8-step bar-progression [CONTRACT-SIM] and the §6.8.2-ban [SPEC] tests | Present at contract level; **runtime bar-counting tests are future** (no exit blocks yet; the progression carrier itself is FUTURE CONTRACT REQUIREMENT FR-1) |
| 5 | Data validation tests | 168 tests in `test_data_source.py` + underflow pack | Present (strong) |
| 6 | No-lookahead tests | sequence/window invariants; execution price causality; `HistoricalContext` invariant (spec-level); HE-P10 §13 audit | Present for current surfaces; extended when contexts land |
| 7 | Deterministic replay tests | ≥10 suites incl. HE-P12 D1 byte-identity, pack_10, per-package determinism suites | Present (deliberately redundant) |
| 8 | State restoration tests | H.3 snapshot/restore suites; recovery identity suites (f3/h3); R5/R6/R7 harnesses | Present |
| 9 | Position lifecycle tests | VPM groups e/f/f2/f3/h1/h2 (≈110 tests) | Present |
| 10 | Exit block tests | **future** — none (no exit blocks) | Missing by design |
| 11 | Exit composition tests | partially: H6 exit-rule suites (Q-4/Q-7), signal mapping, risk exit pass-through (test_d_exit) | Decision-layer present; block composition future |
| 12 | Virtual execution tests | 312 tests incl. gate9_post (TOBL-PI equivalence), window, recovery, fail-closed | Present |
| 13 | Audit integrity tests | ledger chain/reconcile/recovery suites + glue acceptance E2E | Present |
| 14 | Trade-result tests | **future** (TC-5) | Missing |
| 15 | Metrics formula tests | **future** (TC-6) | Missing |
| 16 | Full backtest integration tests | `test_he3_virtual_integration.py` (T01-T12), HE-P12 harness (P/D/N/S), `test_h_end_to_end.py`, H7.5 stack | Present |
| 17 | Historical/streaming adapter compatibility | **future** (Gate F parity T-2) | Missing |
| 18 | Safety boundary tests | AST import allowlists ×8 packages; execution-disabled triple proof (≥6 layers); S1/S2/S3 harness; no-wall-clock/no-IO | Present (strong) |
| 19 | Regression tests | per-package suites + conftest SHA anchors (H.2.1.1 pinning) + stage reports | Present; no CI |

### 13.3. Test classification within the corpus

- **Real production behavior tests** — the overwhelming majority (all behavior suites, E2E list in agent evidence: he3 integration, H7.5 stack, EI-GATE acceptance, decision_engine `test_l_end_to_end`, H5 `test_h_end_to_end`, HE-P12 harness).
- **Contract/AST tests** — ~10 dedicated modules (per-package import allowlists, stdlib-only checks, no-LIVE markers, package composition) + HE-P15 T-suite (validates both spec text and real code invariants).
- **Documentation-inspecting tests** — `test_hep15_contract_architecture.py` partly parses the spec document (T1/T2/T3/T8/T9/T10 sections): these assert documentation consistency, intentionally coupling spec↔tests (a spec edit can break tests — accepted cost of the self-verification design; doc drift is caught only by them).
- **Duplication** — deliberate and protective: execution-disabled triple proof at ≥6 layers; determinism re-proven in 10+ modules; AST security near-identical in 8 packages; basename collisions across verification rounds are evidence of disjoint harnesses.

### 13.4. Regression-protection gaps (all verified)

1. **No CI** — no `.github/`, no pytest/packaging config; the regression protocol lives in stage reports, not in an executable script.
2. **No single cross-package runner** — merged sessions fail on conftest/basename collisions; per-package invocation is mandatory (HE-P11 §3.3).
3. **`durable_persistence` ships zero in-package tests** — its protection lives in `verification/h7_6_r2..r8`, outside every "standard" suite list.
4. **Windows-specific acceptance is an owner obligation** (`REAL_WINDOWS_ONLY` skips; R2/R3/R4 audit reports §0).
5. **Spec-coupling fragility** — HE-P15 spec edits break T-tests even when behavior is unchanged (and vice versa).
6. **Stale-marker trap** — `historical_engine.__stage__ = "HE-1"` vs conftest pin (HE-P11 K5/R13): a unilateral bump fails every HE test session at conftest import.
7. **Python-version matrix** — recorded baselines Linux/3.12.16; only 3 tests cover 3.11 compat; owner also confirmed Windows/Python 3.11 green for the HE-P7 era (owner statement), but no repo-internal multi-env runner.

### 13.5. Quality gates for the roadmap (task §13 requirement)

Per-stage gates defined in Section 16 (each stage: required tests + regression gate = per-package protocol green + no protected-file drift + AST security suites green). Master gates:

- **Gate A (Owner Contract Ratification Ready):** OD-2/OD-2b/OD-10 ratified (documentation act complete). **No code requirement** — Gate A deliberately does NOT require TC-1..TC-4: the original wording made Gate A depend on Stage B's own outputs (a sequencing cycle, corrected in §2.5.6).
- **Gate A2 (Contract Layer Acceptance):** *follows* Stage B implementation — TC-1..TC-4 contract modules exist with unit tests (frozen+sha256, JSON-safe, fail-closed); spec↔code traceability tests extended to the new modules; full per-package regression green; protected-file hashes unchanged.
- **Gate B (Core Historical Engine Ready):** already satisfied by the existing pipeline + HE-P12 harness; re-proven at each stage via regression.
- **Gate C (Exit Family Ready):** ≥1 exit block (time_exit per Stage G) end-to-end with exit→signal→(no order, OD-9 off)→audit RECONCILED; then the ratified subset; every block's test matrix from HE-P15 §7 executed.
- **Gate D (Results & Metrics Ready):** TC-5/TC-6 implemented; trade records reconcile with position accounting totals; metrics formulas tested with synthetic frozen fixtures; run store + comparator operational; byte-identity of repeats preserved.
- **Gate E (Research Backtesting Ready):** orchestrator persists experiment records; comparison across ≥2 runs proven; failed-run records proven.
- **Gate F (Streaming Compatibility Ready):** parity tests (identical normalized stream → identical decisions/states/digests) green; no live connectivity included.
- **Gate G (Production Readiness):** explicitly **out of scope** — separate owner approval process; nothing in this roadmap claims or enables it.

A green test count alone is not proof of architectural correctness — the gates above add protected-file integrity, spec-traceability, and cross-layer reconciliation checks on top of test results (this is the repo's own established doctrine: HE-P15 §11 "результаты не объединялись в один недоказанный итог").

---
## 14. Gap analysis

Severity vocabulary: BLOCKER (prevents the next mandated stage), CRITICAL (prevents a Gate), HIGH, MEDIUM, LOW, INFORMATIONAL. Kind separation: **code** / **contract** / **tests** / **docs** / **ambiguity** / **owner-decision**.

### 14.1. Gap matrix

| ID | Component | Current state | Target state | Exact missing item | Kind | Severity | Deps | Tests required | Owner decision | Next action |
|---|---|---|---|---|---|---|---|---|---|---|
| G-01 | Exit Family blocks | 7 catalog entries SPECIFIED; 0 executors | executable exit blocks per ratified contracts | `implementation_ref` + BlockExecutor per block | code+contract | **CRITICAL** (Gate C) | G-02, G-03, G-05, OD-2/2b/3/4/5/6/7 | per-block matrices (HE-P15 §7) | YES (OD-1…OD-7) | Stage G/H |
| G-02 | Position context channel | no channel; blocks position-blind (GAP-1) | PositionContext provider + envelope | TC-1 module | contract+code | **CRITICAL** (6-7 of 7 blocks) | OD-2b, OD-11 | frozen/sha/provider/anchor tests (T3-style) | YES (OD-2b; OD-11 PROPOSED default) | Stage B/C |
| G-03 | Closed-bar history channel | `candles_ohlcv_closed` dead metadata (GAP-2) | HistoricalContext provider (variant D) | TC-2 module | contract+code | HIGH (2 blocks) | OD-4 | sequence-window/INSUFFICIENT_HISTORY/fail-closed tests | YES (OD-4) | Stage B/D |
| G-04 | Stateful block format | mechanics exist; no production stateful block; catalog `stateful:false` (GAP-3) | state document format + catalog version bumps | TC-3 module + catalog entries vNext | contract+code | HIGH (3 blocks) | OD-10 | T5-style identity/version/restore/replay/corruption | YES (OD-10) | Stage E |
| G-05 | ExitResult + bool adapter | evaluator is bool-only; decl outputs unmapped (GAP-6) | ExitResult envelope + ExitResultAdapter | TC-4 module | contract+code | **CRITICAL** (all 7 blocks) | OD-2 (rules), OD-1 (IntrabarPolicy) | T6-style bool semantics, BLOCKED_EVALUATION default, provenance | YES (OD-2, OD-1) | Stage F |
| G-06 | IntrabarPolicy | undefined simultaneous-price-exit order (GAP-5) | ratified policy applied pre-interpreter | OD-1 rule constant | owner-decision | HIGH | OD-1 | ambiguity-scenario tests after ratification | YES (OD-1) | Stage A/F |
| G-07 | Partial close | designed-out (PD-5/ED-5 protected) (GAP-4) | FSM+fill+quantity-basis extension | separate TZ: FSM status, partial-fill contract, quantity_basis, avg-price rule, chain idempotency, glue multi-transition behavior (NOT_VERIFIED) | contract+code+owner | MEDIUM (blocked deliberately) | OD-7 | full behavioral matrix only after TZ | YES (OD-7) | separate task |
| G-08 | Trade-level results | no per-trade records (completed_trades NOT_COLLECTED) | TradeResult layer from journals | TC-5 | code+contract | HIGH (Gate D) | none (execution-disabled-safe) | join/reconciliation/PnL-verbatim tests | NO (technical) | results v2 |
| G-09 | Metrics engine | profitability NOT_COLLECTED; no portfolio metrics | MetricsEngine over results+trades | TC-6 | code | HIGH (Gate D) | G-08; some formulas owner-gated | formula tests on frozen fixtures; reconciliation-vs-accounting assertion | PARTIAL (exposure/turnover/return-base definitions) | Gate D |
| G-10 | Run store + comparator | documented procedure only | write-once run persistence + section diff | TC-7 | code | MEDIUM | none | identity-equality/compat checks | NO | Gate D/E |
| G-11 | Research orchestrator | single-run runner only | multi-run experiment ownership | new package | code | MEDIUM | G-08..G-10 | orchestration/failure-record tests | NO | Gate E |
| G-12 | Test infrastructure | no CI, no single runner, per-package invocations mandatory | regression runner script (+optional CI config) | scripts + config | tests | MEDIUM | none | runner self-test | NO (technical) | T-0 stage |
| G-13 | durable_persistence integration | Mode N implemented; blockers B-1/B-2/B-3 owner-held; not wired into H7.3/H7.5 cores | wired durability + real-Windows validation | whitelist-test resolution + owner runs | owner+tests | MEDIUM (H7.6 stream, not HE-critical) | owner | existing r2-r8 suites | YES (B-1..B-3) | H7.6 track |
| G-14 | Exit payload in decision layer | `FiredRule` carries no level/fraction; DecisionResult schema frozen (P-29) | levels travel via ExitResult payload in trace, not via DecisionResult (HE-P15 ATD-6: event_binding + payload) | none if OD-2 variant B ratified | contract (design boundary) | INFORMATIONAL if B; CRITICAL if owner demands in-result payload | OD-2 | provenance tests | YES (OD-2) | Stage F |
| G-15 | Risk Gate exit constraints | zero exit groups; EXIT integrity-only; reserved reasons unused | (future) exit-constraint registry v2 | versioned registry + §2.3.11 revision | contract+owner | LOW for research (by design); HIGH only if owner wants exit risk checks | owner | D9/D10 pin revisions | YES | deferred |
| G-16 | Multi-slot portfolio views | >1 open slot → PositionInputError (ED-28/U-9 deferred) | portfolio selector | view-selection contract | code | LOW (single-instrument research scope) | owner | selector tests | YES (deferred) | deferred |
| G-17 | Streaming adapter | missing entirely | Gate F adapter + parity tests | new module | code | HIGH for Gate F; not blocking A-E | Gate C/D | parity T-2 suites | NO (technical) after OD-9 posture unchanged | Gate F |
| G-18 | Portfolio accounting (ledger) | `position_accounting_summary` deferred (OD-13=B in H7.4 scope) | run-scoped accounting summary | ledger v-next section | contract | MEDIUM (needed by G-09 reconciliation) | OD-13 (ledger) | ledger schema tests | YES (ledger OD-13) | align with G-08/09 |
| G-19 | Stale markers / docs drift | `__stage__="HE-1"` stale (K5); `README_CORE_BASELINE.md` composition predates H5-H7; docstring `_EXECUTION_DISABLED` vs constant | refreshed metadata | minor edits — but protected-file rules apply; treat as documentation-only stage with owner visibility | docs | LOW | none | conftest pin update in same stage | NO (technical), owner-visible | T-0 |
| G-20 | Legacy candidate contradiction | frozen `candidate/config.py:76 PROFILE="FORCE_TRADE"` vs README ban | — (frozen snapshot, not maintained) | none in core | docs | LOW / INFORMATIONAL | none | none | NO (out of research core) | note only |

### 14.2. Severity discipline notes

- No gap above is inflated: G-01/G-02/G-05 are CRITICAL only relative to Gate C; the entry-side research loop (Gate B) is fully green without them.
- G-06/G-07 remain owner-blocked by explicit project doctrine; this report does not propose defaults beyond those already PROPOSED in HE-P15 (OD-11 default (a); BLOCKED_EVALUATION fallback).
- The report distinguishes missing **code** (G-01, G-08..G-11, G-17), missing **contracts** (TC-1..TC-7), missing **tests** (future layers 4/10/14/15/17), **documentation** issues (G-19, G-20), **architectural ambiguity** (none remaining in Exit Family scope after HE-P15 except OD-flagged items), and **unresolved owner decisions** (Section 17).

---
## 15. Target architecture blueprint

One recommended technical direction; owner-open points are marked and referenced to Section 17.

### 15.1. Component map and dependency direction (target state = current state + Exit Family + results/metrics + orchestrator + future streaming adapter)

```mermaid
flowchart TB
    subgraph accepted["Accepted protected basis"]
        H2[H.2 contract layer\ndefinitions/profiles/passports/catalog/validators]
        H3[H.3 strategy runtime\nRuntimeEvent/Instance/State/Blocks]
    end
    subgraph orchestration["Orchestration"]
        H5[H.5 runtime_orchestration\nRunSpec/Dispatcher/Loop/Merge/BarSource]
    end
    subgraph decision["Decision pipeline (shared semantics)"]
        H6[H.6 decision_engine]
        H70[H7.0 decision_stream]
        H71[H7.1 signal_interpretation]
        H725[H7.2.5 risk_gate]
    end
    subgraph execution["Execution & accounting"]
        H73[H7.3 virtual_position]
        H75[H7.5 virtual_execution]
        H74[H7.4 audit_ledger]
        GLUE[execution_audit_glue]
    end
    subgraph exitfamily["Exit Family (NEW, per HE-P15 §6)"]
        PC[PositionContext provider TC-1]
        HC[HistoricalContext provider TC-2]
        SF[Stateful format TC-3]
        XR[ExitResult + adapter TC-4]
        EB[Exit blocks B-1..B-7 executors]
    end
    subgraph historical["Historical Engine"]
        DS[data_source + clock + event_driver]
        PB[production computation blocks]
        VI[virtual_integration + runner]
        RES[results collector + trade results TC-5]
        MET[metrics engine TC-6]
    end
    subgraph research["Research workflow (NEW)"]
        ORCH[Backtest orchestrator TC-7]
        STORE[run store + comparator]
    end
    subgraph future["Gate F (future)"]
        SA[streaming adapter]
    end
    H2 --> H3
    H3 --> H5 --> H6 --> H70 --> H71 --> H725 --> H73 --> H75
    H75 --> GLUE --> H74
    PC --> EB
    HC --> EB
    SF --> EB
    EB --> XR --> H6
    DS --> VI
    PB --> H3
    VI --> H5
    VI --> H74
    VI --> RES --> MET
    MET --> ORCH
    RES --> ORCH
    ORCH --> STORE
    SA --> H5
    SA --> HC
```

Dependency rules [PROPOSAL, consistent with verified imports]: the Exit Family modules depend on H.3 contracts + VPM **read-only** API + H.2 canonical primitives; nothing in the Exit Family imports decision_engine internals (bool path consumed via existing evaluator); results/metrics import historical_engine public APIs only; orchestrator imports results/metrics/runner public APIs only; the streaming adapter imports H.5/H.3 public APIs only. **No circular dependencies** — the Exit Family forms a side-entry into block computation, not a layer between existing layers (HE-P15 §8: unit-level DAG acyclic; the disclosed cross-event dataflow cycle position→exit→decision→execution→position is broken at event level by the frozen-commit rule — read only confirmed N-1 state).

### 15.2. Responsibility and contract-ownership map

| Responsibility | Owner (existing/new) | Contract owned |
|---|---|---|
| Trading semantics | owner via H.2 definition+profile | definition/profile/passport |
| Event semantics | H.3 | RuntimeEvent/RuntimeState/snapshot |
| Run identity | H.5 | RunSpec/RunIdentity (AL-1) |
| Decision semantics | H.6 | DecisionInput/Result/Config (+sha) |
| Decision distribution | H7.0 | DC-1..DC-4 |
| Signal semantics | H7.1 | DC-5 |
| Entry risk | H7.2.5 | RiskContext/RiskProfile/RiskVerdict |
| **Exit computation** | **Exit Family (new)** | TC-1..TC-4 (HE-P15 §6.2-6.5) |
| Position lifecycle & PnL | H7.3 | VirtualPosition/Transition/View/ExecutionPrice |
| Virtual order/fill | H7.5 | VirtualOrder/VirtualFill/ExecutionConfig |
| Audit truth | H7.4 (+glue) | AuditRecord/RunIdentity/Reconciliation |
| What-happened statistics | HE-4 | historical_run_result_v1 |
| **Trade results** | **Results layer v2 (new)** | TC-5 |
| **Metrics** | **Metrics Engine (new)** | TC-6 |
| **Experiment workflow** | **Orchestrator (new)** | TC-7 |
| Streaming normalization | Streaming adapter (future) | adapter-local; canonical events on the boundary |

### 15.3. Key flows (condensed; full flows verified in Sections 5-11)

- **Event flow:** adapter → canonical RuntimeEvent → dispatch → transactional runtime → trace readback → decision → stream → signal → risk → (VPM | order_not_created) → journals → ledger → results.
- **Exit evaluation flow (new):** BAR_CLOSED → PositionContext provider (frozen N-1 state, anchor-checked) + HistoricalContext provider (closed-bar window ≤ current sequence) + block state (ATD-5) → ExitBlock pure function → ExitResult envelope → ExitResultAdapter (OD-2 rules; IntrabarPolicy OD-1 pre-interpreter; BLOCKED_EVALUATION on ambiguity until OD-1) → bool into bound output → existing ExitLogicEvaluator path unchanged → EXIT_CANDIDATE → EXIT_SIGNAL → integrity-only RiskGate → VPM close (full remaining) or order_not_created.
- **Audit flow:** unchanged — journals are the only truth; ledger ingests verbatim; RECONCILED-only.
- **Results/metrics flow (new):** journals (RECONCILED) → trade extraction → run document v2 → metrics engine → orchestrator run store → comparator.
- **Backtest orchestration flow:** experiment spec → N × (identity → run → finalize → collect → extract → metrics → persist) → comparisons → experiment record; failed runs persisted as records.

### 15.4. Packaging decisions (avoid premature abstraction)

- Exit Family: **new modules inside a new package** (e.g. `exit_family/`) or `historical_engine/exit_family/` — Stage B/C/D wiring decides; wiring glue is a *new file* per HE-P15 Stage C ("интеграционный glue — новый файл"), protected files untouched.
- Results v2/metrics: extend `historical_engine` (owner of run semantics) with new modules; no schema mutation of `historical_run_result_v1` (additive v2).
- Orchestrator: new top-level package `research_orchestration/`.
- No new universal frameworks: each new contract is a small explicit frozen envelope per the ATD-2/4/6 pattern; no plugin systems, no generic context objects.

---
## 16. Implementation roadmap

### 16.0. Gate structure (task §16)

| Gate | Meaning | Entry criteria |
|---|---|---|
| **A — Owner Contract Ratification Ready** | required owner decisions ratified (documentation act) | OD-2, OD-2b, OD-10 ratified — no code requirement (the former "TC-1..TC-4 modules + tests" clause belonged to the post-implementation acceptance gate, not to ratification — §2.5.6) |
| **A2 — Contract Layer Acceptance** | TC-1..TC-4 implemented and verified | *follows Stage B*: modules + unit tests + regression + protected-file hashes + spec↔code traceability |
| **B — Core Historical Engine Ready** | historical pipeline deterministic | already satisfied (verified); re-proven per stage |
| **C — Exit Family Ready** | seven blocks + state lifecycle implemented & verified | ratified subset of blocks end-to-end, per-block matrices green |
| **D — Results & Metrics Ready** | trade results, run results, metrics reproducible | TC-5/6 + run store + comparator |
| **E — Research Backtesting Ready** | controlled experiments + comparison | orchestrator + experiment records |
| **F — Streaming Compatibility Ready** | shared logic consumes normalized streaming events via separate adapter | parity suites green (no live connectivity) |
| **G — Production Readiness** | **out of scope** — separate future approval process | not claimed by this roadmap |

### 16.1. Stages

**T-0 — Regression & tooling floor** (parallel-safe; no owner decisions)
- Objective: make the regression protocol executable; remove operational traps.
- Scope: new `scripts/run_regression.py` (per-package invocation list, fail on any package failure, emits summary JSON); documentation-only refresh of stale markers (G-19) **with owner visibility** (conftest pin + `__stage__` bump in one authorized micro-stage). **Explicitly out of T-0 scope: run-store and comparison functionality** — the run store and the comparator are owned by TC-7 (§10.2-D, §11.2, Stage D', Gates D–E); T-0 implements neither, not even as scaffolding (de-overlap correction §2.5.6).
- Prerequisites: none. Allowed areas: new scripts/tests, doc-only metadata. Protected: all production code.
- Deliverables: runner script + report. Acceptance: runner reproduces the per-package regression statement of the tree it runs on (2047+1 at `83ae9fa`; 2053 at the corrected revision per spec §11 — counts are commit-bound, §2.5.8) on a clean tree; self-test.
- Tests: runner integrity tests. Regression gate: unchanged suites. Rollback: delete script.
- Exit criteria: one command reproduces the regression statement. Next: enables every later stage.

**A-0 (HE-P15 Stage A) — Owner decision ratification** (sequential; documentation act)
- Objective: ratify OD-2, OD-2b, OD-10 (minimum for Stage B) and schedule OD-1/OD-3/OD-4/OD-5/OD-6/OD-7; PROPOSED OD-11 defaults accepted or rejected.
- Deliverables: owner decision documents (catalog of statuses). Tests: T1 (registry consistency). Rollback: ratification reversible by document; no code.

**B (HE-P16; HE-P15 Stage B) — Shared Contract Layer implementation** — **the exact next implementation stage**, entered **only after** Stage A (A-0) ratification completes
- Entry criteria: Gate A — OD-2, OD-2b, OD-10 ratified. Gate A deliberately requires **no code**: the original draft's circular wording (Gate A demanding TC-1..TC-4 while Stage B was their producer, and Stage B's exit criterion being "Gate A reached") is corrected — acceptance follows implementation (§2.5.6).
- Objective: TC-1..TC-4 contract modules: `PositionContext` (ATD-2 envelope), `HistoricalContext` (ATD-4 envelope), stateful document format library (ATD-5, does not modify `strategy_runtime`), `ExitResult` (ATD-6 envelope) + adapter scaffolding with ratified OD-2 rules as document-constants (precedent E-53). Per CORRECTION-01, the spec's FR table also assigns the **closed-bar progression carrier** (FR-1, spec §6.8.3 variant 3 — stateful BAR_CLOSED-only counter, technical recommendation PROPOSAL) to Stage B/C/E: its ATD-5 *format* can be built here; its *counting conventions* (entry bar / count start / threshold boundary / sessions) remain OD-3-blocked and are wired only after ratification (§2.5.4-1).
- Scope: NEW modules + unit tests only. Protected: VP/VE/decision/SI/RG/audit/catalog/block_contract (§12 manifest).
- Tests: frozen+sha256 self-verification; JSON-safety; absence-≠-zero; fail-closed validation; version gates. Regression gate: full per-package protocol green.
- Rollback: delete new modules (nothing references them). **Exit criteria: Gate A2 (Contract Layer Acceptance) — verification that follows implementation, not a prerequisite for it.** Next: C/D/E (parallelizable after B, see §16.2).

**C (Stage C) — Position Context infrastructure**; **D (Stage D) — Historical Context infrastructure**; **E (Stage E) — Stateful infrastructure** (parallelizable pairwise after B — different files, no shared contracts)
- C: provider over PositionView/VPM read-only API; wiring as new glue file; stale-anchor → INVALID_CONTEXT; FLAT=None semantics. Blockers: OD-11 (PROPOSED default (a)).
- D: provider variant A (dataset window) with variant-C optionality; sequence ≤ current invariant; INSUFFICIENT_HISTORY fail-closed. Blockers: OD-4.
- E: state format library passing existing snapshot/restore unchanged; identity/version/restore/replay/corruption/leakage suites; per CORRECTION-01 this is where the FR-1 closed-bar progression carrier (stateful BAR_CLOSED-only counter, spec §6.8.3 variant 3) and the FR-4 bar-level idempotency/dual-count guarantees land (the ATD-5 format itself is already buildable in Stage B). Blockers: OD-10.

**F (Stage F) — ExitResult adapter wiring**
- Objective: ExitResultAdapter in block_outputs preparation; OD-2 rules as ratified constants; IntrabarPolicy from OD-1 (default BLOCKED_EVALUATION until then); "decl ≠ signal"; fail-closed non-bool.
- Protected: logic_evaluator/decision_model/decision_engine. Tests: T6 semantics on the real evaluator; BLOCKED_EVALUATION scenarios.

**G (Stage G) — first exit block: `time_exit`** (technical-safety order, not profitability)
- Why first: no OD-1/OD-4/OD-5/OD-6 dependencies; needs only PositionContext (Stage C) + the closed-bar progression carrier (FR-1, Stage B/C/E per CORRECTION-01) + OD-3 (max_bars value + counting conventions) + OD-2; simplest bool path; full test contour without intrabar questions (HE-P15 §14 justification, adopted here; post-CORRECTION-01 the B-7 test matrix additionally includes non-bar-does-not-count, duplicate-no-double-count, replay).
- Scope: executor file + catalog promote via public API + fixture definition (NON-TRADING) + matrix tests; full path event→decision→(no order, OD-9 off)→audit RECONCILED (HE-P12 harness precedent). Rollback: block not registered (no default execution, E-04).

**H (Stage H) — remaining blocks in dependency order**: `initial_stop` → `fixed_target` (OD-1/OD-3) → `atr_stop` (Stage D/E + OD-4) → `trailing_stop` (Stage E + OD-5, after atr_stop — shared historical contour) → `break_even` (OD-6; initial-stop carrier decision) → `partial_close` (ONLY after separate OD-7 TZ; outside the main path). Each block: own matrix + promote + tests.

**I (Stage I) — Virtual Position & audit integration**: fixture strategies over the ratified block subset; HE-P12-style harness extensions; full-path RECONCILED; zero orders while disabled; audit consistency across all included blocks.

**D' (parallel with H) — Results & Metrics (Gate D)**: TC-5 trade extraction; TC-6 metrics engine (technical formulas; owner-gated ones flagged); run store + comparator; ledger accounting summary alignment (G-18, owner-visible). No dependency on exit blocks for implementation — but end-to-end value appears after G/H (trades exist only when exits/entries close positions; with execution disabled, trade-level results remain structural/empty — the layer must still be built now to be ready, and proven with fixture-level transitions via harness).

**E' (after D' + G/H subset) — Research orchestrator (Gate E)**: multi-run experiments; failed-run records; comparisons; experiment persistence.

**J (Gate F) — Historical/Streaming shared runtime**: streaming adapter (new module), runtime orchestration for streams (new module), parity tests T-2; durability wiring decision (H7.6 track separate; G-13 owner blockers). OD-9 still gates any execution.

### 16.2. Parallelism rules (task §16)

- **Parallel-safe:** T-0 with everything; C and D and E after B (disjoint files/contracts); D' (results/metrics) with G/H (disjoint areas); documentation stages.
- **Must be sequential:** A-0 (owner ratification) → B (implementation) → Gate A2 acceptance; B → C/D/E; C+F → G; G → H ordering inside the block family (dependency-based, HE-P15 §14); D' → E'; everything exit-block-related behind OD ratifications. Two tasks must never modify the same contracts simultaneously (e.g., ExitResult adapter wiring (F) and the first block (G) share the block_outputs boundary → sequential).
- Protected-file rule for every stage: §12 manifest of HE-P15; any protected edit = stop + separate owner authorization.

### 16.3. Per-stage acceptance template

Every stage: (1) exact deliverable file list; (2) new unit tests green; (3) full per-package regression green via T-0 runner; (4) AST security suites green; (5) protected-file SHA-256 manifest unchanged (HE-P15 §12 method); (6) spec-traceability tests updated if contracts touched; (7) no execution-enablement anywhere; (8) rollback = removal of new files only.

---

## 17. Owner decision register

Consolidated from HE-P15 §5 (normative cards), HE-P13 §21-23, HE-P14 §16, and repository findings. Statuses: CONFIRMED / RECOMMENDED / PROPOSED / UNRESOLVED / NOT_IMPLEMENTED / NOT_VERIFIED. **This register does not resolve owner-controlled decisions.**

| ID | Subject | Why it matters | Alternatives | Consequences | Mandatory? | Resolve by |
|---|---|---|---|---|---|---|
| OD-1 | Simultaneous price-exit order / IntrabarPolicy (GAP-5) | which exit fires when stop and target both touchable in one bar / gap-through | enumerated in OD-1 card (HE-P15 §5.1) | determines exit price & losing-signal audit semantics | YES — blocks all price-based blocks | before Stage G for initial_stop/fixed_target; default BLOCKED_EVALUATION until then |
| OD-2 | ExitResult form & bool semantics (GAP-6) | how declarations become bool signals; what counts as fired | HE-P15 §6.5 + §8 variants; adapter (recommended by P14/P15) | DecisionResult schema untouched vs versioned bump (G-14) | YES — blocks all 7 | Stage A |
| OD-2b | PositionContext channel (GAP-1) | how position reaches block computation | A extend BlockExecutionContext / **B separate immutable context (recommended)** / C exit-engine layer | protected-surface cost vs purity | YES — blocks 6-7 blocks | Stage A |
| OD-3 | Numeric parameters + fixed_target disable representation + bars counting conventions | all seven blocks need values; representation affects profile schema (а/б/в/г variants from owner consolidation bcbeb96) | owner values; counting conventions for `bars_in_position` — per CORRECTION-01 applied to the closed-bar progression carrier (FR-2, spec §6.8.5: entry bar / count start / max_bars boundary / session effects), never to the banned sequence difference (§6.8.2) | profile schema + Stage A validator extension | YES — blocks values | Stage A (values per block acceptable incrementally) |
| OD-4 | ATR convention, availability period, price anchor (GAP-2) | atr_stop/trailing_stop history semantics | variants in card; HistoricalContext provisioning A or C | warm-up/reset behavior | YES — blocks atr/trailing | before Stage H (atr) |
| OD-5 | Trailing algorithm | trailing level update lifecycle | variants in card | block state design | YES — blocks trailing_stop | before Stage H (trailing) |
| OD-6 | Break-even: R definition, fees, one-shot | break_even trigger semantics | variants in card | OD-6 state + carrier of initial-stop level | YES — blocks break_even | before Stage H (break_even) |
| OD-7 | Partial close contracts (GAP-4) | PD-5/ED-5 protected extension: FSM status, partial fill, quantity_basis, avg-price, chain idempotency, glue multi-transition (NOT_VERIFIED today) | separate TZ after main path | touches protected contracts — highest-risk change in the roadmap | YES — hard blocker | separate task, after main path |
| OD-8 | Scope of the first research strategy | which blocks/definition constitute experiment #1 | owner selection | Stage G/H sequencing confirmation | YES (required) | with Stage G |
| OD-9 | Execution authorization | when/whether `execution_enabled=True` ever | off (default) / sandbox-mode enablement by separate act | enables fills/PnL; everything else stays virtual | YES — always | separate act, any time; roadmap assumes OFF |
| OD-10 | Stateful restore policies (GAP-3) | strict version policy, reset semantics for stateful blocks | strict default (PROPOSED) / lenient | StateVersionMismatch behavior | YES — Stage B/E gate | Stage A |
| OD-11 (PROPOSED) | PositionContext freshness policy | anchor strictness | (a) exact equality (recommended default) / (b) bounded staleness | provider validation behavior | recommended default ratified or replaced | Stage C |
| OD-12 (PROPOSED) | IntrabarPolicy contract form | shape of the policy object | enum / pluggable | adapter design | NO (technical shape) | Stage F |
| OD-13 (PROPOSED) | entry-time availability for streaming | wall-clock entry timestamp (anchor.event_time=None today) | bars-only duration / adapter-supplied time | metrics duration semantics | NO for historical | Gate F |
| OD-L1 | Ledger accounting summary (H7.4 OD-13=B deferral) | `position_accounting_summary` absent — needed for metrics reconciliation | keep deferred / add run-scoped summary | ledger schema v-next | YES if Gate D reconciliation wants ledger-level totals | align with D' |
| OD-H1 | H7.6 blockers B-1/B-2/B-3 + real-Windows validation | durability integration path | resolve whitelists / keep Mode N separate | wiring into runtime | YES for H7.6 track only | H7.6 track |
| OD-T0 | Stale metadata refresh (`__stage__`, README composition) | documentation truthfulness | refresh in authorized micro-stage | conftest pin must move in same stage | NO (technical), owner-visible | T-0 |

Technical decisions resolved autonomously by this report (no trading semantics affected): contract-map ownership (§4.3), results/metrics architecture option E2+E5 (§10.2), orchestrator shape (§11.2), packaging (§15.4), test-gate structure (§13.5), roadmap sequencing (§16). Each is labeled PROPOSAL and revisable without trading-semantic impact.

---
## 18. Risk register

Cross-system risks with cause → consequence → prevention → detection → tests → severity. "Prevention" cites the verified mechanism that already exists; "residual" notes what remains open.

| # | Risk | Cause | Affected components | Potential consequence | Prevention (verified) | Detection | Required tests | Severity |
|---|---|---|---|---|---|---|---|---|
| R-01 | Lookahead bias | context/window leakage into blocks | Exit Family (new), decision inputs | silently optimistic backtests | sequence ≤ current invariant (spec §6.3); anchor-based price causality; no-future-data protocol (E-12); provider reads frozen N-1 only | invariant tests; T4-style schema tests | HistoricalContext window tests (Stage D); provider anchor tests (Stage C) | CRITICAL (future) / contained today |
| R-02 | Event/bar sequence confusion | treating general sequence as bar counter | time_exit, metrics | wrong bar counts once streaming interleaves ticks | post-CORRECTION-01 HE-P15: §6.8.2 normative ban on event-sequence-as-bar-counter; counting conventions deferred to OD-3 (FR-2); closed-bar progression carrier = FUTURE CONTRACT REQUIREMENT (FR-1); HistoricalContext = closed bars only; BAR_CLOSED-only historical stream today | T-suite (incl. T4 contract simulation at the corrected revision); future runtime counting tests pinned to ratified OD-3 conventions | Stage G matrix boundary tests | HIGH |
| R-03 | Duplicate event processing | re-delivery | all layers | double state transitions | protocol dedup (`DuplicateEvent`) + per-layer content-hash idempotency (P-19, reader triple dedup, signal/gate/VPM dedup) | existing suites | present | LOW (contained) |
| R-04 | Non-deterministic replay | wall clock/randomness/unordered merge | all | unreproducible research | no-wall-clock AST tests; canonical sha256 everywhere; deterministic merge with total-order fallback; single metadata_now_utc point (H.5) | determinism suites (10+), D1/D2 harness | present; keep per-stage | LOW (contained) |
| R-05 | State leakage between positions/instances | shared mutable state | Exit Family stateful blocks | cross-position contamination | state keyed by `block_instance_id`; identity-checked restore; state knows no positions; PositionContext is the only position channel | T5-style leakage tests (Stage E) | Stage E suites | MEDIUM (future) |
| R-06 | Incorrect partial-close accounting | chain closes/partial fills | VPM, H7.5, metrics | wrong PnL/quantity | partial close structurally absent until OD-7 (UNSUPPORTED unreachable); CLOSED invariant `remaining_qty==0` | existing FSM tests | OD-7 TZ must add its own matrix | contained until OD-7 |
| R-07 | Double-counted results | metrics recomputing accounting | results/metrics (new) | inconsistent reports | doctrine: VPM is the single PnL site; metrics read verbatim + reconciliation assertion vs position totals | reconciliation test in Gate D | Stage D' tests | MEDIUM (future, designed against) |
| R-08 | Inconsistent exit evaluation | adapter misrules | ExitResultAdapter | false signals | bool rules only from ratified OD-2 document-constants; fail-closed EXIT_VALUE_MISSING/TYPE_MISMATCH paths reused | T6-style tests on real evaluator | Stage F suites | HIGH (pre-ratification), contained after |
| R-09 | Historical/streaming divergence | duplicated semantics | future adapter | two behaviors under one name | shared contracts by construction; parity gate T-2 mandated | parity suites (Gate F) | Gate F | MEDIUM (future) |
| R-10 | Timezone/session errors | naive timestamps, DST | data layer | mis-sequenced bars | naive stamps rejected; UTC canonicalization; equality-allowed monotonicity; calendar checks absent **by owner spec** (documented boundary) | 168 data-source tests | present; calendar = owner scope | LOW today / MEDIUM if calendar added |
| R-11 | Missing market data | gaps, `is_complete=false` | data layer, atr/trailing | silent holes in series | gaps allowed by owner spec (documented); incomplete bars typed-rejected; manifest completeness status | data-source tests | INSUFFICIENT_HISTORY fail-closed tests (Stage D) | MEDIUM |
| R-12 | Invalid instrument metadata | wrong FIGI/ticker/uid | data layer, directory | wrong bindings | regex + uniqueness + 1:1 directory (no derivation) | identity tests | present | LOW |
| R-13 | Contract version incompatibility | schema drift | all | broken restores/silent misreads | version constants + typed mismatch (`StateVersionMismatch`, glue compatibility gates, policy v2 gate incl. future-version rejection) | version suites | present; extend to TC-1..TC-7 | LOW-MEDIUM |
| R-14 | Silent data substitution | invented fallbacks | data/pricing/execution | corrupt research | fail-closed everywhere; no-fabricated-OHLC in fills; None-≠-zero conventions; `is_complete` rejection | negative suites | present | LOW (doctrine) |
| R-15 | Incomplete audit trail | partial ingestion | ledger/glue | unverifiable runs | RECONCILED-only delivery; quarantine; verify_chain; finalize gate 5×RECONCILED | ledger/glue suites + EI-GATE E2E | present | LOW |
| R-16 | Unreproducible backtests | environment drift | runs | comparison invalid | content-addressed identity; byte-identity tests; per-package runner (T-0 will codify); no env reads in production modules | t05/D1/D2 | present + T-0 | LOW |
| R-17 | Accidental broker/execution coupling | scope creep | H7.5, HE | safety violation | three-layer disable (constant/config/no-field); AST import allowlists; no network anywhere in core; OD-9 gate | safety suites (≥6 layers) | present | LOW (contained) |
| R-18 | Accidental live activation | config misuse | H7.5 | real orders | `execution_enabled` default False + `EXECUTION_DISABLED` non-setting + `VirtualRunConfig` cannot express it; activation = separate owner act | gate tests (T7; order_not_created audits) | present | LOW (contained) |
| R-19 | Spec↔test coupling fragility | doc-parsing tests | HE-P15 suite | spec edit breaks tests | accepted design trade-off (self-verification); sweep automation | T1/T9 | present; keep consistent | LOW |
| R-20 | Regression protocol erosion | per-package invocations manual | all suites | silent regressions | stage-report discipline; T-0 runner (roadmap) | T-0 | T-0 stage | MEDIUM (until T-0) |

---

## 19. Evidence references

Primary source references (all verified at baseline `83ae9fa`; line numbers valid at baseline):

**Historical Engine:** `historical_engine/data_source.py:136-176,236-288,293-346,364-552,572-670,679,715-742,804-826,828-871,885-970,982-992,1015-1021`; `clock.py:82-153`; `event_driver.py:238-282,287,438-461,481-495,524-657,715-724`; `virtual_integration.py:160,206-212,352,360,488,496-703,504-512,589-596,617-660,664-685,707-721,816-913,926,938,947-967,976-988,993-995`; `results.py:159,163-257,264-354,465-535,538-567,570-621,624-672,675-706,709-741,744-798,801-856,859-900,994-1099,1103-1241,1318-1574`; `production_blocks/registration.py:73-134`; `production_blocks/{bar_range.py:101,candle_body.py:125,volume_value.py:140,candle_direction.py:177}`; tests: `test_data_source.py` (81), `test_he1_a_underflow.py` (87), `test_hep15_contract_architecture.py` (35 at baseline `83ae9fa`; 41 at `aa954a5` after CORRECTION-01 — §2.5.8; T4 :366-420, T6 :440-496, T7 :497-545 at baseline), `test_hep12_readiness_harness.py` (15), `test_hep9_computation_pack.py` (12), `test_he4_results.py` (27), safety/ordering/determinism packs.

**H.3 runtime:** `strategy_runtime/events.py:34-51,72-100,103-115,137-174,182-219,223-355`; `state.py:100-111,123-244,248-351,356-374,431-597,600-624`; `instance.py:129,177-198,285-391,395-471,509-541,543-599,601-670,688-754,756-800`; `blocks.py:27-39,61-116,130-198`; `lifecycle.py:89-181`; `manager.py:68-289`; `errors.py:28-151`.

**Decision pipeline:** `decision_engine/decision_engine.py:112-118,121,263-292,353-364,440-592,596-636,629-631,721-771,836-883`; `decision_model.py:39-122,183-200,281-328,341-478,481-490`; `condition_evaluator.py:28-96,238-243,291-353,363-483`; `logic_evaluator.py:92-210,362-476`; `scoring_evaluator.py:35-140`; `decision_input.py:34-124,127-297`; `decision_journal.py:27-134,137-206`; `decision_config.py:33,101-170`. `decision_stream/reader.py:16-17,262,532-552,558-681,685-781,783-811,815-842,858-868,880-922,926-996,1000-1038,1044-1076,1078-1167,1176-1251,1259-1310,1314-1428`; `events.py:45-97,96-194`; `notices.py:49-106,98-288`; `journal.py:48-71,99-174`. `signal_interpretation/policy.py:42-43,95-132,118-125,150-165,168-286`; `interpreter.py:122-262,283-403,407-462`; `model.py:65-83,154,221-246`. `risk_gate/gate.py:21-106,178-181,201,245-285,294-373,378-451,455-479,497-518,528-595,623-635,721-777`; `context.py:16-21,42-44,77-107,176-297,310-360`; `policy.py:57-107,126-164,182-285`; `verdict.py:52-90,94-117,146-422`.

**Position/execution/audit/orchestration:** `virtual_position/manager.py:82,116,192,228-260,458-588,594-874,856-862,980-1034,1083-1104,1091-1102,1134-1317,1341+,1772-1798`; `model.py:115-140,148-180,182-291,330-333,343-359,362-587,590-741`; `state_machine.py:17-18,48-62,65-88,153,181-297,237-294,297-339`; `policy.py:74-87,122-461,295-303,518,628`; `pricing.py:87-92,95-208,126-152,185-199,230-281,296-343,349-357,360-448`; `views.py:11-15,24,43-49,80-123,184-198`; `journal.py:20-22,40-53,56-121,149-180`; `dictionaries.py:30-48,63-74,85,148-158,192-199,221-243,269-279`. `virtual_execution/models.py:57-111,77,87-92,94-103,117-285,186-213,249-276,291-389,313-332,396,613,659`; `engine.py:91,167,204-214,238-298,372-417,421-456,428-456,469-519,496-519,522-675,720-741,791-801,1185-1408,1257-1352,1410+,2065-2192,2204,2344,2487,2853,2913-2921,3033`; `composition.py:14-16,110-114,269-352,328-329,372-414,446-467,471-528,597-632,674-759,1086,1284-1545,1390-1402,1443-1460,1462-1536`; `pricing.py:54,188-225,228,241-253,259,263-332,275-277`; `identity.py:36-76,104-144`; `lifecycle.py:42-139`; `validation.py:116-155,168-218,224-249`; `dictionaries.py:21-29,44-56,98,139-140`; journal per above. `audit_ledger/ledger.py:57,75,97-128,145-154,156-207,174-182,211-299,260-269,389-465,567-687,585-609,925-926,971-1049,1060-1100`; `model.py:56-83,92-264,200,242-250,278-397,331-361,560-583,580+,696-704,745-847,856`; `dictionaries.py:34-79,104-138,168-200,205-266,240-246,349`; `reconcile.py:52-58,61-97,126-213`. `execution_audit_glue/coordinator.py:37-43,58-62,89-99,104,112-130,133,144,171-211,229-234,250-377,294-319,320-361,341-361,362-377,381-387`; `errors.py:63`. `runtime_orchestration/run_registry.py:55,62-75,108-189,180-183,192-223,238-404,302-316,345-357,359-404,407-416`; `assembler.py:40-44,95,105,194-219`; `instrument_directory.py:42-146`; `lifecycle_controller.py:78-132`; `dispatcher.py:64-87,90,122-143`; `event_loop.py:58-63,100-121,124-178,181-293,219-223,255-280`; `bar_source.py:76,128-193,183-188,197-258,231-247`; `__init__.py:15-23,144`. `durable_persistence`: `platform/durable_write_once.py:9-26,169`; `storage/root.py:13-16,35-64,159,239`; `flush/coordinator.py:9-23,61-120`; `recovery/engine.py:8-31,88-90,208`; `recovery/replay.py:451,988`; `recovery/crosslayer.py:175,296`; `flush/journal_sources.py:1-21,38-49`.

**H.2/H.3 accepted bases:** `strategy_definitions/model.py:573-578`; `strategy_definitions/validate.py:180-195`; `block_registry/data/block_catalog_initial_v1.json` (31 entries; exit family entries at the family `position_management_exit` block; e.g. sma/atr `inputs:["candles_ohlcv_closed"]`); `block_registry/registry.py:76,88-106`; `compat/stage_a_bridge.py:52,101`; `validators/immutability.py:43`; H.3 `RUNTIME_TEST_EXECUTORS` + fixture catalog.

**Documentation:** the 14 docs of `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/` (HE0 1,160 L; HE3 audit 600 L; HE-P2 621 L; HE-P4 872 L; HE-P6 685 L; HE-P8 803 L; HE-P10 1,538 L; HE-P11 2,046 L; HE-P12 609 L; HE-P13 1,690 L; HE-P14 1,554 L; HE-P15 2,708 L; PRODUCTION_BLOCKEXECUTOR audit 605 L; PRODUCTION_BLOCK_CATALOG 655 L); root reports (H7.5 implementation + Corrections A/C/D/E/F; R3-B; R4; H2 integration; SHA256_MANIFEST); package-level HE implementation reports (P1/P3/P5/P7/P9 + P9 independent audit); H7.2-H7.6 doc trees; H.3 runtime spec docs (RUNTIME_API_SPECIFICATION, STATE_AND_LIFECYCLE_SPECIFICATION, EVENT_PROCESSING_SPECIFICATION).

**Executed commands (this research, all at baseline `83ae9fa`):** `git clone/rev-parse/status`; per-package pytest runs (Section 2.1 table); HE-P15 suite run (35/35); catalog JSON inspection (31 entries by family); repo counts (1,016 files; 237 commits; 191,058 Python LOC). *Executed by correction task MASTER-ARCH-REPORT-CORRECTION-01:* `git fetch` + commit chronology/parent verification (`83ae9fa` → `56b1804` → `aa954a5`), per-commit `git show --stat`/`git diff` of the HE-P15 spec and test files, SHA-256 of all file revisions, repository grep for broker-namespace evidence (§2.5.9), and the focused HE-P15 suite at `aa954a5` (41 passed — §2.5.8). No other test runs were performed by the correction task.

---
## 20. Final self-audit (task §19 checklist)

1. **Every major conclusion supported by repository evidence or labeled proposal?** YES — every FACT carries file:line or an executed command; PROPOSAL/SPEC/PROPOSAL-status items are labeled (§4.3, §10.2, §11.2, §15, §16).
2. **No documentation-only feature presented as implemented?** YES — the seven exit blocks, HistoricalContext/PositionContext/ExitResult, metrics engine, orchestrator, streaming adapter are all marked Specified-only/Missing (§3.2, §14.1); HE-P15 §6 contracts marked [SPEC].
3. **No test-only behavior presented as production behavior?** YES — fixture contours (RUNTIME_TEST_EXECUTORS, score_threshold 1.5/2.5, fixture DecisionEngine subclass in H7.5 stack tests) are explicitly identified as fixtures; the K1 default-fallback finding distinguishes fixture defaults from production wiring.
4. **No future component described as existing?** YES — Exit Family, TC-1..TC-7, orchestrator, streaming adapter are future work with stages assigned.
5. **No owner decision silently resolved?** YES — OD-1…OD-13, OD-L1, OD-H1 carried as UNRESOLVED/PROPOSED; the only "resolutions" are explicitly technical, labeled PROPOSAL, and trading-neutral (§17 bottom note). The task's own §0 pre-authorization note is respected by not reopening decided items.
6. **No strategy parameters or trading rules selected?** YES — no threshold/value/rule proposed; OD-3 remains owner-owned; fixture values cited only as NON-TRADING.
7. **No live execution capability proposed?** YES — execution remains hard-disabled; Gate G explicitly out of scope (§13.5, §16.0); OD-9 untouched.
8. **Historical/streaming responsibilities separated?** YES — §12 table; shared-vs-adapter split verified by import scan.
9. **Shared logic not duplicated across adapters?** YES — §12.1/12.3; the semantic stack is adapter-blind by verified imports.
10. **Results/metrics do not duplicate accounting?** YES — §10.2 option E2+E5 with verbatim transport + reconciliation assertion; VPM remains the single PnL site.
11. **Component dependencies coherent?** YES — verified acyclic actual graph (HE-P15 T8 + this research); blueprint adds only side-entry modules (§15.1).
12. **Roadmap respects prerequisite order?** YES — §16 as corrected; A-0 (owner ratification) → B (implementation) → Gate A2 (Contract Layer Acceptance) → C/D/E → F → G → H → I; D'/E' parallel lanes defined with their gates; no stage's entry criteria depend on its own outputs.
13. **Parallel work introduces no conflicting ownership?** YES — §16.2; C/D/E disjoint; F→G sequential on the shared boundary; D' disjoint from G/H.
14. **Roadmap contains explicit acceptance gates?** YES — Gate A/A2–F definitions + per-stage acceptance template (§13.5, §16.0, §16.3); Gate A2 acceptance follows Stage B implementation, not precedes it.
15. **All safety constraints intact?** YES — regime banners verified in code; three-layer execution disable verified; no broker/network/live elements anywhere in the plan.

**Contradiction sweep performed:** (a) HE-P15 §11 totals vs re-executed regression — match (2047+1, baseline revision); (b) HE-P15 §9.2 35 tests vs re-executed 35 — match (baseline revision; the corrected revision's 41 is reconciled in §2.5.8); (c) PRODUCTION_BLOCK_CATALOG §0 (4 production blocks) vs `historical_engine/production_blocks/` (4 executors) — match; (d) H.2 catalog 31 SPECIFIED entries vs HE-P13 §5.1 claim — match; (e) HE-P11 totals (1997+35=2047 after P15) — consistent; (f) one residual cosmetic drift found (`_EXECUTION_DISABLED` docstring vs `EXECUTION_DISABLED` constant) — logged G-19, not an architecture defect. *Correction-task sweep (§7 of the correction task):* stale commit references, baseline-ambiguous present-tense claims, the Gate A/Stage B cycle and the T-0/TC-7 overlap were additionally searched for and resolved — see §2.5.6 for the complete list; no further contradictions found.

**Corrections of earlier assumptions made during the research:** (1) initial assumption that `historical_engine` owned its own events/state/blocks modules was corrected — they belong to the accepted H.3 delivery and are imported as a protected dependency (§3.1 note); (2) assumption that a separate "HE-P15 correction report" file would exist was corrected — the correction is embedded in the delivered spec (§2.1 row 4); (3) the H.2 catalog does not contain the four production blocks — they are runtime registrations tracked in the owner catalog document (§3.3).

---

## 21. Final readiness assessment

| Gate | Status | Basis |
|---|---|---|
| B — Core Historical Engine Ready | **READY (verified)** | full pipeline executable & tested; 2047+1 green; HE-P12 harness accepted; execution disabled |
| A — Owner Contract Ratification Ready | **READY_WITH_OWNER_DECISIONS** (HE-P15 verdict, confirmed) | contracts specified to field level; OD-2/OD-2b/OD-10 (+OD-3 values, OD-1 rule) ratification required before code; contract implementation itself is Stage B (HE-P16), accepted by the post-implementation Gate A2 |
| C — Exit Family Ready | NOT READY | 0 of 7 blocks; blocked by A (ratification) + Stage B/Gate A2 + per-block ODs |
| D — Results & Metrics Ready | NOT READY (run-level collector exists) | TC-5/TC-6/run store/comparator to build; some metric definitions owner-gated |
| E — Research Backtesting Ready | NOT READY | orchestrator/comparison tooling to build (thin layer over existing primitives) |
| F — Streaming Compatibility Ready | NOT READY (architecture-compatible) | shared contracts exist; adapter + parity + durability decisions pending |
| G — Production Readiness | **OUT OF SCOPE** | separate future approval process; not claimed |

**Overall:** the repository is a mature, safety-complete, deterministic research core with an entry-side strategy loop already operational and an exit side specified to implementation-readiness. The single critical path to research-grade backtesting is: Stage A ratification → Stage B contract layer (Gate A2 acceptance) → context providers → ExitResult adapter → first exit block → remaining blocks → results/metrics → orchestrator. Nothing on that path requires touching a protected contract until OD-7 (partial close), which is deliberately sequenced after the main path.

---

## 22. Direct answers to the final questions (task §22)

**1. What is already implemented and reusable?**
The full historical pipeline: fail-closed CSV data source + manifest; deterministic clock; BAR_CLOSED event driver with deterministic merge; H.3 runtime (transactional events, snapshots, block registry); the decision pipeline (condition/entry/exit evaluation, closed taxonomies, sha256 identities); decision stream reader; signal interpreter; risk gate (entry constraints + exit pass-through); VPM (positions, FSM, PnL, views, watermark); virtual execution engine (orders/fills/next-bar-open/recovery — disabled); 6-layer audit ledger + glue; runtime orchestration primitives; 4 production computation blocks; HE-4 run result collector; ~2,880 tests. All reusable as-is, adapter-blind.

**2. What is documented but not implemented?**
The seven exit blocks (SPECIFIED catalog entries); PositionContext/HistoricalContext/Stateful-format/ExitResult contracts (HE-P15 §6, [SPEC]); portfolio metrics and trade results (documented as NOT_COLLECTED); ledger `position_accounting_summary` (deferred); catalog `candles_ohlcv_closed` input channel (dead metadata); streaming adapter; trading-calendar/session handling in the data layer (owner-scoped absence).

**3. What is missing entirely?**
Exit computation blocks; context channels; stateful production block precedent; ExitResult adapter; trade-result layer; metrics engine; run store + comparator; research orchestrator; streaming adapter; cross-package regression runner/CI; in-package durable_persistence tests; real-Windows validation runs.

**4. What is the correct shared Contract Layer architecture?**
Keep H.2 as the owner-owned immutable contract basis; keep per-package canonical envelopes with self-verifying sha256 and version constants (V-9=B exclusion rule); add the four HE-P15 §6 contracts as new independent modules following the ATD-2/4/6 envelope pattern; version via additive schema constants; unknown-field-rejecting parse boundaries; fail-closed validation; adapter-specific normalization stays out of canonical contracts. (§4.2-4.4.)

**5. What is the minimum coherent Historical Engine architecture?**
Exactly the verified chain of §6.2 — data source → dataset → bar source → event driver → composition root → runtime/decision/signal/risk/VPM/execution-disabled → journals → ledger (RECONCILED×5) → results collector — plus, when exits are added, the Exit Family side-entry (§15.1) with PositionContext/HistoricalContext providers and the ExitResult adapter. Mandatory stop points per §6.2; no silent fallbacks.

**6. How should the seven exit blocks be composed?**
As pure-function executors over (PositionContext, HistoricalContext, state, event) producing ExitResult envelopes; a single ExitResultAdapter converts ratified outcomes to bools for the existing ExitLogicEvaluator (Q-4 order, Q-7 priority unchanged); state via the ATD-5 format in `RuntimeState.block_states`; implementation order time_exit → initial_stop → fixed_target → atr_stop → trailing_stop → break_even (partial_close excluded until OD-7). No Exit Engine layer between decision and execution — the existing 3-interface + execution-enabled barrier already separates them.

**7. Where does Position Management end and Execution begin?**
Position Management ends at `VPM.apply(signal, verdict, execution_price)` producing a `PositionTransition` — the single write point. Execution begins at `ExecutionEngine.process_allowed_decision` creating a `VirtualOrder` intent; fills require the later-bar window; `confirm_fill_applied` closes the loop by verifying the transition anchors; `advance()` is the only watermark confirmation. Exit computation sits entirely before both (§9.2 boundary table).

**8. How should the Results & Metrics Collector be structured?**
Two layers: (1) the existing run collector extended with a trade-result section sourced verbatim from RECONCILED journals (TC-5); (2) a separate pure Metrics Engine (TC-6) consuming frozen result documents; plus a write-once run store and a section-wise comparator (TC-7). Option E2+E5 of §10.2; no metric recomputes accounting.

**9. How do we prevent duplicated accounting?**
VPM is the only PnL computation site; trade records transport realized values verbatim; every metric names its source section; a reconciliation assertion ties metric sums to position-accounting totals; journals remain the only counters' source; RESET_CLEARING trades are flagged, never silently excluded (§10.2 rules).

**10. How do we ensure deterministic historical replay?**
Content-addressed identity (canonical sha256 excluding processing_timestamp everywhere), gapless sequences + epochs + dedup at the protocol, deterministic merge with total-order fallback, pure state transitions, no wall clock/randomness (AST-enforced), byte-identical repeat tests (t05/D1) and prefix-invariance (D2) as regression gates (§5.5, §18 R-04).

**11. How can historical and streaming environments share trading logic?**
By construction: shared canonical contracts + shared semantic stack; environment-specific adapters (event production, context provisioning variant, transport, timing) that normalize into the same RuntimeEvent contracts before any shared logic sees data; parity gate T-2 as the acceptance proof (§12).

**12. Which owner decisions block implementation?**
For Stage B/E: OD-2, OD-2b, OD-10. For blocks: OD-3 (values + counting conventions for the closed-bar progression carrier), OD-1 (price-based blocks), OD-4/OD-5 (atr/trailing), OD-6 (break_even), OD-7 (partial_close, hard), OD-8 (first-strategy scope). OD-9 gates any execution ever. OD-11/12/13 are PROPOSED refinements. (§17.)

**13. Which stages can be safely parallelized?**
T-0 with everything; Stages C, D, E pairwise after B; Results/Metrics lane (D') parallel to G/H; documentation refresh. Sequential: A-0 (ratification) → B (implementation) → Gate A2 acceptance; B→C/D/E; C+F→G; G→H; D'→E'. Two tasks must never modify the same contracts simultaneously (§16.2).

**14. What is the exact next implementation stage after HE-P15?**
**Stage B — Shared Contract Layer implementation (call it HE-P16)**, entered immediately after **Stage A owner ratification** of OD-2/OD-2b/OD-10 completes, and accepted by the **Contract Layer Acceptance Gate (Gate A2)** that follows implementation (corrected sequencing — the original draft let Gate A require Stage B's own outputs; §2.5.6). Stage B creates the new immutable contract modules PositionContext (ATD-2), HistoricalContext (ATD-4), the stateful document format (ATD-5), ExitResult (ATD-6) + adapter scaffolding, with unit tests. Why: HE-P15 §14/§15 mark every other stage as dependent on these contracts; they touch no protected files; deletion is a clean rollback; and both context providers (C/D), the stateful infra (E) and the adapter (F) consume exactly these modules. **Hard blockers before HE-P16: OD-2, OD-2b, OD-10** (OD-1/OD-3/OD-4/OD-5/OD-6/OD-7 gate later stages, not Stage B). **Contracts preparable without selecting unresolved semantics:** the four envelope schemas, sha256 identity, JSON-safety, fail-closed parse boundaries and version gates — all field-level specified in HE-P15 §6; explicitly NOT preparable: the OD-2 bool-adaptation rules (Stage F document-constants, need ratification), the OD-1 IntrabarPolicy (default BLOCKED_EVALUATION until ratified), and the OD-3 counting conventions (the FR-1 carrier's ATD-5 *format* may be built in Stage B; its *counting wiring* may not). **Exact first implementation task after ratification:** implement the TC-1 `PositionContext` envelope module per HE-P15 §6.2 with its unit tests (the least dependent contract — H.3 contracts + VPM read-only types + the E-77 anchor), then TC-2 → TC-3 → TC-4. Until Stage A completes, the only permitted parallel work is T-0 (regression runner + doc-metadata refresh), which unblocks operational safety without any trading semantics. Re-checked against the current HE-P15 revision (CORRECTION-01, `56b1804`): the recommendation stands; CORRECTION-01 adds the FR-1 carrier to the Stage B/C/E scope and strengthens, rather than weakens, contract-first sequencing (§2.5).

**15. What is the complete path from current state to research-grade backtesting?**
Stage A (ratify OD-2/2b/10, then OD-3/1/4/5/6) → Stage B (contracts; Gate A2 Contract Layer Acceptance) → Stages C+D+E (providers + stateful infra, incl. the FR-1 carrier per CORRECTION-01) → Stage F (adapter wiring) → Stage G (time_exit end-to-end) → Stage H (remaining blocks; partial_close deferred to OD-7 TZ) → Stage D' (trade results + metrics + run store + comparator) → Stage I (integration harness) → Stage E' (orchestrator + experiments) → Gate E reached; Gate F (streaming adapter + parity) follows when owner prioritizes it; Gate G remains a separate approval. (§16.)

**16. What must remain explicitly outside scope until separate approval?**
Any activation of execution (OD-9); all trading parameter values, thresholds, rules, and the counting-convention choice for the bar-progression carrier (OD-3/OD-1); partial-close contract changes to protected PD-5/ED-5 (OD-7); the first-strategy composition (OD-8); any production-readiness claims (Gate G); live/streaming connectivity and its durability wiring (Gates F/G + H7.6 owner blockers); changes to accepted H.2/H.3 bases, previous reports, and all protected contract surfaces; compatibility claims toward the legacy Samsung bot (NOT_VERIFIED).

---

**END OF REPORT** — one new file added by task MASTER-ARCH-RESEARCH-01; no existing file modified; no git operations performed by the research. Original scope audit: baseline HEAD == final HEAD `83ae9fa22f5d116065282427370af4dbf1a7fa9e` at research delivery. *Post-delivery event, resolved:* the repository advanced (`56b1804` HE-P15 CORRECTION-01, then `aa954a5` this report's own delivery commit); per the contingency clause above, the new HEAD was identified and the evidence reconciled — see §2.5 (added by correction task MASTER-ARCH-REPORT-CORRECTION-01, which modified only this file and performed no git write operations).
