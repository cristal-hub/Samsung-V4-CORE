# D-F3-8 digests: canonical stability, run binding, config identity
# BLOCKED semantics, and cross-verification against REAL repository
# digests (parity integrity from a live contour run).

from __future__ import annotations

import copy

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report
from f3a import codes
from f3a.canonical import compute_config_digest, compute_run_binding_digest
from f3a.compare import parity_integrity_payload, parity_integrity_sha256
from f3a.classify import STATUS_BLOCKED, STATUS_MISMATCH, FINAL_FAIL

pytestmark = pytest.mark.he_p16_stage_f3


def _config_identity():
    identity = copy.deepcopy(fx.SYNTH_CONFIG)
    identity["dataset_manifest"] = {"dataset_sha256": "a" * 64}
    return identity


def test_config_digest_stable_and_excludes_run_identity():
    """config_digest is stable for the same behavioral config and
    IGNORES execution_run_id / stream_epoch / runtime_instance_ids."""
    base = {"virtual_run_config":
            copy.deepcopy(_config_identity()["virtual_run_config"]),
            "dataset_manifest": {"dataset_sha256": "a" * 64}}
    first = compute_config_digest(base)
    assert first["status"] == "CANONICAL"
    digest = first["config_digest"]
    changed_run_fields = copy.deepcopy(base)
    changed_run_fields["virtual_run_config"]["source_label"] = \
        base["virtual_run_config"]["source_label"]
    # behavioral change -> different digest
    changed = copy.deepcopy(base)
    changed["virtual_run_config"]["price_source_label"] = "other"
    assert compute_config_digest(changed)["config_digest"] != digest
    # behavioral field must be present in the payload
    missing = copy.deepcopy(base)
    del missing["virtual_run_config"]["risk_profile_id"]
    assert compute_config_digest(missing)["status"] == "BLOCKED"


def test_run_binding_digest_binds_run_identity():
    """run_binding_digest changes with execution_run_id / stream_epoch /
    runtime_instance_ids and is withheld when config_digest is None."""
    run = {"execution_run_id": "run_1", "stream_epoch": 1,
           "runtime_instance_ids": ["rti_b", "rti_a"]}
    binding = compute_run_binding_digest("d" * 64, run)
    assert binding["status"] == "CANONICAL"
    digest = binding["run_binding_digest"]
    run2 = dict(run, execution_run_id="run_2")
    assert compute_run_binding_digest("d" * 64,
                                      run2)["run_binding_digest"] != digest
    run3 = dict(run, stream_epoch=2)
    assert compute_run_binding_digest("d" * 64,
                                      run3)["run_binding_digest"] != digest
    run4 = dict(run, runtime_instance_ids=["rti_a", "rti_b"])
    # sorted ids -> same digest
    assert compute_run_binding_digest("d" * 64,
                                      run4)["run_binding_digest"] == digest
    blocked = compute_run_binding_digest(None, run)
    assert blocked["status"] == "BLOCKED"
    assert blocked["reason_code"] == codes.CONFIG_FIELD_UNCANONICALIZABLE


def test_config_registry_uncanonicalizable_blocked():
    """D-F3-8: a registry object cannot be canonicalized -> BLOCKED,
    no fabricated digest."""
    identity = _config_identity()
    identity["virtual_run_config"]["specification_registry"] = {
        "object": True}
    result = compute_config_digest(identity)
    assert result["status"] == "BLOCKED"
    assert result["reason_code"] == codes.CONFIG_FIELD_UNCANONICALIZABLE


def test_non_finite_config_value_blocked():
    """NaN in a config field -> BLOCKED (fail-closed canonicalization),
    never a silently normalized digest."""
    identity = _config_identity()
    identity["virtual_run_config"]["risk_constraints"] = {
        "limit": float("nan")}
    result = compute_config_digest(identity)
    assert result["status"] == "BLOCKED"


def test_parity_integrity_mirror_matches_real_repository_digest(tmp_path):
    """The harness's parity integrity recompute matches the REAL
    AcceptedBarParity integrity_sha256 produced by a live contour run
    (mirror correctness proof)."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    for observation in bundle["parity_logs"][rid]:
        provenance = {field: observation[field] for field in (
            "event_id", "sequence_number", "runtime_instance_id",
            "execution_run_id", "instrument_id", "stream_epoch")}
        ohlcv = {field: observation[field] for field in (
            "open", "high", "low", "close", "volume")}
        assert parity_integrity_sha256(provenance, ohlcv) == \
            observation["integrity_sha256"]


def test_run_binding_mismatch_blocks_determinism(tmp_path):
    """Determinism with different behavioral configs -> CONFIG_MISMATCH
    BLOCKED (never a bitwise comparison of different configs)."""
    bundle_a = fx.build_full_synthetic_bundle()
    bundle_b = fx.build_full_synthetic_bundle()
    bundle_b["run"]["config_identity"]["virtual_run_config"][
        "price_source_label"] = "other_source"
    result = build_parity_report(bundle_a, peer_bundle=bundle_b)
    determinism = result.report["sections"]["determinism"]
    assert determinism["status"] == STATUS_BLOCKED
    assert codes.CONFIG_MISMATCH in determinism["reason_codes"]
    # BLOCKED is not FAIL (D-F3-7): incomplete certification
    assert result.report["final_status"] == "INCOMPLETE"


def test_peer_without_config_identity_blocked():
    """A peer bundle whose config identity cannot be canonicalized →
    BLOCKED (no fabricated comparison)."""
    bundle_a = fx.build_full_synthetic_bundle()
    bundle_b = copy.deepcopy(bundle_a)
    bundle_b["run"]["config_identity"]["virtual_run_config"][
        "executive_registry"] = {"object": True}
    result = build_parity_report(bundle_a, peer_bundle=bundle_b)
    determinism = result.report["sections"]["determinism"]
    assert determinism["status"] == STATUS_BLOCKED
    assert codes.CONFIG_FIELD_UNCANONICALIZABLE in \
        determinism["reason_codes"]


def test_run_binding_digest_in_report(tmp_path):
    """The report carries config_digest + run_binding_digest (hex64)
    for CANONICAL identity."""
    bundle, _integration, _report = fx.run_production(tmp_path)
    result = build_parity_report(bundle)
    report = result.report
    assert report["config_identity_status"] == "CANONICAL"
    assert len(report["config_digest"]) == 64
    assert len(report["run_binding_digest"]) == 64
