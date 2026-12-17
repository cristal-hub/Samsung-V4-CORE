# Section: determinism (two explicitly passed evidence bundles of the
# same semantic configuration).
#
# Rules (owner task D-F3-8 / draft §4):
#   - a single run can NEVER be declared deterministic (no VERIFIED
#     from one run): missing peer -> NOT_COLLECTED;
#   - gates: equal config_digest AND equal dataset_sha256, otherwise
#     CONFIG_MISMATCH -> BLOCKED;
#   - run-specific IDs (execution_run_id, runtime_instance_ids) are
#     normalized per bundle (D-F3-8) and checked separately inside
#     each run (run binding checks live in other sections);
#   - processing_timestamp is excluded per master-roadmap §12.4;
#   - comparison set: delivery report, traces, instance states,
#     certification/parity ленты, contour states, progression views,
#     VPM snapshot, audit ledger, collector result (whatever both
#     sides provide).
#   - any divergence after normalization -> DETERMINISM_RUNS_DIVERGE.

from __future__ import annotations

from typing import List

from .. import codes
from ..classify import (Finding, SectionResult, STATUS_BLOCKED,
                        STATUS_MISMATCH, STATUS_NOT_COLLECTED,
                        STATUS_VERIFIED)
from ..compare import (first_divergence, normalize_run_fields,
                       strip_wall_clock)
from ..evidence import EvidenceView
from .. import opcount
from .base import CheckContext

_COMPARED_ARTIFACTS = (
    "delivery_report", "execution_traces", "instance_state_payloads",
    "certification_logs", "parity_logs", "carrier_state_payloads",
    "progression_views", "vpm", "audit_ledger", "collector_result",
)


def check_determinism(view: EvidenceView, ctx: CheckContext,
                      ) -> "tuple[SectionResult, List[Finding]]":
    name = "determinism"
    findings: List[Finding] = []
    peer = ctx.peer_view
    if peer is None:
        result = SectionResult(
            name, STATUS_NOT_COLLECTED,
            reason_codes=[codes.SECTION_NOT_COLLECTED],
            details={"reason": "determinism requires TWO explicitly "
                               "passed evidence bundles; peer absent"})
        findings.append(Finding(
            name, codes.SECTION_NOT_COLLECTED,
            detail={"reason": "peer evidence bundle absent"},
            severity=codes.SEVERITY_LIMITATION))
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

    peer_config = ctx.peer_config_identity_status
    if peer_config != "CANONICAL" or ctx.peer_config_digest is None:
        result = SectionResult(
            name, STATUS_BLOCKED,
            reason_codes=[codes.CONFIG_FIELD_UNCANONICALIZABLE],
            details={"reason": "peer config identity unavailable"})
        findings.append(Finding(
            name, codes.CONFIG_FIELD_UNCANONICALIZABLE,
            detail={"kind": "peer_config_identity_blocked"},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings
    if ctx.peer_config_digest != ctx.config_digest:
        result = SectionResult(
            name, STATUS_BLOCKED,
            reason_codes=[codes.CONFIG_MISMATCH],
            details={"reason": "config_digest divergence between the "
                               "two runs"})
        findings.append(Finding(
            name, codes.CONFIG_MISMATCH,
            detail={"kind": "config_digest", "primary": ctx.config_digest,
                    "peer": ctx.peer_config_digest},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings
    if view.dataset_sha256 and peer.dataset_sha256 and \
            view.dataset_sha256 != peer.dataset_sha256:
        result = SectionResult(
            name, STATUS_BLOCKED,
            reason_codes=[codes.CONFIG_MISMATCH],
            details={"reason": "dataset_sha256 divergence"})
        findings.append(Finding(
            name, codes.CONFIG_MISMATCH,
            detail={"kind": "dataset_sha256",
                    "primary": view.dataset_sha256,
                    "peer": peer.dataset_sha256},
            severity=codes.SEVERITY_LIMITATION))
        return result, findings

    token_map = {"execution_run_id": {}, "runtime_instance_id": {}}
    for evidence_view in (view, peer):
        run_id = evidence_view.execution_run_id
        if run_id:
            opcount.count_ops(1)
            token_map["execution_run_id"][run_id] = "{RUN}"
        sorted_rids = sorted(evidence_view.runtime_instance_ids)
        for index, rid in enumerate(sorted_rids):
            opcount.count_ops(1)
            token_map["runtime_instance_id"][rid] = f"{{RTI:{index}}}"

    compared = 0
    compared_artifacts: List[str] = []
    wall_clock_stripped = False
    divergence = None

    for artifact in _COMPARED_ARTIFACTS:
        opcount.count_ops(1)
        left = _artifact(view, artifact)
        right = _artifact(peer, artifact)
        if left is None or right is None:
            if left is not None or right is not None:
                findings.append(Finding(
                    name, codes.SECTION_NOT_COLLECTED,
                    detail={"kind": "artifact_only_on_one_side",
                            "artifact": artifact,
                            "primary": left is not None,
                            "peer": right is not None},
                    severity=codes.SEVERITY_LIMITATION))
            continue
        compared_artifacts.append(artifact)
        left_norm = strip_wall_clock(
            normalize_run_fields(left, token_map))
        right_norm = strip_wall_clock(
            normalize_run_fields(right, token_map))
        compared += _count_leaves(left_norm)
        opcount.count_ops(1)
        divergence = first_divergence(left_norm, right_norm,
                                      path=artifact)
        if divergence is not None:
            break

    if divergence is not None:
        result = SectionResult(
            name, STATUS_MISMATCH,
            compared_count=compared,
            reason_codes=[codes.DETERMINISM_RUNS_DIVERGE],
            details={"runs_compared": 2,
                     "compared_artifacts": compared_artifacts,
                     "first_divergence": divergence})
        findings.append(Finding(
            name, codes.DETERMINISM_RUNS_DIVERGE,
            detail=divergence, severity=codes.SEVERITY_DEFECT))
        return result, findings

    result = SectionResult(
        name, STATUS_VERIFIED, compared_count=compared,
        details={"runs_compared": 2,
                 "compared_artifacts": compared_artifacts,
                 "bitwise_equal": True,
                 "run_specific_ids_normalized": True,
                 "wall_clock_fields_excluded":
                     ["processing_timestamp"]})
    if token_map["execution_run_id"] or \
            token_map["runtime_instance_id"]:
        findings.append(Finding(
            name, codes.DETERMINISM_WALL_CLOCK_DETECTED,
            detail={"kind": "processing_timestamp_excluded_per_rule",
                    "rule": "master-roadmap §12.4"},
            severity=codes.SEVERITY_INFO))
    return result, findings


def _artifact(view: EvidenceView, artifact: str):
    if artifact == "delivery_report":
        return view.delivery_report
    if artifact == "vpm":
        return view.vpm
    if artifact == "collector_result":
        return view.collector_result
    value = view._bundle.get(artifact)
    return value


def _count_leaves(value) -> int:
    """Number of leaf comparisons a full traversal would perform
    (O(N); used for the compared_count metric). Op-counted: one op per
    visited node (Correction F3-A-C1: the metric pass is a real
    pass)."""
    opcount.count_ops(1)
    if isinstance(value, dict):
        return sum(_count_leaves(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return sum(_count_leaves(item) for item in value)
    return 1
