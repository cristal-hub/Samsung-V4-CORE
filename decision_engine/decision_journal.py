# decision_engine/decision_journal.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Append-only журнал решений
# (P-22/P-26).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Прецедент — append-only execution_trace H.3 [ФАКТ]: deep-frozen
# записи, конкатенация кортежа, журнал НИКОГДА не очищается (reset не
# трогает журнал); отдельная история по runtime_instance_id; записи
# содержат DecisionResult.as_dict() и reason_code доставки для
# не-accepted событий — ТОЛЬКО из ЗАКРЫТОГО словаря H.5 (коды доставки
# не смешиваются с DECISION_REASON_CODES).

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.decision_model import DecisionResult
from decision_engine.errors import DecisionInputError

# ЗАКРЫТЫЙ словарь причин доставки H.5 [ФАКТ, dispatcher.py:77-87]
H5_DELIVERY_REASON_CODES = frozenset({
    "OK",
    "H3_REJECTED",
    "NO_INSTANCE_FOR_KEY",
    "NO_ACTIVE_TARGET",
    "AMBIGUOUS_TARGET",
})

# kinds записей журнала (закрытый набор; J-12: DECISION_ERROR и
# NO_DECISION различимы kind'ом и причинами)
KIND_DECISION_PREFIX = "decision"
KIND_RESET = "reset"
KIND_DELIVERY_FAILURE = "delivery_failure"
KIND_CADENCE_NOT_SELECTED = "cadence_not_selected"


def decision_record(result: DecisionResult) -> Mapping[str, Any]:
    """Запись журнала для результата решения.

    kind отражает значение закрытой таксономии ("NO_DECISION",
    "DECISION_ERROR", ...) — записи решений различных категорий
    различимы структурно (J-12)."""
    return {
        "kind": result.decision,
        "decision": result.decision,
        "runtime_instance_id": result.runtime_instance_id,
        "event_id": result.event_id,
        "event_type": result.event_type,
        "sequence_number": result.sequence_number,
        "stream_epoch": result.stream_epoch,
        "state_version_after": result.state_version_after,
        "result": result.as_dict(),
        "delivery_reason_code": None,
        "error": None,
    }


def cadence_record(*, runtime_instance_id: str, event, outcome) -> (
        Mapping[str, Any]):
    """Диагностическая запись «принято, но не выбрано каденцией»
    (P-18/P-22): решения нет, прослеживаемость батча полная."""
    return {
        "kind": KIND_CADENCE_NOT_SELECTED,
        "decision": None,
        "runtime_instance_id": runtime_instance_id,
        "event_id": event.event_id,
        "event_type": event.event_type.value,
        "sequence_number": event.sequence_number,
        "stream_epoch": event.stream_epoch,
        "state_version_after": outcome.state_version_after,
        "result": None,
        "delivery_reason_code": None,
        "error": None,
        "reason": "CADENCE_NOT_SELECTED",
    }


def reset_record(*, runtime_instance_id: str, event, outcome) -> (
        Mapping[str, Any]):
    """Запись сброса (P-13.4): решения нет; stream_epoch_after —
    НОВАЯ эпоха после RESET H.3."""
    return {
        "kind": KIND_RESET,
        "decision": None,
        "runtime_instance_id": runtime_instance_id,
        "event_id": event.event_id if event is not None else None,
        "event_type": (event.event_type.value
                       if event is not None else None),
        "sequence_number": (event.sequence_number
                            if event is not None else None),
        "stream_epoch": (event.stream_epoch
                         if event is not None else None),
        "state_version_after": outcome.state_version_after,
        "stream_epoch_after": outcome.stream_epoch_after,
        "result": None,
        "delivery_reason_code": None,
        "error": None,
    }


def delivery_failure_record(*, event, outcome,
                            runtime_instance_id: Optional[str]) -> (
        Mapping[str, Any]):
    """Запись отказа доставки (P-22): решения не существует.

    reason_code — ТОЛЬКО закрытый словарь H.5 (fail-closed)."""
    reason_code = outcome.reason_code
    if reason_code not in H5_DELIVERY_REASON_CODES:
        raise DecisionInputError(
            f"delivery reason_code {reason_code!r} вне ЗАКРЫТОГО "
            "словаря H.5 (коды доставки не смешиваются с "
            "DECISION_REASON_CODES)")
    return {
        "kind": KIND_DELIVERY_FAILURE,
        "decision": None,
        "runtime_instance_id": runtime_instance_id,
        "event_id": event.event_id if event is not None else None,
        "event_type": (event.event_type.value
                       if event is not None else None),
        "sequence_number": (event.sequence_number
                            if event is not None else None),
        "stream_epoch": (event.stream_epoch
                         if event is not None else None),
        "state_version_after": outcome.state_version_after,
        "result": None,
        "delivery_reason_code": reason_code,
        "error": outcome.error,
    }


class DecisionJournal:
    """Append-only журнал решений по экземплярам (P-26).

    Записи deep-frozen; ранее записанные результаты никогда не
    изменяются; reset не очищает журнал; публичное чтение
    journal_for(runtime_instance_id); digest — canonical_sha256 всех
    записей (воспроизводимость прогона K-07/L-04)."""

    def __init__(self) -> None:
        self._records: List[Mapping[str, Any]] = []

    # --- запись ------------------------------------------------------------

    def append(self, record: Mapping[str, Any]) -> Mapping[str, Any]:
        """Добавление одной deep-frozen записи (append-only)."""
        if not isinstance(record, Mapping):
            raise DecisionInputError(
                "запись журнала обязана быть Mapping")
        frozen = deep_freeze(jsonable_copy(record))
        self._records.append(frozen)
        return frozen

    def append_decision(self, result: DecisionResult) -> Mapping[str, Any]:
        return self.append(decision_record(result))

    def append_reset(self, *, runtime_instance_id: str, event,
                     outcome) -> Mapping[str, Any]:
        return self.append(reset_record(
            runtime_instance_id=runtime_instance_id, event=event,
            outcome=outcome))

    def append_delivery_failure(self, event, outcome, *,
                                runtime_instance_id: Optional[str] = None) \
            -> Mapping[str, Any]:
        return self.append(delivery_failure_record(
            event=event, outcome=outcome,
            runtime_instance_id=runtime_instance_id))

    def append_cadence_not_selected(self, *, runtime_instance_id: str,
                                    event, outcome) -> Mapping[str, Any]:
        return self.append(cadence_record(
            runtime_instance_id=runtime_instance_id, event=event,
            outcome=outcome))

    # --- чтение ------------------------------------------------------------

    def journal_for(self, runtime_instance_id: str) -> (
            Tuple[Mapping[str, Any], ...]):
        """Все записи экземпляра (append-only, порядок записи)."""
        return tuple(record for record in self._records
                     if record.get("runtime_instance_id")
                     == runtime_instance_id)

    def all_records(self) -> Tuple[Mapping[str, Any], ...]:
        return tuple(self._records)

    def count(self) -> int:
        return len(self._records)

    def count_for(self, runtime_instance_id: str) -> int:
        return len(self.journal_for(runtime_instance_id))

    def digest(self) -> str:
        """Канонический digest всего журнала (canonical_sha256)."""
        return canonical_sha256(jsonable_copy(self._records))

    def digest_for(self, runtime_instance_id: str) -> str:
        return canonical_sha256(jsonable_copy(
            self.journal_for(runtime_instance_id)))
