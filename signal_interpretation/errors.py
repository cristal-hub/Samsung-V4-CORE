# signal_interpretation/errors.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter. Иерархия ошибок
# (зеркало P-23 decision_engine/errors.py и errors.py decision_stream
# H.7.0; решение владельца V-11=ACCEPT — имя пакета утверждено,
# H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Правила (ТЗ H.7.1 §13; S-8 SAFETY_AND_STATE_MODEL.md H.6.2):
#   * fail-closed: никакой скрытой подмены значений дефолтами;
#   * информативные сообщения с контекстом (прецедент errors.py
#     H.3/H.5/H.6/H.7.0);
#   * корректное разделение ошибок конфигурации, входа, состояния и
#     вычисления;
#   * InterpreterStateError НЕ маскируется как
#     InterpreterEvaluationError (запрет маскирования StateError —
#     прецедент коррекций H.6.1.1–H.6.1.3);
#   * InterpreterEvaluationError изолируется на уровне ОДНОГО элемента:
#     диагностическая audit-only запись в журнале сигналов, обработка
#     независимых последующих элементов продолжается (прецедент
#     DECISION_ERROR/P-24 H.6);
#   * DECISION_ERROR остаётся обычным результатом Decision Engine
#     (решение владельца V-12=A, H.6.2.1): ERROR_SIGNAL —
#     audit/diagnostic результат; Interpreter НЕ вводит собственной
#     приостановки, семантика DecisionStateError H.6/H.7.0 не меняется.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations


class InterpreterError(Exception):
    """Базовая ошибка Signal Interpreter (зеркало P-23)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InterpreterConfigError(InterpreterError):
    """Ошибка конфигурации Interpreter'а — возникает ПРИ
    КОНСТРУИРОВАНИИ.

    H.7.1 не содержит настраиваемых торговых параметров (ТЗ H.7.1 §6):
    политика интерпретации v1 зафиксирована модулем policy.py;
    зарезервировано для нарушений конфигурации при будущих
    версионированных расширениях (fail-closed; в v1 конструктор
    Interpreter'а не принимает аргументов)."""


class InterpreterInputError(InterpreterError):
    """Некорректный вход interpret()/apply_reset().

    Не тот тип объекта (вход обязан быть DC-1 DecisionEvent
    / DC-2 ResetNotice из decision_stream), нарушение формата
    идентификаторов (пустые строки, не-hex64), bool вместо int,
    нечисловые/не-конечные score/threshold, значение вне ЗАКРЫТОГО
    словаря (signal_kind, статусы частей, таксономия Q-6),
    недопустимая метка processing_timestamp, strength_basis не None
    при политике v1.

    НЕ приостанавливает обработку: это ошибка ВЫЗЫВАЮЩЕГО кода, а не
    расстройка состояния интерпретации (прецедент DecisionInputError
    H.6 / ReaderInputError H.7.0, не приостанавливающие экземпляр).
    """


class InterpreterStateError(InterpreterError):
    """Расстройка состояния интерпретации (fail-closed, зеркало P-23).

    Повтор уже интерпретированного решения (decision_sha256) в
    пределах экземпляра и текущей эпохи; запись старой эпохи потока
    (stream_epoch ниже floor последнего RESET — S-3/N-14);
    устаревший/внеочередной RESET (stream_epoch_after ниже floor);
    несоответствие decision ↔ signal_kind ↔ статусам частей
    (INTERPRETER_STATE_ERROR по DC-5; зеркало инвариантов сборки
    build_decision_result H.6 — P-25); отсутствие обязательных полей
    result DC-1 (полный DecisionResult.as_dict() обязателен; зеркало
    перекрёстной проверки Reader'а H.7.0).

    Состояние экземпляра при ошибке НЕ изменяется (реестр
    идемпотентности, журналы, floor — без мутаций); Interpreter НЕ
    вводит собственной приостановки (V-12=A: автоматическая
    приостановка downstream не вводится; семантика приостановки
    H.6/H.7.0 сохраняется без изменений).
    """


class InterpreterEvaluationError(InterpreterError):
    """Внутренний дефект сборки ОДНОГО SignalRecord (нарушение
    инвариантов сборки).

    Изолируется на уровне ОДНОГО элемента: диагностическая audit-only
    запись в журнале сигналов (kind="interpreter_evaluation_error"),
    обработка независимых последующих элементов продолжается
    (прецедент DECISION_ERROR/P-24 H.6 и ReaderEvaluationError
    H.7.0). InterpreterStateError в этот класс не преобразуется
    (запрет маскирования StateError — прецедент коррекций
    H.6.1.1–H.6.1.3). Исходное исключение не маскируется: сохраняется
    цепочкой raise … from exc.
    """
