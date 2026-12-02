# decision_stream/events.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader. Контракт DC-1 —
# DecisionEvent (конверт решения для downstream; DATA_CONTRACTS.md §3,
# H.6.2; поля зафиксированы ТЗ H.7.0 §4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Frozen dataclass + as_dict() (JSON-безопасный). Все объекты
# deep-frozen (прецедент H.2 validators/immutability.py, H.6
# deep-freeze результатов). decision_sha256 — первичный ключ
# идемпотентности Reader'а [ФАКТ — вычисляется H.6, canonical_sha256
# без системного времени].
#
# Правила валидации DC-1 (DATA_CONTRACTS.md §3):
#   * формат (пустые идентификаторы, не-hex64, таксономия) —
#     ReaderInputError;
#   * расхождение конверта и result.* (Reader перекрёстно проверяет) —
#     ReaderStateError (зеркало P-23 fail-closed; расхождение не
#     маскируется в DecisionEvent);
#   * state_version_after — ТОЛЬКО из DispatchOutcome [ФАКТ, P-20],
#     Reader его не вычисляет и не подменяет.
#
# V-9=B (решение владельца, H.6.2.1): processing_timestamp НЕ входит в
# DC-1 — отдельное НЕ-identity поле на границе потребления, хранится
# только в журнале Reader'а и не участвует в identity-хешах.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.decision_model import DecisionKind

from .errors import ReaderInputError, ReaderStateError

# Режимы формирования записи (диагностика источника; на identity не
# влияет — DATA_CONTRACTS.md §3).
SOURCE_INLINE = "INLINE"
SOURCE_JOURNAL = "JOURNAL"
ALLOWED_SOURCES = (SOURCE_INLINE, SOURCE_JOURNAL)

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.5
# run_registry.py; локальная регулярка, re — stdlib).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# Закрытая таксономия решений Q-6 (6 значений [ФАКТ decision_model.py]).
DECISION_KIND_VALUES: tuple = tuple(kind.value for kind in DecisionKind)


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ReaderInputError(
            f"DC-1 DecisionEvent.{field_name}: ожидается непустая "
            f"строка; получено {value!r}")
    return value


def _require_hex64(value: Any, field_name: str) -> str:
    _require_non_empty_str(value, field_name)
    if not HEX64_PATTERN.match(value):
        raise ReaderInputError(
            f"DC-1 DecisionEvent.{field_name}: ожидается SHA-256 "
            f"hexdigest (64 hex-символа); получено {value!r}")
    return value


def _require_int(value: Any, field_name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReaderInputError(
            f"DC-1 DecisionEvent.{field_name}: ожидается int "
            f"(bool запрещён); получено {value!r}")
    if value < minimum:
        raise ReaderInputError(
            f"DC-1 DecisionEvent.{field_name}: ожидается int ≥ "
            f"{minimum}; получено {value!r}")
    return value


def _require_state_version(value: Any) -> int:
    """state_version_after — ТОЛЬКО из DispatchOutcome (P-20): int,
    bool запрещён; вычисление/подмена в Reader'е запрещены."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReaderInputError(
            f"DC-1 DecisionEvent.state_version_after: ожидается int "
            f"(bool запрещён); получено {value!r}")
    return value


@dataclass(frozen=True)
class DecisionEvent:
    """DC-1 — иммутабельный конверт решения для downstream слоёв.

    Создаётся ТОЛЬКО DecisionStreamReader (INLINE — из результата
    decide(); JOURNAL — из записи `decision` DecisionJournal H.6).
    `result` — полный DecisionResult.as_dict() [ФАКТ]; поля конверта
    перекрёстно сверяются с result (расхождение — ReaderStateError,
    зеркало P-23: частично согласованный конверт не существует).
    """

    decision_sha256: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    event_id: str
    event_type: str
    sequence_number: int
    stream_epoch: int
    state_version_after: int
    decision: str
    result: Mapping[str, Any]
    decision_config_sha256: str
    source: str                      # INLINE | JOURNAL

    def __post_init__(self) -> None:
        # --- формат (ReaderInputError) -----------------------------------
        _require_hex64(self.decision_sha256, "decision_sha256")
        _require_hex64(self.decision_config_sha256,
                       "decision_config_sha256")
        for field_name in ("runtime_instance_id", "execution_run_id",
                           "instrument_id", "event_id", "event_type"):
            _require_non_empty_str(getattr(self, field_name), field_name)
        _require_int(self.sequence_number, "sequence_number", minimum=1)
        _require_int(self.stream_epoch, "stream_epoch", minimum=1)
        _require_state_version(self.state_version_after)
        _require_non_empty_str(self.decision, "decision")
        if self.decision not in DECISION_KIND_VALUES:
            raise ReaderInputError(
                f"DC-1 DecisionEvent.decision {self.decision!r} вне "
                f"ЗАКРЫТОЙ таксономии Q-6 {list(DECISION_KIND_VALUES)}")
        _require_non_empty_str(self.source, "source")
        if self.source not in ALLOWED_SOURCES:
            raise ReaderInputError(
                f"DC-1 DecisionEvent.source {self.source!r} вне "
                f"закрытого набора {list(ALLOWED_SOURCES)}")
        if not isinstance(self.result, Mapping):
            raise ReaderInputError(
                "DC-1 DecisionEvent.result: ожидается Mapping "
                "(полный DecisionResult.as_dict())")
        object.__setattr__(
            self, "result", deep_freeze(jsonable_copy(self.result)))

        # --- перекрёстная сверка конверта и result (ReaderStateError) ----
        result = self.result
        checks = (
            ("decision_sha256", self.decision_sha256),
            ("runtime_instance_id", self.runtime_instance_id),
            ("execution_run_id", self.execution_run_id),
            ("instrument_id", self.instrument_id),
            ("event_id", self.event_id),
            ("event_type", self.event_type),
            ("sequence_number", self.sequence_number),
            ("stream_epoch", self.stream_epoch),
            ("state_version_after", self.state_version_after),
            ("decision", self.decision),
            ("decision_config_sha256", self.decision_config_sha256),
        )
        for field_name, envelope_value in checks:
            if field_name not in result:
                raise ReaderStateError(
                    f"DC-1: result не содержит поле {field_name!r} "
                    "(полный DecisionResult.as_dict() обязателен; "
                    "fail-closed)")
            if result[field_name] != envelope_value:
                raise ReaderStateError(
                    f"DC-1: расхождение конверта и результата: "
                    f"{field_name} конверта {envelope_value!r} ≠ "
                    f"result.{field_name} {result[field_name]!r} "
                    "(Reader перекрёстно проверяет; зеркало P-23 "
                    "fail-closed)")

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь конверта (прецедент as_dict H.2/H.3)."""
        return {
            "decision_sha256": self.decision_sha256,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
            "decision": self.decision,
            "result": jsonable_copy(self.result),
            "decision_config_sha256": self.decision_config_sha256,
            "source": self.source,
        }
