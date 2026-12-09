# durable_persistence/storage/root.py
# SAMSUNG V4 CORE — H7.6 — R3 — СТРОГАЯ МОДЕЛЬ КОРНЯ ХРАНИЛИЩА
# (StorageRoot)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §4): модель представляет УЖЕ ПРОВЕРЕННЫЙ путь корня
# хранилища. Обязательные свойства:
#   * путь определён явно (аргумент вызова; рабочая каталог-точка
#     процесса НЕ используется для неявного выбора хранилища);
#   * путь относится к локальному Windows-диску; том проверен
#     ИСКЛЮЧИТЕЛЬНО через существующий механизм R2
#     (ensure_ntfs_volume → GetVolumeInformationW);
#   * сетевые и неподдерживаемые пути отклоняются (OD-H76-8);
#   * путь не подменяется автоматически: никакие компоненты пути не
#     добавляются из текущего диска/каталога процесса;
#   * модель не выполняет торговых или исполнительных действий.
#
# Проверка NTFS НЕ копируется в этот модуль: единственный источник —
# R2 API. Проверка тома выполняется при КАЖДОМ построении модели.
#
# Уточнение R3 относительно том-контракта R2: volume_root_for() (R2)
# допускает drive-relative форму "C:storage" для определения КОРНЯ
# ТОМА. Модель StorageRoot требует КОРНЕВОЙ путь: разрешение
# "C:storage" зависит от текущего каталога диска C:, т.е. от
# окружения процесса — для идентичности хранилища это запрещено
# (ТЗ R3 §4, §10.1). Контракт R2 при этом не изменяется.

import ntpath

from durable_persistence.platform.errors import StorageIOError
from durable_persistence.platform.ntfs import ensure_ntfs_volume
from durable_persistence.platform.ntfs import volume_root_for
from durable_persistence.storage.errors import (
    InvalidPathError,
    PathUnavailableError,
    UnsupportedVolumeError,
)

__all__ = ["StorageRoot"]


def _map_volume_error(exc, directory):
    """Преобразование fail-closed ошибки R2 в типизированную ошибку R3
    без ослабления отказа (исходная ошибка сохраняется как причина)."""
    step = getattr(exc, "step", None)
    if step == "volume_root":
        return InvalidPathError(
            f"invalid storage root path {directory!r}: {exc}")
    if step == "ntfs_check":
        return UnsupportedVolumeError(
            f"storage volume is not an allowed local NTFS volume "
            f"for {directory!r}: {exc}")
    return PathUnavailableError(
        f"storage volume determination failed for {directory!r}: {exc}")


class StorageRoot:
    """Неизменяемая модель проверенного корня хранилища.

    Атрибуты:
      path         — канонический корневой путь (ntpath.normpath по
                     исходной строке; ЯВНЫЙ диск + ЯВНЫЙ корень;
                     регистр буквы диска сохраняется как в исходе);
      volume_root  — корень тома вида "X:\\" (результат R2
                     volume_root_for);
      file_system  — имя файловой системы тома ("NTFS"; результат R2
                     ensure_ntfs_volume).

    Построение — только через from_path(): конструктор не считается
    путём проверки. Модель не обращается к текущему каталогу процесса
    и не выполняет торговых/исполнительных действий.
    """

    __slots__ = ("_path", "_volume_root", "_file_system")

    def __init__(self, path, volume_root, file_system):
        # Прямой конструктор намеренно без валидации: единственный
        # вход — from_path() и внутренние проверки этапов R3.
        object.__setattr__(self, "_path", path)
        object.__setattr__(self, "_volume_root", volume_root)
        object.__setattr__(self, "_file_system", file_system)

    @classmethod
    def from_path(cls, directory, *, api=None):
        """Проверка пути и тома через R2; построение модели.

        Порядок проверок (все fail-closed):
          1. тип и непустота значения;
          2. ЯВНЫЙ drive-компонент — лексически, ДО любых операций
             расширения пути (том-контракт R2-B);
          3. ЯВНЫЙ корень пути (ntpath.isabs): формы с диском без
             корня ("C:storage") отклоняются, т.к. их разрешение
             зависит от текущего каталога диска;
          4. NTFS-проверка тома через ensure_ntfs_volume (R2).

        Аргумент api — fault-injection seam тестов (прозрачно
        передаётся в R2), по умолчанию — production-адаптер R2.
        """
        if not isinstance(directory, str) or not directory.strip():
            raise InvalidPathError(
                "storage root path must be a non-empty string; "
                f"got {type(directory).__name__}")
        try:
            volume_root = volume_root_for(directory)
        except StorageIOError as exc:
            raise _map_volume_error(exc, directory) from exc
        if not ntpath.isabs(directory):
            raise InvalidPathError(
                "drive-relative storage root path (explicit drive "
                "without root, e.g. 'C:storage') is rejected: its "
                "resolution depends on the per-drive current "
                "directory of the process, which is an implicit "
                f"storage selection: {directory!r}")
        try:
            fs_name = ensure_ntfs_volume(directory, api=api)
        except StorageIOError as exc:
            raise _map_volume_error(exc, directory) from exc
        return cls(
            path=ntpath.normpath(directory),
            volume_root=volume_root,
            file_system=fs_name,
        )

    # --- доступ только для чтения -------------------------------------------

    @property
    def path(self):
        return self._path

    @property
    def volume_root(self):
        return self._volume_root

    @property
    def file_system(self):
        return self._file_system

    def __repr__(self):
        return (f"StorageRoot(path={self._path!r}, "
                f"volume_root={self._volume_root!r}, "
                f"file_system={self._file_system!r})")
