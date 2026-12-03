# risk_gate/errors.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — иерархия ошибок (зеркало
# P-23 decision_engine/errors.py и errors.py H.7.0/H.7.1; имена
# утверждены — PUBLIC_API_AND_DEPENDENCIES.md §5, V-11=ACCEPT,
# H.6.2.1; решения RQ-1…RQ-12 — APPROVED, H.7.2.4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Правила (наследуются, [ФАКТ] errors.py H.7.0/H.7.1):
#   * fail-closed без скрытых подмен значений дефолтами;
#   * информативные сообщения с контекстом (прецедент errors.py
#     H.3/H.5/H.6/H.7.0/H.7.1);
#   * корректное разделение ошибок конфигурации, входа, состояния и
#     вычисления;
#   * RiskGateStateError НЕ маскируется как RiskGateEvaluationError
#     (запрет маскирования StateError — прецедент коррекций
#     H.6.1.1–H.6.1.3);
#   * RiskGateEvaluationError изолируется на уровне ОДНОГО элемента:
#     диагностическая audit-only запись kind=
#     risk_gate_evaluation_error в журнале Risk Gate, обработка
#     независимых последующих элементов продолжается (прецедент
#     DECISION_ERROR/P-24 H.6); цепочка raise … from exc сохраняется;
#   * собственной приостановки Risk Gate не вводит (V-12=A;
#     RQ-10 — APPROVED, H.7.2.4); семантика ошибок H.6/H.7.0/H.7.1
#     не изменяется.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations


class RiskGateError(Exception):
    """Базовая ошибка Risk Gate (зеркало P-23)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class RiskGateConfigError(RiskGateError):
    """Ошибка конфигурации Risk Gate — возникает ПРИ
    КОНСТРУИРОВАНИИ/РЕГИСТРАЦИИ.

    Некорректный RiskProfile: непустые profile_id/risk_policy_version,
    ключи constraints вне ЗАКРЫТОГО реестра RISK_CONSTRAINT_GROUPS,
    ПУСТОЙ constraints (RQ-2 A — APPROVED, H.7.2.4), enabled не bool,
    limit не конечное число (bool/NaN/±Infinity запрещены), тип
    лимита не соответствует группе (счётные — int ≥ 0; экспозиции —
    конечные ≥ 0; MIN_PERIOD_PNL — любое конечное число),
    risk_policy_sha256 не совпал с canonical payload (профиль с
    произвольным sha не существует — fail-closed; прецедент DC-5).

    Состояние Risk Gate при ошибке НЕ изменяется (профиль не
    регистрируется); запись журнала НЕ пишется
    (FAIL_CLOSED_AND_STATE_MODEL.md §4)."""


class RiskGateInputError(RiskGateError):
    """Некорректный вход check()/apply_reset().

    Не тот тип объекта (вход обязан быть DC-5 SignalRecord из
    signal_interpretation H.7.1 / DC-2 ResetNotice из decision_stream
    H.7.0 / RiskContext из risk_gate), NO_SIGNAL/ERROR_SIGNAL в
    check() (протокол маршрутизации: Risk Gate для них не вызывается —
    матрица H.6.2 §5; защита глубины поверх glue-оркестрации),
    структурно некорректный RiskContext (КЛАСС A — FAIL_CLOSED §3.2:
    типы/обязательные поля/NaN/Infinity/противоречивые разделы/
    искажённый хеш), пустые идентификаторы, недопустимая метка
    processing_timestamp.

    Класс A НЕ создаёт RiskVerdict, НЕ пишет запись журнала и НЕ
    мутирует реестр идемпотентности (RQ-1 A — APPROVED, H.7.2.4);
    это ошибка входных данных — НЕ ERROR/RISK_INTEGRITY_VIOLATION и
    НЕ INDETERMINATE. НЕ приостанавливает обработку: ошибка
    ВЫЗЫВАЮЩЕГО кода, а не расстройка состояния гейта (прецедент
    ReaderInputError/InterpreterInputError [ФАКТ])."""


class RiskGateStateError(RiskGateError):
    """Расстройка состояния Risk Gate (fail-closed, зеркало P-23).

    Повтор signal_sha256 с ФИНАЛЬНЫМ вердиктом в пределах экземпляра
    и текущей эпохи (второго финального вердикта не существует;
    ERROR-исходы слот НЕ занимают — повтор после исправления
    контекста возможен); запись старой эпохи потока (stream_epoch
    ниже floor последнего RESET — S-3/N-14); устаревший/внеочередной
    RESET (stream_epoch_after ниже floor); смена профиля при непустом
    реестре идемпотентности текущей эпохи (RQ-9 A — APPROVED).

    Состояние экземпляра при ошибке НЕ изменяется (реестры, журнал,
    floor — без мутаций); Risk Gate НЕ вводит собственной
    приостановки (V-12=A; RQ-10): RiskGateStateError передаётся
    владельцу для диагностики и решения о RESET (прецедент
    InterpreterStateError [ФАКТ])."""


class RiskGateEvaluationError(RiskGateError):
    """Внутренний дефект оценки/сборки ОДНОГО элемента.

    Нарушение инвариантов сборки DC-6 RiskVerdict
    (DATA_CONTRACTS_H7_2.md §2.3, правила 1–13) или неожиданный
    дефект вычисления конвейера. Изолируется на уровне ОДНОГО
    элемента: диагностическая audit-only запись kind=
    risk_gate_evaluation_error в журнале Risk Gate (прецедент
    DECISION_ERROR/P-24 H.6 и ReaderEvaluationError H.7.0),
    вердикт НЕ существует, реестр идемпотентности НЕ мутирует,
    обработка независимых последующих элементов продолжается.
    RiskGateStateError/RiskGateInputError в этот класс НЕ
    преобразуются (запрет маскирования StateError — прецедент
    коррекций H.6.1.1–H.6.1.3). Исходное исключение не маскируется:
    сохраняется цепочкой raise … from exc."""
