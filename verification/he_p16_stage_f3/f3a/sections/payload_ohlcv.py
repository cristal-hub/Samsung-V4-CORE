# Section: payload_ohlcv (A4 parity лента <-> A1 report OHLCV <->
# A7/A5 witnesses). Bit-level, five fields, no tolerance (Correction
# 02). Non-BAR records are documented limitations (GAP-AUD-01), never
# hidden.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_PARTIAL, STATUS_UNAVAILABLE,
                        STATUS_VERIFIED)
from ..evidence import EvidenceView
from .. import opcount
from ..compare import (parity_dict_shape_valid, parity_integrity_sha256,
                       validate_payload_ohlcv)
from .base import (CheckContext, EVENT_TYPE_BAR_CLOSED, event_slice,
                   events_by_instrument, report_precondition_failure)

_PARITY_SHAPE_INVALID = "PARITY_RESTORE_SHAPE_INVALID"


def check_payload_ohlcv(view: EvidenceView, ctx: CheckContext,
                        ) -> "tuple[SectionResult, List[Finding]]":
    name = "payload_ohlcv"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    parity_available = any(
        view.parity_log(rid) is not None
        for rid in view.runtime_instance_ids)
    if not parity_available:
        # Q-3: contour not wired into the composition -> honest
        # NOT_COLLECTED (never MISMATCH, never VERIFIED).
        result = SectionResult(
            name, STATUS_NOT_COLLECTED,
            reason_codes=[codes.SECTION_NOT_COLLECTED],
            details={"reason": "parity_log ленты not provided "
                               "(F1 contour not connected; Q-3)"})
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"reason": "parity_log ленты absent"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    compared = 0
    mismatches = 0
    per_instrument: "dict[str, dict]" = {}
    non_bar_skipped = 0
    unchecked: List[dict] = []
    witness_checked = True
    contour_state_checked = True

    bar_events = events_by_instrument(report,
                                      event_type=EVENT_TYPE_BAR_CLOSED)
    non_bar_skipped = len(list(report.get("events") or [])) - sum(
        len(items) for items in bar_events.values())

    for rid in sorted(view.runtime_instance_ids):
        parity = view.parity_log(rid)
        certificates = view.certification_log(rid)
        if parity is None:
            continue
        instrument_id = _rid_instrument(view, rid)
        slice_state = per_instrument.setdefault(
            str(instrument_id),
            event_slice(name, STATUS_VERIFIED, 0))
        instrument_id_str = str(instrument_id)

        report_events = bar_events.get(instrument_id, [])

        # --- coverage ------------------------------------------------------
        if certificates is not None and len(parity) != len(certificates):
            mismatches += 1
            _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
            findings.append(Finding(
                name, codes.PAYLOAD_COVERAGE_MISMATCH,
                detail={"kind": "parity_certificates_length",
                        "rid": rid, "parity": len(parity),
                        "certificates": len(certificates)},
                instrument_id=instrument_id_str,
                severity=codes.SEVERITY_DEFECT))
        if len(parity) != len(report_events):
            # wired-but-empty or foreign лента: fail-closed coverage
            # refusal ("пустая лента ≠ пустая проверка")
            mismatches += 1
            _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
            findings.append(Finding(
                name, codes.PAYLOAD_COVERAGE_MISMATCH,
                detail={"kind": "parity_report_length", "rid": rid,
                        "parity": len(parity),
                        "report_bar_closed": len(report_events)},
                instrument_id=instrument_id_str,
                severity=codes.SEVERITY_DEFECT))

        # --- positional comparison ------------------------------------------
        for position, observation in enumerate(parity):
            opcount.count_ops(1)
            if not parity_dict_shape_valid(observation):
                mismatches += 1
                _flag(slice_state, _PARITY_SHAPE_INVALID)
                findings.append(Finding(
                    name, _PARITY_SHAPE_INVALID,
                    detail={"kind": "shape", "position": position},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
                continue
            provenance = {field: observation.get(field)
                          for field in ("event_id", "sequence_number",
                                        "runtime_instance_id",
                                        "execution_run_id",
                                        "instrument_id", "stream_epoch")}
            ohlcv = {field: observation.get(field)
                     for field in ("open", "high", "low", "close",
                                   "volume")}

            # integrity digest recompute (Correction 03 mirror)
            compared += 1
            recomputed = parity_integrity_sha256(provenance, ohlcv)
            if recomputed != observation.get("integrity_sha256"):
                mismatches += 1
                _flag(slice_state, codes.PARITY_INTEGRITY_MISMATCH)
                findings.append(Finding(
                    name, codes.PARITY_INTEGRITY_MISMATCH,
                    detail={"kind": "integrity_sha256",
                            "position": position,
                            "event_id": provenance["event_id"]},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))

            # strict OHLCV values
            problems = validate_payload_ohlcv(ohlcv)
            compared += 5
            if problems:
                mismatches += 1
                _flag(slice_state, problems[0])
                findings.append(Finding(
                    name, problems[0],
                    detail={"kind": "ohlcv_values", "position": position,
                            "ohlcv": ohlcv},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))

            # provenance binding
            if provenance["runtime_instance_id"] != rid:
                mismatches += 1
                _flag(slice_state, codes.CERTIFICATE_CARRIER_MISMATCH)
                findings.append(Finding(
                    name, codes.CERTIFICATE_CARRIER_MISMATCH,
                    detail={"kind": "parity_rid", "position": position,
                            "parity_rid":
                                provenance["runtime_instance_id"],
                            "carrier": rid},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
            if provenance["execution_run_id"] != view.execution_run_id:
                mismatches += 1
                _flag(slice_state, codes.RUN_BINDING_MISMATCH)
                findings.append(Finding(
                    name, codes.RUN_BINDING_MISMATCH,
                    detail={"kind": "parity_execution_run_id",
                            "position": position},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))

            # OHLCV vs the report record with the same identity
            match = _find_report_event(report_events, provenance)
            compared += 5
            if match is None:
                mismatches += 1
                _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
                findings.append(Finding(
                    name, codes.PAYLOAD_COVERAGE_MISMATCH,
                    detail={"kind": "parity_report_binding",
                            "position": position,
                            "event_id": provenance["event_id"],
                            "sequence_number":
                                provenance["sequence_number"]},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
            else:
                field_mismatches = [
                    {"field": field, "parity": ohlcv.get(field),
                     "report": match.get(field)}
                    for field in ("open", "high", "low", "close",
                                  "volume")
                    if ohlcv.get(field) != match.get(field)]
                if field_mismatches:
                    mismatches += 1
                    _flag(slice_state, codes.PAYLOAD_FIELD_MISMATCH)
                    findings.append(Finding(
                        name, codes.PAYLOAD_FIELD_MISMATCH,
                        detail={"kind": "ohlcv_vs_report",
                                "event_id": provenance["event_id"],
                                "mismatches": field_mismatches},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_DEFECT))

        # --- A7 runtime witness (tail-only by construction) -------------------
        witness = view.instance_state_payload(rid)
        if witness is None:
            witness_checked = False
        elif parity:
            compared += _compare_witness(
                name, rid, instrument_id_str, witness, parity[-1],
                "instance_witness_last_bar", slice_state, findings,
                mismatches_flag=True)
        # --- A5 contour state last_bar tail mirror ----------------------------
        contour = view.carrier_state_payload(rid)
        if contour is None:
            contour_state_checked = False
        elif parity:
            compared += _compare_witness(
                name, rid, instrument_id_str, contour, parity[-1],
                "carrier_state_last_bar", slice_state, findings,
                mismatches_flag=True)

        # --- optional live-correlation verdict corroboration -------------------
        verdict = view.correlation_verdict(rid)
        if verdict is not None and parity:
            compared += _crosscheck_verdict(
                name, rid, instrument_id_str, verdict, parity,
                certificates, slice_state, findings)

    if not witness_checked:
        unchecked.append({
            "item": "runtime_witness_tail_last_bar",
            "reason": "instance_state_payloads (A7) not provided",
        })
    if not contour_state_checked:
        unchecked.append({
            "item": "carrier_state_last_bar_tail_mirror",
            "reason": "carrier_state_payloads (A5) not provided",
        })

    defect_count = sum(
        1 for finding in findings
        if finding.section == name
        and finding.severity == codes.SEVERITY_DEFECT)
    if mismatches or defect_count:
        status = STATUS_MISMATCH
    elif compared == 0:
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "wired_but_empty_volume"},
            severity=codes.SEVERITY_LIMITATION))
    elif unchecked:
        status = STATUS_PARTIAL
    else:
        status = STATUS_VERIFIED

    details = {
        "compared_fields": 5,
        "non_bar_closed_records_skipped": non_bar_skipped,
        "gap_aud_01": "non-BAR records are outside payload parity "
                      "volume (accepted limitation; MDU witness "
                      "strengthening = OD-RT-2, F3-B scope)",
    }
    section_codes = []
    for slice_state in (per_instrument or {}).values():
        for code in slice_state.get("reason_codes") or []:
            if code not in section_codes:
                section_codes.append(code)
    if status == STATUS_BLOCKED and codes.EMPTY_PARITY_SET_REFUSED \
            not in section_codes:
        section_codes.append(codes.EMPTY_PARITY_SET_REFUSED)
    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=section_codes or None,
        details=details, per_instrument=per_instrument or None,
        unchecked_volume=unchecked)
    if non_bar_skipped:
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"kind": "non_bar_records_documented",
                    "count": non_bar_skipped,
                    "limitation": "GAP-AUD-01"},
            severity=codes.SEVERITY_INFO))
    return result, findings


