# F3-A orchestrator: evidence -> canonicalization -> independent
# section comparisons -> classification -> deterministic report.
#
# Input-immutability guarantee (T-23 / B-8 / read-only proof): the
# canonical JSON snapshot of every input bundle is taken before and
# after processing; any difference -> HARNESS_MUTATION_ATTEMPTED
# (ERROR-class finding, final FAIL). The harness itself never mutates
# anything; this detects even a hypothetical mutation.

from __future__ import annotations

from typing import List, Mapping, Optional

from . import codes, opcount
from .canonical import (CanonicalizationBlocked, compute_config_digest,
                        compute_run_binding_digest)
from .classify import (Finding, SectionResult, STATUS_ERROR,
                       apply_dependency_blocking,
                       apply_zero_comparison_guard, final_status,
                       FINAL_FAIL)
from .evidence import EvidenceError, EvidenceView, validate_bundle
from .report import assemble_report, final_status_from_sections
from .sections import CheckContext, SECTION_CHECKERS

ACCEPTED_LIMITATIONS = ("L-1", "L-2", "L-3", "L-5", "GAP-AUD-01")


class HarnessResult:
    __slots__ = ("report", "sections", "findings")

    def __init__(self, report: dict, sections, findings) -> None:
        self.report = report
        self.sections = sections
        self.findings = findings


def _error_report(bundle_like, error: EvidenceError) -> HarnessResult:
    """T-17: malformed evidence -> ERROR + SOURCE_READ_FAILED in every
    section; never PARTIAL/VERIFIED; report is still produced."""
    sections = {}
    findings = []
    for name, _checker in SECTION_CHECKERS:
        opcount.count_ops(1)
        sections[name] = SectionResult(
            name, STATUS_ERROR,
            reason_codes=[error.reason_code],
            details={"error": error.detail})
        findings.append(Finding(name, error.reason_code,
                                detail=error.detail,
                                severity=codes.SEVERITY_DEFECT))
    run_meta = {}
    if isinstance(bundle_like, Mapping):
        run = bundle_like.get("run")
        if isinstance(run, Mapping):
            run_meta = {
                "execution_run_id": run.get("execution_run_id"),
                "stream_epoch": run.get("stream_epoch"),
                "runtime_instance_ids":
                    list(run.get("runtime_instance_ids") or []),
            }
    report = assemble_report(
        run_meta=run_meta, config_digest=None,
        config_identity_status="BLOCKED",
        config_identity_detail=error.detail, run_binding_digest=None,
        sections=sections, findings=findings,
        inputs_mutation_check="NOT_PERFORMED",
        accepted_limitations=list(ACCEPTED_LIMITATIONS),
        final=FINAL_FAIL)
    return HarnessResult(report, sections, findings)


