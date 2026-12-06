# virtual_execution/validation.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A — FOUNDATION).
# Структурная валидация входов слоя исполнения и восстановление
# исходных входных объектов apply() (ED-22 Option A; RECOVERY §8).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ПРАВИЛА:
#   * валидация — fail-closed: первое нарушение → ExecutionInputError;
#     НОЛЬ эффектов (прецедент guards 0-9 VPM [ФАКТ manager.py:568]);
#   * восстановление объектов (SignalRecord/RiskVerdict/ExecutionPrice)
#     выполняется ТОЛЬКО из canonical payload'ов собственного EJ
#     (recovery_inputs fill_created — ED-22 Option A; единственный
#     основной механизм; Option B — опциональная верификация glue);
#     конструкторы upstream fail-closed верифицируют собственные
#     identity-хеши [ФАКТ model.py:169-172; verdict identity gate.py:693;
#     pricing §2.2 п.9] — «чужой» объект НЕ собирается;
#   * никакой подмены отсутствующих данных нулями/фиктивными значениями;
#   * никакой wall-clock/случайности/сети (N-20).
#
# Только stdlib + принятые публичные типы upstream (ED-19 whitelist).

from __future__ import annotations

import math
from typing import Any, Mapping, Optional

from signal_interpretation import SignalRecord
from risk_gate import RiskVerdict
from virtual_position import ExecutionPrice

from . import dictionaries as D
from .errors import ExecutionInputError
from .identity import is_hex64

# tuple-поля вердикта восстанавливаются как tuple [ФАКТ RECOVERY §8.2;
# verdict.py:186-188/250-260]
_VERDICT_TUPLE_FIELDS = (
    "triggered_constraints", "not_evaluated_groups",
    "not_applicable_groups",
)


# --- базовые проверки ----------------------------------------------------------


