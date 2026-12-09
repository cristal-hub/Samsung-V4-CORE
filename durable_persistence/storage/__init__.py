# durable_persistence/storage/__init__.py
# SAMSUNG V4 CORE — H7.6 — R3 — ПАКЕТ STORAGE INITIALIZATION & DISCOVERY
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §2): минимальный безопасный слой создания и обнаружения
# локального хранилища:
#   * StorageRoot — строгая модель уже проверенного корня (том —
#     только через существующий механизм R2);
#   * init_storage — создание нового хранилища ТОЛЬКО по явной команде
#     INITIALIZE_NEW (полная нормативная раскладка Stage 0 §3.1 +
#     паспорт storage_format.json по схеме §3.4 через примитив R2);
#   * discover_storage — обнаружение и проверка существующего
#     хранилища (только чтение и проверка).
#
# Границы R3 (фиксируются явно):
#   * импорт пакета НЕ выполняет никаких действий с файловой системой;
#   * никакого автоматического создания/отбора/fallback хранилища;
#   * никаких журналов (PJ/EJ/AJ), audit-реестра, координатора
#     сброса, координатора восстановления, восстановления записей,
#     replay, снимков, retention, rotation, усечения, узла-свидетеля,
#     реального протокола фиксации подтверждением записи,
#     брокерских операций и торгового исполнения — это будущие этапы
#     R4–R9, не реализованные и не имитируемые;
#   * R2 не изменяется; проверка тома — только через R2 API.
#
# Граница durability (честно, ТЗ R3 §6.4; решение владельца Q5):
# примитив R2 доказывает долговечность СОДЕРЖИМОГО файла; долговечность
# имени файла и каталогов (namespace) после потери питания —
# UNPROVEN (U9) до отдельного R8-B. Окно частичной инициализации при
# потере питания документируется в отчёте этапа; никакая
# неподтверждённая гарантия не заявляется.

from durable_persistence.storage.discovery import (
    DiscoveredStorage,
    discover_storage,
)
from durable_persistence.storage.errors import (
    AlreadyInitializedError,
    ArtifactConflictError,
    ContentHashMismatchError,
    DiscoveryError,
    FormatVersionUnsupportedError,
    InvalidPathError,
    ManifestWriteError,
    OperationModeError,
    PathUnavailableError,
    StorageError,
    StorageFormatInvalidError,
    StorageFormatMissingError,
    StorageRootNotFoundError,
    StructureInvalidError,
    UnsupportedVolumeError,
)
from durable_persistence.storage.format_manifest import (
    CANONICALIZER,
    CANONICALIZER_KEY,
    FLUSH_ORDER,
    FLUSH_ORDER_KEY,
    JOURNALS_DIRNAME,
    JOURNAL_IDS,
    JOURNAL_IDS_KEY,
    MANIFEST_FILENAME,
    METADATA_DIRNAME,
    SNAPSHOTS_DIRNAME,
    STAMP_ALGORITHM,
    STAMP_ALGORITHM_KEY,
    STORAGE_CREATED_AT_UTC_KEY,
    STORAGE_SCHEMA_VERSION_KEY,
    SUPPORTED_STORAGE_SCHEMA_VERSION,
)
from durable_persistence.storage.initialize import (
    INITIALIZE_NEW,
    init_storage,
)
from durable_persistence.storage.root import StorageRoot

__all__ = [
    "INITIALIZE_NEW",
    "init_storage",
    "discover_storage",
    "DiscoveredStorage",
    "StorageRoot",
    "StorageError",
    "InvalidPathError",
    "UnsupportedVolumeError",
    "StorageRootNotFoundError",
    "PathUnavailableError",
    "ArtifactConflictError",
    "AlreadyInitializedError",
    "OperationModeError",
    "ManifestWriteError",
    "DiscoveryError",
    "StorageFormatMissingError",
    "StructureInvalidError",
    "StorageFormatInvalidError",
    "ContentHashMismatchError",
    "FormatVersionUnsupportedError",
    "MANIFEST_FILENAME",
    "SUPPORTED_STORAGE_SCHEMA_VERSION",
    "STORAGE_SCHEMA_VERSION_KEY",
    "JOURNAL_IDS",
    "JOURNAL_IDS_KEY",
    "FLUSH_ORDER",
    "FLUSH_ORDER_KEY",
    "STAMP_ALGORITHM",
    "STAMP_ALGORITHM_KEY",
    "CANONICALIZER",
    "CANONICALIZER_KEY",
    "STORAGE_CREATED_AT_UTC_KEY",
    "JOURNALS_DIRNAME",
    "METADATA_DIRNAME",
    "SNAPSHOTS_DIRNAME",
]
