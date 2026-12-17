# Section: restore_restart (segmented vs continuous semantics, L-1/L-5,
# D-F3-8 run binding, D-F3-11 TC-7 boundary).
#
# A segmented run is represented by bundle["segments"] — segment ленты
# of ONE logical run (each segment is a legitimate лента from zero
# after a strict restore). The harness verifies:
#   1. segment contiguity/order (no reorder/duplicate/remove/foreign);
#   2. run binding across segments (execution_run_id + config_digest);
#   3. restore cursor mirror at segment boundaries (when markers are
#      provided);
#   4. optional: concat(segments) bitwise == continuous reference
#      (explicitly passed; run-specific IDs normalized per D-F3-8).
#
# A continuous run without reset markers is provably NOT_APPLICABLE.
# Storing/selecting runs is TC-7's job (explicit non-overlap).

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_APPLICABLE,
                        STATUS_PARTIAL, STATUS_UNAVAILABLE,
                        STATUS_VERIFIED)
from ..compare import first_divergence, normalize_run_fields
from ..evidence import EvidenceView
from .. import opcount
from .base import (CheckContext, EVENT_TYPE_BAR_CLOSED, event_slice,
                   count_defect_findings, events_by_instrument,
                   report_precondition_failure, reset_trace_records)

_CURSOR_CODES = (codes.RESTORE_CURSOR_MISMATCH,
                 codes.CONTOUR_RESTORE_CURSOR_MISMATCH)


