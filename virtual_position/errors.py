# virtual_position/errors.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group A — ИЕРАРХИЯ ОШИБОК
# (ERROR_MODEL §1/§5; PUBLIC_API_AND_DEPENDENCIES §5; зеркало P-23 H.6
# и иерархии risk_gate H.7.2.5).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА (ERROR_MODEL §1):
#   * НОВЫЕ классы вверх по стеку не вводятся; исключения принятых
#     пакетов (ReaderInputError, InterpreterInputError,
#     RiskGateInputError, InvalidLifecycleTransition и т.п.)
#     пробрасываются как есть, БЕЗ маскировки.
#   * PositionConfigError  — политика/конфигурация; состояние не
#     меняется; реестры не занимаются; БЕЗ журнальной записи.
#   * PositionInputError   — структурно некорректный вход (класс A):
#     НОЛЬ побочных эффектов; БЕЗ журнальной записи; повтор разрешён
#     после исправления caller'а.
#   * PositionStateError   — протокол/состояние: состояние НЕ меняется;
#     journal protocol_violation при протокольных причинах; слой
#     экземпляра приостановлен до RESET (P-24).
#   * PositionEvaluationError — дефект сборки ОДНОГО элемента:
#     audit-only (journal position_evaluation_error); изолировано.
#
# Только stdlib.

from __future__ import annotations

from typing import Optional


class PositionError(Exception):
    """Базовый класс ошибок H.7.3 Virtual Position Manager
    (ERROR_MODEL §1; зеркало P-23 H.6)."""


class PositionConfigError(PositionError):
    """Дефект/неполнота PositionOperationPolicy (вкл. отсутствие
    ОБЯЗАТЕЛЬНЫХ fees-сумм — их отсутствие ≠ 0, PD-8); недопустимые
    значения; смена position_config_sha256 при непустом state-реестре
    (PD-17). Возникает ДО конвейера (при конструировании/смене
    политики); состояние не меняется; реестры не занимаются; журнальной
    записи НЕТ (ERROR_MODEL §1)."""


class PositionInputError(PositionError):
    """Структурно некорректный вход apply()/advance()/on_reset()
    (класс A): типы/поля, self-хеши, RESET неизвестного rid, пустые
    идентификаторы, неверный processing_timestamp, неизвестное значение
    закрытого словаря. НОЛЬ побочных эффектов: никакого
    вердиктоподобного исхода, никакой записи журнала, никакой мутации
    реестров (ERROR_MODEL §2.1). Повтор разрешён после исправления
    caller'а."""


class PositionStateError(PositionError):
    """Нарушение протокола/состояния (ERROR_MODEL §1/§2.2–§2.5):
    apply при allowed=False (DC-7 протокол); рассинхрон пары (guard 2);
    PREFIX_NOT_CONFIRMED; дубликат state-changing решения (PD-17);
    EPOCH_MISMATCH; GAP_DETECTED; BASELINE_UNRESOLVED; UNRECOVERED-
    операции (PD-13); устаревший RESET; WATERMARK_INCONSISTENT;
    CONFLICTING_RESET; RECOVERY_CONSISTENCY_UNPROVEN.

    Состояние НЕ меняется (все проверки до мутаций); реестры/журнал/
    watermark'и не тронуты (кроме журнальной записи protocol_violation,
    выполняемой менеджером для протокольных причин). Слой экземпляра
    приостановлен до RESET (P-24); повтор НЕ выполнять без устранения
    причины.

    Атрибут reason — протокольная причина из закрытого словаря
    PROTOCOL_VIOLATION_REASONS (ERROR_MODEL §4) или None (нарушения
    вне PD-20-словаря: allowed=False, дубликат, невязка пары — точная
    детализация в payload журнальной записи protocol_violation)."""

    def __init__(self, message: str, *,
                 reason: Optional[str] = None) -> None:
        super().__init__(message)
        self.reason = reason


class PositionEvaluationError(PositionError):
    """Дефект сборки ОДНОГО элемента (инварианты DATA_CONTRACTS §4.2
    нарушены сборщиком). Изолировано: не маскирует, не «чинит», не
    мутирует; journal position_evaluation_error (audit-only);
    обработка независимых последующих элементов продолжается
    (прецедент DECISION_ERROR/P-24; ERROR_MODEL §1)."""
