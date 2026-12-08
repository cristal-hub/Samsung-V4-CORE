# execution_audit_glue/__init__.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — EXTERNAL EXECUTION
# AUDIT GLUE — публичный API пакета (прецедент экспорта дословно через
# __init__.py: audit_ledger/__init__.py, virtual_execution/__init__.py).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# НАЗНАЧЕНИЕ (ТЗ Stage 3 §1/§2): внешний координационный слой,
# доставляющий записи РЕАЛЬНОГО ExecutionJournal из H7.5 в AuditLedger
# H7.4 под политикой ap_v2_execution. Отдельный glue-компонент: НЕ
# часть H7.4, НЕ часть H7.5, контракты принятых модулей не изменяет
# (audit_ledger/ и virtual_execution/ — НОЛЬ изменений; см. отчёт
# Stage 3 и SHA-256 сверку H7.4/H7.5). Восемь полноценных EI-GATE
# доказательств относятся к Stage 4 и здесь НЕ выполняются.
#
# НАПРАВЛЕНИЕ ЗАВИСИМОСТЕЙ (ТЗ §2.2): ТОЛЬКО внешний glue имеет право
# импортировать ОБА пакета; H7.4 не импортирует H7.5, H7.5 не
# импортирует H7.4 (ED-19; тест №16 проверяет это AST-гейтом);
# используются ИСКЛЮЧИТЕЛЬНО публичные API обоих пакетов.
#
# IMPORT-ПОРЯДОК: audit_ledger импортируется ПЕРВЫМ — bootstrap
# принятой базы H.2 (validators) выполняется стороной H7.4
# (audit_ledger/__init__._bootstrap_validators_path; production-
# прецедент). Собственных манипуляций sys.path пакет НЕ выполняет.
#
# ГРАНИЦЫ (ТЗ §5; IMPLEMENTATION_SPECIFICATION §6.3): без сети, без
# брокеров, без live-ордеров, без реальных денег; без таймеров,
# фоновых потоков и wall-clock; без persistence и долговременного
# watermark (H7.6); glue не вызывает ни одной мутирующей операции
# H7.5 (движок/composition не управляются glue) и не встраивается в
# ExecutionCompositionRoot; cadence доставки — решение внешнего
# владельца (после каждого run()/singleton-run()/batch, повторные
# ручные вызовы безопасны).

from __future__ import annotations

import audit_ledger  # noqa: F401  (bootstrap H.2 + публичный API H7.4)

from execution_audit_glue.errors import (          # noqa: E402
    ExecutionAuditGlueError,
    GlueCompatibilityError,
    GlueStateError,
    GlueProtocolError,
    GlueReconcileStatusError,
)
from execution_audit_glue.coordinator import (     # noqa: E402
    V2_POLICY_LABEL,
    STATE_READY,
    STATE_QUARANTINED,
    INITIAL_WATERMARK,
    DELIVERY_LAYER,
    DeliveryResult,
    ExecutionAuditCoordinator,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    # координатор (главный публичный компонент — ТЗ §2.1)
    "ExecutionAuditCoordinator",
    "DeliveryResult",
    # константы протокола
    "V2_POLICY_LABEL",
    "STATE_READY",
    "STATE_QUARANTINED",
    "INITIAL_WATERMARK",
    "DELIVERY_LAYER",
    # закрытая модель ошибок glue (ошибки H7.4/H7.5 не подменяются)
    "ExecutionAuditGlueError",
    "GlueCompatibilityError",
    "GlueStateError",
    "GlueProtocolError",
    "GlueReconcileStatusError",
]
