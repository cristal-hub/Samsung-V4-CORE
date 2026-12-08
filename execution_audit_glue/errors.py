# execution_audit_glue/errors.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — EXTERNAL EXECUTION
# AUDIT GLUE. Модель ошибок glue-канала (прецедент закрытых иерархий
# ошибок принятых пакетов: audit_ledger/errors.py,
# virtual_execution/errors.py).
#
# IMPLEMENTATION V1 / READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Glue — НЕ часть H7.4 и НЕ часть H7.5: собственные имена ошибок не
# пересекаются с ошибками принятых пакетов и НИКОГДА не подменяют их.
# Исключения, возникшие ВНУТРИ публичных API H7.4/H7.5 при доставке,
# распространяются к вызывающему коду КАК ЕСТЬ (fail-closed
# прозрачность: glue ничего не маскирует и не оборачивает — ТЗ Stage 3
# §2.8 «передать ошибку вызывающему коду»). Собственные ошибки glue —
# ТОЛЬКО для фактов, принадлежащих самому glue-каналу: отказ связывания
# (совместимость объектов), доставка в запрещённом состоянии,
# нарушение протокола доставки, выявленное самим glue, и статус сверки,
# отличный от RECONCILED (проблема целостности канала — ТЗ §2.7).
#
# Только stdlib.

from __future__ import annotations

__all__ = [
    "ExecutionAuditGlueError",
    "GlueCompatibilityError",
    "GlueStateError",
    "GlueProtocolError",
    "GlueReconcileStatusError",
]


class ExecutionAuditGlueError(Exception):
    """Базовая ошибка внешнего execution-audit glue-канала (Stage 3).

    Не является ошибкой H7.4 (audit_ledger.*) или H7.5
    (virtual_execution.*): те распространяются к вызывающему коду без
    изменений. Все собственные ошибки glue наследуются отсюда — один
    закрытый корень для except-дисциплины владельца."""


class GlueCompatibilityError(ExecutionAuditGlueError):
    """Отказ связывания координатора с источником/потребителем
    (конструктор, fail-closed, НОЛЬ побочных эффектов):
      * источник — НЕ реальный ExecutionJournal H7.5 (публичный класс;
        произвольные подмены/stub'ы/двойники отклоняются — ТЗ §4 №15);
      * потребитель — НЕ реальный AuditLedger H7.4 (публичный класс);
      * политика Ledger'а не РОВНО ap_v2_execution + V2_ENABLED_LAYERS
        (v1 или любая иная конфигурация — ТЗ §4 №2; подмена v1→v2
        «незаметно» невозможна — ТЗ §2.3);
      * Ledger не готов к операциям записи (UNRECOVERED)."""


class GlueStateError(ExecutionAuditGlueError):
    """Операция доставки вызвана в состоянии координатора, которое её
    запрещает (QUARANTINED — дальнейшая доставка через ЭТОТ экземпляр
    запрещена; ТЗ §4 №10). Восстановление канала — отдельное действие
    владельца после диагностики (новый экземпляр координатора);
    автоматической процедуры снятия quarantine НЕ существует."""


class GlueProtocolError(ExecutionAuditGlueError):
    """Нарушение протокола доставки, выявленное САМИМ glue (ТЗ §2.8,
    структурная проверка координатора):
      * ответ all_records() источника не соответствует контрактной
        форме (None / не-Sequence / не-Mapping элементы);
      * record_index наблюдаемого журнала не непрерывен 0..n-1 —
        доставляется ТОЛЬКО непрерывный суффикс в порядке record_index
        (CORRECTION A.1 A'; дыра/смещение в середине → перманентный
        MISMATCH_DIGEST, поэтому доставка НЕ выполняется вовсе).
    Состояние координатора: QUARANTINED. Исходные записи источника не
    изменяются; никаких авто-повторов и авто-исправлений."""


class GlueReconcileStatusError(ExecutionAuditGlueError):
    """Сверка AuditLedger.reconcile(execution_journal) вернула статус,
    ОТЛИЧНЫЙ от РОВНО RECONCILED (ТЗ §2.7: любой иной статус —
    проблема целостности интеграционного канала): MISMATCH_DIGEST /
    MISMATCH_COUNT / SOURCE_UNAVAILABLE. Состояние координатора:
    QUARANTINED. Никакой интерпретации причины и никакого
    «автоматического лечения» ни в одну сторону (ратифицированный
    комментарий ledger.py:631-639; CORRECTION B/D)."""
