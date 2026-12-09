# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/__init__.py — платформенный persistence-слой
# H7.6 (Mode N). Этап R2: ТОЛЬКО платформенный write-once примитив.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# ГРАНИЦЫ R2 (ТЗ R2 §2; документ 6 §R2):
#   * реализован ТОЛЬКО примитив durable_write_once (документ 3 §3.1,
#     вариант A: CreateFileW(CREATE_NEW) → WriteFile с проверкой
#     written == len → FlushFileBuffers → CloseHandle, один HANDLE);
#   * GetVolumeInformation-проверка NTFS — платформенная функция для
#     будущего init_storage (R3); полный init/open НЕ реализован;
#   * НЕ реализованы: storage/ (R3), flush/ (R4), recovery/ (R5),
#     snapshot/кросс-слойные механизмы (R6/R7), crash-тесты (R8);
#     никаких пустых заглушек будущих этапов не создаётся;
#   * НЕ создаётся универсальный persistence framework.
#
# ЧЕСТНАЯ ФОРМУЛИРОВКА ДОЛГОВЕЧНОСТИ (обязательная, ТЗ R2 §11; W-γ):
# Реализована документированная последовательность CREATE_NEW →
# WriteFile → FlushFileBuffers → CloseHandle. Успешный FlushFileBuffers
# подтверждает выполнение документированного сброса данных и metadata
# ФАЙЛА. Namespace durability остаётся UNPROVEN (U9); фактическая
# сохранность при power-loss не доказана и требует отдельного R8-B на
# конкретной конфигурации. R8-A и R8-B не входят в R2.
#
# Публичный API R2 (стабильный контракт для R3):
#   durable_write_once(directory, filename, payload_bytes) -> WriteOnceResult
#   PersistenceError / StorageIOError / WriteOnceViolationError

from durable_persistence.platform.durable_write_once import (
    WriteOnceResult,
    durable_write_once,
)
from durable_persistence.platform.errors import (
    PersistenceError,
    StorageIOError,
    WriteOnceViolationError,
)

__all__ = [
    "WriteOnceResult",
    "durable_write_once",
    "PersistenceError",
    "StorageIOError",
    "WriteOnceViolationError",
]

__version__ = "R2"
