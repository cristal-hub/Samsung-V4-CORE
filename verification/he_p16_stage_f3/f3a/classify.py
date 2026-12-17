# F3-A result classification (layer 4) — D-F3-7 statuses, D-F3-10
# per-instrument aggregation, final PASS/FAIL/INCOMPLETE rules.

from __future__ import annotations

from typing import Any, List, Optional

from . import codes, opcount

# Exactly eight statuses (D-F3-7).
STATUS_VERIFIED = "VERIFIED"
STATUS_MISMATCH = "MISMATCH"
STATUS_PARTIAL = "PARTIAL"
STATUS_UNAVAILABLE = "UNAVAILABLE"
STATUS_NOT_COLLECTED = "NOT_COLLECTED"
STATUS_NOT_APPLICABLE = "NOT_APPLICABLE"
STATUS_BLOCKED = "BLOCKED"
STATUS_ERROR = "ERROR"

STATUSES = frozenset({
    STATUS_VERIFIED, STATUS_MISMATCH, STATUS_PARTIAL, STATUS_UNAVAILABLE,
    STATUS_NOT_COLLECTED, STATUS_NOT_APPLICABLE, STATUS_BLOCKED,
    STATUS_ERROR,
})

FINAL_PASS = "PASS"
FINAL_FAIL = "FAIL"
FINAL_INCOMPLETE = "INCOMPLETE"

_SCOPE_RUN_LEVEL = "run_level"
_SCOPE_PER_INSTRUMENT = "per_instrument"

# Aggregation precedence (worst first); MISMATCH dominates so that a
# single divergent slice is never hidden (D-F3-10).
_AGGREGATION_PRECEDENCE = (
    STATUS_MISMATCH, STATUS_ERROR, STATUS_UNAVAILABLE,
    STATUS_NOT_COLLECTED, STATUS_BLOCKED, STATUS_PARTIAL,
)

# Sections whose comparison is meaningless when event identity diverged
# (closure §2.2 BLOCKED example).
_IDENTITY_DEPENDENT_SECTIONS = ("payload_ohlcv", "progression")

# Sections requiring canonical config identity (D-F3-8).
_CONFIG_DEPENDENT_SECTIONS = ("restore_restart", "determinism")


class Finding:
    __slots__ = ("section", "instrument_id", "severity", "reason_code",
                 "detail")

    def __init__(self, section: str, reason_code: str,
                 detail: Any = None,
                 instrument_id: Optional[str] = None,
                 severity: str = codes.SEVERITY_DEFECT) -> None:
        self.section = section
        self.instrument_id = instrument_id
        self.severity = severity
        self.reason_code = reason_code
        self.detail = detail

    def as_dict(self) -> dict:
        return {
            "section": self.section,
            "instrument_id": self.instrument_id,
            "severity": self.severity,
            "reason_code": self.reason_code,
            "detail": self.detail,
        }


class SectionResult:
    __slots__ = ("name", "status", "scope", "compared_count",
                 "reason_codes", "per_instrument", "details",
                 "unchecked_volume", "blocked_by")

    def __init__(self, name: str, status: str,
                 scope: str = _SCOPE_RUN_LEVEL,
                 compared_count: int = 0,
                 reason_codes: Optional[List[str]] = None,
                 per_instrument: Optional[dict] = None,
                 details: Optional[dict] = None,
                 unchecked_volume: Optional[list] = None,
                 blocked_by: Optional[list] = None) -> None:
        if status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        self.name = name
        self.status = status
        self.scope = scope
        self.compared_count = compared_count
        self.reason_codes = list(reason_codes or [])
        self.per_instrument = per_instrument
        self.details = dict(details or {})
        self.unchecked_volume = list(unchecked_volume or [])
        self.blocked_by = list(blocked_by or [])
        self._enforce_invariants()

    def _enforce_invariants(self) -> None:
        # PARTIAL without an explicit unchecked list is forbidden
        # (closure §2.2).
        if self.status == STATUS_PARTIAL and not self.unchecked_volume:
            raise ValueError(
                f"section {self.name}: PARTIAL requires an explicit "
                "unchecked_volume list and a reason")
        if self.status == STATUS_BLOCKED and not (
                self.blocked_by or self.reason_codes):
            raise ValueError(
                f"section {self.name}: BLOCKED requires blocked_by or "
                "a reason_code")
        # Zero comparisons can never be VERIFIED (B-8).
        if self.status == STATUS_VERIFIED and self.compared_count == 0:
            raise ValueError(
                f"section {self.name}: zero comparisons cannot be "
                "VERIFIED (EMPTY_PARITY_SET_REFUSED)")

    def add_reason(self, code: str) -> None:
        if code not in self.reason_codes:
            self.reason_codes.append(code)

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "scope": self.scope,
            "compared_count": self.compared_count,
            "reason_codes": list(self.reason_codes),
            "per_instrument": self.per_instrument,
            "details": self.details,
            "unchecked_volume": self.unchecked_volume,
            "blocked_by": self.blocked_by,
        }


