# H7.6 OWNER DECISION RECORD — 2026-12-09

**Project:** Samsung V4 CORE  
**Stage:** H7.6 Stage 0 — Owner Ratification  
**Record type:** Supplemental owner decision record based on explicit owner approval on 2026-12-09.

## A. Platform and Witness

**OD-H76-8 / ND-4:** Owner selected Windows for development and use, with local NTFS for v1. Linux/POSIX is outside v1. This is a platform choice, not durability evidence; Windows-specific durable-write/replace behavior and crash recovery must be tested in R2/R8.

**OD-H76-9:** Owner selected Mode N: one local storage device, no independent Witness domain. Mode F and remote Mode R are excluded from v1. If recovery evidence is ambiguous, the system must enter BLOCKED / fail-closed and require explicit owner intervention. Total erasure of the single storage domain cannot be distinguished technically from a genuinely new store; this limitation is accepted.

## B. Core architecture — B-1…B-6

**B-1 / OD-H76-6 — RATIFY WITH LIMITATIONS.** ACK_COMMIT remains the sole durable confirmation point; verify-then-commit and sequential flush-cycle rules remain. The six-phase profile is not applied literally to Mode N: WITNESS_PREPARE is omitted. Mode N write path: PJ → EJ → AJ → METADATA → ACK_COMMIT. The Implementation Spec must define a coherent N-specific ACK schema and metadata/discovery rules without witness_content_sha256 or witness-chain dependencies, plus exact verify gates and crash classifications. Any ambiguous unconfirmed tail is RECOVERY_BLOCKED; automatic fallback is prohibited.

**B-2 — RATIFY.** One EJ segment in original record_index order; source records and identity/digest formulas remain verbatim; system time is not used to establish confirmation order.

**B-3 — RATIFY WITH LIMITATIONS.** Retain ten-state fail-closed model; prohibit BLOCKED → COMPLETE without a valid explicit recovery path. Mode N cases must not invent witness states or evidence.

**B-4 — RATIFY.** Snapshots are verification anchors only, never source of truth.

**B-5 — RATIFY WITH LIMITATIONS.** Retain two-way EJ↔PJ reconciliation and RESET classification. PI-2 global cross-journal EJ/PJ ordering remains NOT COVERED.

**B-6 — RATIFY.** Variant A: canonical JSON write-once segments. SQLite, binary journals, network databases, and snapshots-as-source are excluded from v1.

## C. Open decisions — C-1…C-11

**OD-H76-1 — RATIFY WITH LIMITATIONS.** Approve restore_records contract for three journals as architecture only. Implementation is separate and cannot modify protected packages without separate authorization.

**OD-H76-2 — RATIFY WITH LIMITATIONS.** Approve public register_slot_identity as intended contract. Implementation is separate; protected VPM is not changed by this ratification.

**OD-H76-3 — DEFER_PENDING_EVIDENCE.** v1 blocks RESUME when epoch continuation cannot be proven. Alternatives A/B remain future work.

**OD-H76-4 / ND-2 — RATIFY WITH LIMITATIONS.** Flush after every deliver() with nonempty suffix and after every RecoverySession. Accept operational I/O cost; review cadence only after statistics. In Mode N, ambiguous tails lead to BLOCKED.

**OD-H76-5 — DEFER_TO_IMPLEMENTATION_SPEC.** Retention/rotation are specified later. Write-once history and prohibition on automatic deletion of confirmed records remain.

**OD-H76-8 — RATIFY WITH LIMITATIONS.** Windows + local NTFS, one primary storage domain. Implementation Spec must identify supported Windows durable-write/replace mechanism and R2/R8 crash tests. POSIX directory-fsync semantics must not be assumed. No durability claim before evidence.

**OD-H76-9 — RATIFY WITH LIMITATIONS.** Mode N selected for v1; no independent Witness storage.

**OD-H76-10 / ND-1 — DEFER_TO_IMPLEMENTATION_SPEC.** Owner-managed truncation only, with incident record; never automatic. ND-1 remains OPEN. G+1 plus resume sentinel is only a candidate, not an approved invariant.

**OD-H76-11 — RATIFY WITH LIMITATIONS.** INITIALIZE_NEW and init_storage require explicit owner intent and must refuse initialization if any artifacts exist. No automatic or repeated initialization. Mode N: no witness directory and no witness-000000; a new store is established only by explicit owner declaration and decision record. Empty store alone is not proof of newness.

**ND-3 — DEFER_TO_IMPLEMENTATION_SPEC.** Recovery runbooks are mandatory in the Implementation Specification and a condition of R9 acceptance.

**Package name:** owner selected durable_persistence/.

## D. Still open / not approved

- ND-1 remains open; G+1/sentinel is not ratified.
- Retention/rotation details remain for Implementation Specification.
- Windows durability implementation and R2/R8 evidence remain prerequisites.
- Mode N-specific ACK/metadata/discovery contract must be derived and reviewed before implementation.
- PI-2 remains NOT COVERED.
- BL-1…BL-10 and L-1…L-22 still require a final owner-facing disposition audit; this record does not waive them.

## E. Authorization boundary

This decision package does not authorize implementation or any R1–R9 stage, changes to protected packages, EXECUTION activation, broker connectivity, live orders, or real-money activity. A separate Implementation Specification and acceptance gates are required.

## F. Blocker dispositions BL-1…BL-10

* **BL-1:** restore_records contract approved; code changes remain separate and protected-package changes need separate authorization.
* **BL-2:** register_slot_identity contract approved; implementation remains separate.
* **BL-3:** v1 RESUME is blocked if stream_epoch continuation cannot be proven; A/B deferred.
* **BL-4:** Mode N selected; independent Witness and its attestation are not part of v1.
* **BL-5:** Windows + local NTFS selected. Windows-specific durability evidence and crash tests remain a hard prerequisite before R2 claims/acceptance; no durability guarantee is asserted now.
* **BL-6:** explicit owner INITIALIZE_NEW selected; no witness backup in Mode N. External backup/restore procedure for the single storage domain is deferred to mandatory runbooks before R9.
* **BL-7:** ACK architecture approved with limitations; Mode N-specific ACK/metadata/discovery profile is a mandatory Implementation Spec prerequisite.
* **BL-8:** manual owner-managed truncation only; ND-1 remains open and is deferred to Implementation Spec; no automatic truncation.
* **BL-9:** flush cadence and its operational cost accepted.
* **BL-10:** runbooks deferred to Implementation Spec and mandatory for R9 acceptance.

All BL-1…BL-10 are therefore either dispositioned or explicitly deferred; none authorizes implementation by itself.
