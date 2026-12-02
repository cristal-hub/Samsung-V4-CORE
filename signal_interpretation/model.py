# signal_interpretation/model.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter. Контракт DC-5 —
# SignalRecord (DATA_CONTRACTS.md §7, H.6.2; поля зафиксированы
# ТЗ H.7.1 §4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Frozen dataclass + as_dict() (JSON-безопасный). Все поля родословной
# наследуются из DC-1 DecisionEvent БЕЗ пересчёта и подмены (ТЗ H.7.1
# §4; S-4 — полная родословная «решение ↔ исходное событие»).
# signal_sha256 — canonical_sha256 канонического payload ВСЕХ полей,
# кроме самого signal_sha256 (validators.canonical.canonical_sha256
# [ФАКТ H.2]; без системного времени, случайности, локальных счётчиков
# и времени обработки — ТЗ H.7.1 §7).
#
# Правила валидации DC-5 (ТЗ H.7.1 §11; DATA_CONTRACTS.md §7):
#   * типы и непустые идентификаторы; hex64 — regex;
#   * запрет bool вместо int; конечность float; запрет NaN/Infinity;
#   * соответствие signal_kind ЗАКРЫТОМУ Signal Dictionary
#     (V-11=ACCEPT);
#   * entry_status/exit_status — закрытые наборы статусов частей
#     DecisionResult H.6 [ФАКТ];
#   * strength_basis при политике v1 ВСЕГДА None (ТЗ H.7.1 §4/§6 —
#     никаких собственных расчётов силы сигнала, нормализации,
#     порогов, коэффициентов и весов);
#   * signal_sha256 обязан совпадать с canonical_sha256 identity-payload
#     (fail-closed верификация identity при любом конструировании).
#
# Политика времени V-9=B (решение владельца, H.6.2.1): DC-5 не содержит
# временных полей; системное время и время обработки не входят в
# signal_sha256; processing_timestamp допускается ТОЛЬКО как отдельное
# не-identity поле на границе журнала (journal.py), значение передаётся
# владельцем или остаётся None — Interpreter не обращается к системным
# часам.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import InterpreterInputError
from .policy import (
    ENTRY_STATUS_VALUES,
    EXIT_STATUS_VALUES,
    INTERPRETATION_POLICY_VERSION,
    SIGNAL_KIND_VALUES,
)

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.5 run_registry.py
# и events.py H.7.0; локальная регулярка, re — stdlib).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# Поля identity-payload (все поля DC-5, кроме signal_sha256; порядок в
# canonical JSON не значим — sort_keys). ВЕРСИЯ ПОЛИТИКИ входит в
# payload (ТЗ H.7.1 §7).
IDENTITY_PAYLOAD_FIELDS: tuple = (
    "decision_sha256",
    "interpretation_policy_version",
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "event_id",
    "event_type",
    "sequence_number",
    "stream_epoch",
    "state_version_after",
    "signal_kind",
    "entry_status",
    "exit_status",
    "score",
    "threshold",
    "strength_basis",
    "decision_config_sha256",
)


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: ожидается непустая "
            f"строка; получено {value!r}")
    return value


def _require_hex64(value: Any, field_name: str) -> str:
    _require_non_empty_str(value, field_name)
    if not HEX64_PATTERN.match(value):
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: ожидается SHA-256 "
            f"hexdigest (64 hex-символа); получено {value!r}")
    return value


def _require_int(value: Any, field_name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: ожидается int "
            f"(bool запрещён); получено {value!r}")
    if value < minimum:
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: ожидается int ≥ "
            f"{minimum}; получено {value!r}")
    return value


def _require_state_version(value: Any) -> int:
    """state_version_after — verbatim из DC-1 (P-20): int, bool
    запрещён; Interpreter его не вычисляет и не подменяет."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InterpreterInputError(
            "DC-5 SignalRecord.state_version_after: ожидается int "
            f"(bool запрещён); получено {value!r}")
    return value


def _require_optional_finite_number(value: Any, field_name: str) -> Any:
    """score/threshold — конечное число или None (переносится БЕЗ
    изменения значения из DecisionEvent.result — ТЗ H.7.1 §4/§6
    правило 10; NaN/Infinity запрещены)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: ожидается конечное число "
            f"или None; получено {value!r}")
    if not math.isfinite(value):
        raise InterpreterInputError(
            f"DC-5 SignalRecord.{field_name}: NaN/Infinity запрещены "
            "(детерминированная сериализация невозможна); получено "
            f"{value!r}")
    return value


def identity_payload(signal: "SignalRecord") -> Mapping[str, Any]:
    """Канонический payload signal_sha256: ВСЕ поля DC-5, кроме самого
    signal_sha256 (ТЗ H.7.1 §7). Без системного времени, случайных
    значений, локальных счётчиков и времени обработки."""
    return {
        field: jsonable_copy(getattr(signal, field))
        for field in IDENTITY_PAYLOAD_FIELDS
    }


