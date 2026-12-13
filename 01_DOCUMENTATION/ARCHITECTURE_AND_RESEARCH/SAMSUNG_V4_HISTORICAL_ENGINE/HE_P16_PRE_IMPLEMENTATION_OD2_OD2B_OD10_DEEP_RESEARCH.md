# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P16 PRE-IMPLEMENTATION DEEP RESEARCH
# OD-2 / OD-2b / OD-10 CONTRACT INVESTIGATION, CROSS-LAYER IMPACT ANALYSIS AND OWNER DECISION PACKAGE

Document: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_PRE_IMPLEMENTATION_OD2_OD2B_OD10_DEEP_RESEARCH.md`
Task: MASTER RESEARCH TASK — HE-P16 PRE-IMPLEMENTATION (OD-2 / OD-2b / OD-10 deep contract investigation)
Repository: `cristal-hub/Samsung-V4-CORE`, branch `main`
Mandatory baseline: `7ee53947a60feb75a206cc1149bdb2a12ef01d73`
Mode: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION. This document makes **no owner decision** and changes **no repository file other than itself**.

Labeling convention (used on every material statement):
- **[FACT]** — verified against repository source/tests/Git at the fixed baseline (path + line numbers re-checked at `7ee5394`).
- **[SPEC]** — content of an accepted normative specification (HE-P15/HE-P14/master roadmap); a requirement or proposal in the document, not a runtime fact.
- **[PROPOSAL]** — this report's own technical proposal; not ratified, not part of any accepted specification.
- **[OWNER DECISION REQUIRED]** — a decision reserved to the repository owner; this report only prepares it.
- **[FUTURE REQUIREMENT]** — a normative future-implementation requirement (spec FUTURE CONTRACT REQUIREMENT); nothing in the baseline implements it.
- **[NOT VERIFIED]** — could not be verified at the baseline; no guess is offered.

---

## 1. Executive summary

1.1. Baseline `7ee53947a60feb75a206cc1149bdb2a12ef01d73` is **verified and locked** (Section 2). [FACT] The commit chain `bcbeb962` → `83ae9fa` → `56b1804` → `aa954a5` → `7ee5394` is linear and proven from Git; between the HE-P15 evidence baseline `bcbeb962d001292e908def96fa4b1edad13c5cba` and the mandatory baseline `7ee5394` **exactly three files changed — all documentation/test artifacts of the HE-P15/master-report deliveries** (`git diff --name-only bcbeb962..7ee5394` = the HE-P15 specification, the master roadmap, the HE-P15 contract test file). **All production code is byte-identical across the whole chain**, so every line reference of HE-P15 §3.1 applies verbatim at `7ee5394`; this report re-opened each key file and re-verified the material evidence entries individually (Section 3).

1.2. **OD-2 (ExitResult form and bool semantics)** — the decisive production fact [FACT]: `ExitLogicEvaluator.evaluate` (`decision_engine/logic_evaluator.py:376-476`) consumes **strictly `bool`** values looked up as `block_outputs[instance_id][output_name]`; `None` → `EXIT_VALUE_MISSING`, any non-bool → `EXIT_TYPE_MISMATCH`, both → `INDETERMINATE` (never a signal, Q-7); `value is True` → `FIRED`; `False` → NOT_FIRED only when **all** rules are determinately False. `False`, missing, invalid, blocked and not-evaluated are **not distinguishable in the bool value itself** (a bool has only two states) but **are distinguishable in the decision trace and reason codes** (closed dictionary `DECISION_REASON_CODES`, `decision_engine/decision_model.py:79-100`). `DecisionResult` (`decision_model.py:281-328`) is a **frozen, closed-vocabulary contract with no payload/level field** — it cannot carry an explanatory exit payload without a protected-surface change. The normative answer (HE-P15 §6.5, ATD-6; HE-P14 §8.2-B/§8.4) is the **ExitResult envelope + ExitResultAdapter** — a new, non-protected module pair that transforms ratified outcomes into the single bool the evaluator already consumes, keeping one signal path and putting the structured envelope (with `exit_result_sha256` + event binding) into `block_outputs`/trace for provenance. Recommendation: **variant B**. [OWNER DECISION REQUIRED] — not ratified here.

1.3. **OD-2b (PositionContext delivery channel)** — the decisive production facts [FACT]: `BlockExecutionContext` has **exactly 5 fields** (`strategy_runtime/blocks.py:61-69`) and no position or history field; the decision layer is **position-blind by import evidence** (`decision_engine`, `signal_interpretation`, `risk_gate` contain zero `virtual_position` imports — verified by grep at baseline; `risk_gate/__init__.py:28-30` documents the approved dependency direction); position state exists **only** inside `VirtualPositionManager` (owned slots/occurrences), exposed read-only through `VirtualPositionManager.position_view(rid)` (`virtual_position/manager.py:1755-1782`) / `portfolio_view(rid)` (`:1784+`) and `PositionView` (`virtual_position/model.py:593-663`, FLAT = None-fields, never zeros). The composition root **already implements the exact provisioning pattern** a PositionContextProvider needs: fail-closed `position_view` read before Risk Gate, stale-epoch detection (`POSITION_VIEW_STALE`), typed failures (`POSITION_VIEW_UNAVAILABLE`/`INVALID`/`AMBIGUOUS`), and a glue-supplied self-verifying context factory (`virtual_execution/composition.py:820-901`, `_risk_context_factory` at `historical_engine/virtual_integration.py:762-768`) — proving variant B (separate immutable, self-verifying `PositionContext`, RiskContext precedent `risk_gate/context.py:310-360`) is buildable **without touching any protected file**. Recommendation: **variant B** (with variant A reserved as a future carrying shell if the owner later ratifies `block_contract_v2`). [OWNER DECISION REQUIRED] — not ratified here.

1.4. **OD-10 (stateful restore policies)** — the decisive production facts [FACT]: the runtime snapshot/restore machinery is complete and fail-closed — `build_snapshot_envelope` (`strategy_runtime/state.py:356-374`) stamps `{snapshot_schema_version, stage, identity, lifecycle_status, state, content_sha256}`; `validate_snapshot_envelope` (`state.py:431-527+`) rejects unknown/missing keys and **raises `StateIntegrityError` for envelope-version mismatch but the distinct `StateVersionMismatch` for state `schema_version != runtime_state_v2`** (`state.py:449-455` vs `:494-503`) — no automatic migration exists; `RuntimeInstance.restore_snapshot` (`strategy_runtime/instance.py:688-754`) enforces identity equality including `definition_hash`/`profile identity` (`:738-744`), INITIALIZED-only restore target, and never mutates lifecycle status; duplicates are rejected before block execution (`:447-452`); RESET ends the stream (`stream_epoch+1`, cursor restart, block states re-initialized, `:543-599`); `RuntimeState` has **no bar counter** (`state.py:133-141`) — `events_processed` counts all accepted events of any of the five types [FACT], and HE-P15 CORRECTION-01 (§6.8) **normatively bans** interpreting the general event `sequence_number` as a closed-bar counter [SPEC]. What production proves today is the **container policy** (strict envelope + identity + single schema version, no migration); what remains owner-owned is the **exit-block state document policy** (ATD-5 format is [SPEC]/[CONTRACT-SIM] only; ExitState is a FUTURE REQUIREMENT). The three OD-10 alternatives (strict reject / manual migration tool / re-initialize with warm-up) are reconstructed verbatim; recommendation: **(а) strict** — the only alternative fully aligned with the proven fail-closed runtime behavior. [OWNER DECISION REQUIRED] — not ratified here.

1.5. **Cross-decision analysis** (Section 7): the three decisions are **independent to ratify** (none changes the question of another) but **coupled to implement** through a shared identity/version/error model (canonical sha256 + `*_version` fields + typed fail-closed errors + event binding). OD-2 must be decided with the `no-position` status semantics of OD-2b in view (the OD-2b card names OD-2 as its blocking dependency); OD-10 shares the version/identity model with both. The minimum complete decision set for HE-P16 Stage B is exactly **OD-2 + OD-2b + OD-10** — everything else (OD-1, OD-3…OD-8, OD-11/12/13) blocks later stages only. [SPEC, verified against HE-P15 §13/§14/§15 and master roadmap §16]

1.6. **Test evidence discipline** [FACT]: this task executed **only** the focused HE-P15 contract suite at the baseline — `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider` → **41 passed, 0 failed** (Linux, Python 3.12.16, pytest 9.0.2), working tree clean before and after. No other suite was run; no test count is transferred between commits; prior regression records (2053 at `83ae9fa` per spec §11; 2047+1 at the master-report research baseline) are cited **as records of their own commits**, not as results of this task.

1.7. Final readiness: the repository is **READY_FOR_OWNER_DECISIONS** — all three decision packages below (Section 12) are technically complete, source-backed, and decision-ready; no implementation may start before the owner explicitly ratifies OD-2, OD-2b and OD-10 (Stage A; HE-P15 §14 "До ратификации R-0 код exit-блоков не пишется"; master roadmap §16.1 stage B entry criteria).

---

## 2. Baseline and methodology

### 2.1. Baseline verification record (all [FACT] unless noted)

| Item | Recorded value |
|---|---|
| Required baseline | `7ee53947a60feb75a206cc1149bdb2a12ef01d73` |
| Commit metadata | author `cristal-hub`, subject `Add files via upload`, committed `2026-12-13 13:05:55 +0300` |
| Working tree HEAD at research time | `7ee53947a60feb75a206cc1149bdb2a12ef01d73` (detached checkout at the exact baseline commit) |
| `origin/main` after `git fetch origin main` | `7ee53947a60feb75a206cc1149bdb2a12ef01d73` — fetch advanced `aa954a5..7ee5394` |
| Local branch pointer note | local branch `main` remained at the stale pointer `83ae9fa22f5d116065282427370af4dbf1a7fa9e` (the sandbox clone had not been advanced since the master-research session); it was **not** moved. The research checkout is the detached baseline commit whose content equals `origin/main` exactly. No ref rewrite, no merge, no rebase was performed. |
| Working tree cleanliness | `git status --porcelain` → empty before research and after every operation (one previously-untracked copy of the pre-correction master report, byte-identical to `aa954a5`'s blob `f161db9f…`, was removed before checkout — its content is preserved in Git at `aa954a5`; see §2.4) |
| Python / pytest | Python 3.12.16; pytest 9.0.2 (Linux) |
| Repository totals at baseline | 1,017 tracked files; 240 commits; 191,254 raw Python lines (`git ls-tree -r --name-only` / `git rev-list --count` / line count) |

**Chronology proof (from Git, not assumed).** Parent chain via `git log --format='%H %P'`:

| # | Commit | Parent | Committed (+0300) | Content |
|---|---|---|---|---|
| 0 | `bcbeb962d001292e908def96fa4b1edad13c5cba` | `216c552` | 2026-12-12 (earlier) | `HE-P14: consolidate fixed_target disable semantics into OD-3` — the owner's OD-3 consolidation; **evidence baseline of HE-P15's registry** |
| 1 | `83ae9fa22f5d116065282427370af4dbf1a7fa9e` | `bcbeb962` | 2026-12-12 23:21:06 | HE-P15 original delivery (spec + test, exactly 2 files) — research baseline of the master report |
| 2 | `56b1804c769dd2419273d90d24abf144e827d9c2` | `83ae9fa` | 2026-12-13 12:26:00 | HE-P15 CORRECTION-01 v1.1 (same 2 files, +636/−103) |
| 3 | `aa954a5b5e783a6be70b08b06b3fe6c1d229e9e7` | `56b1804` | 2026-12-13 12:38:37 | Master report delivery, revision 1 (1 file, +1,180) |
| 4 | `7ee53947a60feb75a206cc1149bdb2a12ef01d73` | `aa954a5` | 2026-12-13 13:05:55 | **Mandatory baseline of this task** — master report corrected to revision 2 with §2.5 Post-Research Repository Reconciliation (+126/−38, same file) |

The chain is linear; each commit is the direct parent of the next. No other commits exist between `83ae9fa` and `7ee5394`. This matches and completes the corrected master report §2.5.2 chronology (which ended at `aa954a5`).

**Production-code stability proof.** `git diff --name-only bcbeb962..7ee5394` returns **exactly three files**:

1. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md`
2. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md`
3. `historical_engine/tests/test_hep15_contract_architecture.py`

Consequence [FACT]: **every production source file, every contract schema, the block catalog and every other test file are byte-identical between the HE-P15 evidence baseline `bcbeb962`, the master-research baseline `83ae9fa`, and the mandatory baseline `7ee5394`.** HE-P15 §3.1 evidence entries (E-codes, registered against `bcbeb962`) therefore remain valid line references at `7ee5394`; this report additionally re-opened each material file and re-verified the claims individually (Section 3).

### 2.2. Naming note

The task text names `HE-P14_EXIT_CONTRACT_ARCHITECTURE_DESIGN.md` (hyphen); the actual tracked filename is `HE_P14_EXIT_CONTRACT_ARCHITECTURE_DESIGN.md` (underscore). All references in this report use the on-disk name. [FACT]

### 2.3. Method

1. Read the complete normative corpus at the baseline: HE-P15 specification (all of §§1-17, 3,007 lines, sha256 `7bd48c4e…`), HE-P14 design (1,554 lines, sha256 `bb4f5015…`, specifically §5 GAP-1 variants, §8 GAP-6 variants, §16 OD register, §17 sequence, §18 protected contracts), and the corrected master roadmap (1,268 lines, sha256 `3f404bd3…`, specifically §2.5 reconciliation, §4.2-4.3 contract map TC-1..TC-8, §8, §16 gates/stages, §17 OD register).
2. Re-verify every material production claim against actual source at `7ee5394` with exact path/line references (Section 3 inventory). No claim is taken from the specifications without a source check.
3. Reconstruct the three OD decision packages strictly from the normative alternatives (HE-P14 §5.2-5.6, §8.2-8.4; HE-P15 §5.1 OD-2/OD-2b/OD-10, §6.2, §6.4, §6.5, §6.8, ATD-2/5/6/7/8; master roadmap §16-17) — no alternative is invented, and any additional technical option introduced by this report is explicitly labeled [PROPOSAL].
4. Build the cross-decision compatibility analysis, the implementation blueprint, the failure-mode audit, the test matrix and the owner decision cards.
5. Execute only the focused HE-P15 contract suite (read-only, `-B`, `-p no:cacheprovider`), clean artifacts, re-verify `git status --porcelain` empty.
6. Deliver exactly one new Markdown file (this document) plus a ZIP containing only this file at its repository-relative path. No commit, no push, no PR.

### 2.4. Prior untracked file disclosure

At research start the working tree contained one untracked file: the **pre-correction** (revision 1, 1,180-line) master report `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md`, byte-identical to the blob delivered in `aa954a5` (sha256 of both = `f161db9f093c8fc15ba3d0b40b05ab697bd69dc4084185677f6535a4656e6741`; proven by `git show aa954a5:<path> | sha256sum` against the local file). Because the mandatory baseline tracks the **corrected** revision 2 of that path, the stale untracked copy was removed before checkout to obtain a clean tree. Its content is permanently preserved in Git at commits `aa954a5`/`56b1804-history` (blob `f161db9f…`). This is disclosed rather than silently dropped. [FACT]

### 2.5. What this task deliberately does NOT do

- Does not run the full per-package regression to "produce a large number" (task §9). Only the focused suite was executed (§1.6).
- Does not modify any production file, test file, or existing documentation. The only file this task creates is this report.
- Does not select OD-1 IntrabarPolicy rules, OD-3 numeric values or counting conventions, OD-4/5/6/7 semantics, or any other owner-controlled value. The words "recommendation" below never mean "ratified".
- Does not change any OD status in any repository document.

---

## 3. Repository evidence inventory

### 3.1. Key files inspected (SHA-256 at baseline `7ee5394`)

| File | sha256 |
|---|---|
| `decision_engine/logic_evaluator.py` | `ecffa6a84de3dbd401ef9cbfbfec0c320ebe2b5bc54d4659fb6ea8f40f6e8c20` |
| `decision_engine/decision_model.py` | `cab1bbd5635e990d4e5a04841bf18c83cb948161868a5cce01107ef5f8f5c45c` |
| `decision_engine/decision_engine.py` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` |
| `decision_engine/decision_input.py` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` |
| `Samsung_V4_STAGE_H3/…/strategy_runtime/blocks.py` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` |
| `Samsung_V4_STAGE_H3/…/strategy_runtime/instance.py` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` |
| `Samsung_V4_STAGE_H3/…/strategy_runtime/state.py` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` |
| `Samsung_V4_STAGE_H3/…/strategy_runtime/events.py` | (verified: RuntimeEventType :72-79, BAR_KEYS :92, RuntimeEvent.from_mapping :183+; five payload schemas, unknown keys rejected) |
| `Samsung_V4_STAGE_H3/…/strategy_runtime/identity.py` | (verified: `RuntimeInstanceIdentity` :92-130, excludes lifecycle_status/state_version) |
| `signal_interpretation/policy.py` | `e051a51a6e4b87e458889c1cab6df0a67f59af70f9b0d307227bc7a5b3f51da1` |
| `signal_interpretation/interpreter.py` | `70281f2af3cf815213211b29b568a62d5180f75756e6df4407e72d988bb91579` |
| `risk_gate/gate.py` | `17fa476729213c8be6ad251b1071a9a556c50240d444d0bb8dd30104eedc2c14` |
| `risk_gate/context.py` | `357823b7e88ec4d956a5eff48eb57223486afcd0a8baf592ff05bc68afdc92ea` |
| `virtual_position/model.py` | `4e5daec7be233ed7e2aa5ce15a02c59c4be104cb6370bb097dde6c31a63f7729` |
| `virtual_position/views.py` | `e75bd1d922d88cba8c5f05843b1772ac6af860783b2a6cc877a7fa0533868fcc` |
| `virtual_position/manager.py` | `89c526761b9330d894911f822821b414cb5cb5960ea48de10997e3f1086fd1f3` |
| `virtual_position/state_machine.py` | `9cfd52c1ca08e5604bb49279e325670769afd662b56bc7d3aa7292feb4208bd1` |
| `virtual_execution/models.py` | `063ddd9b2ab3ce57babefb22a58408f6311c32c25adfcf01685db830148b9738` |
| `virtual_execution/engine.py` | `95fd19e28246795446fe6feb0ab43bfb86a0f494308dbe6725f29f756e124949` |
| `virtual_execution/composition.py` | (verified: fail-closed position-view read :820-901, RiskContext factory call :833-851) |
| `historical_engine/virtual_integration.py` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` |
| `historical_engine/data_source.py` | (verified: HistoricalDatasetManifest :572+, HistoricalDataset :598+, strict bar parse :474+) |
| `audit_ledger/model.py` | `99cc9d2eab1fa5687932d82a4ac5e37d7bf247ea82296b68eda6a6156e85775a` |
| `execution_audit_glue/coordinator.py` | `317ab016d44afa1a3beeeba4ce8a32c27f2be22d00ca274ca79caad09a264edb` |
| `historical_engine/tests/test_hep15_contract_architecture.py` | `320d05c53bd6ab82ac7e0c8c9250f6ee9586728d77ff6878644f4b98349c481f` |
| `01_DOCUMENTATION/…/HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md` | `7bd48c4eaf5e98c947c0f9bd412408b15fe9175d90cf95c6b0c2420127f98fcf` |
| `01_DOCUMENTATION/…/HE_P14_EXIT_CONTRACT_ARCHITECTURE_DESIGN.md` | `bb4f5015248535bea8078f72464469b1889a8a0ab9943c6b21ecfb52c57d5da4` |
| `01_DOCUMENTATION/…/MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md` | `3f404bd313e5689e351224c62311055f738dbda98c17b0145a1e8031fff60c8c` |

### 3.2. E-code re-verification (HE-P15 §3.1 registry → baseline source)

Every material E-code used by the three decision tracks was re-opened at `7ee5394`. Result: **all re-verified, zero discrepancies** (production code byte-identical across the chain, §2.1). Verbatim-verified entries:

| E-code | Claim | Verified location |
|---|---|---|
| E-01 | BlockExecutionContext — exactly 5 fields, no position/history field | `strategy_runtime/blocks.py:61-69` |
| E-02 | BlockExecutionResult — outputs + next_state | `blocks.py:72-83` |
| E-03 | BlockExecutor contract (pure function, initial_state, stateful flag) | `blocks.py:85-116` |
| E-04 | ExecutiveBlockRegistry fail-closed registration (SPECIFIED rejected, outputs/params subset, no silent replacement) | `blocks.py:119-219` |
| E-10..E-17 | RuntimeInstance lifecycle, transactional block execution, event protocol, commit, snapshot/restore, trace | `strategy_runtime/instance.py:129-215, 440-471, 501-519, 543-599, 601-670, 674-686, 688-754, 756-788` |
| E-20 | `runtime_state_v2`/`runtime_snapshot_v2` constants, no auto-migration | `strategy_runtime/state.py:101-102` |
| E-21 | RuntimeState fields incl. `blocks`, `last_bar` (single bar) | `state.py:123-176` |
| E-22 | Snapshot invariants (stateful composition, stateless-with-state rejection, JSON safety) | `state.py:318-351` |
| E-23..E-25 | RuntimeEvent strict schemas; 5 event types; BAR_KEYS exactly OHLCV | `strategy_runtime/events.py:72-92, 183-235+` |
| E-26 | RuntimeInstanceIdentity (definition_hash/profile identity) | `identity.py:92-130` |
| E-30..E-33 | H.2 BlockInstance/DefinitionDocument/exit-rule validation/Stage A profile validation | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py:144-179`, `strategy_definitions/validate.py:170-192`, `parameter_profiles/validate.py:100-125` |
| E-40..E-42 | DecisionEngine, exit gate per decision, `_primary_decision` priority (Q-7) | `decision_engine/decision_engine.py:490-592, 721-771` |
| E-43..E-45 | DecisionKind 6 values; ExitPartStatus 4 values; closed DECISION_REASON_CODES | `decision_engine/decision_model.py:39-100` |
| E-46, E-47 | ExitLogicEvaluator bool-only; None → EXIT_VALUE_MISSING; non-bool → EXIT_TYPE_MISMATCH; primary = fired[0] | `decision_engine/logic_evaluator.py:373-476` |
| E-48, E-49 | DecisionInput (block_outputs deep-frozen), DecisionInputAdapter 1:1 alignment | `decision_engine/decision_input.py:83-148, 183-298` |
| E-50..E-53 | SignalInterpreter, closed SIGNAL_KIND_VALUES (4), DECISION_TO_SIGNAL_KIND, POLICY_V1_RULES (position-blind rule 5) | `signal_interpretation/policy.py:95-165`, `interpreter.py:122+` |
| E-60..E-62 | RiskGate EXIT integrity-only PERMITTED; RiskContext self-verifiable anchor precedent | `risk_gate/gate.py:495-518`, `risk_gate/context.py:290-360` |
| E-70..E-79 | VirtualPosition frozen field set; PositionView FLAT=None; build_position_view; VPM apply as sole write channel; EXIT closes full remainder; UNSUPPORTED_OPERATION; opened_event_anchor with event_time=None verbatim; FSM exactly 3 state-changing transitions | `virtual_position/model.py:148-181, 593-663`, `views.py:43-77`, `manager.py:594-618, 1068`, `state_machine.py:48-52, 65-88, 114-150, 153-165`, `dictionaries.py:146-158 region` |
| E-80..E-86 | ExecutionConfig.execution_enabled default False; OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED); EXECUTION_DISABLED=True stage constant; VirtualRunConfig has no execution_enabled field; VirtualOrder/VirtualFill identity; full-fill ED-5; ExecutionPrice OWNER_EXPLICIT | `virtual_execution/models.py:57-111`, `engine.py:496-519`, `historical_engine/virtual_integration.py:160-163, 205-264`, `virtual_position/pricing.py:95-116 region` |
| E-90, E-91 | AuditRecord closed 14-field v1, constructed only by AuditLedger; glue continuous-suffix VERBATIM delivery | `audit_ledger/model.py:570-644`, `execution_audit_glue/coordinator.py:290-349` |
| E-A0..E-A2 | HistoricalDataset immutable, file-order chronology, fail-closed bar validation | `historical_engine/data_source.py:474+, 572+, 598+` |
| E-C2 | Sequence-continuity protocol (event order/dedup/replay — explicitly NOT a bar counter) | `instance.py:440-471` |
| E-C3, E-C4 | build_snapshot_envelope / validate_snapshot_envelope (roundtrip, tamper → StateIntegrityError, version → StateVersionMismatch) | `state.py:356-374, 431-527` |
| E-B0 | HE-P12 readiness harness precedent | `historical_engine/tests/test_hep12_readiness_harness.py` |

