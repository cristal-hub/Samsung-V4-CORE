# runtime_orchestration/dispatcher.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# EventDispatcher — детерминированная маршрутизация RuntimeEvent к
# экземплярам по (instrument_id, execution_run_id) с гейтом ACTIVE и
# явной фиксацией причин отказа доставки (CORRECTION C-3; уточнено
# R-4/R-6; точка raise — CORRECTION T-2, ТЗ H.5 §8.4).
#
# КОНТРАКТ (ТЗ §8.4):
#   * Адресаты = все экземпляры, у которых instrument_id ==
#     event.instrument_id И execution_run_id == event.execution_run_id
#     И lifecycle_status == ACTIVE (гейт адресуемости: событие не
#     отправляется экземпляру не в ACTIVE; чтение публичного свойства —
#     правило маршрутизации, законность переходов остаётся H.3);
#   * 0 адресатов -> DispatchError (fail-closed; событие НЕ отбрасывается
#     молча; сообщение содержит event_id, причину и ФАКТИЧЕСКИЕ статусы
#     найденных по ключу не-ACTIVE экземпляров — R-4); атрибут reason:
#     "NO_INSTANCE_FOR_KEY" | "NO_ACTIVE_TARGET";
#   * 1 адресат -> instance.process_event(event); отказ ->
#     DispatchOutcome(accepted=False, reason_code="H3_REJECTED",
#     error=класс+сообщение); состояние экземпляра при отказе не
#     меняется (транзакционность H.3);
#   * >1 адресатов -> AmbiguousDispatchError, НЕ DispatchOutcome
#     (CORRECTION T-2: диспетчер — ТОЧКА RAISE, не точка формирования
#     исхода; конфликт идентичности не маскируется и НЕ «разрешается»
#     выбором одного из кандидатов — ни случайного, ни по какому-либо
#     правилу). Сообщение исключения содержит event_id и
#     ОТСОРТИРОВАННЫЙ по runtime_instance_id кортеж всех кандидатов;
#     атрибут reason == "AMBIGUOUS_TARGET". Преобразование в РОВНО ОДИН
#     per-event исход выполняет ТОЛЬКО SequentialEventLoop (§8.3 шаг 3);
#   * порядок обхода адресатов — отсортированный по runtime_instance_id
#     (детерминизм);
#   * диспетчер НЕ изменяет событие, НЕ хранит его и НЕ выполняет
#     lifecycle-переходов (R-4: ни initialize(), ни start(), ни reset()).
#
# (R-6) DispatchOutcome: поля stream_epoch_after/reason_code добавлены
# АДДИТИВНО; runtime_instance_id/kind/state_version_after — Optional
# (None для отказов доставки). Значения принимаются ТОЛЬКО из
# EventProcessingResult (не пересчитываются).
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from strategy_runtime.errors import StrategyRuntimeError
from strategy_runtime.events import RuntimeEvent
from strategy_runtime.instance import RuntimeInstance
from strategy_runtime.lifecycle import LifecycleStatus

from .errors import (
    DISPATCH_REASON_AMBIGUOUS_TARGET,
    DISPATCH_REASON_NO_ACTIVE_TARGET,
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    AmbiguousDispatchError,
    DispatchError,
    OrchestrationStateError,
)
from .run_registry import ExecutionRunRegistry


@dataclass(frozen=True)
class DispatchOutcome:
    """Итог доставки ОДНОГО события (R-6; ТЗ §8.4/§8.6.4)."""

    runtime_instance_id: "str | None"  # None — адресат не разрешён
    accepted: bool                     # True — H.3 принял событие
    kind: "str | None"                 # "event" | "reset" | None
    state_version_after: "int | None"  # None — доставка не состоялась
    stream_epoch_after: "int | None"   # для kind="reset" — НОВЫЙ поток
    reason_code: str                   # закрытый словарь §8.6.4
    error: "str | None"                # класс+сообщение; None при OK


REASON_CODE_OK = "OK"
REASON_CODE_H3_REJECTED = "H3_REJECTED"

# Закрытый словарь reason_code DispatchOutcome (ТЗ §8.6.4).
REASON_CODES = (
    REASON_CODE_OK,
    REASON_CODE_H3_REJECTED,
    DISPATCH_REASON_NO_ACTIVE_TARGET,
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    DISPATCH_REASON_AMBIGUOUS_TARGET,
)


