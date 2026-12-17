# F3-A pure comparison kernels (layer 3).
#
# Every function here is a PURE function: it never mutates its inputs
# and never depends on the environment (no wall-clock, no randomness,
# no I/O). Complexity is O(N) via hash indexes + positional merge
# passes (D-F3-9).

from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Mapping, Optional

from . import codes, opcount
from .identity import (PARITY_OHLCV_FIELDS, PARITY_PROVENANCE_FIELDS,
                       bit_equal)

PARITY_SCHEMA_VERSION = "accepted_bar_parity_v1"
POSITION_CONTEXT_ID_PREFIX = "posctx-v1-"
POSITION_CONTEXT_V1 = "position_context_v1"
HISTORICAL_CONTEXT_V1 = "historical_context_v1"

# Layer digest composition (verbatim mirror of audit_ledger/dictionaries
# LAYER_DIGEST_COMPOSITION).
DIGEST_COMPOSITION_FULL_MINUS_LABEL = "DIGEST_FULL_MINUS_LABEL"
DIGEST_COMPOSITION_POSITION_SIX_FIELD = "DIGEST_POSITION_SIX_FIELD"
LAYER_DIGEST_COMPOSITION = {
    "DECISION_STREAM": DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    "SIGNAL": DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    "RISK": DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    "POSITION": DIGEST_COMPOSITION_POSITION_SIX_FIELD,
    "EXECUTION": DIGEST_COMPOSITION_POSITION_SIX_FIELD,
}

AUDIT_JOURNAL_SOURCE_LEDGER = "LEDGER"
WALL_CLOCK_EXCLUDED_KEYS = frozenset({"processing_timestamp"})


# --- canonical helpers ---------------------------------------------------

