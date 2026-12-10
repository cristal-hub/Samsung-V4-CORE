# durable_persistence/recovery/__init__.py
# SAMSUNG V4 CORE — H7.6 — R5 — ПУБЛИЧНАЯ ПОВЕРХНОСТЬ RECOVERY-ПАКЕТА
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Экспорт публичной поверхности R5 (план §16.3; документ 6 §R5).
# Без side-effects: импорт пакета не выполняет никаких операций
# ввода-вывода, не создаёт каталогов/файлов и не активирует никакой
# автоматической логики (прецедент flush/__init__.py; C-9).
#
# Границы R5: read-only классификация (гейты N0–N4, классификация
# N-01…N-17, BLOCKED-диагностика); НЕ реализованы: restore/replay (R6),
# cross-layer (R7), RecoverySession, RESUME-гейт, IncidentRecordStore,
# снимок-гейт (R7), терминальный RECOVERY_COMPLETE (полный протокол
# R6/R7). Никаких write-поверхностей: пакет не содержит и не вызывает
# ни durable_write_once, ни init_storage, ни любых операций записи
# (ТЗ §15; план §16.4).

from durable_persistence.storage.initialize import INITIALIZE_NEW
from durable_persistence.recovery.engine import run_recovery
from durable_persistence.recovery.results import (
    DiscoveryReport,
    ErrorEntry,
    GateCounters,
    PartialAckCandidateInfo,
    RECOVER_EXISTING,
    RECOVERY_STATES,
    RecoveryOutcome,
    RecoveryReport,
    STATES_EXECUTED_R5,
    STATES_PENDING_R5,
    StorageInventory,
    TailCaseEntry,
)

__all__ = [
    # точка входа
    "run_recovery",
    # закрытые типы результатов (план §16.3; документ 4 §3/§7)
    "RecoveryOutcome",
    "RecoveryReport",
    "DiscoveryReport",
    "StorageInventory",
    "GateCounters",
    "ErrorEntry",
    "TailCaseEntry",
    "PartialAckCandidateInfo",
    # закрытые перечни intent/состояний
    "RECOVER_EXISTING",
    "INITIALIZE_NEW",
    "RECOVERY_STATES",
    "STATES_EXECUTED_R5",
    "STATES_PENDING_R5",
]

__version__ = "R5"
