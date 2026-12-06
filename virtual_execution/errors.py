# virtual_execution/errors.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A — FOUNDATION).
# Virtual Execution Engine: типизированная модель ошибок слоя исполнения.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Модель ошибок — зеркало downstream-прецедента [ФАКТ
# DOWNSTREAM_ARCHITECTURE.md §7; virtual_position/errors.py]: иерархия
# ошибок слоя, никакие исключения не глотаются, каждая ошибка несёт
# диагностируемый контекст. Новые классы исключений вводятся РОВНО в
# объёме модели ошибок слоя H.7.5 (ED-1: errors.py — прецедент
# virtual_position/errors.py).
#
# Только stdlib; никаких wall-clock/случайности/сети/потоков (N-20).

from __future__ import annotations


class ExecutionError(Exception):
    """Корень иерархии ошибок слоя H.7.5 (зеркало PositionError)."""


class ExecutionConfigError(ExecutionError):
    """Дефект конфигурации слоя исполнения (ExecutionConfig/policy-
    binding; зеркало PositionConfigError). Конструирование с
    некорректной конфигурацией невозможно (fail-closed)."""


class ExecutionInputError(ExecutionError):
    """Дефект входных данных протокольной операции (класс A —
    структурная валидация; НОЛЬ эффектов; зеркало
    PositionInputError)."""


class ExecutionStateError(ExecutionError):
    """Недопустимый переход/операция над состоянием (класс B;
    восстановление fail-closed; зеркало PositionStateError). Публично
    при конфликте дедупа (ED-4), запрещённом переходе автомата,
    операциях в UNRECOVERED-статусе, операции на заблокированном
    экземпляре."""


class ExecutionEvaluationError(ExecutionError):
    """Ошибка оценки/дефект сборки одного элемента (класс C;
    журнальная запись execution_evaluation_error; зеркало
    PositionEvaluationError)."""


class PriceEvidenceUnavailable(ExecutionError):
    """Типизированный ЯВНЫЙ отказ доверенного provider'а цены
    (EXECUTION_PRICE_POLICY §1.2; ED-8/U-5). Причина — РОВНО из
    закрытого словаря PRICE_EVIDENCE_UNAVAILABLE_REASONS = {UNAVAILABLE,
    INVALID_STRUCTURE, INVALID_ANCHORS}. НИКОГДА не «цена-заглушка»:
    отказ provider'а приводит к отмене ордера без fallback."""

    def __init__(self, reason: str, detail: str = "") -> None:
        # причина верифицируется словарём в pricing-политике; здесь —
        # честное хранение без молчаливой нормализации
        self.reason = reason
        self.detail = detail
        super().__init__(f"PriceEvidenceUnavailable({reason!r}): {detail}")


__all__ = [
    "ExecutionError",
    "ExecutionConfigError",
    "ExecutionInputError",
    "ExecutionStateError",
    "ExecutionEvaluationError",
    "PriceEvidenceUnavailable",
]