### 3.3. Block catalog facts (OD-2/OD-2b/OD-10 dependencies) [FACT]

`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json` — 31 entries dumped programmatically at baseline. The seven exit blocks are **all `status=SPECIFIED` (execution forbidden), all `stateful=False` in the catalog**, with declarative outputs:

| Block | Family | Outputs declared |
|---|---|---|
| initial_stop v1.0.0 | position_management_exit | `stop_level_decl` |
| fixed_target v1.0.0 | position_management_exit | `target_level_decl` |
| atr_stop v1.0.0 | position_management_exit | `stop_level_decl` |
| trailing_stop v1.0.0 | position_management_exit | `stop_level_decl` |
| break_even v1.0.0 | position_management_exit | `stop_level_decl` |
| partial_close v1.0.0 | position_management_exit | `close_fraction_decl` |
| time_exit v1.0.0 | position_management_exit | `exit_signal_decl` |

The four implemented production executors are `bar_range`, `candle_body`, `candle_direction`, `volume_value` (`historical_engine/production_blocks/*.py`; e.g. `candle_direction.py:174-180` returns `BlockExecutionResult(outputs={"candle_direction": value})`). **No exit-block executor exists** — consistent with HE-P15 §16 "0 of 7 implemented" and M-1…M-12. [FACT]

### 3.4. Import-direction facts (dependency direction) [FACT]

- `decision_engine` → imports `validators.*` (H.2) and `decision_engine.errors`; **zero references to `virtual_position`** (grep over non-test files: 0 hits).
- `signal_interpretation` → imports `decision_engine.decision_model`; **zero references to `virtual_position`**.
- `risk_gate` → **zero references to `virtual_position`**; `risk_gate/__init__.py:28-30` documents the approved rule: Risk Gate "не импортирует H.7.3 (virtual_position/)" — the dependency direction between the position layer and the risk layer is maintained through composition-root data delivery, not imports (RQ-11 A APPROVED).
- `virtual_position` → imports `risk_gate` types (e.g. `RiskVerdict` in `manager.apply` signature, `manager.py:594`).
- Position data reaches the risk layer only through the composition root: `VpmPositionStateSource` wraps `vpm.position_view/portfolio_view` (`virtual_execution/composition.py:143-202, 890+`), and `_risk_context_factory` (`historical_engine/virtual_integration.py:762-768`) builds the self-verifying `RiskContext` from public fields.

### 3.5. Test evidence (commit-bound)

| Evidence | Status for this task |
|---|---|
| Focused HE-P15 suite (`historical_engine/tests/test_hep15_contract_architecture.py`, 41 tests) | **EXECUTED by this task** at `7ee5394`: 41 passed / 0 failed / 0 skipped (Python 3.12.16, pytest 9.0.2, `python3 -B -m pytest … -q --no-header -p no:cacheprovider`). Matches the spec §9.2 record (collected 41, passed 41). |
| Full per-package regression (12 packages) | **NOT re-run by this task.** Cited records only: `2053 passed / 1 skipped` at `83ae9fa` (spec §11 CORRECTION-01 record) and `2047+1` at the master-report research baseline — each bound to its own commit per master roadmap §2.5.8. |
| Other existing suites (decision_engine 180, H.3 runtime 150, virtual_position 207, … per spec §11) | **Inspected only, not executed** by this task; counts are the repository's own committed records. |

Test-name discipline observed in the focused suite [FACT]: names encode the proof level (`*_production_*`, `*_source_static_*`, `*_spec_*`, `*_contract_simulation_*` — e.g. `test_t6_production_bool_true_is_fired` executes the real evaluator; `test_t5_bar_progression_state_contract_simulation` proves only the ATD-5 contract shape; `test_t5_spec_exitstate_future_requirements_declared` asserts ExitState is a declared future requirement, not an implementation). SPEC/CONTRACT-SIM tests are never presented as runtime proof — the same discipline is applied in Section 10 of this report.

---

## 4. OD-2 deep analysis — ExitResult form and boolean semantics

### 4.1. Normative reconstruction (what the accepted documents actually say)

**OD-2 card (HE-P15 §5.1, lines 1806-1820)** [SPEC]:
- Status: `OWNER_DECISION_REQUIRED`.
- Question: "как структурированный ExitResult преобразуется в bool предиката ExitLogicEvaluator; как интерпретируются уровень/доля" — how the structured ExitResult becomes the bool of the ExitLogicEvaluator predicate; how level/share are interpreted.
- Code situation cited: evaluator requires bool (E-46/E-47); the catalog declares decl-outputs; the `EXIT_*` taxonomy is closed (E-43/E-44).
- **Alternatives (verbatim, complete)**: **A** — bool directly ("нечестно семантически" — semantically dishonest); **B** — structured result + adapter (the HE-P14/HE-P15 recommendation); **C** — versioned contract with integration into DecisionEngine.
- Technical consequences: B/C preserve the closed dictionaries; A requires a new catalog version with a bool output.
- Impact: REQUIRED for all seven blocks; zero impact on Historical/Streaming layers (layer does not depend on event source); VirtualPosition unaffected ("результат ≠ переход"); VirtualOrder/Fill: candidates create orders ONLY in enabled execution (OD-9); Audit Ledger: sha256 of the result and event binding in trace.
- Required tests: T6 (bool semantics of the real evaluator); "decl ≠ signal"; fail-closed on non-bool.
- Blocking dependency: **OD-1** (IntrabarPolicy inside the adapter).
- Work without decision: yes — §6.5 contract and tests are designed; adapter implementation only after ratification.

**HE-P14 GAP-6 variants (§8.1-8.5)** [SPEC]: the same three variants are reconstructed with more detail:
- **A. Computational block returns bool** under the declarative output name — technically passes the evaluator but contradicts the catalog semantics of the name (decl = level/share, not a fact), hides the result structure, loses level provenance. "Semantically dishonest path; acceptable only if the owner ratifies a new catalog record with a bool output (which is variant C in different packaging)."
- **B. Structured result + separate adapter to bool.** The block returns a structured ExitResult (fact/level/status of certainty); a new `ExitResultAdapter` positioned "between `DecisionInputAdapter` and `ExitLogicEvaluator`" builds bool values for bound outputs according to ratified rules (OD-2). Fail-closed: unknown structure/invalid data → `EXIT_VALUE_MISSING`/`EXIT_TYPE_MISMATCH` path of the evaluator used as-is. Pros: protected dictionaries of DE unchanged; level preserved in provenance (trace); EXIT semantics unchanged. Con: new component in the layer boundary (must be a pure function of ExitResult + OD-2 rules).
- **C. New versioned exit-result contract with explicit integration into DecisionEngine** — `exit_result_v1` (self-verifying, sha256, RiskContext-style) + a new version of the DE entry point reading the contract explicitly. Pros: maximum strictness/extensibility (meta-statuses `FIRED_CONFIRMED`, `NOT_TRIGGERED`, `INSUFFICIENT_DATA`, `NO_POSITION` as sections). Cons: changes the decision_engine surface (protected package, HE-P14 §18) — requires a new contract version and careful compatibility; more work.
- §8.3 mandatory properties in any variant: absence/insufficient data → INDETERMINATE path (never "false on insufficient data"); result-vs-position conflict (e.g. exit fact with no position) → INDETERMINATE, resolution never "pushed down" to the position layer (FSM itself classifies `EXIT_IGNORED_NO_POSITION`, `state_machine.py:77-81`); audit provenance (structured result + sha256 in trace); extensibility via new contract versions without changing closed DE dictionaries (N-20 precedent); **declaration of a level NEVER automatically counts as a fired exit** — only a ratified transformation rule (OD-2) in an explicit adapter can produce a bool.
- §8.4 recommendation [SPEC]: **variant B** as minimally sufficient with unchanged protected surfaces; variant C — the target form for later evolution (if the owner approves a new decision-surface version). Variant A not recommended semantically.
- §8.5 unchanged in any variant: `EXIT_CANDIDATE`/`EXIT_REJECTED`/`EXIT_SIGNAL`/`NO_SIGNAL` values; exit-over-entry priority; Q-7 prohibitions at INDETERMINATE.

**HE-P15 §6.5 ExitResult normative contract (PROPOSAL until OD-2)** [SPEC]:
- `evaluation_status` (technical processing) vs `trading_outcome` (trading meaning, only at EVALUATED and only after OD-2):

| evaluation_status | Meaning | trading_outcome | bool adaptation (OD-2) |
|---|---|---|---|
| EVALUATED | evaluation done on sufficient data | NO_EXIT / EXIT_CANDIDATE_FULL / EXIT_CANDIDATE_PARTIAL / PROTECTIVE_LEVEL_UPDATED (list is a draft, not approved semantics) | only EXIT_CANDIDATE_* can yield True under the ratified rule; PROTECTIVE_LEVEL_UPDATED — never True |
| INSUFFICIENT_DATA | insufficient data (history/context) | absent | no value → EXIT_VALUE_MISSING path (INDETERMINATE, E-47) |
| INVALID_CONTEXT | context failed anchor check | absent | no value → INDETERMINATE |
| DUPLICATE_EVENT | defensive status; protocol rejects earlier (E-12) | absent | no value |
| BLOCKED_EVALUATION | owner decision required (SEMANTIC_OWNER, ATD-7) | absent | no value |
| ERROR | internal computation error | absent | BlockExecutionError path; transaction (E-11) |

- Five separation guarantees (§6.5): (1) a computed level in payload is NEVER treated as execution — position transitions only via VPM.apply on a signal (E-74/E-78); (2) catalog decl-outputs keep their meaning (HE-P13 P-15; E-46); (3) bool adaptation is a separate pure step (ExitResultAdapter) under ratified OD-2 rules, with IntrabarPolicy (OD-1) applied at the boundary BEFORE the interpreter; (4) fail-closed: any indeterminacy → absence of a bool value → the existing INDETERMINATE path without modifying the evaluator; (5) provenance: `exit_result_sha256` + event_binding (ATD-6/ATD-9); event_binding is event order/causality, NOT bar duration (§6.8).

**ATD-6 envelope (HE-P15 §5.3)** [SPEC]: `{exit_result_version, block_instance_id, event_binding{event_id, sequence_number, stream_epoch, state_version_after}, evaluation_status, trading_outcome (only at EVALUATED), payload, exit_result_sha256}`.

**ATD-7 error taxonomy** [SPEC]: TECHNICAL (contract violation → exception/journal, state unchanged), DATA_INSUFFICIENT (insufficient data → non-signal, INDETERMINATE path E-47), SEMANTIC_OWNER (owner decision required → ExitResult status BLOCKED_EVALUATION).

**Roadmap anchors** [SPEC]: TC-4 = `ExitResult` (+adapter), envelope ATD-6, depends on the unchanged ExitLogicEvaluator bool path + OD-2 rules, Stage F (master roadmap §4.3); Gate C "Exit Family Ready" requires the ratified subset end-to-end (§16.0); Stage F wiring: "ExitResultAdapter in block_outputs preparation; OD-2 rules as ratified constants; IntrabarPolicy from OD-1 (default BLOCKED_EVALUATION until then)" (§16.1 F).

### 4.2. Actual production path — complete source-backed call graph [FACT]

Every arrow below was verified at `7ee5394` (line references current).

```
HistoricalDataset (data_source.py:598+, immutable, file-order bars)
  └→ HistoricalEventDriver (event_driver.py): BAR_CLOSED events, deterministic
     order (event_time moment, FIGI tie-break), singleton batches to sink
     └→ RuntimeInstance.process_event (instance.py:430-541)
        ├─ event protocol: stream_epoch match :440-446, DuplicateEvent
        │  rejection :447-452, sequence continuity :453-461, event_time
        │  monotonicity :462-471
        └─ _execute_blocks (instance.py:601-670)
           ├─ BlockExecutionContext built: exactly 5 fields —
           │  (block_instance, role, params, event, state) :613-620
           │  [NO position field, NO history field — E-01]
           ├─ executor.execute(context) → BlockExecutionResult
           │  (outputs must equal declared outputs exactly :635-641;
           │   JSON-safe validation :642-648; stateful next_state
           │   required+JSON-safe :649-662; stateless next_state forbidden)
           └─ outputs[instance_id] = jsonable_copy(result.outputs) :669
        → state committed transactionally with_committed_event :501-519
        → trace record appended (block_outputs inside, deep-frozen,
           append-only) :520-530, _append_trace_record :756-771
        → execution_trace() public append-only frozen journal :773-788
```

```
DecisionInputAdapter.build_input (decision_input.py:183-298)
  ├─ reads execution_trace readback (cursor forward-only), aligns
  │  event↔outcome 1:1 (align :142-179; deterministic_stream_merge)
  └─ DecisionInput(frozen) with block_outputs deep_freeze(jsonable_copy(...))
     (decision_input.py:103-110)  [block_outputs = Mapping[instance_id,
      Mapping[output_name, value]] — the ONLY data channel from blocks
      into the decision layer]
  └→ DecisionEngine.decide (decision_engine.py:490-592)
     ├─ state registration (DecisionStateError → suspend instance) :493-498
     ├─ entry gates :508-517
     ├─ **exit gate on EVERY decision, independent of entry (P-16.6)
     │  :519-524** — ExitLogicEvaluator.evaluate(definition.exit_logic,
     │  resolved_rule_outputs=self._effective_rule_outputs,
     │  block_outputs=decision_input.block_outputs)
     ├─ exit trace entries appended to result trace :530
     ├─ _build_result → _primary_decision (decision_engine.py:721-771):
     │    FIRED          → DecisionKind.EXIT_CANDIDATE
     │    NOT_FIRED      → DecisionKind.EXIT_REJECTED
     │    INDETERMINATE  → DecisionKind.NO_DECISION + reason
     │                      EXIT_INDETERMINATE — priority OVER ANY entry
     │                      outcome (Q-7) :737-751
     └─ build_decision_result (decision_model.py:341-380+): closed 6-value
        taxonomy (DecisionKind :39-47), closed reason dictionary
        (:79-100), category reason sets (:104-115), exactly-one-reason
        for EXIT_CANDIDATE/EXIT_REJECTED; fail-closed construction;
        DecisionResult frozen :281-328 — fields: decision, reasons,
        entry_part, exit_part (FIRED carries fired_rules + primary_rule
        :231-278), score, threshold, conditions_trace, decision_sha256,
        identity fields. **NO exit level/qty/payload field exists.**
  └→ decision journal append (decision_engine.py:591, append-only)
```