def canonical_json_text(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def canonical_sha256(payload: Any) -> str:
    return hashlib.sha256(
        canonical_json_text(payload).encode("utf-8")).hexdigest()


# --- field-level comparison ---------------------------------------------

def is_strict_finite_number(value: Any) -> bool:
    """Strict number (bool forbidden, NaN/±Inf forbidden)."""
    opcount.count_ops(1)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return value == value and value not in (float("inf"), float("-inf"))


def compare_fields(left: Mapping, right: Mapping,
                   fields: "tuple | list",
                   ) -> "list[dict]":
    """Compare named fields bit-exactly; returns a deterministic list
    of mismatch descriptors {field, left, right}. O(len(fields))."""
    mismatches = []
    for field in fields:
        opcount.count_ops(1)
        a, b = left.get(field), right.get(field)
        if not bit_equal(a, b):
            mismatches.append({"field": field, "left": a, "right": b})
    return mismatches


def validate_payload_ohlcv(ohlcv: Mapping) -> "list[str]":
    """Strict OHLCV validation: exactly the five fields, strict finite
    numbers. Returns a deterministic list of reason codes (empty = OK).
    Op-counted: one op per field (Correction F3-A-C1)."""
    problems: "list[str]" = []
    for field in PARITY_OHLCV_FIELDS:
        opcount.count_ops(1)
        value = ohlcv.get(field)
        if value is None:
            problems.append(codes.PAYLOAD_FIELD_MISMATCH)
        elif isinstance(value, bool) or \
                not isinstance(value, (int, float)):
            problems.append(codes.PAYLOAD_TYPE_INVALID)
        elif value != value or value in (float("inf"), float("-inf")):
            problems.append(codes.PAYLOAD_NON_FINITE)
    return sorted(set(problems))


# --- parity integrity (Correction 03 mirror) ------------------------------

def parity_integrity_payload(provenance: Mapping,
                             ohlcv: Mapping) -> dict:
    """Verbatim mirror of the protected _parity_integrity_payload:
    schema_version + 6 provenance fields + 5 OHLCV fields."""
    payload = {"schema_version": PARITY_SCHEMA_VERSION}
    payload.update({f: provenance[f] for f in PARITY_PROVENANCE_FIELDS})
    payload.update({f: ohlcv[f] for f in PARITY_OHLCV_FIELDS})
    return payload


def parity_integrity_sha256(provenance: Mapping, ohlcv: Mapping) -> str:
    return canonical_sha256(
        parity_integrity_payload(provenance, ohlcv))


def parity_dict_shape_valid(record: Mapping) -> bool:
    """Serialized AcceptedBarParity (as_dict) shape: exactly the closed
    key set (schema_version + 6 provenance + 5 OHLCV + integrity)."""
    expected = ({"schema_version", "integrity_sha256"}
                | set(PARITY_PROVENANCE_FIELDS)
                | set(PARITY_OHLCV_FIELDS))
    opcount.count_ops(1)
    return isinstance(record, Mapping) and set(record.keys()) == expected


# --- TC-1 PositionContext self-hash (documented composition mirror) -------

def position_context_hash_payload(envelope: Mapping) -> dict:
    """Mirror of exit_contracts/position_context.py _hash_payload:
    canonical payload of the envelope WITHOUT position_state_sha256 and
    WITHOUT context_id (context_id is derived FROM the hash)."""
    return {
        "position_context_version":
            envelope.get("position_context_version",
                         POSITION_CONTEXT_V1),
        "runtime_instance_id": envelope.get("runtime_instance_id"),
        "execution_run_id": envelope.get("execution_run_id"),
        "instrument_id": envelope.get("instrument_id"),
        "stream_epoch": envelope.get("stream_epoch"),
        "state_version": envelope.get("state_version"),
        "has_position": envelope.get("has_position"),
        "position_section": envelope.get("position_section"),
    }


def position_context_self_hash(envelope: Mapping) -> str:
    return canonical_sha256(position_context_hash_payload(envelope))


def position_context_id_valid(envelope: Mapping) -> bool:
    context_id = envelope.get("context_id")
    digest = envelope.get("position_state_sha256")
    if not isinstance(context_id, str) or not isinstance(digest, str):
        return False
    return context_id == POSITION_CONTEXT_ID_PREFIX + digest[:16]


# --- TC-2 HistoricalContext self-hash (documented composition mirror) -----

def historical_context_hash_payload(envelope: Mapping) -> dict:
    """Mirror of exit_contracts/historical_context.py _hash_payload:
    canonical payload WITHOUT historical_context_sha256 (ATD-9)."""
    return {
        "historical_context_version":
            envelope.get("historical_context_version",
                         HISTORICAL_CONTEXT_V1),
        "runtime_instance_id": envelope.get("runtime_instance_id"),
        "execution_run_id": envelope.get("execution_run_id"),
        "instrument_id": envelope.get("instrument_id"),
        "stream_epoch": envelope.get("stream_epoch"),
        "bound_event": envelope.get("bound_event"),
        "bars": envelope.get("bars"),
        "oldest_sequence": envelope.get("oldest_sequence"),
        "newest_sequence": envelope.get("newest_sequence"),
        "status": envelope.get("status"),
    }


def historical_context_self_hash(envelope: Mapping) -> str:
    return canonical_sha256(historical_context_hash_payload(envelope))


# --- layer digest (verbatim mirror of audit_ledger/reconcile.py) ----------

def strip_wall_clock(value: Any) -> Any:
    """Recursively drop excluded wall-clock keys (P-ID projection;
    master-roadmap §12.4 rule). Op-counted: one op per visited node
    (Correction F3-A-C1: transformation passes are real passes)."""
    opcount.count_ops(1)
    if isinstance(value, Mapping):
        return {key: strip_wall_clock(item) for key, item in value.items()
                if key not in WALL_CLOCK_EXCLUDED_KEYS}
    if isinstance(value, (list, tuple)):
        return [strip_wall_clock(item) for item in value]
    return value


def layer_record_identity(layer: str, record: Mapping) -> Mapping:
    """Verbatim mirror of record_identity_for_digest (reconcile.py):
    full-minus-label for DECISION_STREAM/SIGNAL/RISK (full record minus
    processing_timestamp; record_sha256 INCLUDED); six-field for
    POSITION/EXECUTION ({record_index, kind, source,
    runtime_instance_id, event_time, payload})."""
    composition = LAYER_DIGEST_COMPOSITION.get(layer)
    record_json = json.loads(canonical_json_text(dict(record)))
    if composition == DIGEST_COMPOSITION_FULL_MINUS_LABEL:
        identity = dict(record_json)
        identity.pop("processing_timestamp", None)
        return identity
    return {
        "record_index": record_json["record_index"],
        "kind": record_json["kind"],
        "source": record_json["source"],
        "runtime_instance_id": record_json["runtime_instance_id"],
        "event_time": record_json["event_time"],
        "payload": record_json["payload"],
    }


def expected_layer_digest(layer: str,
                          records: Iterable[Mapping]) -> "str | None":
    """canonical_sha256(list of identity forms in chain order).
    None if the layer composition is unknown (no fabricated digest)."""
    if layer not in LAYER_DIGEST_COMPOSITION:
        return None
    return canonical_sha256(
        [layer_record_identity(layer, r) for r in records])


# --- PositionJournal / AuditJournal record identity (six-field P-ID) ------

def journal_record_identity(record: Mapping) -> dict:
    """Six-field identity with recursive processing_timestamp strip
    (P-ID rule; mirrors virtual_position/journal.py:40-53 and
    audit_ledger/journal.py:45-62)."""
    identity = {
        "record_index": record.get("record_index"),
        "kind": record.get("kind"),
        "source": record.get("source"),
        "runtime_instance_id": record.get("runtime_instance_id"),
        "event_time": record.get("event_time"),
        "payload": strip_wall_clock(record.get("payload")),
    }
    return json.loads(canonical_json_text(identity))


def journal_record_sha256(record: Mapping) -> str:
    return canonical_sha256(journal_record_identity(record))


# --- audit chain -----------------------------------------------------------

def audit_record_identity_payload(record: Mapping) -> dict:
    """All 14 AUDIT_RECORD_FIELDS except audit_sha256 (the record's own
    chain hash), P-ID projection applied."""
    identity = {key: record.get(key) for key in (
        "audit_index", "layer", "record_kind", "record_sha256",
        "decision_sha256", "runtime_instance_id", "event_id",
        "stream_epoch", "payload", "run_identity", "event_time",
        "processing_timestamp", "prev_audit_sha256")}
    return json.loads(canonical_json_text(strip_wall_clock(identity)))


def audit_record_sha256(record: Mapping) -> str:
    return canonical_sha256(audit_record_identity_payload(record))


def verify_audit_chain(records: "list[Mapping]") -> "dict[str, Any]":
    """O(N) chain verification: per-record audit_sha256 recompute +
    prev_audit_sha256 linkage. Deterministic first-failure report.
    Op-counted: one op per verified record (Correction F3-A-C1)."""
    prev_hash: Optional[str] = None
    for position, record in enumerate(records):
        opcount.count_ops(1)
        recomputed = audit_record_sha256(record)
        stored = record.get("audit_sha256")
        if recomputed != stored:
            return {"ok": False, "position": position,
                    "problem": "audit_sha256_mismatch",
                    "expected": recomputed, "actual": stored}
        if position != record.get("audit_index"):
            return {"ok": False, "position": position,
                    "problem": "audit_index_continuity",
                    "expected": position,
                    "actual": record.get("audit_index")}
        if prev_hash is not None and \
                record.get("prev_audit_sha256") != prev_hash:
            return {"ok": False, "position": position,
                    "problem": "prev_link_mismatch",
                    "expected": prev_hash,
                    "actual": record.get("prev_audit_sha256")}
        prev_hash = stored
    return {"ok": True, "position": len(records),
            "last_audit_sha256": prev_hash}


# --- normalized bitwise compare (determinism) -------------------------------

def normalize_run_fields(value: Any,
                         run_token_map: Mapping) -> Any:
    """Replace run-specific identity strings by canonical tokens:
    execution_run_id -> token, runtime_instance_id -> token.
    run_token_map: {"execution_run_id": {rid: token},
                    "runtime_instance_id": {rid: token}}.
    Op-counted: one op per visited node (Correction F3-A-C1:
    transformation passes are real passes)."""
    opcount.count_ops(1)
    if isinstance(value, Mapping):
        return {key: normalize_run_fields(item, run_token_map)
                for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize_run_fields(item, run_token_map)
                for item in value]
    if isinstance(value, str):
        exec_map = run_token_map.get("execution_run_id", {})
        if value in exec_map:
            return exec_map[value]
        inst_map = run_token_map.get("runtime_instance_id", {})
        if value in inst_map:
            return inst_map[value]
    return value


def first_divergence(left: Any, right: Any,
                     path: str = "") -> "dict | None":
    """Deterministic first-divergence search over canonical structures
    (sorted mapping keys; fixed list order). O(N). Op-counted: one op
    per key/element iteration; leaf comparisons are counted by the
    recursive bit_equal call (Correction F3-A-C1)."""
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        for key in sorted(set(left) | set(right)):
            opcount.count_ops(1)
            sub = first_divergence(left.get(key), right.get(key),
                                   f"{path}.{key}" if path else str(key))
            if sub is not None:
                return sub
        return None
    if isinstance(left, (list, tuple)) and \
            isinstance(right, (list, tuple)):
        if len(left) != len(right):
            return {"path": path, "left_len": len(left),
                    "right_len": len(right)}
        for index, (a, b) in enumerate(zip(left, right)):
            opcount.count_ops(1)
            sub = first_divergence(a, b, f"{path}[{index}]")
            if sub is not None:
                return sub
        return None
    if not bit_equal(left, right):
        return {"path": path, "left": left, "right": right}
    return None
