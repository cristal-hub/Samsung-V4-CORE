# decision_stream/errors.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader. Иерархия ошибок
# (зеркало P-23 decision_engine/errors.py; решение владельца V-8=A —
# Reader отдельный самостоятельный package, H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Правила (ТЗ H.7.0 §9; S-8 SAFETY_AND_STATE_MODEL.md H.6.2):
#   * fail-closed: никакой скрытой подмены значений дефолтами;
#   * информативные сообщения с контекстом (прецедент errors.py
#     H.3/H.5/H.6);
#   * корректное разделение ошибок конфигурации, входа, состояния и
#     вычисления;
#   * ReaderStateError НЕ маскируется как ReaderEvaluationError:
#     повтор уже выданного решения, расхождение конверта DC-1 и
#     результата, повреждённая запись журнала H.6, запись старой эпохи
#     — приостановка соответствующего экземпляра Reader'а (ЛОКАЛЬНАЯ
#     приостановка Reader'а, НЕ команда на изменение DecisionEngine
#     или H.3);
#   * ReaderEvaluationError изолируется на уровне ОДНОГО элемента:
#     диагностическая audit-only запись в журнале Reader'а, обработка
#     независимых последующих элементов продолжается (прецедент
#     DECISION_ERROR);
#   * DECISION_ERROR остаётся обычным результатом Decision Engine
#     (решение владельца V-12=A, H.6.2.1): представим в DC-1 как
#     DecisionEvent, автоматической приостановки Reader'а или других
#     слоёв не вызывает; семантика DecisionStateError H.6 не меняется.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations


class ReaderError(Exception):
    """Базовая ошибка Decision Stream Reader (зеркало P-23)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ReaderConfigError(ReaderError):
    """Ошибка конфигурации Reader'а — возникает ПРИ КОНСТРУИРОВАНИИ.

    Неизвестная форма привязки, конфликтующие привязки одного
    runtime_instance_id (неоднозначность identity), расхождение ключа
    привязки и identity объекта-экземпляра.
    """


class ReaderInputError(ReaderError):
    """Некорректный вход consume()/replay().

    Не тот тип объекта, неизвестная привязка runtime_instance_id,
    недопустимый reason_code вне ЗАКРЫТОГО словаря H.5, несогласованные
    аргументы вызова (result вместе с decide_error), нарушение формата
    идентификаторов (пустые строки, не-hex64).

    НЕ приостанавливает экземпляр Reader'а: это ошибка ВЫЗЫВАЮЩЕГО
    кода, а не расстройка состояния потребления (прецедент
    DecisionInputError H.6, не приостанавливающий экземпляр).
    """


class ReaderStateError(ReaderError):
    """Расстройка состояния потребления (fail-closed, зеркало P-23).

    Повтор уже выданного решения (decision_sha256), повторная выдача
    RESET того же (runtime_instance_id, stream_epoch_after),
    расхождение конверта DC-1 и результата, повреждённая запись
    журнала H.6, запись старой эпохи потока, обработка при
    приостановке экземпляра Reader'а.

    Приводит к ЛОКАЛЬНОЙ приостановке соответствующего экземпляра
    Reader'а до ResetNotice; снимается только обработкой ResetNotice
    этого экземпляра (внешний сброс владельца). DecisionEngine и H.3
    не изменяются. НЕ маскируется как ReaderEvaluationError.
    """


class ReaderEvaluationError(ReaderError):
    """Внутренний дефект сборки ОДНОГО элемента потребления
    (нарушение инвариантов сборки).

    Изолируется на уровне ОДНОГО элемента: диагностическая audit-only
    запись в журнале Reader'а (kind="reader_evaluation_error"),
    обработка независимых последующих элементов продолжается
    (прецедент DECISION_ERROR/P-24 H.6). ReaderStateError в этот класс
    не преобразуется (запрет маскирования StateError — прецедент
    коррекций H.6.1.1–H.6.1.3).
    """