@dataclass(frozen=True)
class SignalRecord:
    """DC-5 — иммутабельный интерпретированный сигнал.

    Создаётся ТОЛЬКО SignalInterpreter (H.7.1) из DC-1 DecisionEvent
    по неизменяемой политике signal_interpretation_policy_v1.
    Поля родословной наследуются из DC-1 без пересчёта и подмены;
    score/threshold переносятся без изменения значений;
    strength_basis при политике v1 всегда None. signal_sha256 —
    canonical_sha256(identity payload); конструктор верифицирует
    соответствие (fail-closed: SignalRecord с произвольным sha не
    существует).
    """

    signal_sha256: str
    decision_sha256: str
    interpretation_policy_version: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    event_id: str
    event_type: str
    sequence_number: int
    stream_epoch: int
    state_version_after: int
    signal_kind: str
    entry_status: str
    exit_status: str
    score: Optional[float]
    threshold: Optional[float]
    strength_basis: Optional[Mapping[str, Any]]
    decision_config_sha256: str

    def __post_init__(self) -> None:
        # --- формат (InterpreterInputError) ------------------------------
        _require_hex64(self.signal_sha256, "signal_sha256")
        _require_hex64(self.decision_sha256, "decision_sha256")
        _require_hex64(self.decision_config_sha256,
                       "decision_config_sha256")
        for field_name in ("runtime_instance_id", "execution_run_id",
                           "instrument_id", "event_id", "event_type"):
            _require_non_empty_str(getattr(self, field_name), field_name)
        _require_non_empty_str(self.interpretation_policy_version,
                               "interpretation_policy_version")
        _require_int(self.sequence_number, "sequence_number", minimum=1)
        _require_int(self.stream_epoch, "stream_epoch", minimum=1)
        _require_state_version(self.state_version_after)
        _require_non_empty_str(self.signal_kind, "signal_kind")
        if self.signal_kind not in SIGNAL_KIND_VALUES:
            raise InterpreterInputError(
                f"DC-5 SignalRecord.signal_kind {self.signal_kind!r} "
                f"вне ЗАКРЫТОГО Signal Dictionary "
                f"{list(SIGNAL_KIND_VALUES)} (V-11=ACCEPT; "
                "дополнительные значения запрещены)")
        _require_non_empty_str(self.entry_status, "entry_status")
        if self.entry_status not in ENTRY_STATUS_VALUES:
            raise InterpreterInputError(
                f"DC-5 SignalRecord.entry_status {self.entry_status!r} "
                f"вне закрытого набора {list(ENTRY_STATUS_VALUES)} "
                "[ФАКТ EntryPartStatus H.6]")
        _require_non_empty_str(self.exit_status, "exit_status")
        if self.exit_status not in EXIT_STATUS_VALUES:
            raise InterpreterInputError(
                f"DC-5 SignalRecord.exit_status {self.exit_status!r} "
                f"вне закрытого набора {list(EXIT_STATUS_VALUES)} "
                "[ФАКТ ExitPartStatus H.6]")
        _require_optional_finite_number(self.score, "score")
        _require_optional_finite_number(self.threshold, "threshold")
        if self.strength_basis is not None:
            if self.interpretation_policy_version == \
                    INTERPRETATION_POLICY_VERSION:
                raise InterpreterInputError(
                    "DC-5 SignalRecord.strength_basis: политика v1 "
                    "запрещает любые расчёты силы сигнала — значение "
                    "обязано быть None (ТЗ H.7.1 §4/§6); получено "
                    f"{self.strength_basis!r}")
            if not isinstance(self.strength_basis, Mapping):
                raise InterpreterInputError(
                    "DC-5 SignalRecord.strength_basis: ожидается "
                    f"Mapping или None; получено "
                    f"{type(self.strength_basis).__name__}")
            object.__setattr__(
                self, "strength_basis",
                deep_freeze(jsonable_copy(self.strength_basis)))

        # --- верификация identity (fail-closed) --------------------------
        expected = canonical_sha256(identity_payload(self))
        if self.signal_sha256 != expected:
            raise InterpreterInputError(
                "DC-5 SignalRecord.signal_sha256 не соответствует "
                f"canonical payload (ожидается {expected!r}; получено "
                f"{self.signal_sha256!r}; ТЗ H.7.1 §7: sha вычисляется "
                "от canonical payload всех полей, кроме самого "
                "signal_sha256)")

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь конверта (прецедент as_dict H.2/H.3/
        H.7.0)."""
        return {
            "signal_sha256": self.signal_sha256,
            "decision_sha256": self.decision_sha256,
            "interpretation_policy_version":
                self.interpretation_policy_version,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
            "signal_kind": self.signal_kind,
            "entry_status": self.entry_status,
            "exit_status": self.exit_status,
            "score": self.score,
            "threshold": self.threshold,
            "strength_basis": (
                jsonable_copy(self.strength_basis)
                if self.strength_basis is not None else None),
            "decision_config_sha256": self.decision_config_sha256,
        }
