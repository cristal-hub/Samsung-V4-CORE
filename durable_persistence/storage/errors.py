# durable_persistence/storage/errors.py
# SAMSUNG V4 CORE — H7.6 — R3 — ТИПИЗИРОВАННЫЕ ОШИБКИ СЛОЯ
# STORAGE INITIALIZATION & DISCOVERY
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §4.1): ошибки слоя хранения должны быть типизированы и
# различимы. Никакая неопределённость не маскируется успехом:
# каждый отказ поднимает типизированную ошибку, наследующую базовый
# класс persistence-слоя H7.6 (R2, без изменения защищённой
# поверхности R2).
#
# Границы:
#   * классы-наследники только ДОБАВЛЯЮТСЯ; базовые классы R2
#     (PersistenceError и его подклассы) не изменяются;
#   * соответствие будущей recovery-семантике (документ Stage 0)
#     фиксируется в отчёте этапа, не в коде: токены recovery-машины
#     R5 в production-коде R3 отсутствуют;
#   * никакая ошибка не сопровождается автоматическим исправлением,
#     очисткой, повтором или выбором альтернативного пути.

from durable_persistence.platform.errors import PersistenceError

__all__ = [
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
]


class StorageError(PersistenceError):
    """Базовый класс ошибок слоя Storage Initialization & Discovery
    (R3). Наследует базовому классу persistence-слоя H7.6, поэтому
    вызывающий код может перехватывать PersistenceError, не зная
    полного перечня."""


class InvalidPathError(StorageError):
    """Некорректный путь корня хранилища.

    Причины: не-string/пустая строка; отсутствие ЯВНО указанного
    drive-компонента; UNC/сетевые и extended/device-пути; path-relative
    форма с диском без корня ("C:storage"), разрешение которой зависит
    от текущего каталога диска (неявный выбор хранилища запрещён
    ТЗ R3 §4)."""


class UnsupportedVolumeError(StorageError):
    """Том пути не относится к разрешённой локальной конфигурации:
    файловая система не NTFS (FAT32/exFAT/ReFS/сетевые — OD-H76-8)."""


class StorageRootNotFoundError(StorageError):
    """Корень хранилища по явно указанному пути отсутствует."""


class PathUnavailableError(StorageError):
    """Путь/том недоступны: отказ API определения тома, отказ
    перечисления каталога, отказ чтения файла, отказ создания
    каталога по причинам ввода-вывода."""


class ArtifactConflictError(StorageError):
    """В корне хранилища или в нормативной раскладке существуют
    артефакты, конфликтующие с инициализацией/обнаружением.

    Никакие артефакты при этом конфликте не удаляются, не
    переименовываются и не перезаписываются (ТЗ R3 §6.1, §7.1)."""


class AlreadyInitializedError(ArtifactConflictError):
    """Хранилище уже инициализировано: паспорт формата существует
    (или занял имя к моменту записи через CREATE_NEW). Повторная
    инициализация запрещена (ТЗ R3 §6.2)."""


class OperationModeError(StorageError):
    """Операция не помечена явным INITIALIZE_NEW (ТЗ R3 §6.1 п.7)."""


class ManifestWriteError(StorageError):
    """Запись паспорта формата через примитив R2 завершилась отказом
    (частичная запись, отказ сброса/закрытия). Частично созданные
    артефакты сохраняются как есть; последующая инициализация
    обнаружит конфликт и откажет (ТЗ R3 §6.3)."""


class DiscoveryError(StorageError):
    """Базовый класс отказов обнаружения существующего хранилища
    (только чтение и проверка; никаких исправлений)."""


class StorageFormatMissingError(DiscoveryError):
    """Паспорт формата отсутствует в корне хранилища."""


class StructureInvalidError(DiscoveryError):
    """Нормативная раскладка каталогов неполна или повреждена
    (в том числе состояние частичной инициализации)."""


class StorageFormatInvalidError(DiscoveryError):
    """Паспорт формата повреждён или нарушает строгую схему:
    некорректный JSON/UTF-8, пустой файл, NaN/Infinity, дубликаты
    ключей, отсутствующие/неизвестные поля, неверные типы или
    значения полей, несовпадение content_sha256."""


class ContentHashMismatchError(StorageFormatInvalidError):
    """Заявленный content_sha256 не совпадает с фактическим
    каноническим содержимым документа без штампа (нормативный
    алгоритм H2 validators.persistence). Документ повреждён или
    изменён задним числом; никакой починки не выполняется."""


class FormatVersionUnsupportedError(DiscoveryError):
    """storage_schema_version паспорта превышает поддерживаемую
    версия кода (SCHEMA_VERSIONING §2: никакой best-effort
    интерпретации неизвестных версий)."""