def aggregate_slices(slice_statuses: "dict[str, str]",
                     ) -> "tuple[str, list[str]]":
    """D-F3-10 aggregation of per-instrument slices: VERIFIED iff all
    applicable slices VERIFIED; one MISMATCH slice -> MISMATCH; other
    states aggregate without hiding incompleteness. NOT_APPLICABLE
    slices do not downgrade the aggregate. Op-counted (Correction
    F3-A-C1)."""
    opcount.count_ops(len(slice_statuses))
    if not slice_statuses:
        return STATUS_BLOCKED, [codes.EMPTY_PARITY_SET_REFUSED]
    applicable = [s for s in slice_statuses.values()
                  if s != STATUS_NOT_APPLICABLE]
    if not applicable:
        return STATUS_NOT_APPLICABLE, []
    for status in _AGGREGATION_PRECEDENCE:
        opcount.count_ops(1)
        if status in applicable:
            return status, []
    return STATUS_VERIFIED, []


def apply_zero_comparison_guard(result: SectionResult,
                                findings: List[Finding]) -> SectionResult:
    """B-8: zero comparisons can never be VERIFIED. Consistent empty
    volume -> BLOCKED + EMPTY_PARITY_SET_REFUSED (an honest refusal to
    certify, not a defect invention); INCOMPLETE final follows."""
    if result.status == STATUS_VERIFIED and result.compared_count == 0:
        result.status = STATUS_BLOCKED
        result.add_reason(codes.EMPTY_PARITY_SET_REFUSED)
        findings.append(Finding(
            result.name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"compared_count": 0},
            severity=codes.SEVERITY_LIMITATION))
    return result


def apply_dependency_blocking(sections: "dict[str, SectionResult]",
                              findings: List[Finding]) -> None:
    """Identity MISMATCH makes payload/progression comparisons
    meaningless -> BLOCKED with the blocking reason (closure §2.2).
    Canonical config identity BLOCKED -> run-comparison sections
    BLOCKED (D-F3-8)."""
    identity = sections.get("event_identity")
    if identity is not None and identity.status == STATUS_MISMATCH:
        for name in _IDENTITY_DEPENDENT_SECTIONS:
            opcount.count_ops(1)
            target = sections.get(name)
            if target is None or target.status in (
                    STATUS_MISMATCH, STATUS_ERROR):
                continue
            target.status = STATUS_BLOCKED
            target.blocked_by = ["event_identity"]
            if not target.reason_codes:
                target.add_reason(codes.IDENTITY_MISMATCH)
    config_blocked = any(
        code in sections.get("event_identity").reason_codes
        for code in (codes.CONFIG_FIELD_UNCANONICALIZABLE,)
    ) if sections.get("event_identity") is not None else False
    if config_blocked:
        for name in _CONFIG_DEPENDENT_SECTIONS:
            opcount.count_ops(1)
            target = sections.get(name)
            if target is None or target.status in (
                    STATUS_MISMATCH, STATUS_ERROR):
                continue
            target.status = STATUS_BLOCKED
            target.blocked_by = ["config_identity"]
            target.add_reason(codes.CONFIG_FIELD_UNCANONICALIZABLE)


def final_status(sections: "dict[str, SectionResult]") -> str:
    """D-F3-7: PASS iff every section VERIFIED or provably
    NOT_APPLICABLE; FAIL if any MISMATCH or ERROR; INCOMPLETE
    otherwise (UNAVAILABLE/NOT_COLLECTED/PARTIAL/BLOCKED never look
    like full certification). Op-counted (Correction F3-A-C1)."""
    opcount.count_ops(len(sections))
    statuses = [section.status for section in sections.values()]
    if any(s in (STATUS_MISMATCH, STATUS_ERROR) for s in statuses):
        return FINAL_FAIL
    if all(s in (STATUS_VERIFIED, STATUS_NOT_APPLICABLE)
           for s in statuses):
        return FINAL_PASS
    return FINAL_INCOMPLETE


def sort_findings(findings: List[Finding]) -> List[Finding]:
    """Deterministic findings order (no set/dict traversal in output):
    sort by (section, instrument_id or "", reason_code, canonical
    detail text). Op-counted scan over findings (Correction F3-A-C1);
    the sort itself is O(F log F), F = findings (output-bounded)."""
    opcount.count_ops(len(findings))
    def sort_key(finding: Finding) -> tuple:
        from .compare import canonical_json_text
        detail = canonical_json_text(finding.detail) \
            if finding.detail is not None else ""
        return (finding.section, finding.instrument_id or "",
                finding.reason_code, detail)
    return sorted(findings, key=sort_key)
