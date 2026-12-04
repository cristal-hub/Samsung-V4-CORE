# audit_ledger/errors.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Group A — ИЕРАРХИЯ ОШИБОК
# AUDIT LEDGER (PUBLIC_API_AND_DEPENDENCIES_H7_4 §7; зеркало P-23 H.6
# и иерархий H.7.0/H.7.1/H.7.2.5/H.7.3).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА (PUBLIC_API §7):
#   * НОВЫЕ классы вверх по стеку не вводятся; исключения принятых
#     пакетов пробрасываются как есть, БЕЗ маскировки.
#   * AuditConfigError     — конфигурация/RunIdentity: неполнота,
#     невалидные значения, смена audit config при непустом журнале
#     (OD-14); состояние не меняется; реестры не занимаются; БЕЗ
#     журнальной записи.
#   * AuditInputError      — структурно некорректный вход (класс A):
#     неизвестный layer/kind, disabled-слой, EXECUTION в v1, нарушение
#     формы записи слоя, observe("LEDGER"), неатрибутируемый источник
#     сверки, отсутствие expected_digest в digest-only. НОЛЬ побочных
#     эффектов: никакой записи chain, никакой мутации реестров
#     (IDEMPOTENCY §2 №4/№5/№6/№7). Повтор разрешён после исправления
#     caller'а.
#   * AuditStateError      — протокол/состояние: UNRECOVERED-операции;
#     разрыв сцепки chain; чужой run_identity; конфликт дедуп-ключа;
#     дефект собственного журнала при recover() (JOURNAL_DEFECT и все
#     CHAIN_VIOLATION_REASONS). Fail-closed до расследования владельцем.
#   * AuditEvaluationError — изолированный дефект ОБРАБОТКИ ОДНОЙ
#     слой-записи (пересчёт record_sha256 не сошёлся): факт дефекта
#     зафиксирован LEDGER-инцидентом ledger_integrity_violation в chain
#     (audit-only), дефектная запись в chain НЕ попадает; обработка
#     независимых элементов продолжается.
#
# Только stdlib.

from __future__ import annotations


class AuditError(Exception):
    """Базовый класс ошибок H.7.4 Audit Ledger (PUBLIC_API §7; зеркало
    P-23 H.6)."""


class AuditConfigError(AuditError):
    """Дефект/неполнота RunIdentity или AuditOperationPolicy
    (вкл. смену audit config при непустом журнале — OD-14). Возникает
    ДО конвейера (при конструировании); состояние не меняется; реестры
    не занимаются; журнальной записи НЕТ."""


class AuditInputError(AuditError):
    """Структурно некорректный вход (класс A): типы/поля записи слоя,
    неизвестные значения закрытых словарей, disabled-слой, EXECUTION в
    v1, observe("LEDGER"), неатрибутируемый источник сверки, невалидный
    expected_digest. НОЛЬ побочных эффектов (IDEMPOTENCY §2 №4–№7):
    никакого вердиктоподобного исхода, никакой записи chain, никакой
    мутации реестров. Повтор разрешён после исправления caller'а."""


class AuditStateError(AuditError):
    """Нарушение протокола/состояния (PUBLIC_API §7): операции при
    UNRECOVERED; разрыв сцепки chain (вилка невозможна — HASH_CHAIN
    §5); чужой run_identity; конфликт дедуп-ключа; дефект собственного
    журнала при recover() (дыра/правка/разрыв/чужой прогон/
    несходящийся ledger_operation_id — RESET_AND_RECOVERY §3.3–3.4).
    Состояние НЕ меняется частично; chain/состояние подозрительны до
    расследования владельцем (fail-closed)."""


class AuditEvaluationError(AuditError):
    """Изолированный дефект обработки ОДНОЙ слой-записи: пересчёт
    record_sha256 по контракту источника не сошёлся (AUDIT_RECORD_MODEL
    §4 п.2). Факт зафиксирован LEDGER-инцидентом ledger_integrity_
    violation в chain навсегда (audit-only); дефектная запись в chain
    НЕ попадает; ключ дедуп-реестра НЕ занимает (повтор после
    исправления источника легален — IDEMPOTENCY §2 №3). Обработка
    независимых элементов продолжается."""


__all__ = [
    "AuditError",
    "AuditConfigError",
    "AuditInputError",
    "AuditStateError",
    "AuditEvaluationError",
]