```
DecisionStreamReader (H.7.0, decision_stream) → DecisionEvent
  └→ SignalInterpreter.interpret (interpreter.py:122+; policy.py)
     ├─ interpret_decision: closed table DECISION_TO_SIGNAL_KIND
     │  (policy.py:118-125): EXIT_CANDIDATE→EXIT_SIGNAL;
     │  EXIT_REJECTED→NO_SIGNAL; NO_DECISION→NO_SIGNAL;
     │  DECISION_ERROR→ERROR_SIGNAL; unknown → InterpreterInputError
     │  :150-165
     └─ POLICY_V1_RULES rule 5: interpreter does not analyze virtual
        positions (position-blind, policy.py:136-147)
  └→ SignalRecord (DC-5; carries event/decision identities — no exit
     level, no payload)
  └→ RiskGate.check (gate.py:201+)
     ├─ EXIT path is integrity-only: _exit_verdict (gate.py:495-518)
     │  — risk groups NOT evaluated, verdict PERMITTED/RISK_ALLOWED,
     │  BLOCKED/INDETERMINATE for EXIT do not exist (RQ-1 A)
     └─ context built by composition root (see OD-2b §5.2)
  └→ ExecutionCompositionRoot (virtual_execution/composition.py:815-867)
     ├─ fail-closed position view read BEFORE Risk Gate :820-832
     ├─ RiskContext via glue factory :833-851
     ├─ verdict.allowed gate :852-859
     └─ engine.process_allowed_decision
        └→ ExecutionEngine (engine.py): execution_enabled False by
           default (models.py:57-111) → OrderNotCreatedOutcome
           (EXECUTION_NOT_PERMITTED), order NOT created, journal entry
           order_not_created :496-519; HE-3 hard stage constant
           EXECUTION_DISABLED=True (virtual_integration.py:160-163);
           ExecutionConfig assembled with execution_enabled=False
           unconditionally :627-634; VirtualHistoryRunner refuses an
           integration with execution_enabled != False :938-940;
           VirtualRunConfig has NO execution_enabled field :205-240
           [OD-9 boundary: no path from ExitResult to any order]
        └→ (when execution is ever enabled by separate OD-9 act)
           VirtualOrder → VirtualFill (full fill ED-5, models.py:291-317)
           with ExecutionPrice (OWNER_EXPLICIT, pricing.py:95-116)
  └→ VirtualPositionManager.apply(signal, verdict, execution_price)
     (manager.py:594-618 — the ONLY write channel; guards 0-9 before
      any mutation)
     ├─ resolve_transition_kind (state_machine.py:65-88):
     │  EXIT_SIGNAL@OPEN → CLOSED; EXIT_SIGNAL@FLAT →
     │  EXIT_IGNORED_NO_POSITION (diagnostic, no state change)
     ├─ FSM STATE_CHANGING_TABLE exactly 3 transitions (OPENED, CLOSED,
     │  RESET_CLEARING) :48-52; PARTIALLY_CLOSED does not exist
     ├─ EXIT closes the ENTIRE remainder: qty_delta = 0.0 -
     │  occurrence.remaining_qty (manager.py:1068) — the partial-close
     │  channel is unreachable (PD-5); increase/partial-close request
     │  at open occurrence → UNSUPPORTED_OPERATION
     │  (dictionaries.py:146-158 region)
     └→ PositionJournal transitions (frozen PositionTransition records)
  └→ ExecutionAuditCoordinator.deliver (coordinator.py:290-349):
     continuous-suffix VERBATIM delivery, record_index 0..n-1, dedup by
     ledger, reconcile after every portion
  └→ AuditLedger (model.py:570-644): AuditRecord closed 14-field v1
     composition, constructed ONLY by AuditLedger, hash-chain
     prev_audit_sha256/audit_sha256, closed AUDIT_LAYERS (N-20: layer
     extension is a separate owner decision)
```

**Direct answers to the OD-2 investigation questions** [FACT unless noted]:

