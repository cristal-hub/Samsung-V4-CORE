# Section: progression (A5 progression views <-> A3 certificate ленты
# <-> contour state consistency).

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_PARTIAL, STATUS_UNAVAILABLE,
                        STATUS_VERIFIED)
from ..evidence import EvidenceView
from .. import opcount
from .base import (CheckContext, build_report_bar_index,
                   count_defect_findings, report_precondition_failure)


def check_progression(view: EvidenceView, ctx: CheckContext,
                      ) -> "tuple[SectionResult, List[Finding]]":
    name = "progression"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    views_available = False
    for rid in view.runtime_instance_ids:
        opcount.count_ops(1)
        if view.progression_view(rid) is not None:
            views_available = True
            break
    if not views_available:
        result = SectionResult(
            name, STATUS_NOT_COLLECTED,
            reason_codes=[codes.SECTION_NOT_COLLECTED],
            details={"reason": "progression_views not provided "
                               "(F1 contour not connected; Q-3)"})
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"reason": "progression_views absent"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    compared = 0
    mismatches = 0
    empty_refusal = False
    per_instrument: "dict[str, dict]" = {}
    unchecked: List[dict] = []
    segments_seen = False

    # ONE O(N) pass over report events (Correction F3-A-C1: the
    # zero-certificate branch previously rescanned ALL report events
    # per rid — O(I×N); now a counted index built once — O(N)).
    _bar_index, bar_counts, _non_bar = build_report_bar_index(report)

    for rid in sorted(view.runtime_instance_ids):
        opcount.count_ops(1)
        progression = view.progression_view(rid)
        if progression is None:
            continue
        certificates = view.certification_log(rid)
        instrument_id = progression.get("instrument_id")
        instrument_id_str = str(instrument_id)
        slice_state = {
            "status": STATUS_VERIFIED, "compared_count": 0,
            "reason_codes": [], "details": {},
        }
        per_instrument[instrument_id_str] = slice_state

        # --- run binding of the progression view ---------------------------
        compared += 1
        if progression.get("execution_run_id") != view.execution_run_id:
            mismatches += 1
            _flag(slice_state, codes.RUN_BINDING_MISMATCH)
            findings.append(Finding(
                name, codes.RUN_BINDING_MISMATCH,
                detail={"kind": "progression_execution_run_id",
                        "rid": rid},
                instrument_id=instrument_id_str,
                severity=codes.SEVERITY_DEFECT))
        compared += 1
        if progression.get("runtime_instance_id") != rid:
            mismatches += 1
            _flag(slice_state, codes.CERTIFICATE_CARRIER_MISMATCH)
            findings.append(Finding(
                name, codes.CERTIFICATE_CARRIER_MISMATCH,
                detail={"kind": "progression_rid", "rid": rid},
                instrument_id=instrument_id_str,
                severity=codes.SEVERITY_DEFECT))
        if progression.get("stream_epoch") is not None and \
                progression.get("stream_epoch") != view.stream_epoch:
            compared += 1
            mismatches += 1
            _flag(slice_state, codes.IDENTITY_MISMATCH)
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "progression_stream_epoch",
                        "rid": rid,
                        "view": progression.get("stream_epoch"),
                        "run": view.stream_epoch},
                instrument_id=instrument_id_str,
                severity=codes.SEVERITY_DEFECT))

        if certificates is None:
            unchecked.append({
                "item": f"progression_vs_certificates[{rid}]",
                "reason": "certification_logs (A3) not provided",
            })
        else:
            compared += 2
            progression_count = progression.get("progression_count")
            if progression_count != len(certificates):
                mismatches += 1
                _flag(slice_state,
                      codes.CORRELATION_PROGRESSION_MISMATCH)
                findings.append(Finding(
                    name, codes.CORRELATION_PROGRESSION_MISMATCH,
                    detail={"kind": "progression_count", "rid": rid,
                            "progression_count": progression_count,
                            "certificates": len(certificates)},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
            if certificates:
                last = certificates[-1]
                compared += 2
                if progression.get("last_bar_event_id") != \
                        last.get("event_id"):
                    mismatches += 1
                    _flag(slice_state,
                          codes.CORRELATION_PROGRESSION_MISMATCH)
                    findings.append(Finding(
                        name, codes.CORRELATION_PROGRESSION_MISMATCH,
                        detail={"kind": "last_bar_event_id",
                                "rid": rid,
                                "progression":
                                    progression.get("last_bar_event_id"),
                                "certificate": last.get("event_id")},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_DEFECT))
                if progression.get("last_bar_sequence_number") != \
                        last.get("sequence_number"):
                    mismatches += 1
                    _flag(slice_state,
                          codes.CORRELATION_PROGRESSION_MISMATCH)
                    findings.append(Finding(
                        name, codes.CORRELATION_PROGRESSION_MISMATCH,
                        detail={"kind": "last_bar_sequence_number",
                                "rid": rid,
                                "progression": progression.get(
                                    "last_bar_sequence_number"),
                                "certificate":
                                    last.get("sequence_number")},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_DEFECT))
            else:
                # B-8 family: wired contour with zero certificates.
                # Distinguish consistent emptiness (report has no
                # BAR_CLOSED events for this instrument -> honest
                # refusal to certify) from coverage defect (report HAS
                # bars the contour never certified).
                report_bars = bar_counts.get(instrument_id, 0)
                if report_bars > 0:
                    mismatches += 1
                    _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
                    findings.append(Finding(
                        name, codes.PAYLOAD_COVERAGE_MISMATCH,
                        detail={"kind": "zero_certificates_with_bars",
                                "rid": rid, "report_bar_closed":
                                    report_bars},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_DEFECT))
                else:
                    empty_refusal = True
                    _flag(slice_state, codes.EMPTY_PARITY_SET_REFUSED)
                    findings.append(Finding(
                        name, codes.EMPTY_PARITY_SET_REFUSED,
                        detail={"kind": "zero_certificates_wired_contour",
                                "rid": rid},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_LIMITATION))

        # --- contour state consistency (A5 state_payload last_bar) ---------
        contour = view.carrier_state_payload(rid)
        if contour is None:
            unchecked.append({
                "item": f"contour_state_last_bar[{rid}]",
                "reason": "carrier_state_payloads (A5) not provided",
            })
        else:
            compared += 1
            contour_last = contour.get("last_bar") or {}
            progression_last_event = progression.get(
                "last_bar_event_id")
            state_last_event = (contour.get("last_event") or {}).get(
                "event_id")
            if progression_last_event is not None and \
                    state_last_event is not None and \
                    progression_last_event != state_last_event:
                mismatches += 1
                _flag(slice_state,
                      codes.SOURCE_CONTOUR_STATE_INCONSISTENT)
                findings.append(Finding(
                    name, codes.SOURCE_CONTOUR_STATE_INCONSISTENT,
                    detail={"kind": "contour_last_bar_vs_progression",
                            "rid": rid,
                            "progression": progression_last_event,
                            "state": state_last_event},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))

        # --- optional live-correlation verdict corroboration ----------------
        verdict = view.correlation_verdict(rid)
        if verdict is not None:
            compared += 1
            refusal = verdict.get("refusal_code")
            if refusal:
                mismatches += 1
                _flag(slice_state, refusal)
                findings.append(Finding(
                    name, refusal,
                    detail={"kind": "live_correlation_refusal",
                            "rid": rid,
                            "detail": verdict.get("detail")},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
            elif verdict.get("progression_count") is not None and \
                    verdict.get("progression_count") != \
                    progression.get("progression_count"):
                mismatches += 1
                _flag(slice_state,
                      codes.CORRELATION_PROGRESSION_MISMATCH)
                findings.append(Finding(
                    name, codes.CORRELATION_PROGRESSION_MISMATCH,
                    detail={"kind": "verdict_progression_count",
                            "rid": rid,
                            "verdict": verdict.get("progression_count"),
                            "own": progression.get("progression_count")},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))

    defect_count = count_defect_findings(name, findings)
    # consistent empty volume on a wired contour (all slices refused):
    # the scan over slices is op-counted (Correction F3-A-C1)
    opcount.count_ops(len(per_instrument))
    all_slices_refused = bool(per_instrument) and all(
        codes.EMPTY_PARITY_SET_REFUSED in
        (state.get("reason_codes") or [])
        for state in per_instrument.values())
    if mismatches or defect_count:
        status = STATUS_MISMATCH
    elif empty_refusal and all_slices_refused:
        # consistent empty volume on a wired contour: honest refusal
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "wired_but_empty_volume"},
            severity=codes.SEVERITY_LIMITATION))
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
        details={"segments_seen": segments_seen},
        per_instrument=per_instrument or None,
        unchecked_volume=unchecked)
    return result, findings


def _flag(slice_state: dict, reason_code: str) -> None:
    slice_state["status"] = STATUS_MISMATCH
    codes_list = slice_state.setdefault("reason_codes", [])
    if reason_code not in codes_list:
        codes_list.append(reason_code)


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_UNAVAILABLE,
        reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
