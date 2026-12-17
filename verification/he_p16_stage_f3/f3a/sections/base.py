# Shared section checker base: context, A1 preconditions, helpers.

from __future__ import annotations

from typing import Any, List, Mapping, Optional

from .. import codes, opcount
from ..classify import (Finding, SectionResult, STATUS_ERROR,
                        STATUS_MISMATCH, STATUS_NOT_APPLICABLE,
                        STATUS_UNAVAILABLE)

DELIVERED = "DELIVERED"
EVENT_TYPE_BAR_CLOSED = "BAR_CLOSED"
EVENT_TYPE_RESET = "RESET"

_STOP_ARTIFACT_KEYS = ("stop_error", "rejected_event_id",
                       "rejected_reason_codes")


class CheckContext:
    """Immutable per-run context computed once by the orchestrator."""

    __slots__ = ("config_digest", "config_identity_status",
                 "config_identity_detail", "run_binding_digest",
                 "peer_view", "peer_config_digest",
                 "peer_config_identity_status", "peer_run_binding_digest",
                 "continuous_reference_view",
                 "reference_config_digest", "reference_config_identity_status")

    def __init__(self, config_digest: Optional[str],
                 config_identity_status: str,
                 config_identity_detail: Optional[str] = None,
                 run_binding_digest: Optional[str] = None,
                 peer_view: Any = None,
                 peer_config_digest: Optional[str] = None,
                 peer_config_identity_status: Optional[str] = None,
                 peer_run_binding_digest: Optional[str] = None,
                 continuous_reference_view: Any = None,
                 reference_config_digest: Optional[str] = None,
                 reference_config_identity_status: Optional[str] = None) -> None:
        self.config_digest = config_digest
        self.config_identity_status = config_identity_status
        self.config_identity_detail = config_identity_detail
        self.run_binding_digest = run_binding_digest
        self.peer_view = peer_view
        self.peer_config_digest = peer_config_digest
        self.peer_config_identity_status = peer_config_identity_status
        self.peer_run_binding_digest = peer_run_binding_digest
        self.continuous_reference_view = continuous_reference_view
        self.reference_config_digest = reference_config_digest
        self.reference_config_identity_status = \
            reference_config_identity_status


def section_failed_precondition(name: str, reason_code: str,
                                detail: Any = None,
                                instrument_id: Optional[str] = None,
                                ) -> "tuple[SectionResult, List[Finding]]":
    result = SectionResult(
        name, STATUS_UNAVAILABLE, reason_codes=[reason_code],
        details={"precondition": detail} if detail is not None else {})
    finding = Finding(name, reason_code, detail=detail,
                      instrument_id=instrument_id,
                      severity=codes.SEVERITY_LIMITATION)
    return result, [finding]


def report_stop_artifacts(report: Mapping) -> "dict | None":
    """Stop artifacts of a DeliveryReport-as-dict; None = clean."""
    artifacts = {}
    for key in _STOP_ARTIFACT_KEYS:
        opcount.count_ops(1)
        value = report.get(key)
        if value is None or value == () or value == []:
            continue
        artifacts[key] = value
    return artifacts or None


def report_precondition_failure(name: str, report: Mapping,
                                ) -> "tuple[SectionResult, List[Finding]] | None":
    """Closure §6 A1 gate: DELIVERED status + consistent counters +
    no stop artifacts. None = preconditions OK."""
    if report is None:
        return section_failed_precondition(
            name, codes.SOURCE_REPORT_NOT_DELIVERED,
            detail="delivery_report absent")
    status = report.get("status")
    if status != DELIVERED:
        return section_failed_precondition(
            name, codes.SOURCE_REPORT_NOT_DELIVERED,
            detail={"status": status, "stop_error": report.get("stop_error"),
                    "rejected_event_id": report.get("rejected_event_id")})
    artifacts = report_stop_artifacts(report)
    if artifacts:
        return section_failed_precondition(
            name, codes.SOURCE_STOP_ARTIFACTS_PRESENT, detail=artifacts)
    prepared = report.get("prepared_event_count")
    delivered = report.get("delivered_count")
    events = report.get("events") or []
    if not (prepared == delivered == len(events)):
        return section_failed_precondition(
            name, codes.SOURCE_COUNTERS_MISMATCH,
            detail={"prepared_event_count": prepared,
                    "delivered_count": delivered,
                    "events": len(events)})
    return None


