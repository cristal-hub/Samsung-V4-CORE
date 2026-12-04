# virtual_position/canonical.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group A — CANONICAL-ХЕШИ И
# PAYLOAD'Ы ИДЕНТИЧНОСТИ VPM.
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Конвенции наследуются [ФАКТ H.2/H.7.x]: canonical_json/canonical_sha256
# (sort_keys, allow_nan=False, ensure_ascii=True — validators/canonical.py
# H.2, ПРИНЯТАЯ база; deep_freeze/jsonable_copy — validators/immutability.py
# H.2). VPM НЕ переопределяет канонизацию — переиспользует принятую
# (TRACEABILITY_MATRIX §3: canonical_sha256/jsonable_copy/deep_freeze —
# H.2, использование H.7.3, изменение контракта — НЕТ).
#
# Identity БЕЗ системного времени, случайности, локальных счётчиков и
# времени обработки (PD-19; V-9=B; AI-14): processing_timestamp в любые
# identity-payload НЕ включается.
#
# Только stdlib + принятая публичная база H.2 (validators).

from __future__ import annotations

import math
import re
from typing import Any, Mapping

from validators.canonical import canonical_json, canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.5/H.7.0/H.7.1/
# risk_gate).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# Допустимый допуск при проверке кратности tick_size (PD-7: проверка
# ТОЛЬКО валидации, БЕЗ округления/квантизации; допуск — документированная
# константа валидации IEEE-754, не «молчаливый round()»).
TICK_SIZE_TOLERANCE = 1e-9


def is_hex64(value: Any) -> bool:
    """True — значение является SHA-256 hexdigest (64 hex-символа)."""
    return isinstance(value, str) and HEX64_PATTERN.match(value) is not None


def is_finite_number(value: Any) -> bool:
    """Конечное число (bool запрещён; NaN/±Infinity запрещены;
    прецедент _is_finite_number risk_gate/verdict.py)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def is_positive_finite_number(value: Any) -> bool:
    """Конечное число > 0 (bool/NaN/±Infinity запрещены)."""
    return is_finite_number(value) and value > 0


def is_non_negative_finite_number(value: Any) -> bool:
    """Конечное число ≥ 0 (bool/NaN/±Infinity запрещены)."""
    return is_finite_number(value) and value >= 0


def position_identity_payload(*, runtime_instance_id: str,
                              execution_run_id: str, instrument_id: str,
                              definition_sha256: str, profile_hash: str,
                              stream_epoch: int, position_seq: int) -> Mapping:
    """Канонический payload position_id (PD-1; DOMAIN_MODEL §3;
    rid входит В PAYLOAD явно). Без UUID/часов/случайных счётчиков."""
    return {
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "definition_sha256": definition_sha256,
        "profile_hash": profile_hash,
        "stream_epoch": stream_epoch,
        "position_seq": position_seq,
    }


def position_id_from(*, runtime_instance_id: str, execution_run_id: str,
                     instrument_id: str, definition_sha256: str,
                     profile_hash: str, stream_epoch: int,
                     position_seq: int) -> str:
    """position_id = canonical_sha256(position identity payload) (PD-1)."""
    return canonical_sha256(position_identity_payload(
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        definition_sha256=definition_sha256,
        profile_hash=profile_hash,
        stream_epoch=stream_epoch,
        position_seq=position_seq))


def position_key_sha256_from(*, runtime_instance_id: str,
                             execution_run_id: str, instrument_id: str,
                             definition_sha256: str, profile_hash: str,
                             stream_epoch: int) -> str:
    """position_key_sha256 — slot-уровневая диагностика без seq
    (DOMAIN_MODEL §3.3): canonical_sha256(slot_key + текущая эпоха).
    Отдельное поле, НЕ путать с position_id."""
    return canonical_sha256({
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "definition_sha256": definition_sha256,
        "profile_hash": profile_hash,
        "stream_epoch": stream_epoch,
    })


def reset_clearing_decision_key(*, runtime_instance_id: str,
                                stream_epoch_after: int) -> str:
    """Синтетический decision-ключ RESET_CLEARING
    (EVENT_PROCESSING_AND_IDEMPOTENCY §7; RESET_AND_RECOVERY §3):
    canonical_sha256({rid, epoch_after, "reset_clearing"}) —
    детерминированный, replay-устойчивый."""
    return canonical_sha256({
        "runtime_instance_id": runtime_instance_id,
        "stream_epoch_after": stream_epoch_after,
        "reset_clearing": True,
    })


def watermark_after_payload(*, applied, confirmed,
                            reset_version_anchor) -> Mapping:
    """Каноническая форма watermark_after перехода/снимка
    (DATA_CONTRACTS §4.2; PD-20; CORRECTION-1): {applied: (epoch, version)
    | None, confirmed: (epoch, version) | "OPEN", reset_version_anchor:
    int | None}. confirmed в payload сериализуется как строка "OPEN" либо
    [epoch, version]-список (JSON-совместимость)."""
    if confirmed == "OPEN":
        confirmed_serialized = "OPEN"
    else:
        confirmed_serialized = [int(confirmed[0]), int(confirmed[1])]
    if applied is None:
        applied_serialized = None
    else:
        applied_serialized = [int(applied[0]), int(applied[1])]
    return {
        "applied": applied_serialized,
        "confirmed": confirmed_serialized,
        "reset_version_anchor": (
            None if reset_version_anchor is None
            else int(reset_version_anchor)),
    }


def tick_size_violation(price: float, tick_size: float) -> bool:
    """Проверка кратности tick_size БЕЗ округления (PD-7): True — цена
    НЕ кратна tick_size (документированный допуск TICK_SIZE_TOLERANCE;
    нарушение → PRICE_PRECISION_MISMATCH, никакой молчаливой
    нормализации)."""
    if tick_size <= 0:
        return True
    quotient = price / tick_size
    nearest = round(quotient)
    return abs(quotient - nearest) > TICK_SIZE_TOLERANCE * max(
        1.0, abs(quotient))


def price_precision_violation(price: float, price_precision: int) -> bool:
    """Проверка числа десятичных знаков БЕЗ округления (PD-7): True —
    десятичное представление цены длиннее price_precision
    (нарушение → PRICE_PRECISION_MISMATCH)."""
    if price_precision < 0:
        return True
    text = repr(float(price))
    if "e" in text or "E" in text:
        mantissa = text.lower().split("e")[0]
    else:
        mantissa = text
    if "." not in mantissa:
        return False
    return len(mantissa.split(".")[1]) > price_precision


__all__ = [
    "canonical_json",
    "canonical_sha256",
    "deep_freeze",
    "jsonable_copy",
    "is_hex64",
    "is_finite_number",
    "is_positive_finite_number",
    "is_non_negative_finite_number",
    "position_identity_payload",
    "position_id_from",
    "position_key_sha256_from",
    "reset_clearing_decision_key",
    "watermark_after_payload",
    "tick_size_violation",
    "price_precision_violation",
    "HEX64_PATTERN",
    "TICK_SIZE_TOLERANCE",
]
