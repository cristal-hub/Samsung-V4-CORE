# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/__init__.py — платформенный подслой
# (Windows + локальная NTFS; документ 3).
#
# Состав R2 (ТЗ R2 §2):
#   errors.py              — закрытая модель ошибок R2 (документ 4 §6);
#   windows_api.py         — production-порт WinAPI (ctypes/kernel32,
#                            только HANDLE, без преобразований в fd);
#   retry.py               — серия retry/deadline шага 1 (§3.4) +
#                            изолированный адаптер времени;
#   ntfs.py                — GetVolumeInformation-проверка NTFS (§4,
#                            платформенная функция для init_storage R3);
#   durable_write_once.py  — нормативный примитив (§3.1, вариант A).
#
# Платформа: ТОЛЬКО Windows + локальная NTFS (OD-H76-8). На других
# хостах production-порт fail-closed; скрытого fallback не существует.
# Поддержка сетевых томов, FAT32, exFAT, ReFS, Linux НЕ заявляется.

from durable_persistence.platform.durable_write_once import (
    WriteOnceResult,
    durable_write_once,
)
from durable_persistence.platform.errors import (
    PersistenceError,
    StorageIOError,
    WindowsApiError,
    WriteOnceViolationError,
)
from durable_persistence.platform.ntfs import (
    ensure_ntfs_volume,
    get_volume_file_system,
    volume_root_for,
)
from durable_persistence.platform.retry import (
    RETRY_BACKOFF_SECONDS,
    RETRY_DEADLINE_SECONDS,
    RETRY_MAX_ATTEMPTS,
    RetryClock,
    RetryPolicy,
    classify_create_failure,
)

__all__ = [
    # примитив
    "WriteOnceResult",
    "durable_write_once",
    # ошибки
    "PersistenceError",
    "StorageIOError",
    "WindowsApiError",
    "WriteOnceViolationError",
    # NTFS-проверка
    "ensure_ntfs_volume",
    "get_volume_file_system",
    "volume_root_for",
    # retry/deadline (документ 3 §3.4)
    "RETRY_BACKOFF_SECONDS",
    "RETRY_DEADLINE_SECONDS",
    "RETRY_MAX_ATTEMPTS",
    "RetryClock",
    "RetryPolicy",
    "classify_create_failure",
]
