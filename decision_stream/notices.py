# decision_stream/notices.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader. Контракты DC-2
# (ResetNotice), DC-3 (SuspensionNotice), DC-4 (DeliveryFailureNotice)
# (DATA_CONTRACTS.md §4–§6, H.6.2; поля зафиксированы ТЗ H.7.0 §4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Frozen dataclass + as_dict() (JSON-безопасный); все объекты
# deep-frozen (прецедент H.2 validators/immutability.py).
#
# Ключевые правила:
#   * DC-2: trigger — закрытый набор {"event", "api"} [ФАКТ,
#     ResetSignal decision_input.py:40]; для trigger="event" —
#     stream_epoch_after == stream_epoch исходного события + 1 [ФАКТ —
#     та же проверка в H.6, decision_engine.py:619-623]; event_id и
#     sequence_number nullable ТОЛЬКО для trigger="api";
#     идемпотентность — (runtime_instance_id, stream_epoch_after):
#     повторная выдача одного RESET запрещена;
#   * DC-3: origin — закрытый набор {DECIDE_RAISED, STATE_FLAG}
#     [ФАКТ — семантика DecisionStateError / state.is_suspended()];
#     повторное уведомление с той же причиной не создаёт повторного
#     события (идемпотентный no-op + фиксация факта в аудите Reader'а);
#     приостановка одного экземпляра не затрагивает остальные;
#     снятие — только через внешний RESET владельца (ResetNotice);
#   * DC-4: reason_code — ИСКЛЮЧИТЕЛЬНО ЗАКРЫТЫЙ словарь H.5
#     {OK, H3_REJECTED, NO_INSTANCE_FOR_KEY, NO_ACTIVE_TARGET,
#     AMBIGUOUS_TARGET} [ФАКТ, dispatcher.py + H5_DELIVERY_REASON_CODES
#     decision_journal.py]; коды H.5 не смешиваются с кодами ошибок
#     downstream; runtime_instance_id nullable (при NO_INSTANCE_FOR_KEY
#     адресат не разрешён [ФАКТ dispatcher.py:64-87]).
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.decision_journal import H5_DELIVERY_REASON_CODES

from .errors import ReaderInputError

# --- закрытые наборы значений -------------------------------------------------

RESET_TRIGGER_EVENT = "event"
RESET_TRIGGER_API = "api"
ALLOWED_RESET_TRIGGERS = (RESET_TRIGGER_EVENT, RESET_TRIGGER_API)

SUSPENSION_ORIGIN_DECIDE_RAISED = "DECIDE_RAISED"
SUSPENSION_ORIGIN_STATE_FLAG = "STATE_FLAG"
ALLOWED_SUSPENSION_ORIGINS = (
    SUSPENSION_ORIGIN_DECIDE_RAISED,
    SUSPENSION_ORIGIN_STATE_FLAG,
)

# Ре-экспорт ЗАКРЫТОГО словаря причин доставки H.5 (единый источник —
# decision_engine; никаких локальных копий словаря).
H5_DELIVERY_REASON_CODES = H5_DELIVERY_REASON_CODES


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ReaderInputError(
            f"{field_name}: ожидается непустая строка; получено "
            f"{value!r}")
    return value


def _require_optional_str(value: Any, field_name: str) -> Optional[str]:
    if value is None:
        return None
    return _require_non_empty_str(value, field_name)


