# Section: historical_context (A9 TC-2 frozen envelopes, explicitly
# provided). Separate from PositionContext (SF-1 vs TC-2).
#
# Evidence: list of {envelope: HistoricalContext.as_jsonable(),
# provenance: HistoricalProvisioningProvenance (jsonable, optional)}.
#
# min_bars_required semantics are passed through verbatim (pure
# mechanism, no owner threshold invention): status INSUFFICIENT_HISTORY
# iff min_bars_required is not None and len(bars) < min_bars_required.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_VERIFIED)
from ..compare import historical_context_self_hash
from ..evidence import EvidenceView
from .. import opcount
from .base import (CheckContext, count_defect_findings,
                   report_precondition_failure)

_STATUS_COMPLETE = "COMPLETE"
_STATUS_INSUFFICIENT = "INSUFFICIENT_HISTORY"
_BAR_FIELDS = ("open", "high", "low", "close", "volume")


def check_historical_context(view: EvidenceView, ctx: CheckContext,
                             ) -> "tuple[SectionResult, List[Finding]]":
    name = "historical_context"
    findings: List[Finding] = []
    report = view.delivery_report
    contexts = view.historical_contexts
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure
    if not contexts:
        result = SectionResult(
            name, STATUS_NOT_COLLECTED,
            reason_codes=[codes.SECTION_NOT_COLLECTED],
            details={"reason": "TC-2 HistoricalContext envelopes not "
                               "provided (optional source A9; collected "
                               "only when exit wiring provisions them)"})
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"reason": "historical_contexts absent"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    # report record index per instrument: (instrument_id) ->
    # {sequence_number: event} — O(N) one pass, op-counted.
    events = list(report.get("events") or [])
    by_instrument: "dict[str, dict]" = {}
    for event in events:
        opcount.count_ops(1)
        by_instrument.setdefault(
            str(event.get("instrument_id")), {})[
            event.get("sequence_number")] = event

    compared = 0
    mismatches = 0
    per_instrument: "dict[str, dict]" = {}

    for position, item in enumerate(contexts):
        opcount.count_ops(1)
        envelope = item.get("envelope") if isinstance(item, dict) \
            else None
        provenance = item.get("provenance") \
            if isinstance(item, dict) else None
        if not isinstance(envelope, dict):
            mismatches += 1
            findings.append(Finding(
                name, codes.SOURCE_READ_FAILED,
                detail={"kind": "envelope_shape", "position": position},
                severity=codes.SEVERITY_DEFECT))
            continue
        instrument_id = str(envelope.get("instrument_id"))
        slice_state = per_instrument.setdefault(instrument_id, {
            "status": STATUS_VERIFIED, "compared_count": 0,
            "reason_codes": [], "details": {},
        })

        # self-hash tamper detection (ATD-9)
        compared += 1
        recomputed = historical_context_self_hash(envelope)
        if recomputed != envelope.get("historical_context_sha256"):
            mismatches += 1
            _flag(slice_state, codes.PARITY_INTEGRITY_MISMATCH)
            findings.append(Finding(
                name, codes.PARITY_INTEGRITY_MISMATCH,
                detail={"kind": "historical_context_self_hash",
                        "position": position},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))

        # run binding
        compared += 1
        if envelope.get("execution_run_id") != view.execution_run_id:
            mismatches += 1
            _flag(slice_state, codes.RUN_BINDING_MISMATCH)
            findings.append(Finding(
                name, codes.RUN_BINDING_MISMATCH,
                detail={"kind": "envelope_execution_run_id",
                        "position": position},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
        compared += 1
        if envelope.get("runtime_instance_id") not in \
                view.runtime_instance_ids:
            mismatches += 1
            _flag(slice_state, codes.CERTIFICATE_CARRIER_MISMATCH)
            findings.append(Finding(
                name, codes.CERTIFICATE_CARRIER_MISMATCH,
                detail={"kind": "envelope_rid", "position": position,
                        "rid": envelope.get("runtime_instance_id")},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))

        # bound_event authenticity (wiring mirror)
        bound = envelope.get("bound_event") or {}
        compared += 1
        instrument_records = by_instrument.get(instrument_id, {})
        bound_event = instrument_records.get(
            bound.get("sequence_number"))
        if bound_event is None or \
                bound_event.get("event_id") != bound.get("event_id"):
            mismatches += 1
            _flag(slice_state, codes.IDENTITY_MISMATCH)
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "bound_event_not_authentic",
                        "position": position,
                        "bound_event": bound},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))

        # bars mirror vs report records (bit-exact OHLCV + event_time)
        bars = envelope.get("bars") or []
        for bar_index, bar in enumerate(bars):
            opcount.count_ops(1)
            compared += 6
            report_event = instrument_records.get(
                bar.get("sequence_number"))
            if report_event is None:
                mismatches += 1
                _flag(slice_state, codes.IDENTITY_MISMATCH)
                findings.append(Finding(
                    name, codes.IDENTITY_MISMATCH,
                    detail={"kind": "bar_not_in_report",
                            "position": position,
                            "bar_index": bar_index,
                            "sequence_number":
                                bar.get("sequence_number")},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
                continue
            problems = []
            if bar.get("event_time") != report_event.get("event_time"):
                problems.append({"field": "event_time",
                                 "envelope": bar.get("event_time"),
                                 "report":
                                     report_event.get("event_time")})
            for field in _BAR_FIELDS:
                opcount.count_ops(1)
                if bar.get(field) != report_event.get(field):
                    problems.append({"field": field,
                                     "envelope": bar.get(field),
                                     "report":
                                         report_event.get(field)})
            if problems:
                mismatches += 1
                _flag(slice_state, codes.PAYLOAD_FIELD_MISMATCH)
                findings.append(Finding(
                    name, codes.PAYLOAD_FIELD_MISMATCH,
                    detail={"kind": "bar_mirror",
                            "position": position,
                            "bar_index": bar_index,
                            "mismatches": problems},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))

        # oldest/newest sequence consistency
        compared += 2
        if bars:
            if envelope.get("oldest_sequence") != \
                    bars[0].get("sequence_number") or \
                    envelope.get("newest_sequence") != \
                    bars[-1].get("sequence_number"):
                mismatches += 1
                _flag(slice_state, codes.IDENTITY_MISMATCH)
                findings.append(Finding(
                    name, codes.IDENTITY_MISMATCH,
                    detail={"kind": "oldest_newest_sequence",
                            "position": position,
                            "oldest": envelope.get("oldest_sequence"),
                            "newest": envelope.get("newest_sequence"),
                            "first_bar": bars[0].get("sequence_number"),
                            "last_bar":
                                bars[-1].get("sequence_number")},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))

        # status vs min_bars_required (pass-through semantics)
        min_bars = None
        if isinstance(provenance, dict):
            min_bars = provenance.get("min_bars_required")
        status_value = envelope.get("status")
        compared += 1
        if min_bars is not None:
            expected_status = _STATUS_INSUFFICIENT \
                if len(bars) < min_bars else _STATUS_COMPLETE
            if status_value != expected_status:
                mismatches += 1
                _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
                findings.append(Finding(
                    name, codes.PARITY_PROVENANCE_INVALID,
                    detail={"kind": "status_vs_min_bars",
                            "position": position,
                            "status": status_value,
                            "expected": expected_status,
                            "min_bars_required": min_bars,
                            "bars": len(bars)},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
        elif status_value not in (_STATUS_COMPLETE, _STATUS_INSUFFICIENT):
            mismatches += 1
            _flag(slice_state, codes.PARITY_PROVENANCE_INVALID)
            findings.append(Finding(
                name, codes.PARITY_PROVENANCE_INVALID,
                detail={"kind": "status_vocabulary",
                        "position": position,
                        "status": status_value},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))

    defect_count = count_defect_findings(name, findings)
    if mismatches or defect_count:
        status = STATUS_MISMATCH
    elif compared == 0:
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "no_verifiable_envelopes"},
            severity=codes.SEVERITY_LIMITATION))
    else:
        status = STATUS_VERIFIED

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
        details={"envelopes": len(contexts)},
        per_instrument=per_instrument or None)
    return result, findings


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