class EventDispatcher:
    """Единица РАЗРЕШЕНИЯ АДРЕСАТА: одно событие -> экземпляры по
    (instrument_id, execution_run_id) с гейтом ACTIVE (ТЗ §8.1/§8.4)."""

    def __init__(self, *, instances: Mapping[str, RuntimeInstance],
                 run_registry: ExecutionRunRegistry) -> None:
        if not isinstance(instances, Mapping):
            raise OrchestrationStateError(
                "instances: ожидается отображение "
                "{runtime_instance_id: RuntimeInstance}; получено "
                f"{type(instances).__name__}")
        if not isinstance(run_registry, ExecutionRunRegistry):
            raise OrchestrationStateError(
                "run_registry: ожидается ExecutionRunRegistry (ТЗ §6.3); "
                f"получено {type(run_registry).__name__}")
        prepared: "dict[str, RuntimeInstance]" = {}
        for key, instance in instances.items():
            if not isinstance(instance, RuntimeInstance):
                raise OrchestrationStateError(
                    f"instances[{key!r}]: ожидается RuntimeInstance "
                    f"(контракт H.3); получено {type(instance).__name__}")
            if key != instance.runtime_instance_id:
                raise OrchestrationStateError(
                    f"instances: ключ {key!r} не равен "
                    f"runtime_instance_id {instance.runtime_instance_id!r} "
                    "(fail-closed: расхождение ключа и identity)")
            prepared[key] = instance
        self._instances: "dict[str, RuntimeInstance]" = prepared
        self._run_registry = run_registry

    # --- разрешение адресатов -------------------------------------------------------

    def _key_matches(self, instance: RuntimeInstance, event) -> bool:
        return (instance.instrument_id == event.instrument_id
                and instance.execution_run_id == event.execution_run_id)

    def _instances_for_key(self, event) -> "list[RuntimeInstance]":
        """ВСЕ экземпляры под ключ (instrument_id, execution_run_id)
        независимо от статуса (для диагностики NO_ACTIVE_TARGET, R-4)."""
        return sorted(
            (instance for instance in self._instances.values()
             if self._key_matches(instance, event)),
            key=lambda item: item.runtime_instance_id)

    def targets_for(self, event) -> "tuple[str, ...]":
        """Сортированный кортеж runtime_instance_id ВСЕХ ACTIVE-адресатов
        — в т.ч. обоих кандидатов при неоднозначности (неоднозначность
        выявляется и фиксируется, а не «разрешается» — T-2, сценарий 83).
        """
        return tuple(sorted(
            instance.runtime_instance_id
            for instance in self._instances.values()
            if self._key_matches(instance, event)
            and instance.lifecycle_status is LifecycleStatus.ACTIVE))

    def instance_ids(self) -> "tuple[str, ...]":
        return tuple(sorted(self._instances))

    # --- доставка -----------------------------------------------------------------

    def dispatch(self, event) -> "list[DispatchOutcome]":
        """Доставка ОДНОГО события (ТЗ §8.4; CORRECTION T-2: точка
        raise AmbiguousDispatchError).

        Возвращает список из РОВНО ОДНОГО DispatchOutcome для
        разрешённого адресата; отказы разрешения — DispatchError /
        AmbiguousDispatchError (преобразование в исход — контракт
        цикла, §8.3 шаг 3).
        """
        if not isinstance(event, RuntimeEvent):
            raise OrchestrationStateError(
                "dispatch: ожидается RuntimeEvent (контракт H.3 §6); "
                f"получено {type(event).__name__}")

        key_instances = self._instances_for_key(event)
        if not key_instances:
            raise DispatchError(
                f"dispatch: событие {event.event_id!r} "
                f"(instrument_id={event.instrument_id!r}, "
                f"execution_run_id={event.execution_run_id!r}): ни "
                "одного экземпляра с ключом (instrument_id, "
                "execution_run_id) не зарегистрировано (fail-closed: "
                "событие не отбрасывается молча)",
                DISPATCH_REASON_NO_INSTANCE_FOR_KEY)

        active_targets = [
            instance for instance in key_instances
            if instance.lifecycle_status is LifecycleStatus.ACTIVE]
        if len(active_targets) > 1:
            candidates = tuple(sorted(
                instance.runtime_instance_id
                for instance in active_targets))
            raise AmbiguousDispatchError(
                f"dispatch: событие {event.event_id!r} "
                f"(instrument_id={event.instrument_id!r}, "
                f"execution_run_id={event.execution_run_id!r}) имеет "
                f"НЕСКОЛЬКО ACTIVE-адресатов: {candidates} (конфликт "
                "идентичности не маскируется и не разрешается выбором "
                "кандидата; T-2: диспетчер — точка raise, преобразование "
                "в исход — SequentialEventLoop §8.3 шаг 3)")
        if not active_targets:
            statuses = ", ".join(
                f"{instance.runtime_instance_id}="
                f"{instance.lifecycle_status.value}"
                for instance in key_instances)
            raise DispatchError(
                f"dispatch: событие {event.event_id!r} "
                f"(instrument_id={event.instrument_id!r}, "
                f"execution_run_id={event.execution_run_id!r}): "
                "экземпляры есть, но ни один не в ACTIVE; статусы: "
                f"{statuses} (восстановление адресуемости — обязанность "
                "владельца через RuntimeLifecycleController §7; R-4)",
                DISPATCH_REASON_NO_ACTIVE_TARGET)

        target = active_targets[0]
        try:
            result = target.process_event(event)
        except StrategyRuntimeError as exc:
            # Отказ обработки H.3: исход H3_REJECTED (R-6); состояние
            # экземпляра не изменилось (транзакционность H.3).
            return [DispatchOutcome(
                runtime_instance_id=target.runtime_instance_id,
                accepted=False,
                kind=None,
                state_version_after=None,
                stream_epoch_after=None,
                reason_code=REASON_CODE_H3_REJECTED,
                error=f"{type(exc).__name__}: {exc}",
            )]
        return [DispatchOutcome(
            runtime_instance_id=target.runtime_instance_id,
            accepted=True,
            kind=result.kind,
            state_version_after=result.state_version_after,
            stream_epoch_after=result.stream_epoch,
            reason_code=REASON_CODE_OK,
            error=None,
        )]
