# HE-P16 Owner Decision Ratification — OD-2, OD-2b, OD-10

**Document status:** ACCEPTED  
**Ratification date:** 2026-12-13  
**Repository baseline at ratification:** `a210c2d57af42ecb5c2b84d9467adf8a53d2514a`  
**Scope:** Architecture decisions authorizing the corresponding HE-P16 design and implementation work.  
**Execution posture:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY. No live orders, broker execution, real money, or automatic execution activation.

## 1. Ratification record

The project owner accepts the following structural architecture choices:

| Decision | Accepted choice | Scope |
|---|---|---|
| OD-2 | Variant B — structured `ExitResult` envelope plus a separate adapter | Exit Block output representation and adaptation boundary |
| OD-2b | Variant B — separate immutable, self-verifying `PositionContext` input channel | Position-state context supplied to Exit Blocks |
| OD-10 | Strict restore; no automatic migration | Stateful Exit Block state restoration |

These choices are accepted as the architectural basis for HE-P16. They do not authorize changes to protected contracts, trading semantics, or execution safety boundaries beyond the explicit scope below.

## 2. OD-2 — ExitResult envelope plus separate adapter

### 2.1 Accepted

1. Exit Blocks produce a structured, versioned `ExitResult` rather than changing the protected Decision Engine contract.
2. A separate adapter is responsible for translating an eligible ExitResult into the legacy decision input representation where required.
3. The adapter is a distinct boundary; it must not be hidden inside or implemented by modifying the protected Decision Engine.
4. The structured result must preserve provenance and distinguish:
   - a determinate no-exit result;
   - a candidate exit;
   - a protective-level update;
   - insufficient or invalid context;
   - duplicate or blocked evaluation;
   - evaluation error.
5. Missing, invalid, unknown, or unsupported information must fail closed. No truthiness conversion, implicit coercion, or default-to-false behavior is permitted.
6. `NO_POSITION` must remain semantically distinct from `NO_EXIT`. Absence of a position is not evidence that an evaluated exit condition returned false.
7. Partial-close outcomes remain unavailable unless and until the separate OD-7 ownership and contract questions are resolved. No partial-close workaround may be introduced.

### 2.2 Explicitly not ratified by this decision

This ratification does **not** approve the final trading-semantic mapping from every ExitResult status/outcome to `True`, `False`, or an indeterminate/missing value.

In particular, the adapter's exact mapping for full-exit candidates, partial-exit candidates, and any other outcome remains a separate owner decision. The implementation must not infer that mapping from this document or silently choose it for convenience.

The following also remain outside this ratification:
- Exit Block algorithms, thresholds, trigger conditions, and strategy rules;
- intrabar ordering and conflict-resolution policy;
- partial-close support and OD-7;
- any change to the protected Decision Engine, DecisionInput, DecisionResult, or existing evaluator contracts.

## 3. OD-2b — Separate immutable PositionContext channel

### 3.1 Accepted

1. Position data is supplied to Exit Blocks through a separate `PositionContext` channel.
2. `PositionContext` is immutable, read-only, versioned, and self-verifying.
3. The provider reads a pinned prior state from the Virtual Position Manager (VPM) views. Exit Blocks do not mutate VPM state through this context.
4. The context carries an explicit identity/freshness anchor covering:
   - `runtime_instance_id`;
   - `execution_run_id`;
   - `instrument_id`;
   - `stream_epoch`;
   - `state_version`;
   - `state_sha256`.
5. Freshness validation uses exact anchor equality against the expected pinned state. A mismatch is stale/invalid context and must fail closed.
6. Position states such as FLAT, OPEN, INVALID, and MISSING remain distinguishable. Missing or invalid data must not be converted into zero-valued position fields.
7. The existing `BlockExecutionContext v1` contract remains unchanged. This decision does not authorize a contract-v2 migration or fixture rollover.

### 3.2 Explicitly not ratified by this decision

This decision does not approve:
- a new or parallel Exit Engine execution path;
- any second source of truth for position lifecycle or PnL;
- direct mutation of VPM state by Exit Blocks;
- changes to protected BlockExecutionContext v1 files or their established semantics;
- a broader redesign of the block executor.

VPM remains the single source of truth for position lifecycle and position accounting.

## 4. OD-10 — Strict state restore, no automatic migration

### 4.1 Accepted

1. Stateful Exit Block restoration uses a strict, versioned, identity-bound, self-verifying state contract.
2. No automatic migration, compatibility guessing, silent repair, or implicit reset is allowed.
3. Restore must fail closed for:
   - unsupported older or newer state versions;
   - corrupted or mismatched integrity hashes;
   - identity mismatch;
   - missing required fields;
   - partial, unknown, or structurally invalid state where the schema requires rejection.
4. Any reset must be explicit and controlled, with provenance. It must not occur silently as a restore fallback.
5. Stateful progression must respect the established event semantics and BAR_CLOSED-only progression requirements. `sequence_number` is causal ordering metadata, not a closed-bar counter.

### 4.2 Explicitly not ratified by this decision

OD-10 does not decide the separate OD-3 counting convention, nor does it authorize changing event-order semantics, bar-count semantics, or any protected runtime-state contract.

## 5. Cross-cutting invariants

All HE-P16 work governed by this ratification must preserve these invariants:

- READ ONLY DATA.
- RESEARCH ONLY.
- VIRTUAL EXECUTION ONLY.
- NO LIVE ORDERS.
- NO REAL MONEY.
- NO BROKER EXECUTION.
- NO AUTOMATIC EXECUTION ACTIVATION.
- No network/broker execution path may be added or enabled.
- No strategy logic, thresholds, filters, entry/exit conditions, or trading rules may be optimized or changed under the authority of this document.
- Protected previous-stage files and contracts remain byte-identical unless a later, explicit owner authorization identifies the exact exception.
- Fail-closed behavior, deterministic provenance, and reproducibility remain mandatory.
- VPM remains the sole owner of position lifecycle and PnL accounting.
- Research-only virtual fills/virtual execution authorization is not granted by this ratification and remains a separate owner decision.

## 6. Implementation sequencing and authorization boundary

This document ratifies architecture choices only. It does not itself authorize an implementation task to bypass normal stage gates.

Required sequence:

1. Record and verify this ratification document in the repository.
2. Prepare a separate HE-P16 implementation specification using the accepted choices and the explicit non-decisions above.
3. Resolve any remaining owner decisions that are hard blockers for the implementation slice being proposed.
4. Implement only the approved slice, with exact path allowlists, protected-path checks, deterministic tests, and a documented evidence package.
5. Review the resulting repository diff and test evidence before authorizing dependent work.

Dependent tasks must not be launched in parallel before their required input deliverables have been completed, reviewed, and committed. Independent research tasks may proceed in parallel only when they genuinely do not depend on one another's outputs.

## 7. Acceptance statement

The project owner has accepted OD-2 structural Variant B, OD-2b Variant B, and OD-10 strict restore as the architectural basis for HE-P16, subject to all scope limits and non-decisions recorded in this document.

**This is not authorization for live execution, broker connectivity, real-money activity, partial closes, strategy optimization, or unratified trading-semantic mappings.**