1. **Where is a block declaration currently represented?** In the catalog (`block_catalog_initial_v1.json`): each exit block declares its output name (`stop_level_decl` etc., §3.3) and `stateful=False`. The definition binds rules to instances; `resolved_rule_outputs` maps rule_id → output name via `DecisionOutputBinding` (validated against the catalog; `_effective_rule_outputs` at `decision_engine.py:522`). [FACT]
2. **Where is the actual bool consumed?** Exactly one place: `ExitLogicEvaluator.evaluate` — `value is True` at `logic_evaluator.py:435` (fired), `isinstance(value, bool)` check at `:419`. [FACT]
3. **Does the evaluator accept only bool?** Yes. `None` → `EXIT_VALUE_MISSING` (:406-417); non-bool → `EXIT_TYPE_MISMATCH` (:419-433, value recorded in trace only if int/float/str, else str()-ed); both → INDETERMINATE, no signal. There is no additional acceptance behavior (no numeric truthiness, no string coercion, no duck-typing). [FACT]
4. **Absent values?** `block_outputs.get(instance_id)` returning `None` (block absent from outputs) or `outputs.get(output_name)` returning `None` (output absent) both take the identical `EXIT_VALUE_MISSING` path (:404-417). [FACT]
5. **`None` values?** Identical to absent (the `value is None` branch). [FACT]
6. **Non-bool values?** `EXIT_TYPE_MISMATCH` → INDETERMINATE (:419-433). The trace record preserves the offending value for int/float/str, else its `str()` — no silent conversion into a signal. [FACT]
7. **Are false / missing / invalid / blocked / not-evaluated distinguishable?** In the **bool value**: no (a bool is True/False; missing and invalid never produce False — they produce no value). In the **decision record**: yes, fully — `NOT_FIRED` requires every rule determinately False (trace outcome FALSE, reason None, :446-452); missing → `EXIT_VALUE_MISSING`; invalid → `EXIT_TYPE_MISMATCH`; no exit_logic at all → `NOT_EVALUATED` (:379-382); "blocked" does not exist in the evaluator today — `BLOCKED_EVALUATION` is a PROPOSED ExitResult status (§6.5) which, under variant B, would simply produce no bool value and land on the INDETERMINATE path (its richer meaning survives only in the envelope). [FACT + SPEC for the BLOCKED_EVALUATION status]
8. **Can current production contracts carry an explanatory exit payload?** No. `DecisionResult` is frozen with a closed composition (281-328); `ExitDecisionPart` carries only status/reasons/fired_rules/primary_rule (231-278); trace entries are evaluator-built mappings with fixed keys (`_exit_trace_entries`, decision_engine.py; entries at logic_evaluator.py:411-417, 425-433, 440-445, 447-452 carry rule_id/instance_id/output_name/priority/position/value/outcome/reason). Adding a payload field would be a decision_engine surface change — protected (HE-P14 §18; HE-P15 §14 Stage F protected list). [FACT]
9. **Is `DecisionResult` protected/frozen?** Yes — frozen dataclass, created only through the fail-closed factory `build_decision_result`, closed vocabularies enforced at construction (decision_model.py:31-37, 281-328, 341-380+). The decision_engine package is protected (HE-P14 §18; HE-P15 §14). [FACT + SPEC for the protected status]
10. **Can a proposed adapter be introduced without modifying protected files?** Yes — with one precise caveat. The adapter itself is a NEW module (not protected). Its **wiring point** is the block_outputs preparation boundary: today `DecisionInput.block_outputs` is built by `DecisionInputAdapter.build_input` from the instance trace (`decision_input.py` — inside the protected decision_engine package) and deep-frozen at construction (:103-110). HE-P14 §8.2-B positions the adapter "between DecisionInputAdapter and ExitLogicEvaluator", and HE-P15 Stage F allows "wiring в подготовке block_outputs" while declaring `logic_evaluator/decision_model/decision_engine` protected. The implementation-consistent resolution (also the HE-P15 Stage C pattern for the position provider): a **new glue/wiring module outside the protected packages** that interposes the transformation before the frozen `DecisionInput` is constructed (or wraps the composition's decision-input construction), leaving `decision_input.py` byte-identical. [PROPOSAL for the exact wiring point — the normative documents mandate the boundary but do not name the file; this is an implementation detail deferred to HE-P16 Stage F design, and it is listed in §13 unresolved technical items]
11. **Can the ExitResult payload be retained in trace/audit without a second signal path?** Yes — this is exactly the variant-B design: the block emits the structured envelope **as its declared block output** (JSON-safe dict validated by `_execute_blocks` :635-648), so it flows through `execution_trace` (append-only, deep-frozen, :756-788) into `DecisionInput.block_outputs` and from there into the evaluator trace and the decision record's conditions_trace. The Audit Ledger is NOT extended (E-90 closed; N-20) — provenance lives in the existing trace chain plus `exit_result_sha256` inside the envelope. The bool still flows through the SAME evaluator — no second signal path is created. [FACT for the mechanics; SPEC/PROPOSAL for the envelope shape]

### 4.3. Alternative analysis (OD-2)

Normative alternatives only (A/B/C); no imaginary alternative is added. Impact dimensions per task §3.3:

| Dimension | A: bool directly | B: ExitResult envelope + adapter (recommended) | C: versioned contract + DE integration |
|---|---|---|---|
| Compatibility with existing production code | Evaluator passes a bool — but blocks must then emit bools under decl-names | Evaluator untouched; adapter feeds it ratified bools | Evaluator untouched; new DE entry point reads contract |
| Compatibility with protected contracts | Violates catalog decl semantics; needs new catalog record with bool output (= C in other notation, per HE-P14 §8.2-A) | None touched (new module only) | Touches decision_engine surface → protected change (HE-P14 §18) |
| Required new files | executor-side only | ExitResult envelope module + ExitResultAdapter module + rules-constants document | contract module + new DE entry version |
| Required modified files | catalog entry version (via public promote API, E-34) — and semantics of decl names | none protected; wiring glue (new file) | decision_engine (protected) |
| Protected files byte-identical | catalog material contract changes → new version required | **YES** | **NO** (new decision surface version) |
| Provenance of level/share | lost (bool erases it) | preserved in envelope → trace | preserved in contract |
| Declaration ≠ firing preserved | NO (bool under decl-name conflates declaration and fact) | YES (adapter-only transformation, ratified rules) | YES |
| Missing/invalid/ambiguous behavior | must be pre-flattened by the block (violates fail-closed "no false on insufficient data" §8.3) | envelope statuses → no bool → INDETERMINATE paths as-is | envelope statuses; NO_POSITION section possible |
| Determinism | same | pure function of (ExitResult, ratified rules, IntrabarPolicy) | pure |
| Auditability | weak | exit_result_sha256 + event_binding in trace | strongest |
| Future streaming compatibility | poor (semantics ambiguous) | same contract both modes (§6.7) | same |
| Test complexity | low but semantically wrong | moderate (T6 matrix on real evaluator + adapter unit tests) | high (new DE surface) |
| Migration/rollback cost | catalog version churn | delete new modules (nothing references them) | version rollback of DE entry — costly |

**Failure-mode matrix (OD-2-scoped)**:

| Failure | A | B | C |
|---|---|---|---|
| Block declares level but adapter rule missing → ambiguity | n/a | BLOCKED_EVALUATION → INDETERMINATE (fail-closed) | INDETERMINATE |
| Non-bool reaches evaluator | intended (it IS bool) | impossible by adapter contract; evaluator still rejects as backstop | same |
| Adapter maps PROTECTIVE_LEVEL_UPDATED → True | n/a | **forbidden by normative bool table** (§6.5); test required | forbidden |
| "false on insufficient data" | possible (semantic hazard) | impossible (statuses never become False) | impossible |
| Two signal paths appear | n/a | impossible (single evaluator input) | risk if DE entry point forks |
| Owner rule drift (undeclared mapping) | n/a | rules only as ratified document-constants (E-53 precedent) | same |

### 4.4. Required OD-2 deliverables

1. **Exact decision statement**: the owner decides (i) which alternative (A/B/C) structures the exit result, (ii) the ratified bool-mapping rule set (which `trading_outcome` values produce True), (iii) the interpretation of level/share payloads (which component consumes `EXIT_CANDIDATE_PARTIAL`'s fraction — noting OD-7 blocks partial execution until a separate TZ). [OWNER DECISION REQUIRED]
2. Normative alternatives: §4.1/§4.3 (A, B, C — verbatim reconstruction). [SPEC]
3. Source-backed feasibility: §4.2 (variant B fully feasible without protected-file modification; variant C requires a decision-engine surface version). [FACT + SPEC]
4. Comparison matrix: §4.3. 5. Failure-mode matrix: §4.3.
6. **Proposed contract shape (PROPOSAL — mirrors ATD-6 + §6.5, not ratified)**:

```
ExitResult (frozen dataclass, JSON-safe, self-verifying):
  exit_result_version: str            # "exit_result_v1" (ATD-8)
  block_instance_id: str              # identity binding (ATD-5 pattern)
  event_binding: frozen mapping       # {event_id, sequence_number,
                                      #  stream_epoch, state_version_after}
                                      # — order/causality, NEVER a bar count
                                      # (§6.8.2 ban)
  evaluation_status: str ∈ {EVALUATED, INSUFFICIENT_DATA, INVALID_CONTEXT,
                            DUPLICATE_EVENT, BLOCKED_EVALUATION, ERROR}
  trading_outcome: Optional[str]      # only when EVALUATED; draft vocabulary
                                      # {NO_EXIT, EXIT_CANDIDATE_FULL,
                                      #  EXIT_CANDIDATE_PARTIAL,
                                      #  PROTECTIVE_LEVEL_UPDATED} — the
                                      # vocabulary itself is part of OD-2
  payload: frozen mapping             # level/share/status detail; values as
                                      # measured, never rounded (§6.2 rule 4)
  exit_result_sha256: str             # canonical_sha256 over the envelope
                                      # without the hash itself (ATD-9;
                                      # RiskContext precedent)
```

7. **Adapter responsibility boundary (PROPOSAL)**: pure function `(ExitResult, ratified OD-2 rule constants, IntrabarPolicy-or-BLOCKED default) → Optional[bool] plus audit trail entry`; never mutates anything; never reads position state (that is OD-2b's channel, not the adapter's); unknown structure → no bool; maps NO trading_outcome value to True unless the ratified rule table says so; PROTECTIVE_LEVEL_UPDATED and all non-EVALUATED statuses never produce True.
8. **Bool-mapping table for every relevant state** (PROPOSAL — the rows are normative at §6.5, the True/False column is what OD-2 must ratify):

| Block output state | evaluation_status | trading_outcome | Bool to evaluator (per ratified rule) | Resulting decision path |
|---|---|---|---|---|
| Level computed, threshold condition met per ratified rule | EVALUATED | EXIT_CANDIDATE_FULL | True (only if OD-2 rule says so) | EXIT_CANDIDATE → EXIT_SIGNAL |
| Level computed, condition not met | EVALUATED | NO_EXIT | False (determinate) | EXIT_REJECTED when ALL rules False |
| Level computed, protective update only | EVALUATED | PROTECTIVE_LEVEL_UPDATED | never True (normative) | EXIT_REJECTED / NOT_FIRED path |
| Partial share computed | EVALUATED | EXIT_CANDIDATE_PARTIAL | True only per ratified rule; execution remains OD-7-blocked | as above |
| Insufficient history/context | INSUFFICIENT_DATA | — | **no value** → EXIT_VALUE_MISSING | INDETERMINATE (NO_DECISION) |
| Anchor mismatch | INVALID_CONTEXT | — | no value | INDETERMINATE |
| Duplicate delivery (defensive) | DUPLICATE_EVENT | — | no value | INDETERMINATE |
| Owner decision missing (e.g. OD-1 intrabar ambiguity) | BLOCKED_EVALUATION | — | no value | INDETERMINATE |
| Internal error | ERROR | — | no value | BlockExecutionError path (transaction) |

9. **Required unit tests** (HE-P16 Stage F, per normative T6 + adapter): `test_t6_production_bool_true_is_fired`-class matrix already exists for the evaluator (real evaluator, logic_evaluator.py) [FACT — existing]; new adapter tests: every envelope status → expected bool/no-bool; unknown payload key → no bool; PROTECTIVE_LEVEL_UPDATED → never True; sha256 self-verification; frozen-immutability; JSON-safety; event_binding round-trip; version gate (`exit_result_v1` only). All NON-TRADING TEST FIXTURE. [PROPOSAL]
10. **Required integration tests**: full-path harness (HE-P12 precedent E-B0): block emits envelope → adapter → real evaluator → DecisionResult → SignalRecord → RiskGate → (execution disabled) zero orders → audit RECONCILED; parity of two runs on identical streams; "decl ≠ signal" (declared level in trace never produces an order). [PROPOSAL]
11. **Protected-file impact map**: variant B — zero protected modifications (new modules + new wiring glue only); variant C — decision_engine surface change (protected). [FACT + SPEC]
12. **Recommended option and justification**: **B** — it is the only alternative that (a) keeps every protected surface byte-identical (verified feasibility §4.2), (b) preserves level/share provenance in trace (what A destroys), (c) preserves decl ≠ firing (what A conflates), (d) reuses the existing fail-closed INDETERMINATE paths instead of inventing new ones (§8.3 mandatory property), and (e) is the explicit recommendation of both accepted documents (HE-P14 §8.4, HE-P15 OD-2 card). [SPEC for the recommendation status; this report does not ratify]
13. **Exact owner decision wording** — see the OD-2 decision card, Section 12.1. [OWNER DECISION REQUIRED]

---

## 5. OD-2b deep analysis — PositionContext delivery channel

### 5.1. Normative reconstruction

**OD-2b card (HE-P15 §5.1, lines 1822-1836)** [SPEC]:
- Status: `OWNER_DECISION_BLOCKING` (hard blocker for 6 blocks, CONDITIONAL for atr_stop).
- Question: the delivery channel for position context — **A** extend `block_contract` to v2; **B** separate immutable `PositionContext` by the RiskContext precedent (the recommendation); **C** separate Exit Engine; **B-в-A** hybrid.
- Code situation: BlockExecutionContext — 5 fields (E-01); decision layer does not read VP; PositionView/PortfolioView — ready-made read-only snapshots (E-71/E-72); self-verifiable-context precedent — RiskContext (E-62).
- Technical consequences: B — new contract module + provider without changing protected surfaces; A — new block_contract version + fixture roll-over; C — dual block-execution path (not recommended as first step).
- Impact: REQUIRED for initial_stop/fixed_target/trailing_stop/break_even/partial_close/time_exit; CONDITIONAL for atr_stop (anchor question is OD-4). Historical: provider built from pinned VPM state at the event moment. Streaming: same contract, live adapter; parity T-2. VirtualPosition: read-only pinned reads; block mutations impossible (contract read-only, §6.2). VirtualOrder/Fill: untouched. Audit: `position_context_sha256` in trace via block_outputs. Tests: T3 (frozen/classification/provenance); stale scenarios (§9).
- **Blocking dependency: OD-2** (no-position status in ExitResult).
- Work without decision: yes — contract and provider design; implementation after ratification.

**HE-P14 GAP-1 variants (§5.2-5.6)** [SPEC] — reconstructed verbatim:

- **Variant A — extend `BlockExecutionContext` (new contract version `block_contract_v2`)**: frozen dataclass gains `position_context: Optional[PositionContext]` (or separate fields); the runtime's context assembly builds the position field from a provider snapshot. Consequences per the HE-P14 matrix: the block-entry contract is extended and the runtime must build the position field; anchor `(stream_epoch, state_version)` mandatory (RiskContext precedent, `context.py:334-336`); absent position = `None`/empty context, block must work in no-position mode (fail-closed — semantics OD-2b); full historical/streaming compatibility; determinism preserved; provenance: context enters trace only indirectly via block_outputs, self-hashed (`position_context_sha256`); **testing cost: medium — changing the common contract touches all blocks and fixtures**; **price: new `block_contract_v2` + context-assembly edit + fixture roll-over; the material record contract changes → NEW catalog entry version** (`registry.py:100-106`).
- **Variant B — separate immutable `PositionContext` as an independent input**: a standalone frozen, self-verifying contract (RiskContext precedent `context.py:310-343`: closed sections, absence ≠ zero, origin `(runtime_instance_id, execution_run_id, instrument_id, stream_epoch, state_version, state_sha256)`); delivery via a **parallel channel** (second input of the exit-block executor / slip with the event), NOT changing `BlockExecutionContext` v1; existing `DecisionInput` already carries `stream_epoch`/`state_version_after` (`decision_input.py:100-101`) — the cursor the adapter needs already exists. Testing cheaper than A: v1 block contracts untouched, no fixture roll-over; no circular dependencies (position N-1 → computation N, no callback); price: new contract module + provider + delivery channel into the exit computation; **no protected-surface modification**.
- **Variant C — separate Exit Engine / Position Management Layer**: a layer owning position reads that itself invokes computational blocks and feeds results into DecisionEngine as block_outputs (bypassing or parallel to `_execute_blocks`). Costs: new major architectural surface (EG-1 HE-P13); **two block-execution paths**; own freshness protocol (duplicates RiskContext anchoring); largest testing burden; provenance needs new records while AuditRecord v1 is closed (N-20); "who then executes stateful exit blocks?" overlap with `_execute_blocks`. Not recommended as the first step; remains an architecturally admissible later target.
- **Comparison matrix (HE-P14 §5.5)** and **recommendation (§5.6)** [SPEC]: **variant B as primary** — separate self-verifying immutable PositionContext built by a provider from pinned VPM state at the anchor event, delivered by a parallel channel without changing `BlockExecutionContext` v1; if the owner later ratifies entry-contract extension — variant A as the carrying shell (B inside A) in `block_contract_v2`. Choice = `OWNER_DECISION_REQUIRED` (OD-2b). Designable WITHOUT the decision: field composition (the TZ list), anchoring, sectional structure, sha256 contract, provider interface — as variants, not as approved.
- Task §4.1 additionally names a **B-in-A hybrid** — verified as the HE-P14 §5.6 fallback sentence above. [SPEC]

**HE-P15 §6.2 PositionContext normative contract (PROPOSAL until OD-2b)** [SPEC]: basis = variant B; data = PINNED N-1 state via PositionView/VPM (E-71/E-72/E-74); envelope ATD-2 (`position_context_version, context_id, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, state_version, position_state_sha256, has_position` + position section); freshness = OD-11 (PROPOSED, default (a): exact anchor equality). Field table (T3-parsed) with origin and classification per field — `position_id`, `position_side`, `entry_price`, `opened_event_anchor`, `opened_qty`, `accrued_entry_fee`, `stream_epoch`, `position_seq` (IMMUTABLE_OPEN_FACT); `remaining_qty`, `fees_paid_total`, `realized_pnl`, `status` (MUTABLE_POSITION_STATE); `has_position` (DERIVED); `bars_in_position` (CONDITIONAL — **FUTURE CONTRACT REQUIREMENT via §6.8 carrier, never from the event sequence; counting conventions = OD-3**); `entry_timestamp` (TBD — does not exist, `anchor.event_time=None` verbatim, OD-13); `previous_stop_level`/`previous_exit_events`/`partial_close_history` (TBD — no carrier; OD-5/OD-6/OD-7). Six contract rules (§6.2): read-only (no VPM mutation possible — frozen structures, writes only via VPM.apply E-74); FLAT/no-position = `has_position=false` + None fields (no zero substitution, E-71 precedent); anchor mismatch → INVALID_CONTEXT, no result (fail-closed; OD-11); values passed as-is, never rounded/recomputed; every envelope carries `position_context_version` + `position_state_sha256`; **Event Sequence ≠ Closed-Bar Progression (CORRECTION-01)** — `bars_in_position` NEVER computed as a sequence_number difference.

**ATD-2** [SPEC]: frozen structure per RiskContext precedent E-62; sha256 over canonical form; provider must build the envelope; block only reads.

**OD-11 (PROPOSED)** [SPEC]: freshness strictness — (a) exact equality of `(stream_epoch, state_version)` of the decision-assembly moment (recommended default, PROPOSAL), (b) "last pinned ≤ current" with delta recorded. Code situation: RiskContext anchors `(stream_epoch, state_version, state_sha256)` (E-62); blocks execute before the event commits, position is N-1 state.

**Roadmap anchors** [SPEC]: TC-1 = `PositionContext` (+provider), envelope ATD-2, depends on VPM read-only API (`position_view`, `PositionView`) and anchor E-77, canonical location "new `historical_engine` sibling or new package per Stage C wiring" (master roadmap §4.3); Stage C (§16.1): provider over PositionView/VPM read-only API, wiring as a NEW glue file outside protected files; stale-anchor → INVALID_CONTEXT; FLAT=None semantics; blocker OD-11 (PROPOSED default (a)).

### 5.2. Actual architecture investigation [FACT]

**Where position state exists today**: exclusively inside `VirtualPositionManager` — per-`runtime_instance_id` instances with slots and occurrences (`virtual_position/manager.py`; slots hold `VirtualPosition` frozen occurrences, `model.py:148-181`). VPM owns lifecycle and PnL: transitions happen only through `apply(signal, verdict, execution_price, ...)` (manager.py:594-618), the single write channel (E-73/E-74); realized PnL/fees are computed inside VPM transition records (`manager.py:1048-1092`).

**Which component may read position state**: public read-only accessors `position_view(rid)` (manager.py:1755-1782) and `portfolio_view(rid)` (:1784+) — both build frozen `PositionView`/`PortfolioView` snapshots (model.py:593-663, 666-700+). The composition root wraps these reads in `VpmPositionStateSource` with typed failures (`virtual_execution/composition.py:143-202`).

**Can a production computation block currently receive position information?** **No.** `BlockExecutionContext` has exactly 5 fields (blocks.py:61-69); `_execute_blocks` builds it from `(block_instance, role, params, event, state)` where `state` is the block's own H.3 state mapping (instance.py:613-620) — no VPM reference exists anywhere in the H.3 runtime import graph. The decision layer is position-blind by rule 5 of POLICY_V1_RULES (policy.py:136-147) and by import evidence (§3.4). [FACT]

**Can the proposed PositionContext be constructed without modifying protected files?** **Yes.** The complete provisioning pattern already exists in production code: `virtual_execution/composition.py:820-901` reads `position_view(rid)` BEFORE Risk Gate with fail-closed typed failures (`POSITION_VIEW_UNAVAILABLE` for None view :891-894; `POSITION_VIEW_INVALID` for wrong type/status :898-899+; `POSITION_VIEW_AMBIGUOUS` for >1 open slots, mirroring manager.py's fail on multi-slot :1769-1772 region; `POSITION_VIEW_STALE` for epoch mismatch :880-882), validates FLAT/OPEN invariants, and builds a self-verifying context through a glue-supplied factory (`_risk_context_factory`, virtual_integration.py:762-768, canonical sha256 computed over the fields). A PositionContextProvider is the same pattern pointed at the full PositionView field set, wired as a NEW glue module — the HE-P15 Stage C prescription. [FACT for the existing pattern; SPEC for the Stage C prescription]

**Can stale position state be detected?** Yes — three existing mechanisms: (1) composition-root epoch checks raising `POSITION_VIEW_STALE` (composition.py:880-882); (2) `evaluate_mark`/freshness machinery in views.py:80-123 (epoch mismatch, watermark comparison, MARK_STALE); (3) PortfolioView.freshness mapping (views.py:80-96, model.py:682) exposing `(stream_epoch, confirmed_watermark, applied_watermark, reset_version_anchor, reset_seen)`. [FACT]

**Can FLAT be represented as absence without confusing it with invalid context?** Yes — `PositionView` FLAT = confirmed absence with None fields enforced by the constructor (model.py:617-624: FLAT with non-None position_id/direction/qty/avg fails) and by `build_position_view` (views.py:50-60). Note the deliberate nuance [FACT]: the *transition-record* snapshot uses a different, ratified convention — `build_state_snapshot` returns zeros-when-confirmed for FLAT slots (`state_machine.py:114-130`, PD-10 ZERO_WHEN_CONFIRMED; `remaining_qty: 0.0` but `avg_entry_price: None`). The PositionContext contract follows the PositionView convention (absence ≠ zero), NOT the transition-snapshot convention — this distinction must be preserved in HE-P16 tests (§10).

**Can a context be bound to the exact event/position anchor?** Yes — `opened_event_anchor` exists on every occurrence with the exact composition `{event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time=None}` (state_machine.py:153-165, event_time verbatim None per V-9=B), carried into `PositionView.opened_event_anchor` (views.py:71). The proposed ATD-2 header anchors `(stream_epoch, state_version, position_state_sha256)` exactly as RiskContext does (context.py:328-343). [FACT for carriers; SPEC for the proposed header]

**Can a block accidentally receive mutable VPM state?** No — on three levels: (1) the channel does not exist today (5-field context); (2) the proposed provider hands out a NEW frozen envelope (deep-frozen dataclass), not a VPM reference; (3) `VirtualPosition`/`PositionView` are frozen dataclasses whose constructors reject inconsistent state, and `snapshot()`/`state_payload()` precedents show the deep-freeze discipline (instance.py:674-694, 790-794). [FACT]

**Does the channel create circular imports or hidden coupling?** No. Import directions verified (§3.4): the provider (new module) would import `virtual_position` (public API) — the same direction `virtual_execution` already uses; nothing in `virtual_position` imports the provider; the actual-subgraph acyclicity is algorithmically verified per run by T8 of the focused suite [FACT]; the proposal edges (position → provider → ExitBlock → adapter → DecisionInput) close an *inter-event data-flow loop* that HE-P15 §8.1 explicitly discloses (DATAFLOW-LOOP-DISCLOSURE) and breaks with the frozen-commit rule "in event N, read only state pinned strictly before N" (instance.py commit semantics E-13; provider reads N-1). [FACT + SPEC for the disclosure]

**H.2/H.3 contract surfaces involved** [FACT]: definition blocks bind exit rules to instances with family `position_management_exit` enforcement (strategy_definitions/validate.py:170-192); profiles deliver block params as dot-names `<instance_id>.<param>` grouped per block (instance.py:177-199), Stage-A-validated fail-closed (parameter_profiles/validate.py:100-125); the event side carries 5 normalized types with closed payload schemas (events.py:72-92) and BAR_CLOSED = exactly OHLCV.

**Test executors/fixtures precedent** [FACT]: `runtime_test_blocks` fixture catalog loaded by `VirtualIntegrationBuilder._load_fixture_catalog` (virtual_integration.py:707-721, allow_fixtures=True; working catalog NOT loaded); HE-P12 harness is the executable full-path precedent (E-B0).

### 5.3. Alternative comparison (normative A / B / C, plus the B-in-A hybrid)

| Dimension | A: block_contract_v2 | **B: separate immutable PositionContext (recommended)** | C: Exit Engine layer | B-in-A hybrid |
|---|---|---|---|---|
| Dependency direction | runtime → provider → VPM snapshot (interface-bound) | provider → VPM state; blocks depend only on the PositionContext type | ExitEngine → VPM, ExitEngine → blocks | as B, delivered through v2 field |
| Coupling to H.3 runtime | high — contract version + assembly + fixtures | none on the v1 contract; slip/parallel channel | replaces/parallels `_execute_blocks` | high (as A) |
| Coupling to VPM | indirect via provider | indirect via provider (read-only public API) | direct ownership/caching — new truth source, sync risk | indirect |
| Protected-file modifications | **YES** (block contract + runtime assembly + catalog version + fixtures) | **NO** | no direct edits, but a new execution path beside a protected contract | YES (as A) |
| Historical execution compatibility | full (built in same `_execute_blocks`) | full (provider reads pinned N-1 state) | requires embedding into HE-3/glue pipeline | full |
| Future streaming compatibility | full | full — same contract, live adapter (§6.7) | natural landing but dual path persists | full |
| Immutability | frozen v2 dataclass | frozen self-verifying envelope | layer-defined (flexible = weaker contract) | frozen |
| Stale-anchor protection | mandatory anchor in v2 | mandatory anchor in envelope (INVALID_CONTEXT) | own protocol needed | as B |
| Fail-closed behavior | whole-context-or-nothing (all-or-nothing validation) | sectional provided-semantics; INVALID_CONTEXT typed failure | layer-defined | as B |
| Testability | medium — all blocks + fixtures roll over | lower — v1 untouched, no fixture roll-over | highest — new layer + dual path | medium-high |
| Rollback | contract version rollback (costly) | delete new modules + unwire glue | remove layer (largest) | contract version rollback |
| Long-term maintenance | every block-entry change bumps v2 | sectional evolution without breaking v1 | two execution paths forever | maintenance of both |
| Matches approved RiskContext precedent | partially | **fully** | no | fully |

**New package vs new module in an existing package** (task §4.3 question) [PROPOSAL]: the contracts must be engine-independent (master roadmap §4.2 answer 7 explicitly lists "the future ExitResult/PositionContext/HistoricalContext contracts" as must-be-engine-independent) and shared by historical and future streaming runtimes (§6.7/§12). A **new top-level package** (e.g. `exit_contracts/` — exact name is an implementation decision) keeps all three TC-1/TC-2/TC-4 envelopes and their providers in one owner, importable by both runtimes, with zero imports added to any protected package; the provider's permitted dependency list is then exactly: H.2 validators (`canonical_sha256`, immutability), `virtual_position` public read API, and H.3 read-only identity types — and its forbidden list: anything from `decision_engine`, `signal_interpretation`, `risk_gate`, `virtual_execution`, broker/network modules. A module inside `historical_engine` would tie the shared contracts to the historical stage and complicate the Stage J streaming reuse. This is a technical [PROPOSAL], not ratified; the master roadmap TC-1 row explicitly allows either ("new `historical_engine` sibling or new package per Stage C wiring").

### 5.4. Required OD-2b deliverables

1. **Exact decision statement**: the owner selects the channel — A (block_contract_v2 extension) / B (separate immutable PositionContext, parallel channel) / C (Exit Engine layer) / B-in-A (hybrid). [OWNER DECISION REQUIRED]
2. Verified alternatives: §5.1/§5.3 (verbatim reconstruction from HE-P14 §5.2-5.6 + HE-P15 §6.2 + OD-2b card). [SPEC]
3. **Real source-level data-flow diagram** [FACT]:

```
CURRENT (production, verified):
  VPM slots/occurrences ──(writes: ONLY apply(), manager.py:594)── SIGNAL path
        │
        └─(reads: public position_view/portfolio_view :1755/1784)
              ├→ VpmPositionStateSource (composition.py:143-202)
              │    └→ RiskContext aggregates → RiskGate (EXIT: integrity-only)
              └→ nothing else. Blocks receive NO position data (E-01).
  Blocks → block_outputs → trace → DecisionInput → evaluator (bool-only)
        → DecisionResult → SignalInterpreter → RiskGate → VE (disabled)
        → VPM.apply → journals → glue → AuditLedger

PROPOSED (variant B, [SPEC/PROPOSAL]):
  VPM pinned N-1 state ─→ PositionContextProvider (NEW module)
        ├─ reads position_view(rid) / portfolio_view(rid) — public API only
        ├─ builds ATD-2 envelope (frozen, position_context_sha256,
        │   anchor {stream_epoch, state_version}; FLAT → has_position=false
        │   + None fields; anchor mismatch → INVALID_CONTEXT)
        └─ delivers via parallel channel to exit-block computation
            (wiring = NEW glue file; block v1 contract untouched)
  ExitBlock(context...) → ExitResult envelope → adapter → bool → evaluator
        (unchanged) → ... (rest identical to CURRENT)
```

4. **Current vs proposed object ownership map** [FACT/SPEC]:

| Object | Current owner | Proposed additional reader |
|---|---|---|
| VirtualPosition occurrences, slots, PnL | VPM (sole writer) | provider reads pinned N-1 snapshot only |
| PositionView/PortfolioView | VPM (producer), composition (reader) | PositionContextProvider (read-only) |
| BlockExecutionContext (5 fields) | RuntimeInstance._execute_blocks | unchanged under B |
| PositionContext envelope | — (does not exist) | provider (producer); ExitBlock (consumer); nobody mutates |
| DecisionInput.block_outputs | DecisionInputAdapter (from trace) | unchanged under B |
| DecisionResult | DecisionEngine (factory-only) | unchanged |

5. **Dependency graph for all alternatives**: §5.3 matrix rows 1-3 + HE-P14 §5.5; the proposal-edge dataflow loop disclosure is normative (HE-P15 §8.1) — no modular cycle exists or is introduced. [FACT + SPEC]
6. **Stale-context and anchor-integrity analysis**: stale detection precedents exist (POSITION_VIEW_STALE, freshness watermarks, §5.2); the envelope must fail closed on `(stream_epoch, state_version)` mismatch per OD-11 default (a) — exact equality — with variant (b) (bounded staleness + delta record) available if the owner ratifies OD-11 differently. The N-1 pinning rule is enforced structurally by the frozen commit (state is replaced only after full block success, instance.py:501-519). [FACT + SPEC]
7. **FLAT / OPEN / INVALID / MISSING behavior matrix** [FACT for carriers; PROPOSAL for the proposed rows]:

| Slot situation | PositionView today | Proposed PositionContext | ExitResult interaction (needs OD-2) |
|---|---|---|---|
| FLAT (confirmed absence) | status=FLAT, identity/qty/price fields None (enforced, model.py:617-624) | `has_position=false`, position section absent, envelope still valid + self-hashed | blocks needing position return NO_POSITION outcome; evaluation_status per §6.5 — bool semantics OD-2 |
| OPEN occurrence | full field set, frozen | full position section, values as-is (no rounding) | normal evaluation |
| >1 open slot | `position_view` raises PositionInputError (manager.py fail-closed; composition maps to POSITION_VIEW_AMBIGUOUS) | provider must propagate typed failure INVALID_CONTEXT (no selection invented) | INVALID_CONTEXT → no bool |
| Unknown rid / view None | POSITION_VIEW_UNAVAILABLE typed failure (composition.py:891-894) | INVALID_CONTEXT (or UNAVAILABLE typed failure — same family) | INVALID_CONTEXT → no bool |
| Epoch/version mismatch | POSITION_VIEW_STALE (composition.py:880-882) | INVALID_CONTEXT per OD-11(a) | INVALID_CONTEXT → no bool |
| Corrupt envelope (hash mismatch) | — (no such object today) | construction/reception fails closed (RiskContext precedent context.py:290-297) | INVALID_CONTEXT → no bool |

8. **Immutability and serialization requirements** [SPEC/PROPOSAL]: frozen dataclass; `position_context_version` field (ATD-8); `position_state_sha256` over canonical JSON of the envelope without the hash (ATD-9; canonical_sha256 H.2 primitive); JSON-safe values only (jsonable_copy discipline); no system time/randomness (V-9=B); FLAT = None never 0 (E-71); values passed as measured (§6.2 rule 4).
9. **Required unit and integration tests** — see Section 10 rows P-1..P-9.
10. **Protected-file impact map**: variant B — zero protected modifications; variant A — `strategy_runtime/blocks.py` + `instance.py` (protected H.3) + catalog entry version + fixture roll-over; variant C — no direct edits but a new execution path adjacent to protected contracts plus audit-surface questions (AuditRecord v1 closed, N-20). [FACT + SPEC]
11. **Recommended option**: **B** (with B-in-A reserved as the future carrying shell if the owner later ratifies block_contract_v2 for other reasons) — full RiskContext-precedent conformance, zero protected-surface cost, no dual execution path, cheapest tests, and the explicit recommendation of both accepted documents. [SPEC; not ratified here]
12. **Exact owner decision wording** — Section 12.2. [OWNER DECISION REQUIRED]

---

## 6. OD-10 deep analysis — stateful restore policies

### 6.1. Normative reconstruction

**OD-10 card (HE-P15 §5.1, lines 1943-1956)** [SPEC]:
- Status: `OWNER_DECISION_REQUIRED`.
- Question: the restore/migration policy of stateful-block state — behavior on `state_schema_version` mismatch; on profile change; on gaps after restore; on RESET between runs.
- Code situation: restore fail-closed with identity check (E-15); schema version without automigration (E-20); reset zeroes state and increments stream_epoch (E-16); composition invariants (E-22).
- **Alternatives (verbatim, complete)**: **(а) strict** — refuse on incompatible version (HE-P15 recommendation, precedent `StateVersionMismatch`); **(б) manual migration by a separate tool**; **(в) re-initialization with repeated warm-up**.
- Technical consequences: the choice determines operational behavior on contract-version changes.
- Impact: REQUIRED for atr_stop/trailing_stop/time_exit; NOT_REQUIRED for the four stateless blocks. Historical: replay restores from snapshot. Streaming: restart/resilience policies. VirtualPosition: block state never mixes with the position (identity binding §6.4). VirtualOrder/Fill/Audit: none. Tests: T5 (replay/restore/corruption), cross-position leakage.
- Blocking dependencies: the state format (ATD-5) is technically ready; the policy is the owner's.
- Work without decision: yes — format and tests; the policy (а/б/в) is the owner's.

**ATD-5 state document format** [SPEC]: `{state_schema_version, block_instance_id, scope:"runtime_instance", payload}` — mandatory binding to `block_instance_id`; payload is a trade-neutral block dictionary; restore through the existing snapshot/restore (E-14/E-15); incompatible version — refusal (precedent E-20).

**HE-P15 §6.4 Stateful Contract model** [SPEC] (PROPOSAL until OD-10): State Identity = key `block_instance_id` inside `RuntimeState.blocks` (E-21); the state document must carry `block_instance_id` and `state_schema_version` (ATD-5); foreign-state restore rejected by identity check (E-15: definition_hash/profile); State Version = document field, incompatible version → controlled refusal (StateVersionMismatch precedent, E-20), policy = OD-10 (strict default); Serialization = JSON-safe at every step (E-11), no system time/randomness (E-03); Restore = only through snapshot/restore_snapshot (E-14/E-15), stateful composition invariant (E-22); Event Identity = `(stream_epoch, sequence_number, event_id)` (ATD-10, E-12); Idempotency = duplicate events rejected before block execution (E-12), state unchanged; Replay = identical stream → identical states (prefix-replay precedent D2 HE-P12); Reset = RESET ends the stream (epoch+1), block states zeroed (E-16), accumulation (warm-up) repeats per OD-4; Corruption Handling = any violation → `StateIntegrityError`/`StateVersionMismatch`, controlled, never silent (E-13/E-22); **cross-position/strategy/instance leakage protection**: `instance_id` + `definition_hash`/profile identity in restore (E-15); state contains NO position identity — position arrives ONLY through PositionContext; cross-position leakage is structurally impossible (state knows no positions), T5 tests the format invariant. Who potentially needs state: atr_stop (variant-C accumulation per OD-4), trailing_stop (level carrier, M-3), **time_exit — potentially the FIRST stateful carrier of the family** (closed-bar counter per §6.8.3 variant 3, updated ONLY by accepted qualifying BAR_CLOSED — FUTURE CONTRACT REQUIREMENT; counting conventions OD-3; restore policy OD-10); initial_stop/fixed_target/break_even/partial_close are stateless by computational nature (break_even one-shot is a separate OD-6 question). Trading level-update rules are NOT defined (OD-4/OD-5).

**FR-1/FR-3/FR-4 interaction** [SPEC]: FR-1 = the closed-bar progression carrier (three variants §6.8.3; technical recommendation PROPOSAL = variant 3, a stateful counter updated only by accepted qualifying BAR_CLOSED; lands in Stage B/C/E, Stage G for time_exit); FR-3 = ExitState of exit blocks — the ATD-5 format, binding, isolation, migration — Stage E; **ExitState is explicitly NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT** (focused-suite test `test_t5_spec_exitstate_future_requirements_declared` pins this [FACT]); FR-4 = bar-level idempotency and dual-count prevention — Stage E/G. FR-2 (counting conventions) = OD-3, owner-controlled, NOT part of OD-10.

**CORRECTION-01 normative constraints relevant to OD-10** [SPEC]: §6.8.1 separates four concepts — event sequence (A, implemented E-12/E-C2), closed-bar progression (B, carrier NOT implemented — FUTURE), position entry anchor (C, event-anchor implemented E-77; bar interpretation OD-3), bars-in-position (D, FUTURE, never from the event sequence). §6.8.2 normative ban: the general runtime `sequence_number` must NOT be interpreted as a closed-bar counter in any of: time_exit, bar-duration computations, any bar-duration-dependent exit block, **restore-state logic and replay**, or any future bar-progression contract. §6.8.4: duplicate events must not double-count bar progression (event-level dedup implemented E-12; bar-level = FUTURE); replay gives identical progression (transaction + dedup implemented; bar-specific = FUTURE); recovery restores the same progression (RuntimeState restore mechanics implemented E-C3/E-C4; bar-specific = FUTURE). §6.8.6 control answer: non-bar events can advance event order but can never independently advance closed-bar progression.

**H.3 RuntimeState/snapshot specification facts** [FACT — verified at baseline]:
- `RUNTIME_STATE_SCHEMA_VERSION = "runtime_state_v2"`, `RUNTIME_SNAPSHOT_SCHEMA_VERSION = "runtime_snapshot_v2"` (state.py:101-102) — "несовместимые форматы не мигрируют автоматически" (incompatible formats do not auto-migrate).
- `RuntimeState` frozen dataclass fields (state.py:123-141): `state_version, events_processed, last_event, session_open, last_price, last_bar, block_states, processed_event_ids, event_stream_epoch`. **There is no bar counter field**; `last_bar` is exactly ONE bar (the last BAR_CLOSED payload); `events_processed` counts every accepted event of any of the five types.
- `payload()`/`state_sha256()` (state.py:145-176): canonical JSON, `runtime_instance_id` deliberately excluded (bit-identical state for identical Definition/Profile/events), `event_stream_epoch` included.
- `with_committed_event` (state.py:180-219): block updates deep-frozen into `blocks`; event appended to `processed_event_ids`.
- `with_reset` (state.py:221-234+): fresh state, `event_stream_epoch = new_stream_epoch`, cursor restarts at 1 inside the new stream.
- `integrity_check` invariants (state.py:318-351): last_event sequence == events_processed (continuous numbering from 1); block_states keys == exactly the stateful blocks (unknown instances rejected; **missing mandatory stateful state rejected**; stateless-with-state rejected); every block state is a Mapping; whole payload JSON-safe — violations are `StateIntegrityError`.
- `build_snapshot_envelope` (state.py:356-374): `{snapshot_schema_version, stage, identity, lifecycle_status, state, content_sha256}` — `content_sha256` covers identity+lifecycle_status+state; deep-frozen.
- `validate_snapshot_envelope` (state.py:431-527+): non-mapping → StateIntegrityError; **envelope `snapshot_schema_version` != runtime_snapshot_v2 → StateIntegrityError** (:449-455); `verify_document_stamp` failure (tamper/partial write) → PersistenceError → StateIntegrityError (:456-460); unknown/missing envelope or state keys → StateIntegrityError; lifecycle_status unknown → StateIntegrityError; **state `schema_version` != runtime_state_v2 → the distinct `StateVersionMismatch`** (:494-503) — "несовместимый формат состояния не восстанавливается автоматически"; per-field type/range checks (state_version ≥ 1, stream_epoch ≥ 1, events_processed ≥ 0, session_open bool, last_event strict sub-validation :387-428).
- `RuntimeInstance.restore_snapshot` (instance.py:688-754): target must be a prepared INITIALIZED instance (RESTORE_TARGET_STATUS; RESET → controlled refusal — initialize() would discard the restored state); snapshot lifecycle_status must be in SNAPSHOT_STATUSES_RESTORE_ALLOWED (INITIALIZED/ACTIVE/PAUSED; FAILED/COMPLETED terminal — restoring them would bypass a terminal decision; RESET/CREATED — nothing to restore); **identity payload equality enforced** — `identity_payload != self._identity.as_dict()` → `StateIntegrityError` covering runtime_instance_id, instrument_id, execution_run_id, definition_hash, profile identity (:738-744); `rebuild_state_from_payload` re-validates structure and stateful composition; restore NEVER changes lifecycle_status (owner must call start() explicitly); journal not cleared (append-only preserved).
- Event protocol (instance.py:440-471): stream_epoch membership; DuplicateEvent rejection BEFORE blocks (state unchanged); sequence continuity `== last + 1`; event_time monotonicity.
- RESET handling (instance.py:543-599): RESET_REQUESTED ends the old stream (`stream_epoch+1`), cursor restart, block states re-initialized from `initial_state` factories, lifecycle → RESET, trace record appended, journal preserved; events of the old epoch rejected afterward by the epoch check.
- Commit integrity failure → instance FAILED, previous state not replaced (instance.py:509-518).

**H7.6 durability relevance** [FACT, bounded]: `durable_persistence/` provides storage/recovery primitives (`durable_persistence/recovery/{ack_chain, replay, engine, metadata_bind, …}.py`, `durable_persistence/storage/{format_manifest, initialize, root, …}.py`); the envelope stamp verification (`verify_document_stamp` → PersistenceError → StateIntegrityError) is the mechanism that detects interrupted/partial persistence of a snapshot envelope. The H7.6 track has its own owner blockers (master roadmap OD-H1: B-1/B-2/B-3 + real-Windows validation) and stays OUT of OD-10's scope — OD-10 concerns the **policy**, and the runtime restore machinery is the only persistence boundary exit-block state uses (HE-P15 Stage E: "формат проходит существующие snapshot/restore без их изменения"). [SPEC for the boundary]

### 6.2. What production behavior proves vs what remains specification [FACT/SPEC separation]

| Claim | Status | Evidence |
|---|---|---|
| Snapshot envelope build/stamp/verify, tamper detection | PROVEN [FACT] | state.py:356-374, 431-460; focused tests `test_t5_production_snapshot_envelope_roundtrip_tamper_and_version_mismatch` |
| Envelope-version mismatch → StateIntegrityError; state-schema mismatch → StateVersionMismatch (no migration) | PROVEN [FACT] | state.py:449-455 vs :494-503 |
| Identity binding (instance/instrument/run/definition_hash/profile) | PROVEN [FACT] | instance.py:738-744, identity.py:92-130 |
| Restore target/lifecycle status restrictions | PROVEN [FACT] | instance.py:688-737 |
| Duplicate rejection before blocks | PROVEN [FACT] | instance.py:447-452 |
| RESET: epoch+1, cursor restart, state zeroed, journal kept | PROVEN [FACT] | instance.py:543-599, state.py:221-234 |
| Stateful composition invariants (missing/stateless-with-state) | PROVEN [FACT] | state.py:318-351 |
| Transactionality (failed block/event → state unchanged) | PROVEN [FACT] | instance.py:501-519, 601-670 |
| Replay determinism, prefix-replay | PROVEN [FACT] | E-12/E-49 mechanics; HE-P12 D2 precedent (committed record) |
| **Per-block `state_schema_version` field and per-block version policy** | SPEC ONLY (ATD-5 [SPEC]/[CONTRACT-SIM]) | ATD-5; T5 contract-simulation test |
| **ExitState of exit blocks** | NOT IMPLEMENTED — FUTURE REQUIREMENT | FR-3; `test_t5_spec_exitstate_future_requirements_declared` |
| **Closed-bar progression carrier + its restore semantics** | NOT IMPLEMENTED — FUTURE REQUIREMENT | FR-1; §6.8.3; no bar counter in RuntimeState [FACT] |
| **Restore policy (а/б/в) for exit-block documents** | OWNER DECISION REQUIRED | OD-10 card |

The runtime has **one** schema version for the whole instance state; exit-block documents (ATD-5) would carry their **own** `state_schema_version` validated by the new state-format library (not by `state.py`, which stays byte-identical) — the version-compatibility matrix below therefore has two layers. [FACT for the runtime layer; SPEC for the document layer]

### 6.3. Restore alternatives — full matrix

Alternatives (а) strict / (б) manual migration tool / (в) re-initialize with warm-up [SPEC], analyzed across the required situations. Distinguish the five possible outcomes: **Reject restore** (typed error, nothing loaded) / **Reset to initial state** (controlled re-init) / **Restore with compatible fields** (partial acceptance) / **Migrate state** (transform old→new) / **Continue with degraded state** (proceed with gaps). These are NOT interchangeable: the runtime's own precedent implements only outcomes 1 and 2 (reject via typed error; reset via RESET), and never 3/4/5. [FACT]

| Situation | (а) strict (recommended) | (б) manual migration tool | (в) re-init + warm-up |
|---|---|---|---|
| Missing state (stateful block absent from snapshot) | Reject restore — `StateIntegrityError` (runtime proven, state.py:330-335) | tool could inject — violates E-22 invariants unless it goes through the runtime API | re-init would pass integrity — but silently discards history |
| Empty state (`{}` initial) | Accept only for genuinely initial states (composition invariant decides) | n/a | accept |
| Unknown version (document `state_schema_version` unknown) | **Reject** — `StateVersionMismatch` (proven precedent at runtime layer) | migrate old→current | re-init |
| Older version | Reject (no auto-migration — runtime precedent) | migrate via tool (explicit, auditable, separate authorization) | re-init |
| Future version | Reject (same typed error) | tool refuses (cannot migrate forward) | re-init |
| Corrupt hash (stamp/content mismatch) | Reject — StateIntegrityError (proven) | reject (no basis for migration) | re-init (dangerous: corruption cause unexplored) |
| Wrong block identity (foreign instance_id) | Reject — composition invariant (proven) | n/a | re-init |
| Wrong block instance identity | Reject (E-22) | n/a | re-init |
| Wrong run identity | Reject — identity payload equality (proven, instance.py:738-744) | n/a | re-init |
| Wrong strategy/profile identity (definition_hash/profile) | Reject (proven) | n/a | re-init |
| Wrong instrument/position binding | Reject (instrument_id in identity payload, proven) — and the exit-block state document carries NO position identity at all (state knows no positions; §6.4) | n/a | re-init |
| Incomplete state (missing keys) | Reject (unknown/missing key checks, proven) | tool may complete ONLY with explicit schema knowledge | re-init |
| Unknown fields | Reject (proven at envelope layer; ATD-5 documents must adopt the same rule) | tool decides per schema | re-init |
| Additional fields | Reject (same) | tool decides | re-init |
| Duplicate state (same instance twice) | impossible structurally (blocks is a mapping keyed by instance_id) | n/a | n/a |
| Replay after restore | deterministic (protocol + pure executors, proven); bar-progression-specific replay = FUTURE REQUIREMENT | same | warm-up replays history per OD-4 |
| Repeated restore | Allowed into INITIALIZED-target semantics already proven (restore never mutates lifecycle); each restore re-validates fully | same | n/a |
| State leakage across instances | impossible (identity equality; runtime_instance_id excluded from state payload but present in envelope identity) | n/a | n/a |
| Migration behavior | none — explicit, out of runtime (policy б would add a separate tool + separate owner authorization) | the tool itself | re-init |
| Recovery after interrupted persistence | stamp verification rejects partial writes (proven); recovery = re-run owner action (ledger recover precedent PD-13 — owner-invoked) | tool could repair only with valid schema + explicit owner act | re-init |
| Deterministic replay after restore | yes (state_sha256 comparable; proven) | yes | warm-up determinism depends on OD-4 |

**Outcome mapping for the runtime TODAY** [FACT]: every one of the situations above lands on **Reject restore** (StateIntegrityError/StateVersionMismatch/InvalidLifecycleTransition) or on the **explicit RESET path** (epoch+1, full re-init, owner-visible). Outcome 3 (compatible-fields), 4 (migration) and 5 (degraded continuation) **do not exist** in the runtime. Alternative (а) extends exactly the proven behavior to the exit-block document layer; (б) introduces a NEW actor (migration tool) that must be separately authorized because it changes operational recovery semantics; (в) trades data loss for simplicity but silently discards accumulated state (contrary to the fail-closed "never silently discard" posture visible in GAP_DETECTED "не «додумывается»", manager.py:578-588, and the append-only journal preservation).

### 6.4. Closed-bar progression interaction (critical)

- **What OD-10 must decide NOW** [OWNER DECISION REQUIRED]: the restore/migration policy class (а/б/в) for the exit-block state documents (ATD-5), including the future FR-1 carrier document if variant 3 is chosen; behavior on RESET between runs (state zeroed, epoch+1 — proven runtime semantics; the document layer inherits it); identity binding requirements of the document (block_instance_id mandatory; scope "runtime_instance").
- **What OD-10 must NOT decide / must defer** [SPEC]: OD-3 counting conventions (entry bar, count start, max_bars boundary, session effects) — OD-10's carrier must SUPPORT any of them without mixing event/bar sequences (§6.8.5); the FR-1 carrier variant selection (1/2/3) is a technical PROPOSAL in the spec, confirmed per stage (B/C/E) — this report does not select it either (§13); OD-4 warm-up semantics; OD-5 level-update rules.
- **Restore must never use the event sequence as a bar counter** — §6.8.2 explicitly includes "логики восстановления состояния и replay" in the ban. A restored bar-progression counter must be validated as a counter value, not recomputed from sequence numbers. [SPEC — normative]
- Duplicate BAR_CLOSED after restore: event-level dedup is proven (processed_event_ids + DuplicateEvent, instance.py:447-452); bar-level non-double-count is FR-4 — FUTURE REQUIREMENT, to be implemented and tested in Stage E/G. [FACT + FUTURE REQUIREMENT]
- Restart/recovery: runtime restore mechanics proven (E-C3/E-C4); bar-specific recovery equivalence = FUTURE REQUIREMENT (§6.8.4 last row). [FACT + FUTURE REQUIREMENT]

### 6.5. Required OD-10 deliverables

1. **Exact decision statement**: the owner selects the restore policy class (а strict / б manual migration tool / в re-init + warm-up) for exit-block state documents, and confirms the RESET-between-runs semantics (state zeroed, epoch+1 — the proven runtime behavior) and the identity-binding requirements. [OWNER DECISION REQUIRED]
2. Verified alternatives: §6.1/§6.3 (verbatim from the OD-10 card). [SPEC]
3. **Actual production-state evidence**: §6.1 (H.3 facts) + §6.2 (proven-vs-spec table). [FACT]
4. **Proposed Exit Family state lifecycle** (PROPOSAL — ATD-5 concretized):

```
initial_state() factory → JSON-safe, validated at registration (blocks.py:102-116)
  → updated per event via next_state (transactional, JSON-safe, instance.py:649-662)
  → committed into RuntimeState.blocks[instance_id] (deep-frozen, state.py:197-199)
  → snapshot: travels INSIDE RuntimeState payload → envelope stamp (E-C3)
  → restore: validated by envelope (E-C4) + identity (E-15) + composition (E-22)
  → document-level checks (NEW, exit-block library, not state.py):
      state_schema_version ∈ supported set (per policy а/б/в)
      block_instance_id == target instance
      scope == "runtime_instance"
      payload shape per block's declared state schema
  → RESET: document discarded, factory re-run, epoch+1 (proven)
```

5. **Restore decision table**: §6.3 (21 situations × 3 alternatives). 6. **Version compatibility matrix**: two layers — runtime `runtime_state_v2` (single; mismatch → StateVersionMismatch, proven) and per-block document version (proposed: supported = current only under (а); older = tool-migrated under (б); any mismatch = re-init under (в)); forward versions rejected in all alternatives. [FACT for the runtime layer; PROPOSAL for the document layer]
7. **Corruption and identity failure matrix**: §6.3 rows (corrupt hash, wrong block/instance/run/strategy/profile/instrument) — all Reject under every alternative except (в) which re-inits; stamp/identity mechanisms proven. [FACT + SPEC]
8. **Restart/replay matrix**:

| Scenario | Behavior | Status |
|---|---|---|
| Snapshot → restore into prepared instance → start() | full state restored; identity/versions validated; lifecycle unchanged | PROVEN [FACT] |
| Restore with mismatched identity | StateIntegrityError | PROVEN [FACT] |
| Restore with old runtime schema | StateVersionMismatch | PROVEN [FACT] |
| Replay identical stream after restore | identical states (state_sha256 comparable) | PROVEN [FACT] |
| Prefix-replay (shorter stream) | precedent D2 HE-P12 | committed record [FACT] |
| Duplicate event after restore | DuplicateEvent before blocks | PROVEN [FACT] |
| RESET between runs | epoch+1; block states re-initialized; journal preserved | PROVEN [FACT] |
| Bar-progression counter across restore/replay | must equal pre-restore value; never recomputed from event sequence | FUTURE REQUIREMENT (FR-1/FR-4) [SPEC] |

9. **State leakage prevention design** [FACT + SPEC]: identity equality at restore (proven); blocks-keyed-by-instance_id mapping (proven); exit-block state contains no position identity — position arrives only via PositionContext (§6.4 [SPEC]); document binding `block_instance_id` + scope (ATD-5 [SPEC]); cross-instance isolation by construction (one RuntimeState per instance; bit-identical payload for identical inputs, state.py:145-154).
10. **FR-1/FR-3/FR-4 interaction**: §6.4 (what OD-10 decides now vs defers). 11. **Required tests** — Section 10 rows S-1..S-12. 12. **Protected-file impact map**: the state-format library is a NEW module; `strategy_runtime/state.py`/`instance.py`/`blocks.py` remain byte-identical (HE-P15 Stage E: "НЕ меняет state.py"); no protected modification under any OD-10 alternative. [FACT + SPEC]
13. **Recommended option**: **(а) strict** — it is the only alternative that (a) extends the already-proven runtime behavior with zero new mechanisms, (b) matches the "never silently discard/never silently migrate" fail-closed posture of every accepted layer, (c) keeps HE-P16 Stage E free of a migration-tool surface (which would itself need owner authorization), and (d) is the HE-P15 recommendation. (б) is viable later as a separate, explicitly authorized tool if operational needs appear; (в) loses accumulated state silently and contradicts the GAP_DETECTED posture. [SPEC for the recommendation; not ratified here]
14. **Exact owner decision wording** — Section 12.3. [OWNER DECISION REQUIRED]

---

## 7. Cross-decision compatibility analysis (OD-2 × OD-2b × OD-10)

### 7.1. Does one decision change the question of another?

| Question | Answer | Basis |
|---|---|---|
| Does OD-2 change the required shape or identity of PositionContext? | **No.** The ATD-2 envelope is independent of the ExitResult form. The only interaction is semantic: the `NO_POSITION` handling of exit blocks (what a block outputs when `has_position=false`) is expressed as an ExitResult status — the OD-2b card explicitly names OD-2 as its blocking dependency ("статус no-position в ExitResult"). | OD-2b card [SPEC]; ATD-2 [SPEC] |
| Does OD-2b affect ExitResult provenance or adapter behavior? | **No.** The adapter consumes ExitResults; PositionContext is a separate input channel. Indirect interaction only: `INVALID_CONTEXT` results (anchor mismatch) can only exist if OD-2b delivers an anchorable context — i.e. OD-2b-B enables the INVALID_CONTEXT status path; without OD-2b that status has no trigger. | §6.5 status table [SPEC]; §5.2 [FACT] |
| Does OD-10 require PositionContext identity or event identity in the state envelope? | **No** — the ATD-5 state document binds to `block_instance_id` + `state_schema_version` + scope only; **state contains no position identity** (leakage prevention is structural). Event identity (`stream_epoch, sequence_number, event_id`) appears in the ExitResult event_binding (OD-2), not in the state document. | ATD-5 [SPEC]; §6.4 [SPEC]; §6.5 [FACT for no-bar-counter] |
| Can all three be implemented independently after ratification? | **Yes, with one sequencing constraint**: Stage B builds all three envelope formats first (TC-1/TC-3/TC-4 modules); providers (Stage C) and the adapter wiring (Stage F) are separate later stages. The three contract modules themselves do not import each other (they share only the H.2 hash/immutability primitives). | HE-P15 §14 Stage B/C/F [SPEC]; master roadmap §16.2 [SPEC] |
| Should a common identity/version/error model be shared? | **Yes** — already normatively shared: every envelope carries `*_version` + canonical sha256 (ATD-8/ATD-9); failure classes reuse the typed-error precedents (`StateVersionMismatch`/`StateIntegrityError` shape, ATD-7 taxonomy: TECHNICAL / DATA_INSUFFICIENT / SEMANTIC_OWNER). This is sharing of **conventions**, not of a code base. | ATD-8/ATD-9/ATD-7 [SPEC] |
| Does a shared base contract create unnecessary coupling? | **No, if it is convention-level only** (hash primitive + version-gate helper + error classes). A shared *base class* for the three envelopes is [NOT RECOMMENDED] by this report [PROPOSAL]: the three envelopes have different validation lifecycles (context built per event; result built per block execution; state document built per stateful event) and a common base would couple their evolution. Keep them as three independent frozen dataclasses with a shared helper module. | [PROPOSAL] |
| Which decision constrains another? | OD-2's `trading_outcome` vocabulary must include the no-position and insufficient-data outcomes that OD-2b's FLAT/INVALID paths produce (they already do: INVALID_CONTEXT/INSUFFICIENT_DATA are §6.5 statuses). OD-2b-B's provider needs the anchor fields that exist regardless of OD-2. OD-10's policy must cover the FR-1 carrier **if** the Stage B/C/E scope confirms variant 3 — a scope question, not an OD-2/OD-2b question. | §4/§5/§6 [SPEC] |
| Which must be finalized first? | **OD-2 first** (its status/outcome vocabulary is referenced by the other two), then OD-2b and OD-10 in either order. In practice Stage A ratifies all three together (HE-P15 Stage A: "подписаны OD-2, OD-2b, OD-10"). | HE-P15 §14 Stage A [SPEC] |
| Which choices can remain implementation details? | Module/package names; the exact wiring point of the adapter and provider (new glue files); internal dataclass layout (as long as the normative field sets and guarantees hold); the hash helper's location. | [PROPOSAL] |
| Which choices are true owner-controlled trading semantics? | OD-2: which outcomes fire; interpretation of level/share. OD-2b: the channel decision itself is **architectural**, not trading — but it is owner-owned because it defines a new architectural surface (HE-P14/HE-P15 classification). OD-10: the operational resilience policy. NOT owner-controlled: envelope formats (ATD-2/5/6), error taxonomy (ATD-7), versioning rules (ATD-8), provenance rules (ATD-9) — already decided as ATDs. | HE-P15 §5.1/§5.3 [SPEC] |

### 7.2. Compatibility matrix of the meaningful combinations

Rows = OD-2 alternatives; columns = OD-2b alternatives; cell suffix = OD-10 alternatives (all compatible with every OD-2×OD-2b pair — restore policy is orthogonal). Coherence notes mark interactions.

| OD-2 \ OD-2b | A: block_contract_v2 | **B: separate PositionContext (rec.)** | C: Exit Engine | B-in-A |
|---|---|---|---|---|
| **B: envelope + adapter (rec.)** | coherent; protected cost of A remains; adapter unchanged | **fully coherent — zero protected cost; recommended pair** | coherent but dual execution path (C cost) + adapter; not recommended | coherent; A cost |
| A: bool directly | incoherent with catalog decl semantics (needs bool catalog entries — becomes C-notation); **not recommended in any cell** | same | same | same |
| C: versioned contract + DE integration | coherent; largest protected change (two surfaces) | coherent; DE surface change still required | coherent; maximum surface change | coherent |

OD-10 (а/б/в) × any cell: **all compatible**; only consequences differ (§6.3). The minimum coherent, protected-surface-free, recommendation-aligned set is **OD-2 = B, OD-2b = B, OD-10 = а**. [PROPOSAL for the "recommended pair/triple" framing — the individual recommendations are SPEC]

### 7.3. Minimum complete decision set for HE-P16 Stage B

Exactly **OD-2 + OD-2b + OD-10** (ratified in Stage A) unblocks Stage B (TC-1/TC-3/TC-4 contract modules + unit tests). Everything else is stage-local: OD-1 (IntrabarPolicy — Stage F default BLOCKED_EVALUATION works without it), OD-3 (values/conventions — Stage G), OD-4/5/6/7 (Stage D/H), OD-8 (scope), OD-9 (execution — separate act), OD-11/12/13 (PROPOSED defaults). [SPEC — HE-P15 §13/§14/§15; master roadmap §16]

---

## 8. HE-P16 implementation readiness blueprint (PROPOSAL — not an implementation)

### 8.1. Layer classification of every blueprint item

- **A. Directly mandated by accepted normative specifications** (must be implemented as specified): envelope field sets and guarantees (ATD-2/ATD-4/ATD-5/ATD-6); fail-closed validation; absence ≠ zero; JSON-safety; sha256 self-verification; event binding composition; §6.8.2 ban; version gates; OD-2/OD-2b/OD-10 ratified rules once given.
- **B. Technical recommendations (PROPOSAL, revisable)**: package layout; helper module placement; test naming; wiring-file locations; adapter/provider internal design.
- **C. Owner decisions**: the three ODs of this report; later ODs per stage.
- **D. Deferred to later stages**: providers' runtime wiring (Stage C), historical-context provisioning (Stage D), carrier+FR-4 guarantees (Stage E), adapter wiring (Stage F), block executors (Stage G/H), integration (Stage I), streaming (Stage J).

### 8.2. Proposed module/package layout [PROPOSAL]

```
exit_contracts/                          # NEW top-level package (name = implementation decision)
  __init__.py                            # public API only: the three envelopes + errors
  versioning.py                          # supported-version gates (ATD-8) + typed errors
  position_context.py                    # TC-1 envelope (ATD-2)
  historical_context.py                  # TC-2 envelope (ATD-4) — Stage B format only
  state_document.py                      # TC-3 document format library (ATD-5) — no strategy_runtime import
  exit_result.py                         # TC-4 envelope (ATD-6)
  exit_result_adapter.py                 # adapter scaffolding; OD-2 rules injected as document-constants
  providers/
    position_context_provider.py         # Stage C: reads VPM public API only
    historical_context_provider.py       # Stage D
# wiring (Stage C/F): NEW glue modules OUTSIDE protected packages
# (pattern precedent: historical_engine/virtual_integration.py glue functions)
# unit tests: exit_contracts/tests/ (new; existing test files untouched)
```

Rationale: engine-independence requirement (master roadmap §4.2-7 [SPEC]); TC-1 canonical location allows "new historical_engine sibling or new package" [SPEC]; permitted dependencies of `position_context_provider`: H.2 validators (canonical_sha256, immutability), `virtual_position` public API, H.3 identity types; **forbidden**: decision_engine, signal_interpretation, risk_gate, virtual_execution, candidate/*, broker/network modules; circular-import risk: none (verified import directions §3.4; T8 runs per regression). If the owner prefers, all modules may live in one package — the guarantee-relevant boundary is "no protected-package import and no protected-package modification".

### 8.3. Public APIs and identity rules [SPEC field sets; PROPOSAL signatures]

| Contract | Normative field set (must) | Identity rule (must) |
|---|---|---|
| `PositionContext` (ATD-2, §6.2) | header `{position_context_version, context_id, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, state_version, position_state_sha256, has_position}` + position section (field table §6.2, incl. CONDITIONAL `bars_in_position` ONLY via the FR-1 carrier; TBD fields remain absent, never invented) | `position_state_sha256` = canonical sha256 of the envelope without the hash; anchor `(stream_epoch, state_version)`; mismatch → INVALID_CONTEXT |
| `HistoricalContext` (ATD-4, §6.3) | oldest→newest closed bars `{open,high,low,close,volume,sequence_number,event_time}`; relative-offset access; invariant sequence ≤ current; current event NOT duplicated in the series | deterministic rebuild from identical stream; `historical_context_sha256` |
| State document (ATD-5, §6.4) | `{state_schema_version, block_instance_id, scope:"runtime_instance", payload}` | binding to block instance; version gate per ratified OD-10 policy |
| `ExitResult` (ATD-6, §6.5) | `{exit_result_version, block_instance_id, event_binding{event_id, sequence_number, stream_epoch, state_version_after}, evaluation_status, trading_outcome (EVALUATED only), payload, exit_result_sha256}` | `exit_result_sha256`; event binding = order/causality, NEVER a bar count |

All envelopes: frozen dataclasses; JSON-safe; constructed through validating factories (fail-closed — a partially-valid envelope does not exist; `DecisionResult`/`RiskContext`/`RuntimeEvent` precedents). [FACT for the precedents; SPEC for the field sets]

### 8.4. Validation boundaries, versioning, serialization, fail-closed behavior [SPEC]

- Validation at construction (class A structural) and at reception (class B freshness/binding) — the RiskContext two-class pattern (context.py docstring :322-326).
- Versioning: schema-version constant per envelope (`position_context_v1`, `historical_context_v1`, `state_document_v1`-per-block, `exit_result_v1`); unsupported version → controlled typed failure; material changes = new version (ATD-8); in-place edits forbidden.
- Serialization: canonical JSON everywhere (`canonical_sha256` primitive, H.2); no system time/randomness; `jsonable_copy` at every boundary.
- Fail-closed: absence is a typed status, never zero (roadmap §4.3 policy row); every non-EVALUATED ExitResult → no bool → existing INDETERMINATE paths; provider failures → INVALID_CONTEXT; state-version failures → StateVersionMismatch-family typed errors.

### 8.5. Error taxonomy [SPEC — ATD-7]

TECHNICAL (contract violation → exception/journal, state unchanged — e.g. malformed envelope), DATA_INSUFFICIENT (→ non-signal, INSUFFICIENT_DATA/INSUFFICIENT_HISTORY statuses, E-47 path), SEMANTIC_OWNER (→ BLOCKED_EVALUATION). Proposed concrete classes (PROPOSAL): `ExitContractError` base + `PositionContextInvalidError`, `HistoricalContextInsufficientError`, `StateDocumentVersionError`, `StateDocumentIdentityError`, `ExitResultInvalidError` — named so tests can pin them.

### 8.6. Dependency DAG [PROPOSAL on top of SPEC DAG]

```
H.2 validators (canonical_sha256, immutability)  [existing, protected, read-only import]
        │
exit_contracts/{versioning, envelopes}           [NEW]
        │                    │
providers (Stage C/D)      exit_result_adapter (Stage F scaffolding; wiring glue)
        │                    │
virtual_position public API (read-only)     DecisionInput boundary (wiring glue)
        │
H.3 runtime / decision pipeline  — UNCHANGED (protected)
```

Actual-subgraph acyclic (T8 verifies per run [FACT]); proposal edges disclosed per DATAFLOW-LOOP-DISCLOSURE [SPEC].

### 8.7. Test maps, protected-file manifest strategy, rollback, exit criteria

- **Unit-test map** (Stage B): per-envelope frozen-immutability, sha256 round-trip + tamper rejection, version gates, FLAT=None, JSON-safety, unknown-field rejection, event-binding composition, §6.8.2-ban assertions in spec text. Rows C-1..C-10 in Section 10.
- **Integration-test map** (Stage C/D/E/F): stale anchor → INVALID_CONTEXT; INSUFFICIENT_HISTORY; restore round-trip through the real snapshot/restore; adapter-on-real-evaluator matrix; full-path HE-P12-style harness with zero orders.
- **Regression-test map**: full per-package protocol via the T-0 runner pattern (all 12 packages green per stage); protected-file SHA-256 manifest unchanged (HE-P15 §12 method).
- **Protected-file manifest strategy**: SHA-256 manifest of all tracked files before/after each stage; any protected diff = stop + separate owner authorization (HE-P15 §14 rule).
- **Rollback**: delete new modules/package (nothing references them — Stage B entry state verified: zero imports of exit contracts exist today).
- **Stage B exit criteria (= Gate A2, master roadmap §16.0-16.1)**: TC-1..TC-4 modules exist with unit tests green; frozen+sha256 self-verification verified; absence ≠ zero verified; fail-closed validation verified; JSON-safe verified; full per-package regression green; protected-file hashes unchanged; spec↔code traceability extended (T2-style: every normative claim maps to a module/test). Verification **follows** implementation. [SPEC]
- **Spec-to-code traceability plan**: extend the focused-suite T2 pattern to the new contracts — a machine-readable mapping (spec section → module/class/test) asserted by a dedicated test, so drift fails CI-style at every regression run. [PROPOSAL]

---

## 9. Security and failure-mode audit

Per-failure: trigger → affected component → consequence → required prevention → required detection → required test → severity → **already prevented by current code (C) or only by the future contract (F)**. All current-code claims verified at baseline. [FACT for C items; SPEC/PROPOSAL for F items]

| # | Failure | Trigger | Component | Consequence | Prevention | Detection | Test | Severity | C/F |
|---|---|---|---|---|---|---|---|---|---|
| S-1 | Lookahead/context leakage (position of event N used in computation N) | provider reads post-commit state | PositionContextProvider | exit decisions based on future state | frozen-commit rule: read only N-1 pinned state (E-13 transaction; provider reads before commit) | parity/stale tests; trace comparison | stale-anchor + parity matrix | HIGH | F (carrier absent today; rule proven E-13) |
| S-2 | Stale position context | anchor mismatch (epoch/version) | PositionContextProvider / blocks | evaluation on outdated position | INVALID_CONTEXT fail-closed; OD-11(a) exact equality | typed error + trace | P-6 stale matrix | HIGH | F (detection precedents exist: POSITION_VIEW_STALE [C], envelope rule [F]) |
| S-3 | Mutable state leakage (block mutates VPM) | shared references instead of snapshots | blocks/provider | position corruption outside VPM | frozen envelopes; VPM sole write channel (E-73/E-74); deep-freeze discipline | frozen-type tests (TypeError on write) | T3-class frozen tests | HIGH | C (channel absent; frozen classes proven) |
| S-4 | Cross-instance contamination | foreign snapshot restored | RuntimeInstance.restore | state of another strategy/run executed | identity payload equality (instance.py:738-744) | StateIntegrityError | S-5 identity matrix | HIGH | C |
| S-5 | Cross-run contamination | execution_run_id mismatch | restore / RunIdentity | mixing runs in audit | identity equality incl. execution_run_id (proven); RunIdentity 12-field (glue :779-795) | StateIntegrityError | S-5 | HIGH | C |
| S-6 | Version confusion | unknown/old envelope or document version | envelope validators | silent schema drift | version gates; envelope version → StateIntegrityError; state schema → StateVersionMismatch (proven) | typed errors | S-2/S-3 | MEDIUM | C (runtime layer) / F (document layer) |
| S-7 | Hash mismatch | tamper/partial write | stamp verification | undetected corruption | content_sha256 stamp (E-C3/E-C4) | StateIntegrityError | tamper test (exists, focused suite) | HIGH | C |
| S-8 | Partial restore | interrupted persistence | validate_snapshot_envelope | half-loaded state | stamp covers whole envelope; non-mapping/missing-key rejection (proven) | StateIntegrityError | S-7 | MEDIUM | C |
| S-9 | Duplicate event processing | re-delivery | instance event protocol | double state advance | DuplicateEvent before blocks (proven) | typed error | S-4 | MEDIUM | C |
| S-10 | Replayed closed bars double-counting bar counter | duplicate BAR_CLOSED after restore | FR-1 carrier (future) | premature time_exit | bar-level idempotency (FR-4) | carrier tests | B-7 matrix rows | HIGH | F |
| S-11 | Non-bar event advancing bar counter | MARKET_DATA_UPDATE/SESSION_* treated as bars | FR-1 carrier (future) | inflated bar count | §6.8.2 normative ban; carrier increments ONLY on qualifying BAR_CLOSED | carrier unit tests | T4-class + B-7 matrix | HIGH | F (ban normative [SPEC]; event taxonomy proven [FACT]) |
| S-12 | Missing treated as zero | absent value coerced to 0/False | provider/envelope | silent wrong evaluation | absence ≠ zero everywhere (PositionView FLAT=None proven; envelope statuses; evaluator VALUE_MISSING path proven) | constructor/envelope tests | P-4/S-8 | HIGH | C (precedents) / F (new envelopes) |
| S-13 | False treated as not-evaluated (or vice versa) | adapter conflates determinate False with missing | ExitResultAdapter | lost INDETERMINATE semantics → wrong EXIT_REJECTED | bool-mapping table: statuses never produce False; only determinate evaluation does | adapter matrix | R-1..R-8 | HIGH | F |
| S-14 | Invalid payload silently accepted | non-conforming envelope consumed | envelope factories | corrupted provenance | fail-closed construction (precedents proven) | construction errors | C-1..C-10 | MEDIUM | F |
| S-15 | Unrecognized fields silently ignored | extra keys in envelope/document | factories | schema drift invisible | unknown-key rejection (precedents proven at runtime/ledger layers) | construction errors | C-x | MEDIUM | F (new envelopes adopt the rule) |
| S-16 | Incorrect adapter mapping | undeclared outcome→True rule | ExitResultAdapter | spurious exit signal | rules ONLY as ratified document-constants (E-53 precedent); PROTECTIVE_LEVEL_UPDATED never True (normative) | adapter matrix vs table | R-1..R-8 | HIGH | F |
| S-17 | Dependency on broker/network modules | accidental import | any exit-family module | execution-enablement risk, safety-constraint breach | T7 AST scan of HE surface incl. banned namespaces `tinkoff/tinkoff_client/t_tech/grpc` + network list (test-pinned, evidence-based, candidate/ excluded by design) | AST scan per regression | T7 (exists; extend scan list if the new package is added — test change, owner-visible) | HIGH | C for existing surface; F: add new package to AST_SCAN_PACKAGES (test edit) |
| S-18 | Path that could create/enable real execution | any | whole chain | live orders | EXECUTION_DISABLED=True stage constant (proven); execution_enabled=False default (proven); VirtualRunConfig has no field (proven); runner refuses enabled integration (proven); OD-9 separate authorization | T7 production tests (exist) | T7 + zero-order harness rows | CRITICAL | C |

**Audit conclusion**: every execution-path hazard is already structurally closed by proven mechanisms (S-18 CRITICAL row); every new-contract hazard (S-1..S-16) has a proven precedent for its prevention pattern, and none of the three OD alternatives weakens any of them — variant OD-2-B/OD-2b-B/OD-10-(а) preserve every fail-closed property; variants A/C of OD-2b and (в) of OD-10 introduce the noted extra risks (fixture roll-over surface; silent state loss). [FACT + SPEC]

---

## 10. Test evidence and test design

### 10.1. Evidence classification for this task (task §9 discipline)

- **Executed by this task (read-only, baseline `7ee5394`)**: the focused HE-P15 suite — 41/41 passed (§3.5). That is the ONLY execution performed.
- **Existing tests inspected, not executed**: `decision_engine/tests` (180 collected per spec §11 record), `Samsung_V4_STAGE_H3/.../tests` (150), `virtual_position/tests` (207), `virtual_execution/tests` (312), `risk_gate/tests` (93), `signal_interpretation/tests` (53), `audit_ledger/tests` (145), `execution_audit_glue/tests` (54), `decision_stream/tests` (62), `runtime_orchestration/tests` (85), `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` (159+1 skipped), `historical_engine/tests` total 553 (incl. the focused 41).
- **Results recorded by prior commits**: spec §9.2 (41 passed at CORRECTION-01 baseline `83ae9fa`); spec §11 (2053 total at `83ae9fa`); master roadmap §2.5.8 (35 passed at `83ae9fa` for the pre-CORRECTION-01 suite; 41 re-executed at `aa954a5` by the correction task). No count is transferred across commits.
- **New tests proposed for HE-P16**: §10.3 — never to be labeled as production proof while they test future contracts; levels mirror the spec's [PRODUCTION]/[SOURCE-STATIC]/[SPEC]/[CONTRACT-SIM]/[FUTURE-REQUIRED] discipline. [FACT for the discipline; PROPOSAL for the new tests]

### 10.2. Disputed-fact verification (what the focused run verified for THIS report)

The single executed run re-proved at `7ee5394`: evaluator bool semantics on the REAL evaluator (T6 production tests), real `RuntimeEvent` payload strictness (T4 production), real `RuntimeState`/envelope roundtrip/tamper/version (T5 production), real execution-boundary constants (T7 production), spec integrity of all OD cards/impact matrix/block cards (T1/T9), evidence-registry path/line validity (T2), DAG acyclicity claims (T8), regression-target existence (T10). [FACT]

### 10.3. Proposed HE-P16 test matrix (all NON-TRADING TEST FIXTURE) [PROPOSAL]

**Contract-layer unit tests (Stage B):**

| Proposed name | Contract | Input fixture | Expected output | Failure condition | Type | Tests |
|---|---|---|---|---|---|---|
| C-1 `test_position_context_envelope_roundtrip_and_tamper` | PositionContext | minimal OPEN-context mapping | envelope built; sha256 verified; tamper → error | any field mutation passes | unit | future contract |
| C-2 `test_position_context_flat_has_no_zero_substitution` | PositionContext | FLAT view | `has_position=false`, section fields None | any zero appears | unit | future contract |
| C-3 `test_position_context_unknown_field_rejected` | PositionContext | extra key | construction error | silent acceptance | unit | future contract |
| C-4 `test_position_context_version_gate` | PositionContext | wrong `position_context_version` | typed version error | acceptance | unit | future contract |
| C-5 `test_exit_result_envelope_status_vocabulary` | ExitResult | all six statuses | EVALUATED-only trading_outcome; others reject outcome presence | outcome present at non-EVALUATED | unit | future contract |
| C-6 `test_exit_result_sha256_self_verification` | ExitResult | canonical envelope | hash verified; tamper rejected | mismatch accepted | unit | future contract |
| C-7 `test_exit_result_event_binding_composition` | ExitResult | event quadruple | binding matches exactly; missing member rejected | partial binding | unit | future contract |
| C-8 `test_state_document_identity_binding` | State document | foreign instance_id | rejection | acceptance | unit | future contract |
| C-9 `test_state_document_version_gate_strict` | State document | unknown/older version | rejection per ratified OD-10 policy | migration/re-init without policy | unit | future contract |
| C-10 `test_historical_context_sequence_invariant` | HistoricalContext | element with sequence > current | rejection (lookahead) | acceptance | unit | future contract |

**Contract-simulation tests (Stage B, explicitly NOT production proof):**

| Proposed name | Contract | Fixture | Expected | Type |
|---|---|---|---|---|
| CS-1 `test_bar_progression_carrier_contract_simulation` | FR-1 carrier (variant-3 shape) | 8-step mixed-event deterministic scenario | counter advances ONLY on qualifying BAR_CLOSED; duplicate BAR_CLOSED counts once; non-bar events never count | contract-simulation |
| CS-2 `test_state_document_lifecycle_simulation` | ATD-5 | init→update→snapshot→restore→reset | document survives round-trip; RESET discards; version policy honored per OD-10 | contract-simulation |

**Adapter tests (Stage F, on the REAL evaluator):**

| Proposed name | Contract | Fixture | Expected | Failure condition | Type |
|---|---|---|---|---|---|
| R-1 `test_adapter_full_candidate_true_fires_real_evaluator` | OD-2 rule table | EVALUATED/EXIT_CANDIDATE_FULL under ratified rule | bool True → FIRED | no fire | integration (production evaluator) |
| R-2 `test_adapter_no_exit_false_is_determinate` | OD-2 | EVALUATED/NO_EXIT | False → NOT_FIRED when all rules False | INDETERMINATE | integration |
| R-3 `test_adapter_protective_update_never_true` | §6.5 normative | PROTECTIVE_LEVEL_UPDATED | no True | True | integration |
| R-4 `test_adapter_insufficient_data_no_bool` | §6.5 | INSUFFICIENT_DATA | no value → EXIT_VALUE_MISSING | False/True produced | integration |
| R-5 `test_adapter_invalid_context_no_bool` | §6.5/OD-2b | INVALID_CONTEXT | no value | bool | integration |
| R-6 `test_adapter_blocked_evaluation_no_bool` | §6.5/ATD-7 | BLOCKED_EVALUATION (OD-1 default) | no value | bool | integration |
| R-7 `test_adapter_unknown_structure_no_bool` | fail-closed | malformed envelope | no value | bool | integration |
| R-8 `test_decl_is_not_signal_full_path` | decl ≠ signal | level in trace only | zero orders; EXIT only per ratified rule | order created while disabled | integration |

**Provider tests (Stage C):** P-1 frozen-envelope immutability; P-2 FLAT=None; P-3 OPEN full-field provenance (`position_context_sha256`); P-4 missing ≠ zero; P-5 anchor equality (OD-11a); P-6 stale matrix (epoch/version/unavailable/ambiguous); P-7 multi-slot → typed failure; P-8 no VPM mutation observable; P-9 wiring isolation (protected hashes unchanged).

**Stateful tests (Stage E):** S-1 restore round-trip through the REAL snapshot/restore; S-2 identity mismatch matrix (instance/run/definition/profile/instrument); S-3 version matrix (envelope vs document layer); S-4 tamper; S-5 duplicate-after-restore; S-6 RESET discards + epoch+1; S-7 replay identity (state_sha256); S-8 leakage across instances; S-9 composition invariants; S-10 partial-persistence rejection; S-11 carrier restore equals pre-restore counter (FR-1, future); S-12 carrier replay identity (FR-4, future).

**Static/regression:** A-1 AST security scan extended to the new package (test-file change, owner-visible); A-2 protected-file SHA-256 manifest per stage; A-3 full per-package regression via runner; A-4 spec↔code traceability test (T2-style extension).

---

## 11. Repository and protected-surface audit

### 11.1. Files read by this task (complete, all read-only)

Normative: the three baseline documents (§3.1 hashes) + `HE_P13_EXIT_BLOCKS_ARCHITECTURE_AUDIT.md` referenced sections (via HE-P15 citations). Production: every file in §3.1 + `virtual_execution/composition.py`, `historical_engine/event_driver.py`, `historical_engine/data_source.py`, `virtual_position/dictionaries.py`, `virtual_position/pricing.py`, `strategy_runtime/events.py`, `strategy_runtime/identity.py`, `strategy_runtime/errors.py`, H.2 `strategy_definitions/{model,validate}.py`, `parameter_profiles/validate.py`, `block_registry/data/block_catalog_initial_v1.json` (programmatic dump), `historical_engine/production_blocks/*.py`, `decision_stream` (reader surface), `durable_persistence` (structure only), `risk_gate/__init__.py` (dependency-direction note), `historical_engine/tests/test_hep15_contract_architecture.py`.

### 11.2. What the future contracts would import (public surfaces only)

`validators.canonical.canonical_sha256`, `validators.immutability.{deep_freeze, jsonable_copy}` (H.2, protected read-only); `virtual_position.model.PositionView`, `virtual_position.views.build_position_view`, `VirtualPositionManager.{position_view, portfolio_view}` (public read API); `strategy_runtime.events.RuntimeEvent` (read-only identity fields), `strategy_runtime.state` constants (read-only); `decision_engine` — nothing imported by the contracts (the adapter's wiring consumes block_outputs mappings, not DE internals).

### 11.3. Files HE-P16 would ADD [PROPOSAL]

`exit_contracts/` package per §8.2 (7-9 modules + tests). No existing file modified in Stage B. Later-stage additions: wiring glue (Stage C/F — new files outside protected packages), fixture definitions (Stage G).

### 11.4. Potentially modified in later stages (all requiring explicit authorization if protected) [SPEC]

- Stage F wiring: touches the block_outputs preparation boundary — must be realized WITHOUT modifying `decision_engine/decision_input.py` (protected); the glue-file pattern (Stage C precedent) is the implementation route [PROPOSAL §4.2-10].
- Catalog: exit-block executors arrive via public `promote` API + NEW entry versions (E-34/E-35) — not file edits.
- `historical_engine/tests/test_hep15_contract_architecture.py`: extending AST_SCAN_PACKAGES with the new package = a test-file change (owner-visible; the file is the accepted HE-P15 test — treat as accepted deliverable, modifications only by separate authorization).
- Never without separate owner authorization: `strategy_runtime/*`, `virtual_position/*` (except public-API consumption), `virtual_execution/*`, `decision_engine/*`, `signal_interpretation/*`, `risk_gate/*`, `audit_ledger/*`, `execution_audit_glue/*`, catalog JSON file, H.2 schemas.

### 11.5. Protected and required-byte-identical manifest [FACT baseline list]

The HE-P15 §12 method (SHA-256 manifest of all 1,017 tracked files at the stage baseline; re-verified after each stage; only allowed new files may appear) is adopted unchanged for HE-P16. The protected package list (HE-P14 §18 + HE-P15 §14): PD-*/ED-* position contracts, FSM, closed dictionaries, decision taxonomy/reason codes, signal policy v1, risk gate, virtual execution boundary constants, audit ledger composition, catalog records, block contract v1, H.2 schemas, all previous stage reports.

---

## 12. Owner decision cards

> These cards PREPARE decisions; they do not make them. Ratification wording below is a proposal for the owner to accept, amend, or reject. No OD status in any repository document is changed by this report.

### 12.1. OD-2 — ExitResult form and boolean semantics

1. **Decision ID / title**: OD-2 — ExitResult form and bool semantics (HE-P15 §5.1; HE-P14 §8; GAP-6).
2. **Why required**: the production evaluator consumes strictly bool (`logic_evaluator.py:419,435`), while the catalog declares declarative level/share outputs and HE-P15 requires structured, provenance-bearing results; the transformation from structured result to bool is trading semantics (what "fires") and cannot be chosen autonomously. [FACT + SPEC]
3. **Exact question the owner must answer**: (i) Which structural form: A (bool directly) / B (structured ExitResult envelope + separate ExitResultAdapter) / C (versioned contract with explicit DecisionEngine integration)? (ii) Which `trading_outcome` values of the EVALUATED envelope produce True under the ratified rule table (the §6.5 draft vocabulary `NO_EXIT / EXIT_CANDIDATE_FULL / EXIT_CANDIDATE_PARTIAL / PROTECTIVE_LEVEL_UPDATED` is accepted, amended, or replaced)? (iii) How are level/share payloads interpreted downstream (note: partial-close execution stays OD-7-blocked regardless)? [OWNER DECISION REQUIRED]
4. **Normative alternatives**: §4.1/§4.3 (A/B/C verbatim; no other alternative exists in the accepted documents). [SPEC]
5. **Technical recommendation**: **B**. 6. **Evidence**: §4.2 call graph (one bool consumer; frozen DecisionResult; trace provenance channel); §4.3 matrix (only B keeps protected files byte-identical AND preserves level provenance AND preserves decl ≠ firing); production precedents of adapter-style boundary transformations already accepted (DecisionInputAdapter, glue RiskContext factory). [FACT + SPEC]
7. **Advantages of B**: zero protected modifications; single signal path preserved; INDETERMINATE fail-closed paths reused; envelope sha256 + event binding in trace; identical contract for historical/streaming; cheapest tests. **Disadvantages of B**: one new component at the layer boundary (must remain a pure function); wiring point needs a new glue module (implementation design, §13); bool stays two-valued — richer states survive only in the envelope/trace. [PROPOSAL]
8. **Consequences of each alternative**: A — semantic dishonesty (decl-name carries a fact), provenance loss, catalog version churn; C — strongest contract but modifies the protected decision_engine surface (new DE entry version, compatibility work, owner authorization); B — as listed. [SPEC + PROPOSAL]
9. **Affected contracts**: DecisionKind/ExitPartStatus/DECISION_REASON_CODES (unchanged in B); catalog entry semantics (unchanged in B); new ExitResult envelope. 10. **Affected source modules**: new modules only (B); `decision_engine/*` (C). 11. **Required tests**: §10.3 R-1..R-8 + existing T6 matrix. 12. **Risks if deferred**: Stage B can still build the envelope format as scaffolding, but Stage F cannot wire; all seven blocks remain unimplementable; OD-1's IntrabarPolicy boundary stays BLOCKED_EVALUATION by default. [SPEC]
13. **Trading semantics or technical architecture?** Both: (i) and (ii) are trading semantics (owner); the adapter boundary mechanics are technical. 14. **Blocks**: all seven exit blocks (REQUIRED per impact matrix). 15. **Exact proposed ratification wording**:

> "OD-2 RATIFICATION — I, the repository owner, ratify: (1) ExitResult form = **variant B**: blocks emit a structured, self-verifying ExitResult envelope (ATD-6: `exit_result_version`, `block_instance_id`, `event_binding`, `evaluation_status`, `trading_outcome` at EVALUATED only, `payload`, `exit_result_sha256`); a separate pure ExitResultAdapter transforms ratified outcomes into the single bool consumed by the unchanged ExitLogicEvaluator; DecisionEngine contracts remain untouched. (2) Bool rule table: [owner inserts — e.g. 'EXIT_CANDIDATE_FULL → True; EXIT_CANDIDATE_PARTIAL → True/False per rule R; NO_EXIT and PROTECTIVE_LEVEL_UPDATED → never True; all non-EVALUATED statuses → no bool value (INDETERMINATE path)']. (3) Level/share payloads are provenance-only until a downstream consumer is separately authorized (partial execution remains OD-7-gated). This ratification does not enable execution (OD-9 unaffected) and does not change any protected file."

### 12.2. OD-2b — PositionContext delivery channel

1. **Decision ID / title**: OD-2b — PositionContext contract / delivery channel (HE-P15 §5.1; HE-P14 §5; GAP-1). Status: `OWNER_DECISION_BLOCKING`.
2. **Why required**: `BlockExecutionContext` has no position field (5 fields, proven); six blocks (+atr_stop conditionally) cannot be implemented without a position channel; the channel is a new architectural surface. [FACT + SPEC]
3. **Exact question**: which delivery channel: A (extend `block_contract` to v2 with a position field) / B (separate immutable self-verifying PositionContext delivered by a parallel channel, provider over VPM read-only API) / C (separate Exit Engine layer owning position reads) / B-in-A (hybrid)? And — if B — accept the PROPOSED default freshness policy OD-11(a) (exact anchor equality `(stream_epoch, state_version)`, mismatch → INVALID_CONTEXT) or specify (b)? [OWNER DECISION REQUIRED]
4. **Normative alternatives**: §5.1/§5.3 (A/B/C/B-in-A verbatim). 5. **Recommendation**: **B**, with OD-11 default (a). 6. **Evidence**: §5.2 — the complete provisioning pattern already exists in production (`composition.py:820-901` fail-closed position-view reads with POSITION_VIEW_STALE/UNAVAILABLE/INVALID/AMBIGUOUS typed failures + self-verifying context factory `virtual_integration.py:762-768`); RiskContext precedent (`context.py:310-360`); PositionView FLAT=None enforced (`model.py:617-624`); zero protected imports needed. [FACT + SPEC]
7. **Advantages of B**: zero protected-file cost; full RiskContext-precedent conformance; no dual execution path; cheapest test surface (no fixture roll-over); sectional evolution without breaking block contract v1; identical contract for streaming. **Disadvantages of B**: a parallel channel must be wired (new glue); the envelope is a second input contract to keep in sync with block identity rules. [PROPOSAL]
8. **Consequences**: A — protected H.3 contract + runtime assembly change, catalog entry version bump, fixture roll-over (medium cost, all-or-nothing validation); C — new layer with two block-execution paths, own freshness protocol, audit-surface questions (AuditRecord v1 closed, N-20) — not recommended as first step; B-in-A — B semantics carried by a v2 shell (only if a v2 is ratified for other reasons). [SPEC]
9. **Affected contracts**: block_contract (A only), PositionContext (new), VPM read-only API (consumed, unchanged). 10. **Affected modules**: new contract + provider + glue (B); `strategy_runtime/blocks.py`/`instance.py` (A). 11. **Required tests**: §10.3 P-1..P-9, C-1..C-4. 12. **Risks if deferred**: six blocks stay unimplementable; time_exit (the recommended first block, Stage G) is hard-blocked. 13. **Trading semantics or architecture?** Architectural (owner-owned as a new surface decision); freshness strictness OD-11 has audit-semantic implications but is not itself a trading rule. 14. **Blocks**: OD-2b REQUIRED blocks (impact matrix); interacts with OD-2 only via the no-position status. 15. **Exact proposed ratification wording**:

> "OD-2b RATIFICATION — I, the repository owner, ratify: (1) PositionContext delivery = **variant B**: a separate immutable, self-verifying PositionContext (ATD-2 envelope: `position_context_version`, `context_id`, `runtime_instance_id`, `execution_run_id`, `instrument_id`, `stream_epoch`, `state_version`, `position_state_sha256`, `has_position` + position section per HE-P15 §6.2), built by a read-only provider over the VPM public API from the pinned N-1 state, delivered to exit-block computation by a parallel channel; `BlockExecutionContext` v1 remains unchanged; no protected file is modified. (2) Freshness policy = **OD-11 variant (a)**: exact equality of the anchor `(stream_epoch, state_version)` with the decision-assembly moment; any mismatch → INVALID_CONTEXT (fail-closed). (3) FLAT = confirmed absence (`has_position=false`, None fields, never zeros). (4) A block can never mutate VirtualPosition; writes remain exclusively VPM.apply. This ratification does not enable execution (OD-9 unaffected)."

### 12.3. OD-10 — Stateful restore policies

1. **Decision ID / title**: OD-10 — stateful state restore/migration policy (HE-P15 §5.1; GAP-3 operational layer).
2. **Why required**: exit blocks atr_stop/trailing_stop/time_exit are stateful; the runtime proves strict fail-closed restore with no migration, but the policy for the NEW exit-block state documents (ATD-5) — including the future FR-1 closed-bar counter — is an operational resilience decision. [FACT + SPEC]
3. **Exact question**: which policy class: (а) strict — any incompatible/unknown `state_schema_version` or identity mismatch → controlled refusal (no auto-migration, ever) / (б) strict runtime + a separately-authorized manual migration tool for intentional version upgrades / (в) re-initialization with repeated warm-up instead of refusal? And confirm: RESET between runs zeroes block state and increments `stream_epoch` (proven runtime semantics) — accepted as-is? [OWNER DECISION REQUIRED]
4. **Normative alternatives**: §6.1/§6.3 (а/б/в verbatim). 5. **Recommendation**: **(а) strict**. 6. **Evidence**: §6.1/§6.2 — the entire mechanism chain is proven production behavior (StateVersionMismatch vs StateIntegrityError distinction; identity equality; RESET epoch+1; duplicate rejection; stamp tamper detection); alternative (а) adds zero new mechanisms. [FACT]
7. **Advantages of (а)**: extends proven behavior; zero silent state transformations; matches the fail-closed posture (GAP_DETECTED "не «додумывается»"); no new authorized actor. **Disadvantages of (а)**: a legitimate version upgrade requires a new delivery (owner act), never an automatic path. (б) adds a migration tool that must itself be separately authorized and audited; (в) silently discards accumulated state (contradicts the "never silently discard" posture) and makes warm-up cost recurring. [PROPOSAL]
8. **Consequences**: §6.3 matrix (21 situations × 3 alternatives). 9. **Affected contracts**: ATD-5 state document; FR-1 carrier document (future). 10. **Affected modules**: new state-document library (none of the alternatives modifies `strategy_runtime`). 11. **Required tests**: §10.3 S-1..S-12, C-8/C-9, CS-2. 12. **Risks if deferred**: Stage E cannot implement the state-format library's version gate; time_exit/trailing_stop/atr_stop blocked at the operational layer. 13. **Trading semantics or architecture?** Operational/technical (owner-owned as resilience policy); counting conventions remain OD-3 — OD-10 must not decide them. 14. **Blocks**: Stage E; stateful blocks. 15. **Exact proposed ratification wording**:

> "OD-10 RATIFICATION — I, the repository owner, ratify: (1) Restore policy = **(а) strict**: an exit-block state document (ATD-5: `state_schema_version`, `block_instance_id`, `scope:"runtime_instance"`, `payload`) is restored ONLY through the existing RuntimeState snapshot/restore; any incompatible/unknown `state_schema_version`, identity mismatch (block instance / instance / run / definition / profile / instrument), or integrity failure → controlled typed refusal; NO automatic migration exists; a future version upgrade is a separate owner-authorized delivery (option б's tool, if ever needed, requires its own explicit act). (2) RESET semantics confirmed: RESET ends the event stream (stream_epoch+1), zeroes block state, restarts the cursor, preserves the append-only journal. (3) A restored closed-bar progression counter (future FR-1 carrier) must be validated as a stored counter value and NEVER recomputed from the general event sequence (HE-P15 §6.8.2). This ratification does not decide OD-3 counting conventions."

---

## 13. Unresolved questions (complete list, owner-owned or deferred)

**Owner decisions still unresolved after this report** (none was resolved here; statuses unchanged in all repository documents):

| ID | Subject | Blocks | Earliest stage affected |
|---|---|---|---|
| OD-1 | IntrabarPolicy rule (price-exit order in one bar/gap/multi-exit) | all price-based blocks (adapter defaults BLOCKED_EVALUATION until then) | Stage F (full) / G-H |
| **OD-2** | **ExitResult form + bool rule table** — prepared in §12.1, undecided | all 7 blocks | Stage F |
| **OD-2b** | **PositionContext channel (+OD-11 default)** — prepared in §12.2, undecided | 6 blocks (+atr conditional) | Stage C/G |
| OD-3 | All numeric parameter values; fixed_target disable representation (а/б/в/г); bars counting conventions on the FR-1 carrier | values of every block | Stage G (values) |
| OD-4 | ATR convention, availability period, price anchor, warm-up | atr_stop, trailing_stop | Stage D/H |
| OD-5 | Trailing algorithm + monotonicity | trailing_stop | Stage H |
| OD-6 | Break-even R definition, fees, one-shot carrier | break_even | Stage H |
| OD-7 | Partial-close protected-contract changes (PD-5/ED-5 new versions) | partial_close | separate TZ after main path |
| OD-8 | Scope/combination of the first research strategy | Stage G/H sequencing | Stage G |
| OD-9 | Execution authorization (sandbox first) | any real transition | separate act; OFF by default |
| **OD-10** | **Stateful restore policy (а/б/в)** — prepared in §12.3, undecided | Stage E; stateful blocks | Stage E |
| OD-11 (PROPOSED) | PositionContext freshness (a exact / b bounded) | Stage C default | Stage C (default (a) pending ratification) |
| OD-12 (PROPOSED) | IntrabarPolicy contract form (document+version / profile field / code constant) | Stage F shape | Stage F |
| OD-13 (PROPOSED) | Wall-clock entry time for streaming | metrics duration semantics | Gate F |
| OD-L1 | Ledger accounting summary deferral | Gate D reconciliation | D' |
| OD-H1 | H7.6 durability blockers B-1/B-2/B-3 + real-Windows validation | H7.6 track | H7.6 track |
| OD-T0 | Stale metadata refresh (`__stage__`, README composition) | documentation truthfulness | T-0 |

**Technical items deliberately left open by this report** (implementation-level, not owner-blocking): [PROPOSAL/NOT VERIFIED]
1. The exact adapter wiring file/mechanism in Stage F (normative boundary fixed; glue-file route recommended — §4.2 item 10).
2. The new package's name and whether provider modules live in the same package (§8.2 — either is compliant).
3. The FR-1 carrier variant selection (1/2/3) — technical PROPOSAL variant 3 exists in the spec; confirmation is a Stage B/C/E scope decision, not taken here (§6.4).
4. Whether the ATD-5 document library is one module or split per block family (implementation detail).
5. Compatibility with the old Samsung bot: NOT VERIFIED, out of scope (HE-P15 §6.7; separate audit).
6. Glue behavior under multiple position transitions per decision (M-5-adjacent): NOT VERIFIED at baseline; remains an OD-7-time analysis item.

---

## 14. Final implementation-readiness assessment

**Verdict: READY_FOR_OWNER_DECISIONS — HE-P16 Stage B is implementable immediately after the owner ratifies OD-2, OD-2b and OD-10; nothing else is missing.**

Justification:

1. All three decision packages are technically complete: exact questions, verbatim alternatives, source-backed feasibility, comparison and failure matrices, contract shapes, bool-mapping and restore-decision tables, test maps, protected-file impact maps, and ratification wordings (Sections 4-6, 12).
2. The production evidence base is fully verified at the exact mandatory baseline `7ee5394` (production code byte-identical across the delivery chain; every material E-code re-opened; focused suite 41/41 executed by this task).
3. The implementation blueprint (Section 8) separates normative mandates from technical proposals and owner decisions, and the recommended variant set (OD-2-B / OD-2b-B / OD-10-а) requires **zero protected-file modifications** through Stage F.
4. The security audit (Section 9) shows every execution-path hazard structurally closed by proven mechanisms, and every new-contract hazard covered by a proven prevention pattern plus a pinned test.
5. Cross-decision analysis (Section 7) confirms the three ratifications are independent to decide, sequenced OD-2 → OD-2b/OD-10 for implementation, and constitute the minimum complete decision set for Stage B.
6. Explicitly NOT claimed: no implementation exists; no contract of §6-§8 is ratified; no execution enablement anywhere; no owner status changed; no test result transferred across commits.

---

## 15. Evidence index

### 15.1. Normative sources [SPEC]

| Document | sha256 (at baseline) | Key sections used |
|---|---|---|
| `HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md` (3,007 lines, v1.1 CORRECTION-01) | `7bd48c4e…` | §2.1-2.3, §3.1-3.10, §4, §5.1 (OD-1…OD-13), §5.2, §5.3 (ATD-1…ATD-12), §6.1-6.8, §7 (B-1…B-7), §8, §9.1-9.2, §10.3, §11, §12, §13 (FR-1…FR-5), §14 (Stages A-J), §15-17 |
| `HE_P14_EXIT_CONTRACT_ARCHITECTURE_DESIGN.md` (1,554 lines) | `bb4f5015…` | §4, §5.1-5.6 (GAP-1 variants), §8.1-8.5 (GAP-6 variants), §16 (OD register), §17, §18 |
| `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md` (1,268 lines, corrected rev 2) | `3f404bd3…` | §2.5 (reconciliation), §4.2-4.3 (TC map), §8, §13, §16.0-16.3 (gates/stages), §17 |

### 15.2. Production evidence [FACT] — primary line references used in this report

| Claim | Location |
|---|---|
| BlockExecutionContext 5 fields | `strategy_runtime/blocks.py:61-69` |
| BlockExecutionResult contract | `blocks.py:72-83` |
| Executive registry fail-closed | `blocks.py:119-219` |
| Event protocol (epoch/dedup/continuity/time) | `instance.py:440-471` |
| Transactional commit + FAILED on integrity | `instance.py:501-519` |
| RESET semantics | `instance.py:543-599` |
| _execute_blocks transactional block execution | `instance.py:601-670` |
| snapshot / restore_snapshot / trace | `instance.py:674-686, 688-754, 756-788` |
| runtime_state_v2 constants | `state.py:101-102` |
| RuntimeState fields (no bar counter) | `state.py:123-141` |
| payload/state_sha256 | `state.py:145-176` |
| with_committed_event / with_reset | `state.py:180-219, 221-234` |
| integrity invariants | `state.py:318-351` |
| build/validate snapshot envelope; StateVersionMismatch path | `state.py:356-374, 431-460, 494-503` |
| RuntimeEvent types/schemas/BAR_KEYS | `events.py:72-92, 183+` |
| InstanceIdentity | `identity.py:92-130` |
| Block params dot-name resolution | `instance.py:177-199` |
| Exit-rule family validation | `strategy_definitions/validate.py:170-192` |
| Stage A profile validation | `parameter_profiles/validate.py:100-125` |
| DecisionInput deep-freeze | `decision_input.py:83-110` |
| DecisionInputAdapter align/build | `decision_input.py:127-298` |
| ExitLogicEvaluator bool-only semantics | `logic_evaluator.py:373-476` |
| DecisionKind/ExitPartStatus/reason codes | `decision_model.py:39-100` |
| ExitDecisionPart/DecisionResult frozen | `decision_model.py:231-328` |
| build_decision_result fail-closed | `decision_model.py:341-380+` |
| DecisionEngine exit gate per decision | `decision_engine.py:519-524` |
| _primary_decision Q-7 priority | `decision_engine.py:721-771` |
| Journal append | `decision_engine.py:591` |
| Signal dictionary + DECISION_TO_SIGNAL_KIND + POLICY_V1_RULES | `policy.py:95-165` |
| SignalInterpreter | `interpreter.py:122+` |
| RiskGate EXIT integrity-only | `gate.py:495-518` |
| RiskContext self-verifying anchor | `context.py:290-360` |
| VirtualPosition fields/validation | `model.py:148-264` |
| PositionView FLAT=None enforcement | `model.py:593-663` |
| build_position_view | `views.py:43-77` |
| freshness/evaluate_mark | `views.py:80-123` |
| VPM apply sole channel | `manager.py:594-618` |
| EXIT closes full remainder | `manager.py:1068` |
| position_view/portfolio_view public reads | `manager.py:1755-1782, 1784+` |
| FSM 3 transitions; EXIT_IGNORED_NO_POSITION | `state_machine.py:48-52, 65-88` |
| FLAT zeros-when-confirmed (transition records) | `state_machine.py:114-130` |
| opened_event_anchor (event_time=None verbatim) | `state_machine.py:153-165` |
| ExecutionConfig default False | `virtual_execution/models.py:57-111` |
| OrderNotCreatedOutcome EXECUTION_NOT_PERMITTED | `virtual_execution/engine.py:496-519` |
| Composition: fail-closed view read + RiskContext factory | `virtual_execution/composition.py:143-202, 820-901` |
| EXECUTION_DISABLED / VirtualRunConfig / composition build | `historical_engine/virtual_integration.py:160-163, 205-264, 600-703, 762-768, 926-967` |
| AuditRecord closed composition | `audit_ledger/model.py:570-644` |
| Glue continuous-suffix VERBATIM | `execution_audit_glue/coordinator.py:290-349` |
| HistoricalDataset/manifest/validation | `data_source.py:474+, 572+, 598+` |
| Catalog dump (7 exit blocks SPECIFIED, decl outputs) | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json` |
| Import-direction evidence | grep results §3.4; `risk_gate/__init__.py:28-30` |

### 15.3. Git evidence [FACT]

- Baseline commit `7ee5394` (2026-12-13 13:05:55 +0300); chain `bcbeb962` → `83ae9fa` (2026-12-12 23:21:06) → `56b1804` (12:26:00) → `aa954a5` (12:38:37) → `7ee5394` — parents proven via `git log --format='%H %P'`.
- `git diff --name-only bcbeb962..7ee5394` = exactly 3 documentation/test files → production code byte-identical across the chain.
- Repository totals at baseline: 1,017 tracked files, 240 commits.
- Local-checkout note (§2.1): detached checkout at the baseline; local branch `main` left untouched at the stale pointer `83ae9fa`; `origin/main` == baseline.

### 15.4. Executed-test evidence [FACT]

- `python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider` at `7ee5394` → **41 passed, 0 failed, 0 skipped**; `git status --porcelain` empty after artifact cleanup. No other execution performed.

### 15.5. Delivery metadata

- Deliverable: exactly one new Markdown file (this document) at its repository-relative path; ZIP contains only this file at that path (no wrapper folder).
- Report SHA-256: recorded in the delivery manifest accompanying the ZIP.
- Baseline verification: §2.1. Final source HEAD of this research: `7ee53947a60feb75a206cc1149bdb2a12ef01d73` (unchanged during the entire task; no commit/push/PR/merge performed).
- Changed-file manifest: exactly one added (untracked) file — this document. No production code, test, configuration, or existing-documentation change.
- Judgment: **ACCEPTED** as a research deliverable under the task's quality bar (§13): all three decisions investigated against actual source; alternatives faithfully reconstructed; recommendations justified; cross-decision dependencies analyzed; production vs future separated; protected impact explicit; blueprint actionable; test design precise; no owner decision made; no unsupported test claim; no production change.
