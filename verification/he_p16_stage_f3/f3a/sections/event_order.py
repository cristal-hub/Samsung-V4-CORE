# Section: event_order (A1 ordering rule + per-лента order parity).
#
# Declared volume: pairwise non-decreasing order of DeliveryReport
# events under the documented ordering rule
# "(parse_event_time(event_time), figi)" (HE-2-A; canonical UTC ISO-8601
# strings compare lexicographically == chronologically), plus per-
# instance trace and per-instrument certificate sequence monotonicity.
# O(N) positional passes (D-F3-9).

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_UNAVAILABLE,
                        STATUS_VERIFIED)
from ..evidence import EvidenceView
from .. import opcount
from .base import (CheckContext, EVENT_TYPE_BAR_CLOSED,
                   event_slice, events_by_instrument,
                   report_precondition_failure)


def check_event_order(view: EvidenceView, ctx: CheckContext,
                      ) -> "tuple[SectionResult, List[Finding]]":
    name = "event_order"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    events = list(report.get("events") or [])
    compared = 0
    inversions: List[dict] = []

    # --- report ordering rule (event_time, figi) --------------------------
    per_instrument: "dict[str, dict]" = {}
    for index in range(len(events) - 1):
        opcount.count_ops(1)
        compared += 1
        left, right = events[index], events[index + 1]
        left_key = (str(left.get("event_time")),
                    str(left.get("figi")))
        right_key = (str(right.get("event_time")),
                     str(right.get("figi")))
        if left_key > right_key:
            inversion = {
                "position": index,
                "left": {"event_id": left.get("event_id"),
                         "event_time": left.get("event_time"),
                         "figi": left.get("figi")},
                "right": {"event_id": right.get("event_id"),
                          "event_time": right.get("event_time"),
                          "figi": right.get("figi")},
            }
            if left_key[0] == right_key[0]:
                inversion["kind"] = "tiebreak_violation"
                code = codes.ORDER_TIEBREAK_VIOLATION
            else:
                inversion["kind"] = "time_inversion"
                code = codes.ORDER_INVERSION
            inversions.append(inversion)
            findings.append(Finding(
                name, code, detail=inversion,
                instrument_id=right.get("instrument_id"),
                severity=codes.SEVERITY_DEFECT))
        instrument_id = str(right.get("instrument_id"))
        slice_state = per_instrument.setdefault(
            instrument_id, event_slice(name, STATUS_VERIFIED, 0))
        slice_state["compared_count"] = \
            slice_state.get("compared_count", 0) + 1
        if inversions and inversions[-1].get("position") == index:
            slice_state["status"] = STATUS_MISMATCH
            slice_state["reason_codes"] = [code]

    # --- per-instance trace sequence monotonicity --------------------------
    for rid in sorted(view.runtime_instance_ids):
        trace = view.execution_trace(rid) or []
        opcount.count_ops(len(trace))
        event_records = [record for record in trace
                         if record.get("kind") == "event"]
        compared += _check_monotonic(
            event_records, "sequence_number",
            detail_kind="trace_sequence_inversion",
            instrument_id=_rid_instrument(view, rid),
            findings=findings, name=name)

    # --- per-instrument certificate sequence monotonicity -------------------
    logs = view._bundle.get("certification_logs")
    if logs is not None:
        for rid in sorted(logs.keys()):
            opcount.count_ops(1)
            certificates = view.certification_log(rid) or []
            instrument_id = _rid_instrument(
                view, rid, certificates)
            compared += _check_monotonic(
                certificates, "sequence_number",
                detail_kind="certificate_sequence_inversion",
                instrument_id=instrument_id,
                findings=findings, name=name)

    if inversions:
        status = STATUS_MISMATCH
    elif compared == 0:
        # 0 or 1 events: no order comparison performed -> cannot be
        # VERIFIED (B-8 fail-closed refusal).
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "no_order_pairs", "events": len(events)},
            severity=codes.SEVERITY_LIMITATION))
    else:
        status = STATUS_VERIFIED

    section_codes = []
    opcount.count_ops(len(findings))
    section_codes = [finding.reason_code for finding in findings
                     if finding.severity == codes.SEVERITY_DEFECT]
    if status == STATUS_BLOCKED and codes.EMPTY_PARITY_SET_REFUSED \
            not in section_codes:
        section_codes.append(codes.EMPTY_PARITY_SET_REFUSED)
    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=section_codes or None,
        details={"ordering_rule_reported": report.get("ordering_rule"),
                 "ordering_rule_checked":
                     "(event_time, figi) lexicographic non-decreasing; "
                     "canonical UTC ISO-8601 strings"},
        per_instrument=per_instrument or None)
    return result, findings


def _check_monotonic(records: "list[Mapping_like]",
                     field: str, detail_kind: str,
                     instrument_id, findings, name) -> int:
    """Pairwise non-decreasing check on one field. Returns number of
    comparisons performed."""
    compared = 0
    for index in range(len(records) - 1):
        opcount.count_ops(1)
        compared += 1
        left = records[index].get(field)
        right = records[index + 1].get(field)
        if left is not None and right is not None and left > right:
            findings.append(Finding(
                name, codes.ORDER_INVERSION,
                detail={"kind": detail_kind, "position": index,
                        "left": {field: left,
                                 "event_id":
                                     records[index].get("event_id")},
                        "right": {field: right,
                                  "event_id":
                                      records[index + 1].get("event_id")}},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
    return compared


def _rid_instrument(view: EvidenceView, rid: str,
                    certificates=None):
    """Instrument id associated with a rid (from certificates or
    progression views; None if unknown)."""
    if certificates:
        for certificate in certificates:
            opcount.count_ops(1)
            instrument_id = certificate.get("instrument_id")
            if instrument_id:
                return str(instrument_id)
    progression = view.progression_view(rid)
    if progression and progression.get("instrument_id"):
        return str(progression["instrument_id"])
    return None


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_UNAVAILABLE,
        reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