def events_by_instrument(report: Mapping,
                         event_type: Optional[str] = None,
                         ) -> "dict[str, list[Mapping]]":
    """Group report events by instrument_id (deterministic: report
    order preserved within each instrument). One O(N) pass, op-counted
    (one op per event examined — Correction F3-A-C1: every traversal
    pass is reflected in the operation counters)."""
    grouped: "dict[str, list[Mapping]]" = {}
    for event in report.get("events") or []:
        opcount.count_ops(1)
        if event_type is not None and \
                event.get("event_type") != event_type:
            continue
        grouped.setdefault(event.get("instrument_id"), []).append(event)
    return grouped


def build_report_bar_index(report: Mapping,
                           ) -> "tuple[dict, dict, int]":
    """ONE O(N) pass over report events (Correction F3-A-C1) building:

      bar_index — (instrument_id, event_id, sequence_number) -> list of
        the report BAR_CLOSED event mappings. The instrument-scoped
        identity key carries instrument_id (D-F3-10): a parity record
        claiming a foreign instrument can never match another
        instrument's report record. Duplicate keys keep ALL references
        (len(positions) > 1 => IDENTITY_DUPLICATE finding; never a
        silent merge).
      bar_counts — instrument_id -> BAR_CLOSED record count (coverage
        metric).
      non_bar_count — records outside the BAR_CLOSED volume
        (GAP-AUD-01 documented limitation).

    Op-counted: one op per report event examined, including non-BAR branches. References only
    (no payload copying, O(N) memory)."""
    bar_index: "dict[tuple, list]" = {}
    bar_counts: "dict[object, int]" = {}
    non_bar_count = 0
    for event in report.get("events") or []:
        # Count every visited event, including non-BAR records and the
        # branch/continue path (GAP-AUD-01).
        opcount.count_ops(1)
        if event.get("event_type") != EVENT_TYPE_BAR_CLOSED:
            non_bar_count += 1
            continue
        key = (event.get("instrument_id"), event.get("event_id"),
               event.get("sequence_number"))
        bar_index.setdefault(key, []).append(event)
        instrument_key = event.get("instrument_id")
        bar_counts[instrument_key] = \
            bar_counts.get(instrument_key, 0) + 1
    return bar_index, bar_counts, non_bar_count


def instrument_ids_sorted(report: Mapping) -> "list[str]":
    return sorted(events_by_instrument(report))


def reset_trace_records(view) -> "list[Mapping]":
    """All kind='reset' trace records across instances (deterministic
    order: rid order, record order). Op-counted pass."""
    resets: "list[Mapping]" = []
    for rid in sorted(view.runtime_instance_ids):
        trace = view.execution_trace(rid) or []
        for record in trace:
            opcount.count_ops(1)
            if record.get("kind") == "reset":
                resets.append(record)
    return resets


def count_defect_findings(name: str, findings: "list[Finding]") -> int:
    """Defect-severity findings of ONE section, with the traversal pass
    reflected in the operation counters (Correction F3-A-C1: no
    uncounted passes over data)."""
    opcount.count_ops(len(findings))
    return sum(1 for finding in findings
               if finding.section == name
               and finding.severity == codes.SEVERITY_DEFECT)


def event_slice(name: str, status: str, compared: int,
                reason_codes: Optional[List[str]] = None,
                details: Optional[dict] = None) -> dict:
    """A single per-instrument slice record for the report."""
    return {
        "status": status,
        "compared_count": compared,
        "reason_codes": list(reason_codes or []),
        "details": dict(details or {}),
    }


def make_mismatch(name: str, compared: int, reason_code: str,
                  detail: Any = None,
                  instrument_id: Optional[str] = None,
                  ) -> "tuple[SectionResult, Finding]":
    result = SectionResult(name, STATUS_MISMATCH,
                           compared_count=compared,
                           reason_codes=[reason_code])
    finding = Finding(name, reason_code, detail=detail,
                      instrument_id=instrument_id,
                      severity=codes.SEVERITY_DEFECT)
    return result, finding


def make_error(name: str, reason_code: str, detail: Any = None,
               ) -> "tuple[SectionResult, Finding]":
    result = SectionResult(name, STATUS_ERROR, reason_codes=[reason_code])
    finding = Finding(name, reason_code, detail=detail,
                      severity=codes.SEVERITY_DEFECT)
    return result, finding


def slice_aggregate_status(statuses: "list[str]") -> str:
    from ..classify import aggregate_slices
    if not statuses:
        return STATUS_UNAVAILABLE
    status, _ = aggregate_slices(
        {str(index): status for index, status in enumerate(statuses)})
    return status
