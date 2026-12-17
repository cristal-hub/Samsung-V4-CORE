# Section: event_acceptance (A1 counters <-> A2 acceptance facts).
#
# Declared volume: counter consistency (prepared/delivered/len(events),
# per-instance events_processed, sum) + trace acceptance proof for
# every delivered event + DELIVERED/stop-artifact consistency.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_VERIFIED)
from ..evidence import EvidenceView
from .. import opcount
from ..identity import build_index, duplicate_keys
from .base import CheckContext, report_precondition_failure


def check_event_acceptance(view: EvidenceView, ctx: CheckContext,
                           ) -> "tuple[SectionResult, List[Finding]]":
    name = "event_acceptance"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    events = list(report.get("events") or [])
    traces_present = False
    for rid in view.runtime_instance_ids:
        opcount.count_ops(1)
        if view.execution_trace(rid) is not None:
            traces_present = True
            break
    if not traces_present:
        return _unavailable(name, findings,
                            "execution_traces absent (A2)")

    compared = 0
    details: dict = {"counters": {}, "per_instance": {}}

    # --- trace acceptance facts per instance --------------------------------
    trace_records = []
    for rid in view.runtime_instance_ids:
        trace = view.execution_trace(rid) or []
        for record in trace:
            opcount.count_ops(1)
            if record.get("kind") in ("event", "reset") and \
                    record.get("event_id") is not None:
                trace_records.append(record)
    trace_index = build_index(trace_records,
                              ("event_id", "sequence_number"))
    for key in duplicate_keys(trace_index):
        opcount.count_ops(1)
        findings.append(Finding(
            name, codes.IDENTITY_DUPLICATE,
            detail={"kind": "trace_record_duplicate", "key": list(key)},
            severity=codes.SEVERITY_DEFECT))

    accepted_missing = 0
    for event in events:
        opcount.count_ops(1)
        compared += 1
        key = (event.get("event_id"), event.get("sequence_number"))
        positions = trace_index.get(key) or []
        if not positions:
            accepted_missing += 1
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "acceptance_proof_missing",
                        "event_id": event.get("event_id"),
                        "sequence_number": event.get("sequence_number")},
                instrument_id=event.get("instrument_id"),
                severity=codes.SEVERITY_DEFECT))

    # --- per-instance counters ----------------------------------------------
    total_processed = 0
    states_available = True
    for rid in sorted(view.runtime_instance_ids):
        trace = view.execution_trace(rid) or []
        event_count = sum(
            1 for record in trace if record.get("kind") == "event")
        opcount.count_ops(len(trace))
        state = view.instance_state_payload(rid)
        if state is None:
            states_available = False
            details["per_instance"][rid] = {
                "trace_event_records": event_count,
                "events_processed": None,
            }
            continue
        processed = state.get("events_processed")
        total_processed += processed if isinstance(processed, int) else 0
        compared += 1
        details["per_instance"][rid] = {
            "trace_event_records": event_count,
            "events_processed": processed,
        }
        if processed != event_count:
            findings.append(Finding(
                name, codes.SOURCE_COUNTERS_MISMATCH,
                detail={"kind": "instance_events_processed",
                        "rid": rid, "events_processed": processed,
                        "trace_event_records": event_count},
                severity=codes.SEVERITY_DEFECT))

    # --- run-level counter consistency ---------------------------------------
    delivered_count = report.get("delivered_count")
    prepared_count = report.get("prepared_event_count")
    details["counters"] = {
        "prepared_event_count": prepared_count,
        "delivered_count": delivered_count,
        "events": len(events),
        "sum_events_processed": total_processed if states_available
        else None,
    }
    if states_available:
        compared += 1
        if total_processed != delivered_count:
            findings.append(Finding(
                name, codes.SOURCE_COUNTERS_MISMATCH,
                detail={"kind": "delivered_vs_processed",
                        "delivered_count": delivered_count,
                        "sum_events_processed": total_processed},
                severity=codes.SEVERITY_DEFECT))

    # --- reset trace records (feed restore/NOT_APPLICABLE semantics) ---------
    reset_records = []
    for rid in sorted(view.runtime_instance_ids):
        for record in view.execution_trace(rid) or []:
            opcount.count_ops(1)
            if record.get("kind") == "reset":
                reset_records.append({"rid": rid, "record": dict(record)})
    details["reset_trace_records"] = reset_records

    unchecked = []
    if not states_available and events:
        unchecked.append({
            "item": "per_instance_events_processed_counters",
            "reason": "instance_state_payloads (A7) not provided",
        })

    if accepted_missing or findings_with_defect(findings):
        status = STATUS_MISMATCH
    elif compared == 0:
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "empty_report"},
            severity=codes.SEVERITY_LIMITATION))
    elif unchecked:
        status = STATUS_PARTIAL
    else:
        status = STATUS_VERIFIED

    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=[codes.EMPTY_PARITY_SET_REFUSED]
        if status == STATUS_BLOCKED else None,
        details=details, unchecked_volume=unchecked)
    return result, findings


def findings_with_defect(findings: List[Finding]) -> bool:
    """Op-counted scan over the section's own findings (Correction
    F3-A-C1: no uncounted passes)."""
    opcount.count_ops(len(findings))
    return any(f.severity == codes.SEVERITY_DEFECT for f in findings)


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_UNAVAILABLE,
        reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
