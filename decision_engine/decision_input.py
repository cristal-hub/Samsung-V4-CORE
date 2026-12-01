# decision_engine/decision_input.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Адаптер входа (P-21/P-22).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Канонический интеграционный путь — «trace readback» (P-21):
#   1. align(batch, result) — zip(deterministic_stream_merge(снимок
#      батча), result.outcomes) 1:1 в порядке H.5 [ФАКТ];
#   2. build_input(instance=..., event=..., outcome=...) — для
#      accepted kind="event": поиск записи в ПУБЛИЧНОМ append-only
#      execution_trace() по {event_id, stream_epoch,
#      state_version_after} с курсором чтения ВПЕРЁД на каждый
#      runtime_instance_id; kind="reset" → ResetSignal; не-accepted →
#      DeliveryFailure с ЗАКРЫТЫМ reason_code H.5 (P-22).
#
# Запреты: private-поля H.3 (_trace/_state/_validated/...), буферизация
# между батчами, повторное чтение trace назад, изменение H.5.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence, Tuple

from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.errors import (
    DecisionInputError,
    DecisionStateError,
)


@dataclass(frozen=True)
class ResetSignal:
    """Сигнал сброса для DecisionState (исход kind="reset", P-13.4)."""

    runtime_instance_id: str
    kind: str                       # всегда "reset"
    trigger: str                    # "event" | "api"
    stream_epoch_after: int         # НОВАЯ эпоха после сброса H.3
    state_version_after: Optional[int]
    event_id: Optional[str]
    sequence_number: Optional[int]

    def __post_init__(self) -> None:
        if self.kind != "reset":
            raise DecisionInputError(
                f"ResetSignal.kind обязан быть 'reset', получено "
                f"{self.kind!r}")


@dataclass(frozen=True)
class DeliveryFailure:
    """Диагностика неуспешной доставки (P-22); решение не существует.

    reason_code — ТОЛЬКО из ЗАКРЫТОГО словаря причин доставки H.5
    (OK/H3_REJECTED/NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET/
    AMBIGUOUS_TARGET); коды доставки не смешиваются с
    DECISION_REASON_CODES."""

    event_id: Optional[str]
    event_type: Optional[str]
    sequence_number: Optional[int]
    stream_epoch: Optional[int]
    runtime_instance_id: Optional[str]
    reason_code: str                # закрытый словарь H.5
    error: Optional[str]

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "kind": "delivery_failure",
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "runtime_instance_id": self.runtime_instance_id,
            "reason_code": self.reason_code,
            "error": self.error,
        }


@dataclass(frozen=True)
class DecisionInput:
    """Иммутабельный вход DecisionEngine.decide (ТЗ §5.4).

    block_outputs — результаты блоков ТЕКУЩЕГО события (из публичного
    execution_trace H.3); identity — публичные свойства RuntimeInstance;
    state_version_after — ТОЛЬКО из DispatchOutcome (не пересчёт).
    """

    kind: str                                   # "event" | "reset"
    instance: Any                               # RuntimeInstance (H.3)
    event: Any                                  # RuntimeEvent (H.3)
    outcome: Any                                # DispatchOutcome (H.5)
    block_outputs: Mapping[str, Mapping[str, Any]]
    runtime_instance_id: str
    instrument_id: str
    execution_run_id: str
    state_version_after: int
    stream_epoch: int

    def __post_init__(self) -> None:
        if self.kind not in ("event", "reset"):
            raise DecisionInputError(
                f"DecisionInput.kind обязан быть 'event'|'reset', "
                f"получено {self.kind!r}")
        object.__setattr__(
            self, "block_outputs", deep_freeze(jsonable_copy(
                self.block_outputs)))

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "kind": self.kind,
            "runtime_instance_id": self.runtime_instance_id,
            "instrument_id": self.instrument_id,
            "execution_run_id": self.execution_run_id,
            "event_id": self.event.event_id,
            "event_type": self.event.event_type.value,
            "sequence_number": self.event.sequence_number,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
            "block_outputs": jsonable_copy(self.block_outputs),
        }


