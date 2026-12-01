# runtime_orchestration/lifecycle_controller.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# RuntimeLifecycleController — явный слой активации и повторной
# инициализации (CORRECTION C-3; расширено CORRECTION R-5, ТЗ H.5 §7).
#
# КОНТРАКТ (ТЗ §7):
#   * ЕДИНСТВЕННОЕ место orchestration, где выполняются start()
#     (активация INITIALIZED -> ACTIVE) и initialize() ПОВТОРНОЙ
#     инициализации после RESET (RESET -> INITIALIZED, R-5);
#   * сам переход выполняет ПРИНЯТЫЙ API H.3
#     (instance.start() / instance.initialize() — атомарные переходы
#     единственной таблицы LIFECYCLE_TRANSITIONS; НОВЫЕ СОСТОЯНИЯ НЕ
#     СОЗДАЮТСЯ);
#   * ошибки H.3 InvalidLifecycleTransition ПРОБРАСЫВАЮТСЯ без обёртки:
#     активация CREATED/PAUSED/FAILED/RESET, повторная активация
#     ACTIVE, reinitialize CREATED/INITIALIZED/ACTIVE/PAUSED/COMPLETED/
#     FAILED — контролируемый отказ, состояние и статус экземпляра не
#     изменяются (атомарность переходов H.3), «частично активированных»
#     экземпляров не существует;
#   * контроллер НЕ выполняет start() в составе reinitialize:
#     активация — ВСЕГДА отдельное явное решение (шаг activate);
#   * H.3-семантика initialize() из RESET (FACT, instance.py:307-311):
#     состояние создаётся ЗАНОВО, state_version продолжается монотонно
#     (+1), event_stream_epoch СОХРАНЯЕТСЯ (он уже увеличен выполненным
#     сбросом), курсор последовательности нового потока ожидает первое
#     событие с sequence_number == 1.
#
# Полный цикл после RESET (R-5, свойство 11 §7):
#   RESET -> reinitialize() -> INITIALIZED -> activate() -> ACTIVE;
#   промежуточный INITIALIZED наблюдаем публичным свойством
#   lifecycle_status (тест 54).
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

from dataclasses import dataclass

from strategy_runtime.instance import RuntimeInstance

from .errors import OrchestrationStateError


@dataclass(frozen=True)
class ActivationResult:
    """Итог явной активации (ТЗ §7)."""

    runtime_instance_id: str
    from_status: str            # "INITIALIZED"
    to_status: str              # "ACTIVE"


@dataclass(frozen=True)
class ReinitializeResult:
    """Итог явной повторной инициализации после RESET (CORRECTION R-5).

    state_version_after — состояние пересоздано: +1
    (instance.py:307-309); stream_epoch_after — СОХРАНЁН увеличенный
    при сбросе epoch (instance.py:310-311, H.3.1).
    """

    runtime_instance_id: str
    from_status: str            # "RESET"
    to_status: str              # "INITIALIZED"
    state_version_after: int
    stream_epoch_after: int


def _require_instance(instance: RuntimeInstance) -> RuntimeInstance:
    if not isinstance(instance, RuntimeInstance):
        raise OrchestrationStateError(
            "lifecycle controller: ожидается RuntimeInstance (контракт "
            f"H.3); получено {type(instance).__name__}")
    return instance


class RuntimeLifecycleController:
    """Единственное место orchestration, где выполняются start()
    (активация) и initialize() повторной инициализации после RESET
    (R-5)."""

    def activate(self, instance: RuntimeInstance) -> ActivationResult:
        """Явная активация экземпляра (INITIALIZED -> ACTIVE).

        Предусловие (публичное свойство): lifecycle_status ==
        INITIALIZED; затем instance.start() (атомарный переход H.3,
        instance.py:326-328). Ошибки H.3 InvalidLifecycleTransition
        ПРОБРАСЫВАЮТСЯ без обёртки (активация CREATED/PAUSED/FAILED/
        RESET, повторная активация ACTIVE — контролируемый отказ,
        статус не изменяется).
        """
        _require_instance(instance)
        from_status = instance.lifecycle_status
        # Атомарный переход ПРИНЯТОГО API H.3: недопустимый статус
        # отклоняется таблицей переходов H.3 (InvalidLifecycleTransition
        # пробрасывается без обёртки); «частично активированных»
        # экземпляров не существует.
        instance.start()
        return ActivationResult(
            runtime_instance_id=instance.runtime_instance_id,
            from_status=from_status.value,
            to_status=instance.lifecycle_status.value,
        )

    def reinitialize(self, instance: RuntimeInstance) \
            -> ReinitializeResult:
        """Явная повторная инициализация сброшенного экземпляра
        (R-5, единственный документированный путь RESET -> INITIALIZED
        в orchestration; сам переход выполняет ПРИНЯТЫЙ H.3 API
        instance.initialize() — lifecycle.py:113, instance.py:285-324).

        Предусловие (публичное свойство): lifecycle_status == RESET;
        ошибки H.3 InvalidLifecycleTransition ПРОБРАСЫВАЮТСЯ без
        обёртки (reinitialize CREATED/INITIALIZED/ACTIVE/PAUSED/
        COMPLETED/FAILED — контролируемый отказ). Контроллер НЕ
        выполняет start() в составе reinitialize: активация — ВСЕГДА
        отдельное явное решение (шаг activate).
        """
        _require_instance(instance)
        from_status = instance.lifecycle_status
        # Атомарный переход ПРИНЯТОГО API H.3 (RESET -> INITIALIZED);
        # недопустимый статус отклоняется таблицей переходов H.3.
        instance.initialize()
        state = instance.state_payload()
        return ReinitializeResult(
            runtime_instance_id=instance.runtime_instance_id,
            from_status=from_status.value,
            to_status=instance.lifecycle_status.value,
            state_version_after=int(state["state_version"]),
            stream_epoch_after=int(state["event_stream_epoch"]),
        )
