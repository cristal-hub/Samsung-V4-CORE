# decision_engine/errors.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Иерархия ошибок (P-23).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Правила (ТЗ H.6.0 §5.1, семантика 6.10 P-23):
#   * fail-closed: никакой скрытой подмены значений дефолтами;
#   * информативные сообщения с контекстом (прецедент errors.py H.3/H.5);
#   * корректное разделение ошибок конфигурации, входа, состояния и
#     вычисления;
#   * DecisionEvaluationError перехватывается на уровне ОДНОГО решения и
#     преобразуется в DECISION_ERROR, не прерывая обработку последующих
#     независимых событий;
#   * DecisionStateError НЕ маскируется как отказ условия: решения
#     экземпляра приостанавливаются до явного внешнего сброса владельцем
#     (DecisionState.resume / повторный RESET).

from __future__ import annotations


class DecisionEngineError(Exception):
    """Базовая ошибка Decision Engine (P-23)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DecisionConfigError(DecisionEngineError):
    """Ошибка конфигурации/артефактов — возникает ПРИ КОНСТРУИРОВАНИИ.

    Невалидная привязка выхода (P-1/P-2), отсутствующий/некорректный
    параметр порога scoring (Q-1), несогласованность хешей
    definition/profile/instance (P-17/G-05).
    """


class DecisionInputError(DecisionEngineError):
    """Некорректный вход decide()/адаптера.

    Не тот тип объекта, рассинхронизация события и исхода доставки,
    несогласованные identity-поля входа.
    """


class DecisionStateError(DecisionEngineError):
    """Повреждение/расстройка состояния решений.

    Дубликат (runtime_instance_id, stream_epoch, event_id) (P-19),
    расстройка курсора trace readback (P-21), несогласованный
    stream_epoch (P-13.5), расхождение множества condition_key при
    повторном прогоне (P-13.6), запись чужого condition_key.

    НЕ маскируется как отказ условия: приводит к приостановке решений
    экземпляра до внешнего сброса владельцем.
    """


class DecisionEvaluationError(DecisionEngineError):
    """Невыявляемый внутренний дефект вычислителя (нарушение инвариантов).

    Перехватывается на уровне одного решения → DECISION_ERROR;
    обработка независимых последующих событий продолжается (P-24).
    """