def _require_int(value: Any, field_name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReaderInputError(
            f"{field_name}: ожидается int (bool запрещён); получено "
            f"{value!r}")
    if value < minimum:
        raise ReaderInputError(
            f"{field_name}: ожидается int ≥ {minimum}; получено "
            f"{value!r}")
    return value


def _require_optional_int(value: Any, field_name: str, *,
                          minimum: int) -> Optional[int]:
    if value is None:
        return None
    return _require_int(value, field_name, minimum=minimum)


@dataclass(frozen=True)
class ResetNotice:
    """DC-2 — уведомление о сбросе для всех stateful слоёв downstream.

    identity-поля execution_run_id/instrument_id РАЗРЕШАЮТСЯ Reader'ом
    через явно переданную владельцем привязку
    (runtime_instance_id → instance) — закрывает пробел сервисных
    записей журнала H.6 (G-13); Reader не угадывает identity.
    """

    runtime_instance_id: str
    trigger: str                     # "event" | "api"
    stream_epoch_after: int          # НОВАЯ эпоха после сброса H.3
    state_version_after: Optional[int]
    event_id: Optional[str]          # nullable для trigger="api"
    sequence_number: Optional[int]   # nullable для trigger="api"
    execution_run_id: str
    instrument_id: str

    def __post_init__(self) -> None:
        _require_non_empty_str(self.runtime_instance_id,
                               "DC-2 ResetNotice.runtime_instance_id")
        _require_non_empty_str(self.trigger, "DC-2 ResetNotice.trigger")
        if self.trigger not in ALLOWED_RESET_TRIGGERS:
            raise ReaderInputError(
                f"DC-2 ResetNotice.trigger {self.trigger!r} вне "
                f"закрытого набора {list(ALLOWED_RESET_TRIGGERS)}")
        _require_int(self.stream_epoch_after, "DC-2 ResetNotice."
                     "stream_epoch_after", minimum=1)
        if self.state_version_after is not None:
            if isinstance(self.state_version_after, bool) or not \
                    isinstance(self.state_version_after, int):
                raise ReaderInputError(
                    "DC-2 ResetNotice.state_version_after: ожидается "
                    f"int или None; получено "
                    f"{self.state_version_after!r}")
        if self.trigger == RESET_TRIGGER_EVENT:
            if self.event_id is None or self.sequence_number is None:
                raise ReaderInputError(
                    "DC-2 ResetNotice: trigger='event' требует "
                    "непустые event_id и sequence_number (nullable "
                    "допустим только для trigger='api')")
            _require_non_empty_str(self.event_id,
                                   "DC-2 ResetNotice.event_id")
            _require_int(self.sequence_number,
                         "DC-2 ResetNotice.sequence_number", minimum=1)
        else:
            if self.event_id is not None or \
                    self.sequence_number is not None:
                raise ReaderInputError(
                    "DC-2 ResetNotice: trigger='api' требует "
                    "event_id=None и sequence_number=None (поля "
                    "заполняются только для trigger='event')")
        _require_non_empty_str(self.execution_run_id,
                               "DC-2 ResetNotice.execution_run_id")
        _require_non_empty_str(self.instrument_id,
                               "DC-2 ResetNotice.instrument_id")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "runtime_instance_id": self.runtime_instance_id,
            "trigger": self.trigger,
            "stream_epoch_after": self.stream_epoch_after,
            "state_version_after": self.state_version_after,
            "event_id": self.event_id,
            "sequence_number": self.sequence_number,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
        }


@dataclass(frozen=True)
class SuspensionNotice:
    """DC-3 — уведомление о приостановке решений экземпляра.

    reason — строка причины приостановки из DecisionState H.6 [ФАКТ];
    origin — как обнаружено: DECIDE_RAISED (DecisionStateError при
    decide()) или STATE_FLAG (публичный флаг engine.state.
    is_suspended()). Повторное уведомление с той же причиной —
    идемпотентный no-op (факт повторного наблюдения — в аудите
    Reader'а). Приостановка одного экземпляра не затрагивает
    остальные; снятие — только через внешний RESET владельца.
    """

    runtime_instance_id: str
    reason: str
    origin: str                      # DECIDE_RAISED | STATE_FLAG
    event_id: Optional[str]          # nullable (не на событии)
    stream_epoch: Optional[int]      # nullable (не на событии)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.runtime_instance_id,
                               "DC-3 SuspensionNotice."
                               "runtime_instance_id")
        _require_non_empty_str(self.reason,
                               "DC-3 SuspensionNotice.reason")
        _require_non_empty_str(self.origin,
                               "DC-3 SuspensionNotice.origin")
        if self.origin not in ALLOWED_SUSPENSION_ORIGINS:
            raise ReaderInputError(
                f"DC-3 SuspensionNotice.origin {self.origin!r} вне "
                f"закрытого набора {list(ALLOWED_SUSPENSION_ORIGINS)}")
        _require_optional_str(self.event_id,
                              "DC-3 SuspensionNotice.event_id")
        _require_optional_int(self.stream_epoch,
                              "DC-3 SuspensionNotice.stream_epoch",
                              minimum=1)
        if (self.event_id is None) != (self.stream_epoch is None):
            raise ReaderInputError(
                "DC-3 SuspensionNotice: event_id и stream_epoch "
                "заполняются только парой (nullable одновременно)")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "runtime_instance_id": self.runtime_instance_id,
            "reason": self.reason,
            "origin": self.origin,
            "event_id": self.event_id,
            "stream_epoch": self.stream_epoch,
        }