def _compare_witness(name, rid, instrument_id, witness, observation,
                     kind, slice_state, findings, mismatches_flag) -> int:
    """Tail witness: state last_bar (5 OHLCV) vs last parity
    observation (C04-B semantics)."""
    opcount.count_ops(5)
    state_last_bar = witness.get("last_bar") or {}
    mismatches = []
    for field in ("open", "high", "low", "close", "volume"):
        if state_last_bar.get(field) != observation.get(field):
            mismatches.append({"field": field,
                               "state": state_last_bar.get(field),
                               "parity": observation.get(field)})
    event_id_mismatch = (witness.get("last_event") or {}).get(
        "event_id") != observation.get("event_id") \
        if kind == "instance_witness_last_bar" else False
    if mismatches or event_id_mismatch:
        _flag(slice_state, codes.RUNTIME_WITNESS_MISMATCH)
        findings.append(Finding(
            name, codes.RUNTIME_WITNESS_MISMATCH,
            detail={"kind": kind, "rid": rid,
                    "fields": mismatches,
                    "last_event_id_mismatch": event_id_mismatch},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
        return 6
    return 6


def _crosscheck_verdict(name, rid, instrument_id, verdict, parity,
                        certificates, slice_state, findings) -> int:
    """Corroborate an externally produced correlate_delivery_report
    verdict (jsonable) against harness own observations."""
    compared = 0
    refusal = verdict.get("refusal_code")
    if refusal:
        _flag(slice_state, refusal)
        findings.append(Finding(
            name, refusal,
            detail={"kind": "live_correlation_refusal", "rid": rid,
                    "detail": verdict.get("detail")},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
        compared += 1
        return compared
    observed_count = verdict.get("certificate_count")
    if observed_count is not None and certificates is not None \
            and observed_count != len(certificates):
        _flag(slice_state, codes.IDENTITY_MISMATCH)
        findings.append(Finding(
            name, codes.IDENTITY_MISMATCH,
            detail={"kind": "verdict_certificate_count", "rid": rid,
                    "verdict": observed_count,
                    "own": len(certificates)},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
    compared += 1
    return compared


def _find_report_event(report_events, provenance):
    """O(1) expected; linear scan fallback (report ленты are small
    per instrument in evidence bundles; index built by identity.py
    for O(N) paths)."""
    for event in report_events:
        if event.get("event_id") == provenance["event_id"] and \
                event.get("sequence_number") == \
                provenance["sequence_number"]:
            return event
    return None


def _flag(slice_state: dict, reason_code: str) -> None:
    slice_state["status"] = STATUS_MISMATCH
    codes_list = slice_state.setdefault("reason_codes", [])
    if reason_code not in codes_list:
        codes_list.append(reason_code)


def _rid_instrument(view: EvidenceView, rid: str):
    certificates = view.certification_log(rid)
    if certificates:
        for certificate in certificates:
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
