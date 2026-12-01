# runtime_orchestration/errors.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# Единая иерархия ошибок слоя оркестрации (ТЗ H.5 §6.1, редакция 4
# с MICRO-CORRECTION T-2.1).
#
# ПРИНЦИП (ТЗ H.5 §3 правило 3, §6.1):
#   * любая ошибка — контролируемая; никакой молчаливой подстановки
#     дефолтов и никаких «починенных» входных данных;
#   * ошибки H.2/H.3 (NoActiveSelectionError, InvalidRuntimeIdentity,
#     UnsupportedBlock, InvalidLifecycleTransition, DuplicateEvent,
#     OutOfOrderEvent, InstrumentMismatch, ExecutionRunMismatch,
#     PassportValidationError, DefinitionProfileMismatch,
#     PersistenceError и др.) НЕ заворачиваются без нужды:
#     пробрасываются как есть, если обёртка не требуется контрактом
#     слоя; маскировка причины запрещена;
#   * все сообщения — с причиной и контекстом (прецедент H.3 errors.py).
#
# CORRECTION T-2: DispatchError несёт МАШИНОЧИТАЕМУЮ причину — атрибут
# `reason` со значением из закрытого словаря ТЗ §8.6.4
# ("NO_INSTANCE_FOR_KEY" | "NO_ACTIVE_TARGET"); преобразование исключения
# доставки в per-event исход выполняет ТОЛЬКО SequentialEventLoop (§8.3
# шаг 3). AmbiguousDispatchError — ПОДКЛАСС DispatchError (§6.1) с
# reason == "AMBIGUOUS_TARGET"; диспетчер — точка RAISE (§8.4), цикл —
# точка перехвата (§8.3 шаг 3, CORRECTION T-2.1 фиксирует порядок
# except-веток: специальная ветка ПЕРВОЙ).
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

# Закрытый словарь причин DispatchError (ТЗ §8.6.4; расширение — только
# новой редакцией ТЗ).
DISPATCH_REASON_NO_INSTANCE_FOR_KEY = "NO_INSTANCE_FOR_KEY"
DISPATCH_REASON_NO_ACTIVE_TARGET = "NO_ACTIVE_TARGET"

# Причина специализированного подкласса (CORRECTION T-2).
DISPATCH_REASON_AMBIGUOUS_TARGET = "AMBIGUOUS_TARGET"

# Причины общего DispatchError (без подкласса).
BASE_DISPATCH_REASONS = (
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    DISPATCH_REASON_NO_ACTIVE_TARGET,
)


class RuntimeOrchestrationError(Exception):
    """Базовая ошибка Stage H.5 (fail-closed)."""


class InstrumentIdentityError(RuntimeOrchestrationError):
    """Неразрешённая/неоднозначная/некорректная идентификация
    инструмента (CORRECTION C-1, ТЗ §5/§6.2).

    Возникает при: незнакомой паре (figi, ticker), незнакомом
    instrument_id при обратном поиске, конфликтующей повторной
    привязке, невалидных значениях figi/ticker/instrument_id.
    """


class AssemblyError(RuntimeOrchestrationError):
    """Сборка RuntimeInstance невозможна (ТЗ §6.4).

    Артефакты несовместимы/неполны; обёртка ошибок хранилищ/валидации
    H.2 с СОХРАНЕНИЕМ ПРИЧИНЫ (raise ... from exc); частично собранный
    экземпляр не существует.
    """


class RunIdentityError(RuntimeOrchestrationError):
    """Невалидный/конфликтующий execution_run_id/RunSpec (ТЗ §6.3).

    Повторная регистрация РАЗНЫХ хешей под тем же execution_run_id,
    невалидный формат идентификатора, расхождение хешей при
    присоединении к существующему прогону (CORRECTION C-7).
    """


class RunNotFoundError(RuntimeOrchestrationError):
    """Прогон не зарегистрирован в ExecutionRunRegistry (ТЗ §6.3)."""


class DispatchError(RuntimeOrchestrationError):
    """Доставка события невозможна (ТЗ §6.1, §8.4; CORRECTION T-2).

    Несёт МАШИНОЧИТАЕМУЮ причину — атрибут `reason` из закрытого
    словаря §8.6.4:
      * "NO_INSTANCE_FOR_KEY" — ни одного экземпляра с ключом
        (instrument_id, execution_run_id);
      * "NO_ACTIVE_TARGET" — экземпляры найдены, но ни один не в ACTIVE.
    Преобразуется циклом в per-event исход (§8.3, CORRECTION T-2).
    """

    def __init__(self, message: str, reason: str) -> None:
        allowed = BASE_DISPATCH_REASONS + (DISPATCH_REASON_AMBIGUOUS_TARGET,)
        if reason not in allowed:
            raise RuntimeOrchestrationError(
                "DispatchError: reason обязан принадлежать закрытому "
                f"словарю ТЗ §8.6.4 {allowed}; получено {reason!r}")
        super().__init__(message)
        self.reason = reason


class AmbiguousDispatchError(DispatchError):
    """Более одного ACTIVE-адресата под один ключ
    (instrument_id, execution_run_id) без явного выбора (ТЗ §6.1, §8.4;
    CORRECTION T-2).

    ПОДКЛАСС DispatchError (§6.1) — обязательная иерархия, проверяемая
    сценарием 84(e). Атрибут reason == "AMBIGUOUS_TARGET". Сообщение
    обязано содержать event_id и ОТСОРТИРОВАННЫЙ кортеж
    runtime_instance_id всех кандидатов. Диспетчер НЕ выбирает адресата
    и НЕ формирует исход — исключение преобразуется циклом в РОВНО ОДИН
    per-event исход "AMBIGUOUS_TARGET" (§8.3 шаг 3, CORRECTION T-2.1:
    специальная ветка перехвата стоит РАНЬШЕ общей ветки DispatchError).
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, DISPATCH_REASON_AMBIGUOUS_TARGET)


class BarSourceError(RuntimeOrchestrationError):
    """Источник баров невалиден (ТЗ §6.1, §8.5).

    Структура/геометрия/пустота набора, немонотонное время, невалидная
    инструментальная привязка; бар не «чинится» (fail-closed).
    """


class OrchestrationStateError(RuntimeOrchestrationError):
    """Операция в недопустимом состоянии реестра/диспетчера/цикла
    (ТЗ §6.1).

    Пустой батч, не-RuntimeEvent в батче, расхождение ключа
    экземпляра в mapping диспетчера, не-RuntimeInstance значение.
    """