@dataclass(frozen=True)
class DeliveryFailureNotice:
    """DC-4 — отказ доставки (audit-only для Audit Ledger).

    reason_code — ИСКЛЮЧИТЕЛЬНО ЗАКРЫТЫЙ словарь H.5; коды доставки
    не смешиваются с кодами ошибок downstream (прецедент разделения
    словарей H.6, decision_journal.py:113-118). runtime_instance_id —
    nullable: при NO_INSTANCE_FOR_KEY адресат не разрешён [ФАКТ].
    event_id/event_type/sequence_number/stream_epoch — nullable и
    заполняются только парой/четвёркой (структурная согласованность
    записи журнала H.6, fail-closed). Элементы создаются только при
    фактической записи в журнале; Reader не синтезирует фиктивные
    сбои. cadence_not_selected — ОТДЕЛЬНАЯ штатная audit-only запись
    журнала Reader'а (не сигнал, не решение, не торговое событие;
    новый публичный тип сигнала для неё не создаётся).
    """

    event_id: Optional[str]
    event_type: Optional[str]
    sequence_number: Optional[int]
    stream_epoch: Optional[int]
    runtime_instance_id: Optional[str]
    reason_code: str                 # закрытый словарь H.5
    error: Optional[str]

    def __post_init__(self) -> None:
        event_fields = (self.event_id, self.event_type,
                        self.sequence_number, self.stream_epoch)
        present = [value is not None for value in event_fields]
        if any(present) and not all(present):
            raise ReaderInputError(
                "DC-4 DeliveryFailureNotice: event_id/event_type/"
                "sequence_number/stream_epoch заполняются только "
                "полной четвёркой или все None (структурная "
                "согласованность записи журнала H.6; fail-closed)")
        _require_optional_str(self.event_id,
                              "DC-4 DeliveryFailureNotice.event_id")
        _require_optional_str(self.event_type,
                              "DC-4 DeliveryFailureNotice.event_type")
        _require_optional_int(self.sequence_number,
                              "DC-4 DeliveryFailureNotice."
                              "sequence_number", minimum=1)
        _require_optional_int(self.stream_epoch,
                              "DC-4 DeliveryFailureNotice.stream_epoch",
                              minimum=1)
        _require_optional_str(self.runtime_instance_id,
                              "DC-4 DeliveryFailureNotice."
                              "runtime_instance_id")
        _require_non_empty_str(self.reason_code,
                               "DC-4 DeliveryFailureNotice.reason_code")
        if self.reason_code not in H5_DELIVERY_REASON_CODES:
            raise ReaderInputError(
                f"DC-4 DeliveryFailureNotice.reason_code "
                f"{self.reason_code!r} вне ЗАКРЫТОГО словаря H.5 "
                f"{sorted(H5_DELIVERY_REASON_CODES)} (коды доставки "
                "не смешиваются с кодами ошибок downstream)")
        _require_optional_str(self.error,
                              "DC-4 DeliveryFailureNotice.error")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "runtime_instance_id": self.runtime_instance_id,
            "reason_code": self.reason_code,
            "error": self.error,
        }


def freeze_notice_payload(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    """Глубоко-замороженная JSON-совместимая копия payload записи
    (прецедент append DecisionJournal)."""
    return deep_freeze(jsonable_copy(payload))
