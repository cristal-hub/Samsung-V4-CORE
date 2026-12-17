# F3-A canonicalization and identity digests (D-F3-8).
#
# Canonical JSON convention mirrors the accepted H.2 base
# (Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py):
# json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=True,
# allow_nan=False) -> SHA-256 hexdigest. Verified by tests against real
# repository digests (parity integrity_sha256, layer digests).
#
# No wall-clock, no randomness, no environment reads (G-5).

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Mapping

from . import opcount

CONFIG_DIGEST_VERSION = "f3a_config_digest_v1"
RUN_BINDING_DIGEST_VERSION = "f3a_run_binding_digest_v1"

# VirtualRunConfig behaviorally significant fields (canonical form) —
# mirrored from historical_engine/virtual_integration.py:214-270
# (frozen dataclass). EXCLUDED from config_digest per D-F3-8:
#   execution_run_id, instance_id_prefix, stream_epoch
#   (run-specific identity; runtime_instance_ids are derived from the
#   prefix) and dataset OBJECT (replaced by dataset_sha256 of the
#   immutable HE-1 manifest). specification_registry /
#   executive_registry are registry OBJECTS: if not None they cannot be
#   safely canonicalized -> config_digest BLOCKED (D-F3-8), never a
#   fabricated digest.
_CONFIG_CANONICAL_FIELDS = (
    "bindings",
    "definition_mapping",
    "profile_mapping",
    "data_source_id",
    "execution_policy_version",
    "risk_constraints",
    "risk_profile_id",
    "risk_policy_version",
    "decision_condition_bindings",
    "decision_scoring_threshold_param",
    "position_policy",
    "price_source_label",
    "source_label",
)

_UNCANONICALIZABLE_CONFIG_FIELDS = (
    "specification_registry",
    "executive_registry",
)


class CanonicalizationBlocked(Exception):
    """D-F3-8: a significant field/registry cannot be safely
    canonicalized -> no digest is produced (BLOCKED, separate
    reason_code CONFIG_FIELD_UNCANONICALIZABLE)."""

    def __init__(self, reason_code: str, detail: str) -> None:
        super().__init__(detail)
        self.reason_code = reason_code
        self.detail = detail


def canonical_json_text(payload: Any) -> str:
    """Canonical JSON text (H.2 convention; fail-closed on non-JSON
    values and NaN/Infinity — never silently serialized)."""
    _validate_json_value(payload, "payload")
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise CanonicalizationBlocked(
            "CONFIG_FIELD_UNCANONICALIZABLE",
            f"canonical serialization failed: {exc}") from exc


def canonical_sha256(payload: Any) -> str:
    return hashlib.sha256(
        canonical_json_text(payload).encode("utf-8")).hexdigest()


def _validate_json_value(value: Any, where: str) -> None:
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonicalizationBlocked(
                "CONFIG_FIELD_UNCANONICALIZABLE",
                f"{where}: non-finite float {value!r} is not canonical")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            opcount.count_ops(1)
            if not isinstance(key, str):
                raise CanonicalizationBlocked(
                    "CONFIG_FIELD_UNCANONICALIZABLE",
                    f"{where}: non-string mapping key {key!r}")
            _validate_json_value(item, f"{where}.{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            opcount.count_ops(1)
            _validate_json_value(item, f"{where}[{index}]")
        return
    raise CanonicalizationBlocked(
        "CONFIG_FIELD_UNCANONICALIZABLE",
        f"{where}: value of type {type(value).__name__} is not JSON-safe")


def compute_config_digest(config_identity: Mapping) -> "dict[str, Any]":
    """D-F3-8 config_digest (canonical, versioned, deterministic).

    Input: bundle run.config_identity with:
      virtual_run_config — canonical jsonable VirtualRunConfig fields;
      dataset_manifest   — jsonable HE-1 manifest (contains
                           dataset_sha256).
    Returns {"status": "CANONICAL", "config_digest": hex64} or
    {"status": "BLOCKED", "reason_code": ..., "detail": ...}.
    """
    vrc = config_identity.get("virtual_run_config")
    manifest = config_identity.get("dataset_manifest")
    if not isinstance(vrc, Mapping) or not isinstance(manifest, Mapping):
        return {"status": "BLOCKED",
                "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                "detail": "virtual_run_config/dataset_manifest missing "
                          "or not a mapping"}
    for field in _UNCANONICALIZABLE_CONFIG_FIELDS:
        opcount.count_ops(1)
        if vrc.get(field) is not None:
            return {"status": "BLOCKED",
                    "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                    "detail": f"virtual_run_config.{field} is a registry "
                              "object and cannot be safely canonicalized"}
    dataset_sha256 = manifest.get("dataset_sha256")
    if not isinstance(dataset_sha256, str) or len(dataset_sha256) != 64:
        return {"status": "BLOCKED",
                "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                "detail": "dataset_manifest.dataset_sha256 missing or "
                          "not hex64"}
    payload: "dict[str, Any]" = {
        "config_digest_version": CONFIG_DIGEST_VERSION,
        "dataset_sha256": dataset_sha256,
        "virtual_run_config": {},
    }
    for field in _CONFIG_CANONICAL_FIELDS:
        opcount.count_ops(1)
        if field not in vrc:
            return {"status": "BLOCKED",
                    "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                    "detail": f"virtual_run_config.{field} missing from "
                              "canonical config identity"}
        payload["virtual_run_config"][field] = vrc[field]
    try:
        digest = canonical_sha256(payload)
    except CanonicalizationBlocked as exc:
        return {"status": "BLOCKED",
                "reason_code": exc.reason_code, "detail": exc.detail}
    return {"status": "CANONICAL", "config_digest": digest}


def compute_run_binding_digest(config_digest: "str | None",
                               run: Mapping) -> "dict[str, Any]":
    """D-F3-8 run_binding_digest = config_digest + execution_run_id +
    stream_epoch + sorted runtime_instance_ids.

    If config_digest is None (BLOCKED) the run binding is not issued
    (no fabricated digest).
    """
    if config_digest is None:
        return {"status": "BLOCKED",
                "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                "detail": "run_binding_digest requires a canonical "
                          "config_digest"}
    rids = run.get("runtime_instance_ids")
    if not isinstance(rids, (list, tuple)):
        return {"status": "BLOCKED",
                "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                "detail": "runtime_instance_ids must be a list of "
                          "non-empty strings"}
    opcount.count_ops(len(rids))
    if any(not isinstance(r, str) or not r for r in rids):
        return {"status": "BLOCKED",
                "reason_code": "CONFIG_FIELD_UNCANONICALIZABLE",
                "detail": "runtime_instance_ids must be a list of "
                          "non-empty strings"}
    payload = {
        "run_binding_digest_version": RUN_BINDING_DIGEST_VERSION,
        "config_digest": config_digest,
        "execution_run_id": run.get("execution_run_id"),
        "stream_epoch": run.get("stream_epoch"),
        "runtime_instance_ids": sorted(rids),
    }
    try:
        digest = canonical_sha256(payload)
    except CanonicalizationBlocked as exc:
        return {"status": "BLOCKED",
                "reason_code": exc.reason_code, "detail": exc.detail}
    return {"status": "CANONICAL", "run_binding_digest": digest}
