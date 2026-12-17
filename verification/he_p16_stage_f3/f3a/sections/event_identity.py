# Section: event_identity (A1 <-> A2 <-> A3 identity parity).
#
# Declared volume: report events vs runtime trace records (full field
# identity, per event) + report BAR_CLOSED events vs certification
# certificates per instrument (when A3 provided). O(N) via hash
# indexes (D-F3-9).

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_VERIFIED)
from ..identity import (build_index, duplicate_keys,
                        find_missing_unexpected)
from .. import opcount
from .base import (CheckContext, EVENT_TYPE_BAR_CLOSED,
                   count_defect_findings, event_slice,
                   events_by_instrument, report_precondition_failure)

_CALLER_ACCEPTED = "accepted"


def check_event_identity(view: EvidenceView, ctx: CheckContext,
                         ) -> "tuple[SectionResult, List[Finding]]":
    name = "event_identity"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return section_unavailable(name, findings,
                                   "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    traces_present = False
    for rid in view.runtime_instance_ids:
        opcount.count_ops(1)
        if view.execution_trace(rid) is not None:
            traces_present = True
            break
    if not traces_present:
        return section_unavailable(name, findings,
                                   "execution_traces absent (A2)")

    events = list(report.get("events") or [])
    per_instrument: "dict[str, dict]" = {}
    compared = 0

    # --- A1 <-> A2: full identity per event ------------------------------
    trace_index = _global_trace_index(view)
    for key in duplicate_keys(trace_index):
        opcount.count_ops(1)
        findings.append(Finding(
            name, codes.IDENTITY_DUPLICATE,
            detail={"kind": "trace_record_duplicate", "key": list(key)},
            severity=codes.SEVERITY_DEFECT))

    trace_key_fields = ("event_id", "event_type", "stream_epoch",
                        "sequence_number", "event_time")
    mismatches = 0
    for event in events:
        opcount.count_ops(1)
        key = (event.get("event_id"),
               event.get("sequence_number"))
        positions = trace_index.get(key) or []
        instrument_id = event.get("instrument_id")
        slice_state = per_instrument.setdefault(
            str(instrument_id),
            event_slice(name, STATUS_VERIFIED, 0))
        if not positions:
            mismatches += 1
            slice_state["status"] = STATUS_MISMATCH
            slice_state["reason_codes"] = [codes.IDENTITY_MISMATCH]
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "trace_record_missing", "key": list(key)},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
            continue
        if len(positions) > 1:
            slice_state["status"] = STATUS_MISMATCH
            slice_state["reason_codes"] = [codes.IDENTITY_DUPLICATE]
            continue
        record = positions[0][1]
        compare_fields = trace_key_fields
        if record.get("kind") == "reset":
            # H.3 reset records carry identity (event_id/sequence/
            # epoch) but no event_type/event_time — compare what the
            # record contract actually contains.
            compare_fields = ("event_id", "sequence_number")
        field_mismatches = []
        for field in compare_fields:
            opcount.count_ops(1)
            if record.get(field) != event.get(field):
                field_mismatches.append(
                    {"field": field, "report": event.get(field),
                     "trace": record.get(field)})
        compared += len(compare_fields)
        if field_mismatches:
            mismatches += 1
            slice_state["status"] = STATUS_MISMATCH
            slice_state["reason_codes"] = [codes.IDENTITY_MISMATCH]
            slice_state.setdefault("details", {})[
                "identity_field_mismatches"] = \
                slice_state.get("details", {}).get(
                    "identity_field_mismatches", []) + field_mismatches
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "trace_identity_fields",
                        "key": list(key),
                        "mismatches": field_mismatches},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
        else:
            slice_state["compared_count"] = \
                slice_state.get("compared_count", 0) + len(trace_key_fields)

    # run binding: report stream_epoch / execution_run_id vs run identity
    if report.get("stream_epoch") != view.stream_epoch:
        findings.append(Finding(
            name, codes.RUN_BINDING_MISMATCH,
            detail={"kind": "report_stream_epoch",
                    "report": report.get("stream_epoch"),
                    "run": view.stream_epoch},
            severity=codes.SEVERITY_DEFECT))
        mismatches += 1
    if report.get("execution_run_id") != view.execution_run_id:
        findings.append(Finding(
            name, codes.RUN_BINDING_MISMATCH,
            detail={"kind": "report_execution_run_id"},
            severity=codes.SEVERITY_DEFECT))
        mismatches += 1

    # --- A1 <-> A3 (when certification logs provided) ---------------------
    cert_checked = False
    certs_by_instrument = _certificates_by_instrument(view, findings, name)
    if certs_by_instrument is not None:
        cert_checked = True
        # ONE grouping pass over report events (Correction F3-A-C1:
        # events_by_instrument was previously re-computed per instrument
        # — O(I×N); now computed once — O(N)).
        bar_events = events_by_instrument(
            report, event_type=EVENT_TYPE_BAR_CLOSED)
        for instrument_id, certificates in sorted(
                certs_by_instrument.items()):
            opcount.count_ops(1)
            report_events = bar_events.get(instrument_id, [])
            slice_state = per_instrument.setdefault(
                str(instrument_id),
                event_slice(name, STATUS_VERIFIED, 0))
            compared += _compare_certificates_vs_records(
                name, instrument_id, certificates, report_events,
                slice_state, findings)
            if certificates and report_events and \
                    slice_state["status"] == STATUS_VERIFIED:
                compared += _compare_certificate_identity_binding(
                    name, instrument_id, certificates, view,
                    slice_state, findings)
            elif certificates:
                # certificate-carrier/run binding checks still apply
                compared += _compare_certificate_identity_binding(
                    name, instrument_id, certificates, view,
                    slice_state, findings)

    defect_count = count_defect_findings(name, findings)
    if mismatches or defect_count:
        status = STATUS_MISMATCH
    elif compared == 0:
        # B-8: zero comparisons can never be VERIFIED -> honest refusal
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "empty_report_and_traces"},
            severity=codes.SEVERITY_LIMITATION))
    else:
        status = STATUS_VERIFIED

    section_codes = _aggregate_slice_codes(per_instrument)
    if status == STATUS_BLOCKED and codes.EMPTY_PARITY_SET_REFUSED \
            not in section_codes:
        section_codes.append(codes.EMPTY_PARITY_SET_REFUSED)
    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=section_codes or None,
        per_instrument=per_instrument or None)
    return result, findings


