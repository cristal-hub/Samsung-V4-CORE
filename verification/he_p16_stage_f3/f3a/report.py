# F3-A deterministic report assembly (layer 5) and separate writer
# (layer 6). The report contains NO wall-clock, randomness or
# environment fields (G-5); serialization is canonical JSON
# (sort_keys) so that two identical runs produce byte-identical
# reports.

from __future__ import annotations

import json
import os
from typing import List, Mapping, Optional

from .version import (HARNESS_VERSION, PARITY_PROTOCOL,
                      REPORT_SCHEMA_VERSION, SECTION_NAMES)
from .classify import (Finding, SectionResult, final_status, sort_findings,
                       FINAL_FAIL, FINAL_INCOMPLETE, FINAL_PASS)
from .compare import canonical_json_text
from . import opcount


def assemble_report(run_meta: Mapping,
                    config_digest: Optional[str],
                    config_identity_status: str,
                    config_identity_detail: Optional[str],
                    run_binding_digest: Optional[str],
                    sections: "dict[str, SectionResult]",
                    findings: List[Finding],
                    inputs_mutation_check: str,
                    accepted_limitations: "list[str]",
                    final: str,
                    ) -> dict:
    """Assemble the parity report dict (fixed schema v1). Op-counted
    (Correction F3-A-C1: no uncounted output passes)."""
    opcount.count_ops(len(findings))
    ordered_sections = {}
    for name in SECTION_NAMES:
        opcount.count_ops(1)
        section = sections.get(name)
        if section is not None:
            ordered_sections[name] = section.as_dict()
    report = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "parity_protocol": PARITY_PROTOCOL,
        "harness_version": HARNESS_VERSION,
        "run": {
            "execution_run_id": run_meta.get("execution_run_id"),
            "stream_epoch": run_meta.get("stream_epoch"),
            "runtime_instance_ids": list(
                run_meta.get("runtime_instance_ids") or []),
            "dataset_sha256": run_meta.get("dataset_sha256"),
            "git_head": run_meta.get("git_head"),
            "delivery_status": run_meta.get("delivery_status"),
            "prepared_event_count": run_meta.get("prepared_event_count"),
            "delivered_count": run_meta.get("delivered_count"),
        },
        "config_digest": config_digest,
        "config_identity_status": config_identity_status,
        "config_identity_detail": config_identity_detail,
        "run_binding_digest": run_binding_digest,
        "sections": ordered_sections,
        "findings": [finding.as_dict()
                     for finding in sort_findings(findings)],
        "accepted_limitations_applied": list(accepted_limitations),
        "final_status": final,
        "final_status_rule": (
            "PASS iff every section VERIFIED or provably NOT_APPLICABLE; "
            "FAIL if any MISMATCH or ERROR; otherwise INCOMPLETE "
            "(D-F3-7)"),
        "wall_clock_used": False,
        "random_used": False,
        "network_used": False,
        "inputs_mutation_check": inputs_mutation_check,
    }
    return report


def report_to_canonical_text(report: Mapping) -> str:
    """Deterministic serialization (canonical JSON, sort_keys)."""
    return canonical_json_text(report)


def write_parity_report(report: Mapping, path: str) -> str:
    """Layer 6: SEPARATE write of the finished report to an explicitly
    user-passed path. This is the ONLY file-writing function in the
    harness; it never touches the evidence sources. Returns the
    SHA-256 of the written bytes."""
    text = report_to_canonical_text(report) + "\n"
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def final_status_from_sections(sections: "dict[str, SectionResult]",
                               findings: List[Finding]) -> str:
    """D-F3-7 outcome; a HARNESS_MUTATION_ATTEMPTED defect forces
    FAIL regardless of section statuses. Op-counted (Correction
    F3-A-C1)."""
    opcount.count_ops(len(findings))
    for finding in findings:
        opcount.count_ops(1)
        if finding.reason_code == "HARNESS_MUTATION_ATTEMPTED" and \
                finding.severity == "DEFECT":
            return FINAL_FAIL
    return final_status(sections)