class DecisionInputAdapter:
    """Выравнивание «событие ↔ исход» и построение DecisionInput (P-21).

    Курсор чтения trace — по runtime_instance_id, только вперёд;
    несовпадение ключа на пути сканирования — DecisionStateError
    (fail-closed к расстройке курсора) + приостановка решений
    экземпляра.
    """

    def __init__(self, *, state=None) -> None:
        self._cursors: dict = {}
        self._state = state

    # --- выравнивание 1:1 -------------------------------------------------

    def align(self, batch: Sequence[Any],
              result: Any) -> Tuple[Tuple[Any, Any], ...]:
        """Пары (RuntimeEvent, DispatchOutcome) 1:1 в порядке H.5.

        Порядок пар — deterministic_stream_merge (публичная чистая
        функция H.5 [ФАКТ]); exactly-one-outcome-per-event не
        нарушается (H.6 — потребитель исходов)."""
        from strategy_runtime.events import RuntimeEvent
        from runtime_orchestration.event_loop import EventLoopResult
        from runtime_orchestration.event_loop import (
            deterministic_stream_merge,
        )

        if not isinstance(batch, Sequence) or isinstance(batch, (str, bytes)):
            raise DecisionInputError(
                "batch обязан быть последовательностью RuntimeEvent")
        if not isinstance(result, EventLoopResult):
            raise DecisionInputError(
                "result обязан быть EventLoopResult (H.5)")
        events = list(batch)
        for event in events:
            if not isinstance(event, RuntimeEvent):
                raise DecisionInputError(
                    f"batch содержит не RuntimeEvent: {type(event).__name__}")
        snapshot = tuple(events)
        if len(snapshot) != result.processed_count or \
                result.processed_count != len(result.outcomes):
            raise DecisionInputError(
                "рассинхронизация батча и результата H.5: "
                f"len(batch)={len(snapshot)}, processed_count="
                f"{result.processed_count}, len(outcomes)="
                f"{len(result.outcomes)} (exactly-one-outcome-per-event)")
        ordered = deterministic_stream_merge(snapshot)
        pairs = tuple(zip(ordered, result.outcomes))
        if len(pairs) != len(result.outcomes):
            raise DecisionInputError(
                "выравнивание 1:1 не сошлось с результатом H.5")
        return pairs

    # --- построение входа ---------------------------------------------------

    def build_input(self, *, instance, event, outcome,
                    bindings=None) -> Any:
        """DecisionInput для accepted исхода; ResetSignal-вход для reset.

        accepted kind="event": trace readback (курсор вперёд);
        kind="reset": вход с kind="reset" и пустыми block_outputs.
        Не-accepted исходы сюда не попадают (P-22: решение не
        существует, журнал DeliveryFailure)."""
        from strategy_runtime.events import RuntimeEvent
        from runtime_orchestration.dispatcher import DispatchOutcome

        if not isinstance(event, RuntimeEvent):
            raise DecisionInputError(
                "event обязан быть RuntimeEvent (H.3)")
        if not isinstance(outcome, DispatchOutcome):
            raise DecisionInputError(
                "outcome обязан быть DispatchOutcome (H.5)")
        if instance is None or not hasattr(instance, "execution_trace"):
            raise DecisionInputError(
                "instance обязан быть RuntimeInstance (H.3) — "
                "публичный API")
        if bindings is not None:
            from decision_engine.decision_config import (
                DecisionOutputBinding,
            )
            if not isinstance(bindings, DecisionOutputBinding):
                raise DecisionInputError(
                    "bindings обязан быть DecisionOutputBinding")

        runtime_instance_id = instance.runtime_instance_id
        if outcome.runtime_instance_id is not None and \
                outcome.runtime_instance_id != runtime_instance_id:
            raise DecisionInputError(
                f"outcome указывает на runtime_instance_id="
                f"{outcome.runtime_instance_id!r}, а передан экземпляр "
                f"{runtime_instance_id!r}")

        if outcome.kind == "reset":
            return DecisionInput(
                kind="reset",
                instance=instance,
                event=event,
                outcome=outcome,
                block_outputs={},
                runtime_instance_id=runtime_instance_id,
                instrument_id=instance.instrument_id,
                execution_run_id=instance.execution_run_id,
                state_version_after=int(outcome.state_version_after),
                stream_epoch=int(outcome.stream_epoch_after),
            )

        if not outcome.accepted or outcome.kind != "event":
            raise DecisionInputError(
                f"build_input вызван для не-accepted исхода "
                f"(reason_code={outcome.reason_code!r}); решение не "
                "существует — используйте DeliveryFailure (P-22)")
        if outcome.state_version_after is None or \
                outcome.stream_epoch_after is None:
            raise DecisionInputError(
                "accepted исход без state_version_after/stream_epoch_after")

        block_outputs = self._read_trace(
            instance, event, outcome.state_version_after)
        return DecisionInput(
            kind="event",
            instance=instance,
            event=event,
            outcome=outcome,
            block_outputs=block_outputs,
            runtime_instance_id=runtime_instance_id,
            instrument_id=instance.instrument_id,
            execution_run_id=instance.execution_run_id,
            state_version_after=int(outcome.state_version_after),
            stream_epoch=int(event.stream_epoch),
        )

    # --- trace readback (курсор вперёд, P-21) -----------------------------

    def _read_trace(self, instance, event,
                    state_version_after: int) -> Mapping[str, Any]:
        runtime_instance_id = instance.runtime_instance_id
        cursor = self._cursors.get(runtime_instance_id, 0)
        trace = instance.execution_trace()
        expected = (event.event_id, int(event.stream_epoch),
                    int(state_version_after))
        index = cursor
        while index < len(trace):
            record = trace[index]
            if record.get("kind") == "event":
                found = (record.get("event_id"),
                         record.get("stream_epoch"),
                         record.get("state_version_after"))
                if found == expected:
                    self._cursors[runtime_instance_id] = index + 1
                    return record.get("block_outputs") or {}
                if record.get("stream_epoch") == event.stream_epoch and \
                        record.get("sequence_number", 0) > \
                        event.sequence_number:
                    break
            index += 1
        # Расстройка курсора: запись не найдена вперёд по trace (J-08)
        if self._state is not None:
            self._state.suspend(
                runtime_instance_id,
                "расстройка курсора trace readback: запись "
                f"{expected!r} не найдена после позиции {cursor}")
        raise DecisionStateError(
            f"trace readback: запись события {expected!r} не найдена в "
            f"execution_trace экземпляра {runtime_instance_id!r} после "
            f"курсора {cursor} (P-21 fail-closed)")

    def reset_cursor(self, runtime_instance_id: str) -> None:
        """Сброс курсора чтения trace (после RESET потока; курсор —
        позиция чтения, не буфер событий)."""
        self._cursors.pop(runtime_instance_id, None)
