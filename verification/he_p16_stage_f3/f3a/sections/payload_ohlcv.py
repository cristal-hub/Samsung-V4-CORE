# Section: payload_ohlcv (A4 parity лента <-> A1 report OHLCV <->
# A7/A5 witnesses). Bit-level, five fields, no tolerance (Correction
# 02). Non-BAR records are documented limitations (GAP-AUD-01), never
# hidden.
#
# Correction F3-A-C1 (owner BLOCKER: claimed O(N) not observed): the
# per-observation linear scan _find_report_event() is REPLACED by ONE
# O(N) hash index over the report BAR_CLOSED events keyed by the
# instrument-scoped identity key (instrument_id, event_id,
# sequence_number) built in a single pass (D-F3-9, D-F3-10). Every
# indexing/search/comparison pass is reflected in the operation
# counters.

from __future__ import annotations

from typing import List, Mapping

from .. import codes, opcount
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_PARTIAL, STATUS_UNAVAILABLE,
                        STATUS_VERIFIED)
from ..compare import (parity_dict_shape_valid, parity_integrity_sha256,
                       validate_payload_ohlcv)
from ..evidence import EvidenceView
from ..identity import PARITY_OHLCV_FIELDS, PARITY_PROVENANCE_FIELDS
from .base import (CheckContext, build_report_bar_index,
                   count_defect_findings, event_slice,
                   report_precondition_failure)

_PARITY_SHAPE_INVALID = "PARITY_RESTORE_SHAPE_INVALID"


def lookup_report_event(bar_index: Mapping, provenance: Mapping):
    """O(1)-expected hash lookup by the instrument-scoped identity key
    (instrument_id, event_id, sequence_number). Returns the list of
    report events carrying that exact identity (empty list = no match;
    len > 1 = duplicate report identity). Module-level function so the
    complexity tests can inject a counted quadratic probe and prove the
    growth tests detect it (F3-T20)."""
    opcount.count_ops(1)
    key = (provenance.get("instrument_id"), provenance.get("event_id"),
           provenance.get("sequence_number"))
    return bar_index.get(key) or []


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

    parity_available = False
    for rid in view.runtime_instance_ids:
        opcount.count_ops(1)
        if view.parity_log(rid) is not None:
            parity_available = True
            break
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
    unchecked: List[dict] = []
    witness_checked = True
    contour_state_checked = True

    # --- ONE O(N) instrument-scoped index (Correction F3-A-C1) -----------
    bar_index, bar_counts, non_bar_skipped = build_report_bar_index(
        report)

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

        report_bar_count = bar_counts.get(instrument_id, 0)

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
        if len(parity) != report_bar_count:
            # wired-but-empty or foreign лента: fail-closed coverage
            # refusal ("пустая лента ≠ пустая проверка")
            mismatches += 1
            _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
            findings.append(Finding(
                name, codes.PAYLOAD_COVERAGE_MISMATCH,
                detail={"kind": "parity_report_length", "rid": rid,
                        "parity": len(parity),
                        "report_bar_closed": report_bar_count},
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
                          for field in PARITY_PROVENANCE_FIELDS}
            ohlcv = {field: observation.get(field)
                     for field in PARITY_OHLCV_FIELDS}

            # integrity digest recompute (Correction 03 mirror)
            compared += 1
            recomputed = parity_integrity_sha256(provenance, ohlcv)
            opcount.count_ops(1)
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

            # strict OHLCV values (validate_payload_ohlcv counts one op
            # per field internally)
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

            # provenance binding (carrier rid + run identity)
            opcount.count_ops(2)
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

            # OHLCV vs the report record with the same instrument-scoped
            # identity (Correction F3-A-C1: O(1)-expected hash lookup;
            # the key carries instrument_id per D-F3-10, so a parity
            # record claiming a foreign instrument can never silently
            # match another instrument's report record)
            matches = lookup_report_event(bar_index, provenance)
            compared += 5
            if not matches:
                mismatches += 1
                _flag(slice_state, codes.PAYLOAD_COVERAGE_MISMATCH)
                findings.append(Finding(
                    name, codes.PAYLOAD_COVERAGE_MISMATCH,
                    detail={"kind": "parity_report_binding",
                            "position": position,
                            "instrument_id":
                                provenance["instrument_id"],
                            "event_id": provenance["event_id"],
                            "sequence_number":
                                provenance["sequence_number"]},
                    instrument_id=instrument_id_str,
                    severity=codes.SEVERITY_DEFECT))
            else:
                if len(matches) > 1:
                    # duplicate report identity (H.3: cannot
                    # legitimately exist) — never a silent merge
                    mismatches += 1
                    _flag(slice_state, codes.IDENTITY_DUPLICATE)
                    findings.append(Finding(
                        name, codes.IDENTITY_DUPLICATE,
                        detail={"kind": "report_event_duplicate",
                                "instrument_id":
                                    provenance["instrument_id"],
                                "event_id": provenance["event_id"],
                                "sequence_number":
                                    provenance["sequence_number"],
                                "count": len(matches)},
                        instrument_id=instrument_id_str,
                        severity=codes.SEVERITY_DEFECT))
                match = matches[0]
                opcount.count_ops(len(PARITY_OHLCV_FIELDS))
                field_mismatches = [
                    {"field": field, "parity": ohlcv.get(field),
                     "report": match.get(field)}
                    for field in PARITY_OHLCV_FIELDS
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

    defect_count = count_defect_findings(name, findings)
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
        "report_bar_index_keys": len(bar_index),
        "gap_aud_01": "non-BAR records are outside payload parity "
                      "volume (accepted limitation; MDU witness "
                      "strengthening = OD-RT-2, F3-B scope)",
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
    observation (C04-B semantics). Op-counted: one op per OHLCV field
    plus one op for the witness event identity when applicable
    (Correction F3-A-C1)."""
    state_last_bar = witness.get("last_bar") or {}
    mismatches = []
    for field in PARITY_OHLCV_FIELDS:
        opcount.count_ops(1)
        if state_last_bar.get(field) != observation.get(field):
            mismatches.append({"field": field,
                               "state": state_last_bar.get(field),
                               "parity": observation.get(field)})
    event_id_mismatch = False
    if kind == "instance_witness_last_bar":
        opcount.count_ops(1)
        event_id_mismatch = (witness.get("last_event") or {}).get(
            "event_id") != observation.get("event_id")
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
    opcount.count_ops(1)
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


def _flag(slice_state: dict, reason_code: str) -> None:
    slice_state["status"] = STATUS_MISMATCH
    codes_list = slice_state.setdefault("reason_codes", [])
    if reason_code not in codes_list:
        codes_list.append(reason_code)


def _rid_instrument(view: EvidenceView, rid: str):
    """Instrument attribution of a carrier rid (certificates first,
    progression views second). Op-counted scan (Correction F3-A-C1)."""
    certificates = view.certification_log(rid)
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