def _aggregate_slice_codes(per_instrument) -> list:
    codes_list = []
    for slice_state in (per_instrument or {}).values():
        for code in slice_state.get("reason_codes") or []:
            opcount.count_ops(1)
            if code not in codes_list:
                codes_list.append(code)
    return codes_list


def section_unavailable(name: str, findings: List[Finding],
                        detail: str) -> "tuple[SectionResult, List[Finding]]":
    result = SectionResult(name, STATUS_UNAVAILABLE,
                           reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
                           details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings


def _global_trace_index(view: EvidenceView) -> "dict[tuple, list]":
    """(event_id, sequence_number) -> [(rid, record)] across all
    instances; O(N) one pass, op-counted (one op per record examined).
    Event records AND event-triggered reset records (H.3 appends
    kind="reset" with event identity for reset events) are indexed.

    NOTE (D-F3-10, Correction F3-A-C1): the key is RUN-LEVEL, not
    instrument-scoped — trace records carry no instrument_id field
    (H.3 contract), so the identity key cannot include one. The
    instrument binding is enforced on the instrument-scoped paths
    instead: certificate keys carry instrument_id (A1<->A3 below) and
    the payload parity index carries instrument_id (payload_ohlcv)."""
    index: "dict[tuple, list]" = {}
    for rid in view.runtime_instance_ids:
        for record in view.execution_trace(rid) or []:
            opcount.count_ops(1)
            kind = record.get("kind")
            if kind not in ("event", "reset"):
                continue
            if record.get("event_id") is None:
                continue
            key = (record.get("event_id"),
                   record.get("sequence_number"))
            index.setdefault(key, []).append((rid, record))
    return index


def _certificates_by_instrument(view: EvidenceView,
                                findings: List[Finding],
                                name: str):
    logs = view._bundle.get("certification_logs")
    if logs is None:
        return None
    grouped: "dict[str, list]" = {}
    for rid in sorted(logs.keys()):
        certificates = view.certification_log(rid) or []
        for certificate in certificates:
            opcount.count_ops(1)
            instrument_id = certificate.get("instrument_id")
            # C04-D/B-7: certificate must belong to its carrier rid
            if certificate.get("runtime_instance_id") != rid:
                findings.append(Finding(
                    name, codes.CERTIFICATE_CARRIER_MISMATCH,
                    detail={"kind": "certificate_rid",
                            "certificate": certificate.get(
                                "runtime_instance_id"),
                            "carrier": rid},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
            # run binding: foreign genuine лента of another run (B-6)
            if certificate.get("execution_run_id") != \
                    view.execution_run_id:
                findings.append(Finding(
                    name, codes.RUN_BINDING_MISMATCH,
                    detail={"kind": "certificate_execution_run_id",
                            "certificate": certificate.get(
                                "execution_run_id"),
                            "run": view.execution_run_id},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
            if certificate.get("acceptance_status") != _CALLER_ACCEPTED:
                findings.append(Finding(
                    name, codes.IDENTITY_MISMATCH,
                    detail={"kind": "acceptance_status",
                            "value": certificate.get(
                                "acceptance_status")},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
            if certificate.get("event_type") != EVENT_TYPE_BAR_CLOSED:
                findings.append(Finding(
                    name, codes.IDENTITY_MISMATCH,
                    detail={"kind": "certificate_event_type",
                            "value": certificate.get("event_type")},
                    instrument_id=instrument_id,
                    severity=codes.SEVERITY_DEFECT))
            grouped.setdefault(str(instrument_id), []).append(
                (rid, certificate))
    return grouped


def _compare_certificates_vs_records(name, instrument_id, certificates,
                                     report_events, slice_state,
                                     findings) -> int:
    """Positional merge + index divergence: certificate set vs report
    BAR_CLOSED set per instrument (Correction 01/02 identity).
    Duplicate certificate keys are detected through the index
    (IDENTITY_DUPLICATE — duplicates never silently merge).

    Correction F3-A-C1 (D-F3-10): the divergence keys are
    instrument-scoped — (instrument_id, event_id, sequence_number)."""
    compared = 0
    opcount.count_ops(len(certificates))
    cert_keys = [(c.get("instrument_id"), c.get("event_id"),
                  c.get("sequence_number"))
                 for _, c in certificates]
    cert_index: "dict[tuple, int]" = {}
    for key in cert_keys:
        opcount.count_ops(1)
        cert_index[key] = cert_index.get(key, 0) + 1
    for key, count in sorted(cert_index.items()):
        opcount.count_ops(1)
        if count > 1:
            slice_state["status"] = STATUS_MISMATCH
            if codes.IDENTITY_DUPLICATE not in                     slice_state.setdefault("reason_codes", []):
                slice_state["reason_codes"].append(
                    codes.IDENTITY_DUPLICATE)
            findings.append(Finding(
                name, codes.IDENTITY_DUPLICATE,
                detail={"kind": "certificate_duplicate",
                        "key": list(key), "count": count},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
    opcount.count_ops(len(report_events))
    record_keys = [(e.get("instrument_id"), e.get("event_id"),
                    e.get("sequence_number"))
                   for e in report_events]
    divergence = find_missing_unexpected(record_keys, cert_keys)
    if divergence["missing"] or divergence["unexpected"]:
        slice_state["status"] = STATUS_MISMATCH
        slice_state["reason_codes"] = [codes.IDENTITY_MISMATCH]
        findings.append(Finding(
            name, codes.IDENTITY_MISMATCH,
            detail={"kind": "certificate_record_set_divergence",
                    "missing": [list(k) for k in divergence["missing"]],
                    "unexpected": [list(k)
                                   for k in divergence["unexpected"]]},
            instrument_id=instrument_id,
            severity=codes.SEVERITY_DEFECT))
    opcount.count_ops(len(cert_keys) + len(record_keys))
    compared += len(set(cert_keys) | set(record_keys))
    return compared


def _compare_certificate_identity_binding(name, instrument_id,
                                          certificates, view,
                                          slice_state, findings) -> int:
    """Certificate stream_epoch vs run epoch (T10 positional semantics
    live in the report<->trace comparison; binding-level epoch check
    here)."""
    compared = 0
    for _, certificate in certificates:
        opcount.count_ops(1)
        compared += 1
        if certificate.get("stream_epoch") != view.stream_epoch:
            slice_state["status"] = STATUS_MISMATCH
            slice_state["reason_codes"] = [codes.IDENTITY_MISMATCH]
            findings.append(Finding(
                name, codes.IDENTITY_MISMATCH,
                detail={"kind": "certificate_stream_epoch",
                        "certificate": certificate.get("stream_epoch"),
                        "run": view.stream_epoch},
                instrument_id=instrument_id,
                severity=codes.SEVERITY_DEFECT))
    return compared
