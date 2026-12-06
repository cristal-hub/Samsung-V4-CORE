# virtual_execution/identity.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A — FOUNDATION).
# Каноническая идентичность слоя исполнения (ARCHITECTURE_H7_5 §4.4;
# ED-2/ED-9; PD-19-прецедент «каждый hash — чёткий scope»).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Три хеша РАЗДЕЛЕНЫ (§4.4):
#   order_sha256  = canonical_sha256(ORDER_IDENTITY_FIELDS)
#   fill_sha256   = canonical_sha256(FILL_IDENTITY_FIELDS)
#                   — execution_price_sha256 ВНУТРИ identity филла
#   record_sha256 = canonical_sha256({record_index, kind, source,
#                   runtime_instance_id, event_time, payload})
#                   — композиция-зеркало PositionJournal [ФАКТ
#                   journal.py:114-124]
#
# canonical_json (sort_keys, allow_nan=False) [ФАКТ конвенций H.2];
# processing_timestamp отсутствует во ВСЕХ identity-формах (V-9=B).
# Идентичность БЕЗ системного времени, случайности, локальных счётчиков
# (PD-19; AI-14). Канонизация — ПРИНЯТАЯ база H.2 (validators), никакой
# пере-реализации (TRACEABILITY-прецедент virtual_position/canonical.py).
#
# Только stdlib + принятая публичная база H.2 (validators; ED-19
# whitelist §1.2 «validators/ — canonical/immutability»).

from __future__ import annotations

from typing import Any, Mapping

from validators.canonical import canonical_json, canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

# --- поля identity ордера (ARCHITECTURE §4.4; DC-8; state НЕ входит) ----------

ORDER_IDENTITY_FIELDS: tuple = (
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "decision_sha256",
    "signal_sha256",
    "verdict_sha256",
    "stream_epoch",
    "state_version_after",
    "event_id",
    "event_type",
    "sequence_number",
    "signal_kind",
    "side",
    "quantity",
    "quantity_basis",
    "order_policy_version",
    "execution_config_sha256",
    "created_event_binding",
    "eligible_bar_binding",
)

# --- поля identity филла (ARCHITECTURE §4.4; execution_price_sha256 внутри) ---

FILL_IDENTITY_FIELDS: tuple = (
    "order_sha256",
    "quantity",
    "execution_price_sha256",
    "execution_config_sha256",
)

# --- поля identity журнальной записи (зеркало PositionJournal) -----------------

RECORD_IDENTITY_FIELDS: tuple = (
    "record_index",
    "kind",
    "source",
    "runtime_instance_id",
    "event_time",
    "payload",
)

HEX64_LENGTH = 64


def is_hex64(value: Any) -> bool:
    """SHA-256 hexdigest-проверка (прецедент _require_hex64
    H.5/H.7.0/H.7.1/risk_gate; virtual_position/canonical.py)."""
    return (
        isinstance(value, str)
        and len(value) == HEX64_LENGTH
        and all(character in "0123456789abcdef" for character in value)
    )


def order_identity_payload(order: Mapping) -> dict:
    """Identity-payload ордера: РОВНО ORDER_IDENTITY_FIELDS (V-9=B:
    processing_timestamp/state вне identity)."""
    payload = {}
    for field in ORDER_IDENTITY_FIELDS:
        if field not in order:
            raise KeyError(
                f"order_identity_payload: отсутствует identity-поле "
                f"{field!r}")
        payload[field] = order[field]
    return jsonable_copy(payload)


def order_sha256_of(payload: Mapping) -> str:
    """Каноническая identity ордера (§4.4)."""
    return canonical_sha256(order_identity_payload(payload))


def fill_identity_payload(fill: Mapping) -> dict:
    """Identity-payload филла: РОВНО FILL_IDENTITY_FIELDS."""
    payload = {}
    for field in FILL_IDENTITY_FIELDS:
        if field not in fill:
            raise KeyError(
                f"fill_identity_payload: отсутствует identity-поле "
                f"{field!r}")
        payload[field] = fill[field]
    return jsonable_copy(payload)


def fill_sha256_of(payload: Mapping) -> str:
    """Каноническая identity филла (§4.4); execution_price_sha256 —
    ВНУТРИ identity: два филла с разными ценами/якорями — разные
    identity (зеркало OD-16-границы)."""
    return canonical_sha256(fill_identity_payload(payload))


def record_identity_payload(record: Mapping) -> dict:
    """Identity-часть журнальной записи (БЕЗ record_sha256 и
    processing_timestamp — V-9=B; прецедент PositionJournal
    record_identity_payload [ФАКТ journal.py:40-53]: jsonable_copy
    разворачивает deep-frozen контейнеры)."""
    identity = {}
    for field in RECORD_IDENTITY_FIELDS:
        if field not in record:
            raise KeyError(
                f"record_identity_payload: отсутствует поле {field!r}")
        identity[field] = record[field]
    return jsonable_copy(identity)


def record_sha256_of(record: Mapping) -> str:
    """Каноническая identity журнальной записи (§4.4; §8.1)."""
    return canonical_sha256(record_identity_payload(record))


def freeze_payload(payload: Mapping) -> Mapping:
    """Deep-frozen JSON-безопасная форма payload'а (append-before-state
    журнала; прецедент PositionJournal.append)."""
    return deep_freeze(jsonable_copy(dict(payload)))


def canonical_json_of(payload: Any) -> str:
    """Прямой доступ к принятой канонизации (диагностика/сравнения)."""
    return canonical_json(payload)


__all__ = [
    "ORDER_IDENTITY_FIELDS",
    "FILL_IDENTITY_FIELDS",
    "RECORD_IDENTITY_FIELDS",
    "HEX64_LENGTH",
    "is_hex64",
    "order_identity_payload",
    "order_sha256_of",
    "fill_identity_payload",
    "fill_sha256_of",
    "record_identity_payload",
    "record_sha256_of",
    "freeze_payload",
    "canonical_json_of",
]
