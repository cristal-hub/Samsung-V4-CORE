# Section: position_context (A9 TC-1 via the SF-1 outcome channel).
#
# Evidence: per-event composition outcome records carrying the SF-1
# channel record["position_context"] = provenance + bootstrap_window +
# context envelope (PositionContext.as_jsonable()) or None; reset
# events carry the explicit NOT_APPLICABLE refusal
# RESET_EVENT_NO_PROVISIONING (D-F2-4).
#
# HistoricalContext is verified SEPARATELY (historical_context section).
# Q-3 is NOT decided here: absence of the channel -> honest
# NOT_COLLECTED; presence -> full verification of the channel parity.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_NOT_APPLICABLE, STATUS_VERIFIED)
from ..compare import position_context_id_valid, position_context_self_hash
from ..evidence import EvidenceView
from .. import opcount
from .base import (CheckContext, EVENT_TYPE_RESET,
                   count_defect_findings, report_precondition_failure)

_PROVIDER_STATUSES = ("OPEN", "FLAT", "MISSING", "INVALID")
_RESET_NOT_APPLICABLE = {
    "status": "NOT_APPLICABLE",
    "reason_code": "RESET_EVENT_NO_PROVISIONING",
    "reset_skipped": True,
}



def _build_position_context_record_index(records):
    """Build the SF-1 outcome index with instrument-scoped identity.

    Ordinary BAR/event records carry instrument_id in their TC-1
    provenance. RESET records intentionally carry only the explicit
    NOT_APPLICABLE marker, so their instrument is resolved through the
    runtime_instance_id observed on another record from the same run.
    If no such binding exists, the RESET record is not indexed: an
    unverifiable association must fail closed rather than cross-match.
    """
    runtime_instrument = {}
    ambiguous_runtime_ids = set()
    for record in records:
        opcount.count_ops(1)
        channel = record.get("position_context")
        instrument_id = (
            channel.get("instrument_id")
            if isinstance(channel, dict) else None
        )
        if instrument_id is None:
            instrument_id = record.get("instrument_id")
        rid = record.get("runtime_instance_id")
        if instrument_id is not None and rid is not None:
            instrument_id = str(instrument_id)
            previous = runtime_instrument.get(rid)
            if previous is not None and previous != instrument_id:
                ambiguous_runtime_ids.add(rid)
            else:
                runtime_instrument[rid] = instrument_id
    for rid in ambiguous_runtime_ids:
        opcount.count_ops(1)
        runtime_instrument.pop(rid, None)

    index = {}
    for record in records:
        opcount.count_ops(1)
        channel = record.get("position_context")
        instrument_id = (
            channel.get("instrument_id")
            if isinstance(channel, dict) else None
        )
        if instrument_id is None:
            instrument_id = record.get("instrument_id")
        if instrument_id is None:
            instrument_id = runtime_instrument.get(
                record.get("runtime_instance_id"))
        if instrument_id is None:
            continue
        key = (str(instrument_id), record.get("event_id"),
               record.get("sequence_number"))
        index.setdefault(key, []).append(record)
    return index