def build_parity_report(bundle: Mapping,
                        peer_bundle: Optional[Mapping] = None,
                        continuous_reference: Optional[Mapping] = None,
                        ) -> HarnessResult:
    """Run all ten independent parity sections over ONE logical run's
    explicitly passed evidence. Pure: never mutates the inputs.

    peer_bundle — second independent run's evidence for the determinism
    section (absent -> NOT_COLLECTED; a single run is never
    deterministic).
    continuous_reference — evidence of the continuous run for the
    segmented-vs-continuous comparison of restore_restart.
    """
    # --- input immutability snapshots (before) ---------------------------
    try:
        snapshot_before = _snapshot([bundle, peer_bundle,
                                     continuous_reference])
    except EvidenceError as error:
        return _error_report(bundle, error)

    try:
        primary = validate_bundle(bundle)
        peer = validate_bundle(peer_bundle) \
            if peer_bundle is not None else None
        reference = validate_bundle(continuous_reference) \
            if continuous_reference is not None else None
    except EvidenceError as error:
        return _error_report(bundle, error)

    findings: List[Finding] = []
    sections: "dict[str, SectionResult]" = {}

    # --- config identity / run binding (D-F3-8) ---------------------------
    config = compute_config_digest(primary.config_identity)
    config_digest = config.get("config_digest") \
        if config.get("status") == "CANONICAL" else None
    config_detail = config.get("detail") \
        if config.get("status") == "BLOCKED" else None
    if config.get("status") == "BLOCKED":
        findings.append(Finding(
            "event_identity", config["reason_code"],
            detail={"kind": "config_identity", **config},
            severity=codes.SEVERITY_LIMITATION))
    binding = compute_run_binding_digest(config_digest, primary.run)
    run_binding_digest = binding.get("run_binding_digest") \
        if binding.get("status") == "CANONICAL" else None

    peer_config_digest = None
    peer_config_status = None
    peer_run_binding = None
    if peer is not None:
        peer_config = compute_config_digest(peer.config_identity)
        peer_config_status = peer_config.get("status")
        peer_config_digest = peer_config.get("config_digest") \
            if peer_config_status == "CANONICAL" else None
        peer_binding = compute_run_binding_digest(
            peer_config_digest, peer.run)
        peer_run_binding = peer_binding.get("run_binding_digest") \
            if peer_binding.get("status") == "CANONICAL" else None

    reference_config_digest = None
    reference_config_status = None
    if reference is not None:
        reference_config = compute_config_digest(
            reference.config_identity)
        reference_config_status = reference_config.get("status")
        reference_config_digest = \
            reference_config.get("config_digest") \
            if reference_config_status == "CANONICAL" else None

    ctx = CheckContext(
        config_digest=config_digest,
        config_identity_status=config.get("status"),
        config_identity_detail=config_detail,
        run_binding_digest=run_binding_digest,
        peer_view=peer,
        peer_config_digest=peer_config_digest,
        peer_config_identity_status=peer_config_status,
        peer_run_binding_digest=peer_run_binding,
        continuous_reference_view=reference,
        reference_config_digest=reference_config_digest,
        reference_config_identity_status=reference_config_status,
    )

    # --- independent section checks (fixed order) --------------------------
    for name, checker in SECTION_CHECKERS:
        opcount.count_ops(1)
        try:
            result, section_findings = checker(primary, ctx)
        except EvidenceError as error:
            result = SectionResult(name, STATUS_ERROR,
                                   reason_codes=[error.reason_code],
                                   details={"error": error.detail})
            section_findings = [Finding(name, error.reason_code,
                                        detail=error.detail,
                                        severity=codes.SEVERITY_DEFECT)]
        except Exception as exc:  # harness internal error: never masked
            result = SectionResult(
                name, STATUS_ERROR,
                reason_codes=[codes.HARNESS_INTERNAL_ERROR],
                details={"error": f"{type(exc).__name__}: {exc}"})
            section_findings = [Finding(
                name, codes.HARNESS_INTERNAL_ERROR,
                detail={"error": f"{type(exc).__name__}: {exc}"},
                severity=codes.SEVERITY_DEFECT)]
        apply_zero_comparison_guard(result, section_findings)
        sections[name] = result
        findings.extend(section_findings)

    apply_dependency_blocking(sections, findings)

    mutation_check = "PASS"
    try:
        snapshot_after = _snapshot([bundle, peer_bundle,
                                    continuous_reference])
        if snapshot_after != snapshot_before:
            mutation_check = "MUTATION_DETECTED"
            findings.append(Finding(
                "harness", codes.HARNESS_MUTATION_ATTEMPTED,
                detail={"kind": "input_snapshot_divergence"},
                severity=codes.SEVERITY_DEFECT))
    except EvidenceError as error:
        mutation_check = "NOT_PERFORMED"
        findings.append(Finding(
            "harness", error.reason_code,
            detail={"kind": "snapshot_failed", "detail": error.detail},
            severity=codes.SEVERITY_LIMITATION))

    final = final_status_from_sections(sections, findings)
    report = assemble_report(
        run_meta={
            "execution_run_id": primary.execution_run_id,
            "stream_epoch": primary.stream_epoch,
            "runtime_instance_ids": primary.runtime_instance_ids,
            "dataset_sha256": primary.dataset_sha256,
            "git_head": primary.run.get("git_head"),
            "delivery_status": (primary.delivery_report or {}).get(
                "status"),
            "prepared_event_count":
                (primary.delivery_report or {}).get(
                    "prepared_event_count"),
            "delivered_count": (primary.delivery_report or {}).get(
                "delivered_count"),
        },
        config_digest=config_digest,
        config_identity_status=config.get("status"),
        config_identity_detail=config_detail,
        run_binding_digest=run_binding_digest,
        sections=sections, findings=findings,
        inputs_mutation_check=mutation_check,
        accepted_limitations=list(ACCEPTED_LIMITATIONS),
        final=final)
    return HarnessResult(report, sections, findings)


def _snapshot(bundles: List[Optional[Mapping]]) -> str:
    from .evidence import canonical_snapshot
    return canonical_snapshot([
        None if bundle is None else bundle for bundle in bundles])
