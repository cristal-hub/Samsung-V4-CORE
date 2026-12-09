# H7.6 OWNER DECISION RECORD — 2026-12-09

**Project:** Samsung V4 CORE  
**Stage:** H7.6 Stage 0 — Owner Ratification  
**Record type:** Explicit owner decisions captured from the owner's confirmation in the ChatGPT project conversation on 2026-12-09.  
**Scope:** This record captures only the decisions explicitly confirmed below. It does not imply approval of other open decisions.

## OD-H76-8 / ND-4 — Target platform and filesystem

**Owner decision:** Windows for development and use; local NTFS as the target filesystem for H7.6 v1. Linux/POSIX is outside the current v1 target. A future Linux migration, if desired, requires a separate adaptation and platform-specific validation.

**Limitations:** This platform selection is not evidence that crash durability has already been achieved. The implementation specification and R2/R8 acceptance must identify and test the applicable Windows storage APIs, replacement semantics, flush behavior, and crash-recovery behavior on the target local NTFS configuration. No POSIX guarantees may be assumed to apply to Windows.

**Disposition:** Owner choice recorded; technical durability evidence remains a prerequisite before implementation claims or acceptance.

## OD-H76-9 — Witness mode

**Owner decision:** Select **Mode N** for H7.6 v1: one local storage device, no independent second physical Witness device/domain. Mode F and remote Mode R are excluded from v1.

**Accepted limitation:** Without an independent Witness domain, the system has less ability to distinguish some forms of total storage loss or coordinated deletion from a genuinely new store. When the remaining evidence cannot establish a trustworthy recovery state, the system must stop in BLOCKED / fail-closed state and require explicit owner intervention. It must not silently initialize a new store or pretend that missing history is safe.

**Future option:** Mode F may be reconsidered as a separate future enhancement if a genuinely independent failure domain becomes available and is tested. A second folder or partition on the same physical disk does not qualify as independent.

## Authorization boundary

These decisions do **not**:
- ratify the remaining B-1…B-6 or C-1…C-11 decisions;
- authorize H7.6 implementation or any R1–R9 stage;
- authorize changes to protected packages;
- authorize EXECUTION activation, broker connectivity, live orders, or real-money activity.

H7.6 remains at Owner Ratification until the remaining required decisions and limitations are explicitly recorded. Any implementation requires a separate Implementation Specification and its own acceptance gates.

**Owner confirmation source:** explicit messages in the project conversation dated 2026-12-09:
1. “да подтверждаю виндовс+нтфс”
2. “да подтверждаю” in response to the proposed Witness Mode N decision.
