# durable_persistence/recovery/errors.py
# SAMSUNG V4 CORE — H7.6 — R5 — РЕЭКСПОРТ ЗАКРЫТОЙ МОДЕЛИ ОШИБОК
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (план §16.3; ТЗ R5-IMPLEMENTATION-01 §16): ЕДИНАЯ точка импорта
# закрытой модели ошибок для recovery-пакета. НИ ОДНОГО нового класса
# исключений и НИ ОДНОГО нового H76-кода (ТЗ §16; R4-A §25; документ 4
# §6 — закрытый перечень). Каждый класс определён в своём
# защищённом модуле-источнике и передаётся КАК ЕСТЬ.
#
# Границы:
#   * durable_persistence.platform.errors — базовый класс R2 +
#     R2-подмножество закрытой модели;
#   * durable_persistence.flush.errors — добавления закрытой модели
#     (R4/R4-A); существующие классы не изменяются;
#   * durable_persistence.storage.errors — классы слоя R3;
#   * никакая ошибка не сопровождается автоматическим исправлением,
#     очисткой, повтором или восстановлением (read-only инвариант R5).

from durable_persistence.platform.errors import (
    PersistenceError,
    StorageIOError,
    WindowsApiError,
    WriteOnceViolationError,
)
from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    ChainBranchError,
    ChainCorruptionError,
    ChainGapError,
    ConfirmedArtifactMissingError,
    PersistenceFormatError,
    SegmentOrderError,
    StorageUnavailableError,
    UnfinishedCycleError,
    UnknownArtifactError,
    VerifyFailedError,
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
    PathRedirectionError,
    PathUnavailableError,
    StorageError,
    StorageFormatInvalidError,
    StorageFormatMissingError,
    StorageRootNotFoundError,
    StructureInvalidError,
    UnsupportedVolumeError,
)

__all__ = [
    # R2 (базовый класс + подмножество закрытой модели)
    "PersistenceError",
    "StorageIOError",
    "WriteOnceViolationError",
    # R4/R4-A (добавления закрытой модели документ 4 §6)
    "AckStateUnprovableError",
    "ChainBranchError",
    "ChainCorruptionError",
    "ChainGapError",
    "ConfirmedArtifactMissingError",
    "PersistenceFormatError",
    "SegmentOrderError",
    "StorageUnavailableError",
    "UnfinishedCycleError",
    "UnknownArtifactError",
    "VerifyFailedError",
    # R3 (слой инициализации/обнаружения)
    "AlreadyInitializedError",
    "ArtifactConflictError",
    "ContentHashMismatchError",
    "DiscoveryError",
    "FormatVersionUnsupportedError",
    "InvalidPathError",
    "ManifestWriteError",
    "OperationModeError",
    "PathRedirectionError",
    "PathUnavailableError",
    "StorageError",
    "StorageFormatInvalidError",
    "StorageFormatMissingError",
    "StorageRootNotFoundError",
    "StructureInvalidError",
    "UnsupportedVolumeError",
]
