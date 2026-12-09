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
# Correction R3-A (2026-12-10):
#   1) публичное создание проверенной модели — ИСКЛЮЧИТЕЛЬНО
#      from_path(): прямой вызов конструктора без модульно-приватного
#      маркера подтверждения отклоняется fail-closed
#      (StorageRootConstructionError); непроверенный StorageRoot
#      создать нельзя; альтернативная проверка NTFS НЕ добавляется
#      (единственный источник — R2 API), контракт R2 не изменяется;
#   2) модель заморожена после создания: path, volume_root,
#      file_system и внутренние слоты изменить или удалить нельзя
#      (любая попытка setattr/delattr — AttributeError).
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
    StorageError,
    UnsupportedVolumeError,
)

__all__ = ["StorageRoot", "StorageRootConstructionError"]


# --- внутренний механизм подтверждения построения (Correction R3-A) ---
# Модульно-приватный маркер: передаётся в конструктор ТОЛЬКО
# from_path() после успешного прохождения проверок пути и тома R2.
# Маркер не входит в публичный контракт (не экспортируется через
# __all__, имя — приватное); публичный вызов конструктора без него
# отклоняется.
_CONSTRUCTION_CONFIRMATION = object()


class StorageRootConstructionError(StorageError):
    """Попытка прямого построения StorageRoot без внутреннего
    механизма подтверждения (Correction R3-A).

    Конструктор не является путём проверки: он не выполняет проверку
    тома и не может создать корректную модель. Публичное создание
    проверенной модели — исключительно StorageRoot.from_path().
    Прямой вызов StorageRoot(...) отклоняется fail-closed.
    Класс наследует StorageError (слой R3) на базовом классе
    persistence-слоя H7.6, не изменяя защищённую поверхность R2;
    отдельная проверка NTFS здесь не добавляется.
    """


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

    Построение — ТОЛЬКО через from_path(): конструктор требует
    модульно-приватного маркера подтверждения и при прямом публичном
    вызове отклоняется (StorageRootConstructionError; Correction
    R3-A). Модель не обращается к текущему каталогу процесса и не
    выполняет торговых/исполнительных действий.

    Иммутабельность (Correction R3-A): после создания path,
    volume_root, file_system и внутренние слоты (_path, _volume_root,
    _file_system) изменить или удалить нельзя; добавить новый
    атрибут тоже нельзя (класс объявляет __slots__). Любая попытка
    setattr/delattr поднимает AttributeError (семантика замороженной
    модели).
    """

    __slots__ = ("_path", "_volume_root", "_file_system")

    def __init__(self, path, volume_root, file_system, *,
                 _construction_confirmed=None):
        # Fail-closed (Correction R3-A): без модульно-приватного
        # маркера подтверждения, передаваемого ТОЛЬКО from_path(),
        # прямой конструктор отклоняется — непроверенная модель не
        # может существовать.
        if _construction_confirmed is not _CONSTRUCTION_CONFIRMATION:
            raise StorageRootConstructionError(
                "direct StorageRoot construction is rejected: the "
                "only public way to create a verified model is "
                "StorageRoot.from_path(), which performs the R2 "
                "volume checks; use StorageRoot.from_path()")
        object.__setattr__(self, "_path", path)
        object.__setattr__(self, "_volume_root", volume_root)
        object.__setattr__(self, "_file_system", file_system)

    def __setattr__(self, name, value):
        # Иммутабельность после создания (Correction R3-A): ни
        # публичные свойства, ни внутренние слоты, ни новые
        # атрибуты не изменяются.
        raise AttributeError(
            f"StorageRoot is immutable: {name!r} cannot be modified "
            "after construction")

    def __delattr__(self, name):
        raise AttributeError(
            f"StorageRoot is immutable: {name!r} cannot be deleted")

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
        # Внутреннее подтверждение построения: передаётся только здесь,
        # после успешного прохождения ВСЕХ проверок пути и тома R2
        # (Correction R3-A).
        return cls(
            path=ntpath.normpath(directory),
            volume_root=volume_root,
            file_system=fs_name,
            _construction_confirmed=_CONSTRUCTION_CONFIRMATION,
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
