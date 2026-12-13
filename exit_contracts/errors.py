# exit_contracts/errors.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B (TC-1...TC-4 + adapter).
# Общая таксономия ошибок контрактного слоя Exit Family (спецификация
# HE-P16 §6.5; ATD-7 HE-P15; ратификация владельца OD-2/OD-2b/OD-10 §2-§4).
#
# НАЗНАЧЕНИЕ:
#   Единая типизированная иерархия отказов нового пакет-слоя. Каждая
#   ошибка НЕ маскирует причину: сообщение несёт контракт, поле/причину
#   и (если известен) block_instance_id. Ошибки никогда не превращаются
#   в успешные значения (fail-closed, ратификация §5).
#
# КАТЕГОРИИ (ATD-7):
#   TECHNICAL         — нарушение контракта -> исключение/журнал,
#                       состояние не меняется.
#   DATA_INSUFFICIENT — недостаточные данные -> не-сигнал,
#                       INDETERMINATE/INSUFFICIENT-путь (E-47).
#   SEMANTIC_OWNER    — требуется owner decision -> BLOCKED_EVALUATION.
#
# ГРАНИЦЫ ИМПОРТА (спецификация §15.2/§15.4): только stdlib.
# Никаких импортов других пакетов репозитория.

from __future__ import annotations

import enum


class ErrorCategory(enum.Enum):
    """Категория отказа по ATD-7 (закрытый набор; расширение = новая
    версия контрактов с обоснованием)."""

    TECHNICAL = "TECHNICAL"
    DATA_INSUFFICIENT = "DATA_INSUFFICIENT"
    SEMANTIC_OWNER = "SEMANTIC_OWNER"


class ExitContractError(Exception):
    """Базовый класс (категория TECHNICAL) всех ошибок exit_contracts.

    Любое нарушение контракта — типизированный отказ с сохранением
    причины; никаких None/silent-repair вместо ошибки (спецификация
    §6.5; ТЗ Stage B §9).
    """

    CATEGORY: ErrorCategory = ErrorCategory.TECHNICAL


class ExitContractIndeterminateError(ExitContractError):
    """DATA_INSUFFICIENT-носитель: данные недостаточны.

    Не сигнал; на границе адаптации превращается в отсутствие
    bool-значения (NO_BOOL -> INDETERMINATE-путь E-47). Никогда не
    кодируется как False и как нулевая подстановка.
    """

    CATEGORY: ErrorCategory = ErrorCategory.DATA_INSUFFICIENT


class ExitContractOwnerBlockedError(ExitContractError):
    """SEMANTIC_OWNER-носитель: требуется owner decision.

    Технический контракт корректен, но торговая семантика не
    ратифицирована (ATD-7; например IntrabarPolicy до OD-1). Не сигнал.
    """

    CATEGORY: ErrorCategory = ErrorCategory.SEMANTIC_OWNER


# --- TC-1 PositionContext (спецификация §6.1.5) ----------------------------

class PositionContextError(ExitContractError):
    """Базовый класс отказов TC-1 PositionContext."""


class PositionContextInvalidError(PositionContextError):
    """Конструирование/валидация PositionContext не прошли.

    Любое структурное нарушение: версия, типы, диапазоны, NaN/Infinity,
    неполная OPEN-секция, позиционные поля в FLAT, неизвестные поля,
    подмена self-hash. Объект НЕ создаётся (fail-closed).
    """


class PositionContextStaleError(PositionContextError):
    """Несовпадение точного шести компонентного якоря при приёме.

    Exact anchor equality (ратификация OD-2b §3.1(5)): ЛЮБОЕ несовпадение
    runtime_instance_id / execution_run_id / instrument_id / stream_epoch /
    state_version / position_state_sha256 -> stale/invalid контекст.
    Никаких bounded-staleness допусков; отказ fail-closed.
    """


# --- TC-2 HistoricalContext (спецификация §6.2.3) --------------------------

class HistoricalContextError(ExitContractError):
    """Базовый класс отказов TC-2 HistoricalContext."""


class HistoricalContextLookaheadError(HistoricalContextError):
    """Нарушение no-lookahead инварианта.

    bar.sequence_number >= bound_event.sequence_number (требуется строгое
    `<`), либо попытка доступа к текущему/будущему смещению. Текущее
    событие никогда не входит в окно (спецификация §6.2.2(3)).
    """


class HistoricalContextInsufficientError(HistoricalContextError,
                                         ExitContractIndeterminateError):
    """Недостаточная история (DATA_INSUFFICIENT по ATD-7).

    Носитель статусного канала: конверт со статусом INSUFFICIENT_HISTORY
    существует; этот класс поднимается потребителем, требующим полный
    комплект (HistoricalContext.require_complete). Никогда не сигнал и
    никогда не False (E-47-путь). Пороговые ЗНАЧЕНИЯ — OD-4 (owner),
    контракт несёт только механизм min_bars_required.

    Наследование: HistoricalContextError (семейство TC-2, спецификация
    §6.2.3) + ExitContractIndeterminateError (категория
    DATA_INSUFFICIENT, ATD-7).
    """

    CATEGORY: ErrorCategory = ErrorCategory.DATA_INSUFFICIENT


class HistoricalContextInvalidError(HistoricalContextError):
    """Структурное нарушение TC-2: типы, диапазоны, порядок, дубликаты,
    NaN/Infinity, неизвестные поля, подмена self-hash."""


# --- TC-3 State Document (спецификация §6.3.4; OD-10 strict) ---------------

class StateDocumentError(ExitContractError):
    """Базовый класс отказов TC-3 StateDocument."""


class StateDocumentVersionError(StateDocumentError):
    """Неподдерживаемая state_schema_version (строгая политика OD-10).

    Старая И новая версия -> типизированный отказ. Никаких автоматических
    миграций — НИКОГДА (ратификация OD-10 §4.1(2); таблица поведения
    спецификации §6.3.3).
    """


class StateDocumentIdentityError(StateDocumentError):
    """Несовпадение identity-привязки (block_instance_id и др.).

    Восстановление чужого состояния запрещено (ATD-5; ратификация OD-10
    §4.1(3)). Никакого schema-tolerant merging.
    """


class StateDocumentInvalidError(StateDocumentError):
    """Структурное нарушение документа: отсутствующее обязательное поле,
    неизвестное поле, неверный тип, неверный scope, не-JSON payload,
    повреждённая/неполная структура. Никакого silent repair, никаких
    значений по умолчанию, никакого частичного восстановления."""


# --- TC-4 ExitResult (спецификация §6.4.5) ---------------------------------

class ExitResultError(ExitContractError):
    """Базовый класс отказов TC-4 ExitResult."""


class ExitResultInvalidError(ExitResultError):
    """Нарушение инвариантов ExitResult.

    trading_outcome присутствует тогда и только тогда, когда
    evaluation_status == EVALUATED (обе стороны условия); закрытые
    словари статусов/исходов; неверный event_binding; подмена self-hash.
    """


# --- ExitResult Adapter (спецификация §7; OD-2 scaffolding) ----------------

class ExitResultAdapterError(ExitContractError):
    """Нарушение контракта адаптера при КОНСТРУИРОВАНИИ.

    Например: попытка внедрить нератифицированную (непустую) таблицу
    преобразования в Stage B, неверный тип MappingRules/PolicyBinding.
    Сам результат adapt() ошибок НЕ поднимает — он возвращает
    типизированный AdaptedExitDecision (четырёхзначная таксономия §7.2);
    этот класс — для нарушений на этапе сборки/внедрения компонентов.
    """