def require_non_empty_str(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ExecutionInputError(
            f"{field}: ожидается непустая строка; получено {value!r}")
    return value


def require_hex64(value: Any, field: str, *,
                  nullable: bool = False) -> Optional[str]:
    if value is None:
        if nullable:
            return None
        raise ExecutionInputError(
            f"{field}: ожидается SHA-256 hexdigest; получено None")
    if not is_hex64(value):
        raise ExecutionInputError(
            f"{field}: ожидается SHA-256 hexdigest (64 hex-символа "
            f"нижнего регистра); получено {value!r}")
    return value


def require_int(value: Any, field: str, *,
                minimum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ExecutionInputError(
            f"{field}: ожидается int; получено {value!r}")
    if minimum is not None and value < minimum:
        raise ExecutionInputError(
            f"{field}: ожидается int >= {minimum}; получено {value!r}")
    return value


def require_positive_finite_float(value: Any, field: str) -> float:
    """Конечное число > 0 (bool/NaN/±Infinity запрещены; PD-7:
    без округления движком)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExecutionInputError(
            f"{field}: ожидается конечное число > 0; получено {value!r}")
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ExecutionInputError(
            f"{field}: ожидается конечное число > 0 "
            f"(bool/NaN/±Infinity/ноль запрещены); получено {value!r}")
    return value


def require_mapping(value: Any, field: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise ExecutionInputError(
            f"{field}: ожидается Mapping; получено {type(value).__name__}")
    return value


def require_closed_value(value: Any, field: str,
                         dictionary: "tuple[str, ...]") -> str:
    """Закрытый словарь: неизвестное значение — ошибка, а не молчаливое
    принятие (N-20; ТЗ §5 п.7)."""
    if not isinstance(value, str) or value not in dictionary:
        raise ExecutionInputError(
            f"{field}: значение {value!r} вне закрытого словаря "
            f"{list(dictionary)}")
    return value


# --- связка пары signal↔verdict (зеркало guard 2 VPM [ФАКТ
# manager.py:627-659]; LIFECYCLE §6 п.2) ----------------------------------------


SIGNAL_VERDICT_PAIR_FIELDS: tuple = (
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "event_id",
    "event_type",
    "sequence_number",
    "stream_epoch",
    "state_version_after",
    "signal_kind",
    "decision_sha256",
    "signal_sha256",
    "decision_config_sha256",
)


def validate_signal_verdict_pair(signal: SignalRecord,
                                 verdict: RiskVerdict) -> None:
    """Полная родословная «вердикт → сигнал → решение» совпадает по
    ВСЕМ общим полям (DC-6 S-4; расхождение — дефект сборки пары)."""
    for field in SIGNAL_VERDICT_PAIR_FIELDS:
        signal_value = getattr(signal, field)
        verdict_value = getattr(verdict, field)
        if signal_value != verdict_value:
            raise ExecutionInputError(
                "связка пары (signal↔verdict) нарушена: поле "
                f"{field!r}: signal={signal_value!r}, "
                f"verdict={verdict_value!r} (зеркало guard 2 VPM)")


def require_allowed_verdict(verdict: RiskVerdict) -> None:
    """Движку передаются РОВНО allowed-вердикты (ED-18: glue для
    КАЖДОГО allowed-вердикта обращается к движку). PERMITTED ≠ приказ
    [ФАКТ risk_gate/verdict.py docstring]: не-allowed вердикт в движке —
    дефект композиции (исполнение по denied-вердикту запрещено)."""
    if not verdict.allowed:
        raise ExecutionInputError(
            "verdict.allowed=False: движку передаются только "
            "allowed-вердикты (ED-18); доказательства отказа — "
            "RiskJournal (движок НЕ ослабляет решения Risk Gate)")


# --- structural валидация BarEvidence (ED-23; P §1.4.1/§1.4.2 п.1) --------------

BAR_EVIDENCE_FIELDS: tuple = (
    "event_id", "event_type", "instrument_id", "execution_run_id",
    "stream_epoch", "sequence_number", "event_time", "source",
    "state_version_after", "bar",
)
BAR_KEYS: tuple = ("open", "high", "low", "close", "volume")


def validate_bar_evidence_structure(evidence: Mapping) -> None:
    """Структурная валидация BarEvidence (P §1.4.2 п.1): все поля
    §1.4.1 присутствуют и типизированы; bar-ключи РОВНО
    {open, high, low, close, volume}; значения конечные, OHLC > 0,
    volume >= 0, OHLC-геометрия (те же правила, что [ФАКТ
    events.py:102-131]); state_version_after — целое (None запрещён —
    не-accepted исход не является допустимым баром)."""
    missing = [field for field in BAR_EVIDENCE_FIELDS
               if field not in evidence]
    if missing:
        raise ExecutionInputError(
            f"BarEvidence: отсутствуют поля {missing} (P §1.4.1)")
    require_non_empty_str(evidence["event_id"], "BarEvidence.event_id")
    require_non_empty_str(evidence["event_type"], "BarEvidence.event_type")
    require_non_empty_str(evidence["instrument_id"],
                          "BarEvidence.instrument_id")
    require_non_empty_str(evidence["execution_run_id"],
                          "BarEvidence.execution_run_id")
    require_int(evidence["stream_epoch"], "BarEvidence.stream_epoch",
                minimum=1)
    require_int(evidence["sequence_number"],
                "BarEvidence.sequence_number", minimum=1)
    require_non_empty_str(evidence["event_time"], "BarEvidence.event_time")
    require_non_empty_str(evidence["source"], "BarEvidence.source")
    require_int(evidence["state_version_after"],
                "BarEvidence.state_version_after", minimum=1)
    bar = require_mapping(evidence["bar"], "BarEvidence.bar")
    bar_keys = tuple(sorted(bar.keys()))
    if bar_keys != tuple(sorted(BAR_KEYS)):
        raise ExecutionInputError(
            f"BarEvidence.bar: ключи РОВНО {list(BAR_KEYS)}; получено "
            f"{bar_keys}")
    for key in ("open", "high", "low", "close"):
        value = bar[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(float(value)) or float(value) <= 0:
            raise ExecutionInputError(
                f"BarEvidence.bar[{key!r}]: ожидается конечное число > 0; "
                f"получено {value!r}")
    volume = bar["volume"]
    if isinstance(volume, bool) or not isinstance(volume, (int, float)) \
            or not math.isfinite(float(volume)) or float(volume) < 0:
        raise ExecutionInputError(
            f"BarEvidence.bar['volume']: ожидается конечное число >= 0; "
            f"получено {volume!r}")
    if not (float(bar["low"]) <= float(bar["open"]) <= float(bar["high"])
            and float(bar["low"]) <= float(bar["close"])
            <= float(bar["high"])):
        raise ExecutionInputError(
            "BarEvidence.bar: нарушена OHLC-геометрия "
            "(low <= open/close <= high)")


# --- восстановление исходных входных объектов apply() (ED-22 Option A) ---------


def reconstruct_signal(signal_payload: Mapping) -> SignalRecord:
    """Сборка frozen SignalRecord из canonical payload recovery_inputs
    (ED-22 Option A; R §8.2). Конструктор fail-closed верифицирует
    signal_sha256 [ФАКТ model.py:169-172] — объект, отличный от
    оригинала, НЕ собирается."""
    data = dict(require_mapping(signal_payload, "recovery_inputs.signal"))
    return SignalRecord(**data)


def reconstruct_verdict(verdict_payload: Mapping) -> RiskVerdict:
    """Сборка frozen RiskVerdict из canonical payload recovery_inputs;
    tuple-поля восстанавливаются как tuple [ФАКТ R §8.2]."""
    data = dict(require_mapping(verdict_payload, "recovery_inputs.verdict"))
    for field in _VERDICT_TUPLE_FIELDS:
        if field in data and data[field] is not None:
            data[field] = tuple(data[field])
    return RiskVerdict(**data)


def reconstruct_execution_price(price_payload: Mapping) -> ExecutionPrice:
    """Сборка frozen ExecutionPrice из canonical payload recovery_inputs
    (конструктор fail-closed верифицирует execution_price_sha256 —
    pricing §2.2 п.9)."""
    data = dict(require_mapping(price_payload,
                                "recovery_inputs.execution_price"))
    return ExecutionPrice(**data)


__all__ = [
    "SIGNAL_VERDICT_PAIR_FIELDS",
    "BAR_EVIDENCE_FIELDS",
    "BAR_KEYS",
    "require_non_empty_str",
    "require_hex64",
    "require_int",
    "require_positive_finite_float",
    "require_mapping",
    "require_closed_value",
    "validate_signal_verdict_pair",
    "require_allowed_verdict",
    "validate_bar_evidence_structure",
    "reconstruct_signal",
    "reconstruct_verdict",
    "reconstruct_execution_price",
]