def check_position_context(view: EvidenceView, ctx: CheckContext,
                           ) -> "tuple[SectionResult, List[Finding]]":
    name = "position_context"
    findings: List[Finding] = []
    report = view.delivery_report
    records = view.composition_event_records
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure
    if records is None:
        result = SectionResult(
            name, STATUS_NOT_COLLECTED,
            reason_codes=[codes.SECTION_NOT_COLLECTED],
            details={"reason": "composition_event_records (SF-1 "
                               "position_context channel) not provided"})
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"reason": "SF-1 channel evidence absent"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    events = list(report.get("events") or [])
    record_index = _build_position_context_record_index(records)


    compared = 0
    mismatches = 0
    not_applicable_events = 0
    per_instrument: "dict[str, dict]" = {}

    for event in events:
        opcount.count_ops(1)
        instrument_id = str(event.get("instrument_id"))
        slice_state = per_instrument.setdefault(instrument_id, {
            "status": STATUS_VERIFIED, "compared_count": 0,
            "reason_codes": [], "details": {
                "not_applicable_events": 0},
        })
        key = (instrument_id, event.get("event_id"),
               event.get("sequence_number"))
        matches = record_index.get(key) or []
        if not matches:
            compared += 1
            mismatches += 1
            slice_state["status"] = STATUS_MISMATCH
            if codes.PAYLOAD_COVERAGE_MISMATCH not in \
                    slice_state["reason_codes"]:
                slice_state["reason_codes"].append(
                    codes.PAYLOAD_COVERAGE_MISMATCH)
            findings.append(Finding(
                name, codes.PAYLOAD_COVERAGE_MISMATCH,
                detail={"kind": "outcome_record_missing",
                        "event_id": event.get("event_id"),
                        "sequence_number":
                            event.get("sequence_number")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
            continue
        if len(matches) > 1:
            compared += 1
            mismatches += 1
            slice_state["status"] = STATUS_MISMATCH
            if codes.IDENTITY_DUPLICATE not in slice_state["reason_codes"]:
                slice_state["reason_codes"].append(
                    codes.IDENTITY_DUPLICATE)
            findings.append(Finding(
                name, codes.IDENTITY_DUPLICATE,
                detail={"kind": "outcome_record_duplicate",
                        "key": list(key)},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
            continue
        record = matches[0]
        channel = record.get("position_context")

        # reset event -> explicit NOT_APPLICABLE refusal required
        if event.get("event_type") == EVENT_TYPE_RESET:
            compared += 1
            if channel != _RESET_NOT_APPLICABLE:
                mismatches += 1
                slice_state["status"] = STATUS_MISMATCH
                if codes.PARITY_PROVENANCE_INVALID not in \
                        slice_state["reason_codes"]:
                    slice_state["reason_codes"].append(
                        codes.PARITY_PROVENANCE_INVALID)
                findings.append(Finding(
                    name, codes.PARITY_PROVENANCE_INVALID,
                    detail={"kind": "reset_channel",
                            "expected": "RESET_EVENT_NO_PROVISIONING",
                            "actual": channel},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
            else:
                slice_state["details"]["not_applicable_events"] += 1
                not_applicable_events += 1
            continue

        # accepted event -> channel block required
        compared += 1
        if not isinstance(channel, dict):
            mismatches += 1
            slice_state["status"] = STATUS_MISMATCH
            if codes.PAYLOAD_COVERAGE_MISMATCH not in \
                    slice_state["reason_codes"]:
                slice_state["reason_codes"].append(
                    codes.PAYLOAD_COVERAGE_MISMATCH)
            findings.append(Finding(
                name, codes.PAYLOAD_COVERAGE_MISMATCH,
                detail={"kind": "position_context_block_missing",
                        "event_id": event.get("event_id")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
            continue
        compared += _verify_channel_record(
            name, event, record, channel, instrument_id, slice_state,
            findings, view)

    defect_count = count_defect_findings(name, findings)
    if mismatches or defect_count:
        status = STATUS_MISMATCH
    elif compared == 0:
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "empty_report"},
            severity=codes.SEVERITY_LIMITATION))
    else:
        status = STATUS_VERIFIED

    opcount.count_ops(len(per_instrument or {}))
    slice_na_total = sum(
        (slice_state.get("details") or {}).get("not_applicable_events", 0)
        for slice_state in (per_instrument or {}).values())
    details = {
        "channel": "record['position_context'] (SF-1 outcome channel)",
        "not_applicable_events": not_applicable_events + slice_na_total,
    }
    section_codes = []
    for slice_state in (per_instrument or {}).values():
        for code in slice_state.get("reason_codes") or []:
            opcount.count_ops(1)
            if code not in section_codes:
                section_codes.append(code)
    if status == STATUS_BLOCKED and codes.EMPTY_PARITY_SET_REFUSED \
            not in section_codes:
        section_codes.append(codes.EMPTY_PARITY_SET_REFUSED)
    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=section_codes or None,
        details=details, per_instrument=per_instrument or None)
    return result, findings


def _verify_channel_record(name, event, record, channel, instrument_id,
                           slice_state, findings, view) -> int:
    """Verify one SF-1 channel record against the event identity and
    (when present) the TC-1 envelope integrity."""
    compared = 0

    # provenance anchor identity vs the event. Correction F3-A-C1
    # (D-F3-10): instrument_id is part of the instrument-scoped anchor
    # identity (the SF-1 wiring contract pins provenance.instrument_id
    # to the event instrument; exit_glue/position_context_wiring.py:
    # 352-383).
    anchor_fields = (
        ("event_id", event.get("event_id")),
        ("event_sequence_number", event.get("sequence_number")),
        ("event_stream_epoch", event.get("stream_epoch")),
        ("runtime_instance_id", record.get("runtime_instance_id")),
        ("execution_run_id", view.execution_run_id),
        ("instrument_id", event.get("instrument_id")),
    )
    mismatches = []
    for field, expected in anchor_fields:
        opcount.count_ops(1)
        compared += 1
        if channel.get(field) != expected:
            mismatches.append({"field": field,
                               "channel": channel.get(field),
                               "expected": expected})
    if mismatches:
        _flag(slice_state, codes.IDENTITY_MISMATCH)
        findings.append(Finding(
            name, codes.IDENTITY_MISMATCH,
            detail={"kind": "provenance_anchor",
                    "event_id": event.get("event_id"),
                    "mismatches": mismatches},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))

    provider_status = channel.get("provider_status")
    compared += 1
    if provider_status not in _PROVIDER_STATUSES:
        _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
        findings.append(Finding(
            name, codes.PARITY_PROVENANCE_INVALID,
            detail={"kind": "provider_status",
                    "value": provider_status,
                    "event_id": event.get("event_id")},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
        return compared

    envelope = channel.get("context")
    if provider_status in ("OPEN", "FLAT"):
        compared += 1
        if envelope is None:
            _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
            findings.append(Finding(
                name, codes.PARITY_PROVENANCE_INVALID,
                detail={"kind": "envelope_required",
                        "provider_status": provider_status,
                        "event_id": event.get("event_id")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
            return compared
        compared += _verify_envelope(
            name, event, channel, envelope, instrument_id,
            slice_state, findings)
    else:
        # MISSING/INVALID: envelope must be absent with a typed reason
        compared += 1
        if envelope is not None:
            _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
            findings.append(Finding(
                name, codes.PARITY_PROVENANCE_INVALID,
                detail={"kind": "envelope_forbidden",
                        "provider_status": provider_status,
                        "event_id": event.get("event_id")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
        elif not channel.get("reason"):
            _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
            findings.append(Finding(
                name, codes.PARITY_PROVENANCE_INVALID,
                detail={"kind": "typed_reason_required",
                        "provider_status": provider_status,
                        "event_id": event.get("event_id")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
        else:
            # honest per-event outcome proven by data (T-F2-BST /
            # T-F2-RST semantics): NOT_APPLICABLE slice
            slice_state["details"]["not_applicable_events"] = \
                slice_state["details"].get("not_applicable_events", 0) + 1
    return compared


def _verify_envelope(name, event, channel, envelope, instrument_id,
                     slice_state, findings) -> int:
    compared = 0
    # self-hash tamper detection (§6.1.3 class B)
    compared += 1
    recomputed = position_context_self_hash(envelope)
    if recomputed != envelope.get("position_state_sha256"):
        _flag(slice_state, codes.PARITY_INTEGRITY_MISMATCH)
        findings.append(Finding(
            name, codes.PARITY_INTEGRITY_MISMATCH,
            detail={"kind": "position_context_self_hash",
                    "event_id": event.get("event_id"),
                    "expected": recomputed,
                    "actual": envelope.get("position_state_sha256")},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
    # context_id derivation consistency (§6.1.4)
    compared += 1
    if not position_context_id_valid(envelope):
        _flag(slice_state, codes.PARITY_INTEGRITY_MISMATCH)
        findings.append(Finding(
            name, codes.PARITY_INTEGRITY_MISMATCH,
            detail={"kind": "context_id_derivation",
                    "event_id": event.get("event_id")},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
    # envelope vs provenance cross-consistency
    cross_fields = (
        ("instrument_id", channel.get("instrument_id")),
        ("execution_run_id", channel.get("execution_run_id")),
        ("runtime_instance_id", channel.get("runtime_instance_id")),
    )
    mismatches = []
    for field, expected in cross_fields:
        opcount.count_ops(1)
        compared += 1
        if expected is not None and \
                envelope.get(field) != expected:
            mismatches.append({"field": field,
                               "envelope": envelope.get(field),
                               "provenance": expected})
    if mismatches:
        _flag(slice_state, codes.IDENTITY_MISMATCH)
        findings.append(Finding(
            name, codes.IDENTITY_MISMATCH,
            detail={"kind": "envelope_vs_provenance",
                    "event_id": event.get("event_id"),
                    "mismatches": mismatches},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
    return compared


def _flag(slice_state: dict, reason_code: str) -> None:
    slice_state["status"] = STATUS_MISMATCH
    if reason_code not in slice_state["reason_codes"]:
        slice_state["reason_codes"].append(reason_code)


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_NOT_COLLECTED,
        reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
