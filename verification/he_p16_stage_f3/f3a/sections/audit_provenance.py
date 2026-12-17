# Section: audit_provenance (A8 AuditLedger layer journals +
# RECONCILED + audit chain; A10 collector cross-check).
#
# Declared volume: reconciliation statuses (all RECONCILED), layer
# digest recompute (verbatim mirror of the reconcile composition),
# audit chain integrity (audit_sha256 per record + prev-linkage),
# summary/records counter consistency, audit anchor identity vs the
# run ленты, run binding of run_identity payloads.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_PARTIAL,
                        STATUS_UNAVAILABLE, STATUS_VERIFIED)
from ..compare import (expected_layer_digest, strip_wall_clock,
                       verify_audit_chain, canonical_sha256)
from ..evidence import EvidenceView
from .. import opcount
from .base import CheckContext, report_precondition_failure

_STATUS_RECONCILED = "RECONCILED"


def check_audit_provenance(view: EvidenceView, ctx: CheckContext,
                           ) -> "tuple[SectionResult, List[Finding]]":
    name = "audit_provenance"
    findings: List[Finding] = []
    report = view.delivery_report
    audit = view.audit_ledger
    if report is None:
        return _unavailable(name, findings, "delivery_report absent")
    failure = report_precondition_failure(name, report)
    if failure is not None:
        return failure
    if audit is None:
        result = SectionResult(
            name, STATUS_UNAVAILABLE,
            reason_codes=[codes.SOURCE_LEDGER_NOT_RECONCILED],
            details={"reason": "audit_ledger evidence not provided "
                               "(layer journals + RECONCILED required)"})
        findings.append(Finding(
            name, codes.SOURCE_LEDGER_NOT_RECONCILED,
            detail={"reason": "audit_ledger absent"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    compared = 0
    mismatches = 0
    unchecked: List[dict] = []
    details: dict = {"reconciliations": {}, "layers": {}}

    # --- 1. RECONCILED gate ---------------------------------------------------
    reconciliations = audit.get("reconciliations")
    if not reconciliations:
        return _unavailable(
            name, findings,
            "reconciliations list absent (reconcile() was not run or "
            "not provided)")
    precondition_failed = False
    for reconciliation in reconciliations:
        opcount.count_ops(1)
        compared += 1
        layer = reconciliation.get("layer")
        details["reconciliations"][str(layer)] = {
            "status": reconciliation.get("status"),
            "observed_count": reconciliation.get("observed_count"),
            "source_count": reconciliation.get("source_count"),
        }
        if reconciliation.get("status") != _STATUS_RECONCILED:
            precondition_failed = True
            findings.append(Finding(
                name, codes.SOURCE_LEDGER_NOT_RECONCILED,
                detail={"kind": "reconciliation_status", "layer": layer,
                        "status": reconciliation.get("status")},
                severity=codes.SEVERITY_LIMITATION))
    if precondition_failed:
        # closure §6: not-RECONCILED journal -> comparison never starts
        result = SectionResult(
            name, STATUS_UNAVAILABLE,
            compared_count=compared,
            reason_codes=[codes.SOURCE_LEDGER_NOT_RECONCILED],
            details=details)
        return result, findings

    # --- 2. layer digest recompute ----------------------------------------------
    journals = audit.get("layer_journals") or {}
    # Correction F3-A-C1: reconciliation lookup by layer is a ONE-PASS
    # O(R) hash index (first report wins, preserving the previous
    # first-match semantics); the per-layer linear scan
    # _reconciliation_for() was O(L×R).
    reconciliation_by_layer: "dict[str, dict]" = {}
    for reconciliation in reconciliations:
        opcount.count_ops(1)
        reconciliation_by_layer.setdefault(
            reconciliation.get("layer"), reconciliation)
    for layer in sorted(journals.keys()):
        records = list(journals[layer] or [])
        opcount.count_ops(len(records))
        details["layers"][layer] = {"records": len(records)}
        expected = expected_layer_digest(layer, records)
        if expected is None:
            unchecked.append({
                "item": f"layer_digest[{layer}]",
                "reason": "unknown layer digest composition",
            })
            continue
        compared += len(records)
        reconciliation = reconciliation_by_layer.get(layer)
        if reconciliation is None:
            unchecked.append({
                "item": f"layer_digest[{layer}]",
                "reason": "no reconciliation report for layer",
            })
            continue
        for field in ("expected_digest", "actual_digest"):
            opcount.count_ops(1)
            declared = reconciliation.get(field)
            if declared is not None and declared != expected:
                mismatches += 1
                findings.append(Finding(
                    name, codes.PARITY_INTEGRITY_MISMATCH,
                    detail={"kind": "layer_digest", "layer": layer,
                            "field": field, "declared": declared,
                            "recomputed": expected},
                    severity=codes.SEVERITY_DEFECT))
        observed = reconciliation.get("observed_count")
        source = reconciliation.get("source_count")
        if observed is not None and observed != len(records):
            mismatches += 1
            findings.append(Finding(
                name, codes.SOURCE_COUNTERS_MISMATCH,
                detail={"kind": "observed_count", "layer": layer,
                        "declared": observed,
                        "records": len(records)},
                severity=codes.SEVERITY_DEFECT))
        if source is not None and source != len(records):
            mismatches += 1
            findings.append(Finding(
                name, codes.SOURCE_COUNTERS_MISMATCH,
                detail={"kind": "source_count", "layer": layer,
                        "declared": source, "records": len(records)},
                severity=codes.SEVERITY_DEFECT))

    # --- 3. audit chain integrity -------------------------------------------------
    audit_records = audit.get("audit_records")
    if audit_records:
        compared += len(audit_records)
        chain = verify_audit_chain(list(audit_records))
        details["chain"] = {"ok": chain["ok"],
                            "records": len(audit_records)}
        if not chain["ok"]:
            mismatches += 1
            findings.append(Finding(
                name, codes.PARITY_INTEGRITY_MISMATCH,
                detail={"kind": "audit_chain", **chain},
                severity=codes.SEVERITY_DEFECT))
        declared_last = audit.get("last_audit_sha256")
        if declared_last is not None and \
                declared_last != chain.get("last_audit_sha256"):
            mismatches += 1
            findings.append(Finding(
                name, codes.PARITY_INTEGRITY_MISMATCH,
                detail={"kind": "last_audit_sha256",
                        "declared": declared_last,
                        "recomputed": chain.get("last_audit_sha256")},
                severity=codes.SEVERITY_DEFECT))

        # --- 4. anchor identity vs run ленты -------------------------------------
        event_keys = _run_event_keys(view)
        for record in audit_records:
            opcount.count_ops(1)
            compared += 1
            run_identity = record.get("run_identity") or {}
            if isinstance(run_identity, dict) and \
                    run_identity.get("execution_run_id") and \
                    run_identity.get("execution_run_id") != \
                    view.execution_run_id:
                mismatches += 1
                findings.append(Finding(
                    name, codes.RUN_BINDING_MISMATCH,
                    detail={"kind": "audit_run_identity",
                            "audit_index": record.get("audit_index")},
                    severity=codes.SEVERITY_DEFECT))
            event_id = record.get("event_id")
            if event_id is not None and \
                    (event_id, record.get("stream_epoch")) not in \
                    event_keys:
                mismatches += 1
                findings.append(Finding(
                    name, codes.IDENTITY_MISMATCH,
                    detail={"kind": "audit_anchor_not_in_run",
                            "audit_index": record.get("audit_index"),
                            "event_id": event_id,
                            "stream_epoch":
                                record.get("stream_epoch")},
                    severity=codes.SEVERITY_DEFECT))

        # --- 5. summary consistency ------------------------------------------------
        summary = audit.get("audit_summary")
        if isinstance(summary, dict) and \
                summary.get("audit_count") is not None:
            compared += 1
            if summary.get("audit_count") != len(audit_records):
                mismatches += 1
                findings.append(Finding(
                    name, codes.SOURCE_COUNTERS_MISMATCH,
                    detail={"kind": "audit_summary_count",
                            "declared": summary.get("audit_count"),
                            "records": len(audit_records)},
                    severity=codes.SEVERITY_DEFECT))
    else:
        unchecked.append({
            "item": "audit_chain_integrity",
            "reason": "audit_records not provided",
        })

    # --- 6. A10 collector cross-check (optional) -----------------------------------
    collector = view.collector_result
    if collector is not None:
        compared += _crosscheck_collector(name, collector, view,
                                          findings)

    if mismatches:
        status = STATUS_MISMATCH
    elif unchecked:
        status = STATUS_PARTIAL
    elif compared == 0:
        status = STATUS_BLOCKED
        findings.append(Finding(
            name, codes.EMPTY_PARITY_SET_REFUSED,
            detail={"kind": "no_auditable_volume"},
            severity=codes.SEVERITY_LIMITATION))
    else:
        status = STATUS_VERIFIED

    details["wall_clock_fields_excluded"] = ["processing_timestamp"]
    result = SectionResult(
        name, status, compared_count=compared,
        reason_codes=[codes.EMPTY_PARITY_SET_REFUSED]
        if status == STATUS_BLOCKED else None,
        details=details, unchecked_volume=unchecked)
    return result, findings


def _run_event_keys(view: EvidenceView) -> "set[tuple]":
    """Run-level anchor key set (event_id, stream_epoch) of the run's
    report events. One op-counted pass (Correction F3-A-C1)."""
    keys: "set[tuple]" = set()
    report = view.delivery_report or {}
    for event in (report.get("events") or []):
        opcount.count_ops(1)
        keys.add((event.get("event_id"), event.get("stream_epoch")))
    return keys


def _crosscheck_collector(name, collector, view, findings) -> int:
    """A10 (optional): result_sha256 recompute (payload minus the hash
    field) + run binding of run_identity + dataset identity."""
    compared = 0
    result_payload = {key: value for key, value in collector.items()
                      if key != "result_sha256"}
    opcount.count_ops(len(collector))
    compared += 1
    recomputed = canonical_sha256(strip_wall_clock(result_payload))
    opcount.count_ops(1)
    if recomputed != collector.get("result_sha256"):
        findings.append(Finding(
            name, codes.PARITY_INTEGRITY_MISMATCH,
            detail={"kind": "collector_result_sha256"},
            severity=codes.SEVERITY_DEFECT))
    run_identity = collector.get("run_identity") or {}
    compared += 1
    if isinstance(run_identity, dict) and \
            run_identity.get("execution_run_id") and \
            run_identity.get("execution_run_id") != view.execution_run_id:
        findings.append(Finding(
            name, codes.RUN_BINDING_MISMATCH,
            detail={"kind": "collector_run_identity"},
            severity=codes.SEVERITY_DEFECT))
    compared += 1
    dataset_sha256 = (view.dataset_sha256)
    collector_dataset = (collector.get("dataset_provenance") or {}).get(
        "dataset_sha256")
    if dataset_sha256 and collector_dataset and \
            collector_dataset != dataset_sha256:
        findings.append(Finding(
            name, codes.IDENTITY_MISMATCH,
            detail={"kind": "collector_dataset_sha256"},
            severity=codes.SEVERITY_DEFECT))
    return compared


def _unavailable(name, findings, detail):
    result = SectionResult(
        name, STATUS_UNAVAILABLE,
        reason_codes=[codes.SOURCE_LEDGER_NOT_RECONCILED],
        details={"precondition": detail})
    findings.append(Finding(name, codes.SOURCE_LEDGER_NOT_RECONCILED,
                            detail={"precondition": detail},
                            severity=codes.SEVERITY_LIMITATION))
    return result, findings
