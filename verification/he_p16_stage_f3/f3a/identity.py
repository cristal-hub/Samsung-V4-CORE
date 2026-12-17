# F3-A identity keys and O(N) hash indexes (D-F3-9).
#
# Indexes map identity keys -> list of positions (references into the
# caller-owned evidence lists; no payload copying, O(N) memory).
# Duplicate keys are detected at index build time (IDENTITY_DUPLICATE)
# — per H.3 contract a duplicate key cannot legitimately exist, so its
# appearance is a finding, never a silent merge.
#
# All traversals are over ordered sequences (evidence ленты are ordered
# by construction); no set/dict iteration reaches output paths.

from __future__ import annotations

from typing import Any, Iterable, Mapping, Tuple

from . import opcount

# Fixed identity field tuples (exact evidence contracts).
REPORT_EVENT_IDENTITY_FIELDS = (
    "event_id", "event_type", "instrument_id", "stream_epoch",
    "sequence_number", "event_time",
)
TRACE_EVENT_IDENTITY_FIELDS = (
    "event_id", "event_type", "stream_epoch", "sequence_number",
    "event_time",
)
CERTIFICATE_IDENTITY_FIELDS = (
    "event_id", "event_type", "sequence_number", "runtime_instance_id",
    "execution_run_id", "instrument_id", "stream_epoch",
    "acceptance_status",
)
PARITY_PROVENANCE_FIELDS = (
    "event_id", "sequence_number", "runtime_instance_id",
    "execution_run_id", "instrument_id", "stream_epoch",
)
PARITY_OHLCV_FIELDS = ("open", "high", "low", "close", "volume")
ORDERING_RULE = ("(parse_event_time(event_time), figi); при равном "
                 "event_time — лексикографический FIGI")


def record_key(event_id: str, sequence_number: int,
               instrument_id: "str | None" = None) -> Tuple:
    if instrument_id is None:
        return (str(event_id), int(sequence_number))
    return (str(event_id), int(sequence_number), str(instrument_id))


def build_index(records: Iterable[Mapping],
                key_fields: Tuple[str, ...],
                instrument_field: "str | None" = None,
                ) -> "dict[Tuple, list[int]]":
    """One-pass O(N) hash index: key -> sorted-by-append list of
    positions. Duplicate keys keep ALL positions (duplicate detection
    = len(positions) > 1). Op-counted (one op per record)."""
    index: "dict[Tuple, list[int]]" = {}
    for position, record in enumerate(records):
        opcount.count_ops(1)
        if not isinstance(record, Mapping):
            continue
        try:
            if instrument_field is None:
                key = tuple(record[f] for f in key_fields)
            else:
                key = tuple(record[f] for f in key_fields) + \
                    (record[instrument_field],)
        except KeyError:
            continue
        index.setdefault(key, []).append(position)
    return index


def duplicate_keys(index: Mapping) -> "list[Tuple]":
    """Deterministic duplicate list (sorted by canonical key repr).
    The scan over the index is op-counted (Correction F3-A-C1); the
    sort of the found duplicate subset is O(D log D), D = duplicate
    keys (0 on the verified path)."""
    opcount.count_ops(len(index))
    dups = [key for key, positions in index.items()
            if len(positions) > 1]
    return sorted(dups, key=lambda k: tuple(str(part) for part in k))


def find_missing_unexpected(expected_keys: "list[Tuple]",
                            actual_keys: "list[Tuple]",
                            ) -> "dict[str, list[Tuple]]":
    """O(N) set divergence via hash indexes (missing/unexpected).
    Output lists sorted for deterministic reporting. Op-counted
    (Correction F3-A-C1): one op per key insertion plus one op per
    unique-key scan in the missing/unexpected derivations."""
    expected_index: "dict[Tuple, int]" = {}
    for key in expected_keys:
        opcount.count_ops(1)
        expected_index[key] = expected_index.get(key, 0) + 1
    actual_index: "dict[Tuple, int]" = {}
    for key in actual_keys:
        opcount.count_ops(1)
        actual_index[key] = actual_index.get(key, 0) + 1
    opcount.count_ops(len(expected_index) + len(actual_index))
    missing = [k for k in expected_index
               if k not in actual_index
               or actual_index[k] < expected_index[k]]
    unexpected = [k for k in actual_index
                  if k not in expected_index
                  or expected_index[k] < actual_index[k]]
    return {
        "missing": sorted(missing, key=lambda k: tuple(str(p) for p in k)),
        "unexpected": sorted(unexpected,
                             key=lambda k: tuple(str(p) for p in k)),
    }


def bit_equal(left: Any, right: Any) -> bool:
    """Bit-level equality without tolerance/rounding/normalization
    (Correction 02 precedent, mirrors the protected exact-equality
    comparison CORRELATION_PAYLOAD_MISMATCH).

    bool is distinguished from numbers (bool-vs-number never equal);
    numbers compare by exact == (no tolerance, no rounding);
    mappings/sequences compare via canonical JSON digest equality
    (sort_keys, compact, ensure_ascii) — no normalization of values."""
    opcount.count_ops(1)
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) \
            and left == right
    if isinstance(left, (int, float)) and \
            isinstance(right, (int, float)):
        return left == right
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        return canonical_digest(left) == canonical_digest(right)
    if isinstance(left, (list, tuple)) and \
            isinstance(right, (list, tuple)):
        if len(left) != len(right):
            return False
        return all(bit_equal(a, b) for a, b in zip(left, right))
    return type(left) is type(right) and left == right


def canonical_digest(payload: Any) -> str:
    from .canonical import canonical_sha256
    return canonical_sha256(payload)