def check_restore_restart(view: EvidenceView, ctx: CheckContext,
                          ) -> "tuple[SectionResult, List[Finding]]":
    name = "restore_restart"
    findings: List[Finding] = []
    report = view.delivery_report
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure

    segments = view.segments
    resets = reset_trace_records(view)

    if not segments:
        if resets:
            return _unavailable(
                name, findings,
                "reset trace records present but segment ленты not "
                "provided")
        # continuous run, no resets: inapplicability is PROVEN by the
        # run's own data (closure §2.2 NOT_APPLICABLE definition)
        result = SectionResult(
            name, STATUS_NOT_APPLICABLE,
            details={"proof": {"reset_trace_records": 0,
                               "segments": 0},
                     "semantics": "continuous run; restore at end of "
                                  "run is not segmentation (§3.2)"})
        return result, findings

    if ctx.config_digest is None:
        result = SectionResult(
            name, STATUS_BLOCKED,
            reason_codes=[codes.CONFIG_FIELD_UNCANONICALIZABLE],
            details={"config_identity": ctx.config_identity_detail})
        findings.append(Finding(
            name, codes.CONFIG_FIELD_UNCANONICALIZABLE,
            detail={"kind": "config_identity_blocked"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    compared = 0
    mismatches = 0
    unchecked: List[dict] = []
    section_codes: List[str] = []
    cursor_markers_seen = True

    def emit(code: str, detail, severity=codes.SEVERITY_DEFECT,
             instrument_id=None) -> None:
        if code not in section_codes:
            section_codes.append(code)
        findings.append(Finding(name, code, detail=detail,
                                instrument_id=instrument_id,
                                severity=severity))

    # --- 1. segment contiguity ----------------------------------------------
    indexes = [segment.get("segment_index") for segment in segments]
    compared += len(indexes)
    opcount.count_ops(len(indexes))
    if indexes != list(range(len(segments))):
        if sorted(indexes) != sorted(set(indexes)):
            code = codes.SEGMENT_DUPLICATED
        elif sorted(indexes) != list(range(len(segments))):
            code = codes.SEGMENT_REMOVED
        else:
            code = codes.SEGMENT_REORDERED
        mismatches += 1
        emit(code, {"kind": "segment_indexes", "indexes": indexes})

    # --- 2. run binding across segments ---------------------------------------
    for segment in segments:
        opcount.count_ops(1)
        compared += 1
        segment_report = segment.get("delivery_report")
        segment_run_id = (segment_report or {}).get("execution_run_id") \
            if isinstance(segment_report, dict) else None
        if segment_run_id is not None and \
                segment_run_id != view.execution_run_id:
            mismatches += 1
            emit(codes.RUN_BINDING_MISMATCH,
                     {"kind": "segment_execution_run_id",
                      "segment_index": segment.get("segment_index"),
                      "segment": segment_run_id,
                      "run": view.execution_run_id})
        if segment.get("config_digest") is not None and \
                segment.get("config_digest") != ctx.config_digest:
            mismatches += 1
            emit(codes.CONFIG_MISMATCH,
                     {"kind": "segment_config_digest",
                      "segment_index": segment.get("segment_index")})

    # --- 3. concat identity vs the run's report лента --------------------------
    compared += _verify_concat_identity(
        name, view, segments, emit)

    # --- 4. cursor mirror at boundaries -----------------------------------------
    for position in range(1, len(segments)):
        opcount.count_ops(1)
        marker = segments[position].get("restore_marker")
        if not isinstance(marker, dict):
            cursor_markers_seen = False
            continue
        compared += _verify_cursor_mirror(
            name, view, segments[position - 1], marker, position,
            emit)

    # --- 5. optional continuous reference ---------------------------------------
    reference = ctx.continuous_reference_view
    if reference is not None:
        if ctx.reference_config_identity_status != "CANONICAL" or \
                ctx.reference_config_digest is None or \
                ctx.config_digest is None:
            unchecked.append({
                "item": "concat_vs_continuous",
                "reason": "continuous reference config identity "
                          "unavailable",
            })
        elif ctx.reference_config_digest != ctx.config_digest:
            mismatches += 1
            emit(codes.CONFIG_MISMATCH,
                     {"kind": "reference_config_digest"})
        else:
            compared += _verify_concat_vs_continuous(
                name, view, segments, reference, emit)

    if not cursor_markers_seen:
        unchecked.append({
            "item": "restore_cursor_mirror_at_boundaries",
            "reason": "restore_marker not provided for some segment "
                      "boundaries",
        })

    # defect findings emitted by the helpers define the status
    defect_count = count_defect_findings(name, findings)
    if defect_count:
        status = STATUS_MISMATCH
    elif unchecked:
        status = STATUS_PARTIAL
    else:
        status = STATUS_VERIFIED

    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=section_codes or None,
        details={"segments": len(segments),
                 "reset_trace_records": len(resets)},
        unchecked_volume=unchecked)
    return result, findings


def _segment_certificates(segments: "list") -> "list":
    logs_merged: "list" = []
    for segment in segments:
        logs = segment.get("certification_logs") or {}
        for rid in sorted(logs.keys()):
            certificates = logs[rid] or []
            opcount.count_ops(len(certificates))
            logs_merged.extend(certificates)
    return logs_merged


def _segment_report_bar_keys(segment: dict) -> "list[tuple]":
    report = segment.get("delivery_report") or {}
    keys = []
    for event in (report.get("events") or []):
        opcount.count_ops(1)
        if event.get("event_type") == EVENT_TYPE_BAR_CLOSED:
            keys.append((event.get("instrument_id"),
                         event.get("event_id"),
                         event.get("sequence_number")))
    return keys


def _verify_concat_identity(name, view, segments, emit) -> int:
    """Concat of segment certificate ленты vs the run report BAR_CLOSED
    set: foreign / removed / duplicated / reordered detection. O(N)."""
    compared = 0
    concat_keys: "list[tuple]" = []
    for certificate in _segment_certificates(segments):
        opcount.count_ops(1)
        concat_keys.append((
            certificate.get("instrument_id"),
            certificate.get("event_id"),
            certificate.get("sequence_number")))
    report_keys = _segment_report_bar_keys(
        {"delivery_report": view.delivery_report or {}})
    compared += len(concat_keys) + len(report_keys)

    seen: "dict[tuple, int]" = {}
    for key in concat_keys:
        opcount.count_ops(1)
        seen[key] = seen.get(key, 0) + 1
    duplicated = sorted(k for k, n in seen.items() if n > 1)
    if duplicated:
        emit(codes.SEGMENT_DUPLICATED,
             {"kind": "concat_duplicate",
              "keys": [list(k) for k in duplicated]})

    opcount.count_ops(len(concat_keys) + len(report_keys))
    report_set = set(report_keys)
    concat_set = set(concat_keys)
    foreign = sorted(concat_set - report_set)
    removed = sorted(report_set - concat_set)
    if foreign:
        emit(codes.SEGMENT_FOREIGN,
             {"kind": "concat_foreign",
              "keys": [list(k) for k in foreign]})
    if removed:
        emit(codes.SEGMENT_REMOVED,
             {"kind": "concat_removed",
              "keys": [list(k) for k in removed]})
    if duplicated or foreign or removed:
        return compared

    # order check on the concat лента per instrument (sequence numbers)
    per_instrument: "dict[str, list[int]]" = {}
    for instrument_id, _event_id, sequence in concat_keys:
        opcount.count_ops(1)
        per_instrument.setdefault(str(instrument_id), []).append(
            sequence)
    for instrument_id, sequences in sorted(per_instrument.items()):
        for index in range(len(sequences) - 1):
            opcount.count_ops(1)
            compared += 1
            if sequences[index] > sequences[index + 1]:
                emit(codes.SEGMENT_REORDERED,
                     {"kind": "concat_sequence_order",
                      "instrument_id": instrument_id,
                      "position": index,
                      "left": sequences[index],
                      "right": sequences[index + 1]},
                     instrument_id=instrument_id)
    return compared


def _verify_cursor_mirror(name, view, previous_segment, marker,
                          position, emit) -> int:
    """Boundary mirror: the restore marker of segment N must match the
    tail state of segment N-1 (last certificate identity + confirmed
    watermark)."""
    compared = 0
    previous_certs = _segment_certificates([previous_segment])
    compared += 1
    if previous_certs:
        last = previous_certs[-1]
        marker_last = marker.get("last_certificate") or {}
        if marker_last.get("event_id") != last.get("event_id") or \
                marker_last.get("sequence_number") != \
                last.get("sequence_number"):
            emit(codes.CONTOUR_RESTORE_CURSOR_MISMATCH,
                 {"kind": "last_certificate_mirror",
                  "boundary": position,
                  "marker": marker_last,
                  "previous_tail": {
                      "event_id": last.get("event_id"),
                      "sequence_number":
                          last.get("sequence_number")}})
    marker_watermark = marker.get("confirmed_watermark")
    vpm = view.vpm or {}
    snapshot = vpm.get("freshness_snapshot") or {}
    compared += 1
    if marker_watermark is not None and \
            snapshot.get("confirmed_watermark") is not None:
        if _watermark_tuple(marker_watermark) != \
                _watermark_tuple(snapshot.get("confirmed_watermark")):
            emit(codes.RESTORE_CURSOR_MISMATCH,
                 {"kind": "confirmed_watermark_mirror",
                  "boundary": position,
                  "marker": marker_watermark,
                  "vpm": snapshot.get("confirmed_watermark")})
    return compared


def _watermark_tuple(value) -> "tuple | None":
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (value[0], value[1])
    return None


def _verify_concat_vs_continuous(name, view, segments, reference,
                                 emit) -> int:
    """concat(segments) bitwise == continuous reference ленты after
    run-specific ID normalization (D-F3-8)."""
    compared = 0
    concat_certs = _segment_certificates(segments)
    reference_certs: "list" = []
    for rid in sorted(view.runtime_instance_ids):
        rid_certs = reference.certification_log(rid) or []
        opcount.count_ops(len(rid_certs))
        reference_certs.extend(rid_certs)
    compared += max(len(concat_certs), len(reference_certs))
    divergence = first_divergence(
        normalize_run_fields(concat_certs, _token_map(view, reference)),
        normalize_run_fields(reference_certs,
                             _token_map(reference, view)))
    if divergence is not None:
        emit(codes.SEGMENT_CONCAT_MISMATCH,
             {"kind": "concat_vs_continuous_certificates",
              "divergence": divergence})
    return compared


def _token_map(primary_view, peer_view) -> dict:
    """D-F3-8 normalization: replace run-specific identity strings by
    canonical tokens (execution_run_id -> {RUN}; runtime_instance_id ->
    {RTI:<sorted index>}). Op-counted (Correction F3-A-C1)."""
    exec_map = {}
    for view in (primary_view, peer_view):
        rid_value = view.execution_run_id
        if rid_value:
            opcount.count_ops(1)
            exec_map[rid_value] = "{RUN}"
    inst_map = {}
    for view in (primary_view, peer_view):
        sorted_rids = sorted(view.runtime_instance_ids)
        for index, rid in enumerate(sorted_rids):
            opcount.count_ops(1)
            inst_map[rid] = f"{{RTI:{index}}}"
    return {"execution_run_id": exec_map,
            "runtime_instance_id": inst_map}


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_UNAVAILABLE,
        reason_codes=[codes.SOURCE_REPORT_NOT_DELIVERED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_REPORT_NOT_DELIVERED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
