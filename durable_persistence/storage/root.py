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
# Correction R3-B (2026-12-10) — ГРАНИЦА REPARSE-ОБЪЕКТОВ (fail-closed):
#   NTFS-проверка R2 (ensure_ntfs_volume) выполняется по ЛЕКСИЧЕСКИ
#   определённому drive-корню (ntpath.splitdrive по исходной строке,
#   GetVolumeInformationW("X:\\")) и потому НЕ обнаруживает
#   переадресацию ВНУТРИ пути: "C:\some-junction\storage" проверяется
#   как том C:\, даже если фактический каталог после разрешения
#   junction/точки монтирования находится на другом томе. os.path.isdir()
#   переадресацию ПРОХОДИТ (документировано: "This follows symbolic
#   links"), os.path.islink() видит ТОЛЬКО symlink'ы — junction,
#   точки монтирования и иные reparse-объекты он не различает.
#
#   Механизм R3-B: ensure_no_path_redirection() проверяет КАЖДЫЙ
#   компонент пути хранения через os.lstat() (документировано:
#   "Similar to stat(), but does not follow symbolic links"; на Windows
#   os.lstat не проходит НИ ссылки, НИ reparse-объекты; атрибут
#   st_reparse_tag у stat_result на Windows — с версии 3.8). Отказ по
#   ЛЮБОМУ ненулевому st_reparse_tag (symlink, junction, точка
#   монтирования, неожиданный reparse-объект — документированный
#   перечень stat.IO_REPARSE_TAG_* ЯВНО не исчерпывающий) и по
#   stat.S_ISLNK (POSIX-ветка). Отсутствующий компонент не является
#   переадресацией (его нельзя пройти) и пропускается; прочие ошибки
#   lstat — fail-closed PathUnavailableError.
#
#   Порядок проверок from_path(): 1) тип/непустота; 2) ЯВНЫЙ drive;
#   3) ЯВНЫЙ корень; 4) граница reparse-объектов (R3-B); 5) NTFS-проверка
#   тома через R2 (неизменно). Новый механизм НЕ заменяет и НЕ дублирует
#   R2: отдельного WinAPI-адаптера нет, вызов GetVolumeInformation здесь
#   отсутствует, контракт R2 не изменяется; используется ТОЛЬКО
#   документированный API модулей os/stat (никаких сторонних
#   зависимостей и недокументированных API).
#
#   Честная граница (без claims): проверка по компонентам НЕ атомарна
#   (TOCTOU между проверкой и последующим обращением нельзя закрыть
#   без reparse-aware открытия дескрипторов на уровне WinAPI — вне
#   области R3-B); в initialize.py окно гонки создание-каталога
#   ограничивается повторной проверкой после создания (fail-closed,
#   без очистки/отката); redirect на уровне БУКВЫ ДИСКА (subst,
#   сетевые буквы) не обнаруживается средствами документированного API
#   без QueryDosDevice — зафиксировано как ограничение, не гарантия.
#
#   Долговечность namespace по-прежнему UNPROVEN (U9) — R3-B её не
#   касается и не заявляет.
#
# Уточнение R3 относительно том-контракта R2: volume_root_for() (R2)
# допускает drive-relative форму "C:storage" для определения КОРНЯ
# ТОМА. Модель StorageRoot требует КОРНЕВОЙ путь: разрешение
# "C:storage" зависит от текущего каталога диска C:, т.е. от
# окружения процесса — для идентичности хранилища это запрещено
# (ТЗ R3 §4, §10.1). Контракт R2 при этом не изменяется.

import ntpath
import os
import re
import stat as stat_module

from durable_persistence.platform.errors import StorageIOError
from durable_persistence.platform.ntfs import ensure_ntfs_volume
from durable_persistence.platform.ntfs import volume_root_for
from durable_persistence.storage.errors import (
    InvalidPathError,
    PathRedirectionError,
    PathUnavailableError,
    StorageError,
    UnsupportedVolumeError,
)

__all__ = [
    "StorageRoot",
    "StorageRootConstructionError",
    "ensure_no_path_redirection",
]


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


# --- Correction R3-B: граница reparse-объектов (fail-closed) -----------------

def _windows_path_components(directory):
    """Лексическое разложение абсолютного Windows-пути (чистая операция
    над строкой, без обращений к файловой системе и текущему каталогу;
    контракты upstream — ЯВНЫЙ drive и ЯВНЫЙ корень — проверены ранее
    в from_path()). Возвращает (drive_root, [имена_компонентов]).
    Разделители — оба документированных сепаратора Windows ('\\' и '/')."""
    drive, tail = ntpath.splitdrive(directory)
    names = [name for name in re.split(r"[\\/]+", tail) if name]
    return drive + "\\", names


def _reject_if_reparse(path):
    """Fail-closed проверка ОДНОГО компонента: путь не должен быть
    переадресацией.

    os.lstat() НЕ проходит ссылки и reparse-объекты (документированное
    поведение; на Windows атрибут st_reparse_tag у результата —
    с версии 3.8). Отказ:
      * stat.S_ISLNK(st_mode) — символьная ссылка (ветка POSIX и
        дополнительная страховка на Windows);
      * st_reparse_tag != 0 — ЛЮБОЙ reparse-объект: symlink,
        junction (IO_REPARSE_TAG_MOUNT_POINT), точка монтирования тома,
        неожиданный/фильтр-драйверный тег. Документированный перечень
        stat.IO_REPARSE_TAG_* НЕ исчерпывающий, поэтому проверяется
        ноль-тег, а не membership в перечне.

    FileNotFoundError — компонент отсутствует (его нельзя пройти;
    переадресацией быть не может) — НЕ отказ. ValueError (недопустимые
    для платформы символы, например NUL) — InvalidPathError. Прочие
    ошибки lstat — fail-closed PathUnavailableError (неопределённость
    не маскируется успехом).
    """
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return
    except ValueError as exc:
        raise InvalidPathError(
            "storage path component contains characters that are not "
            f"valid for the platform: {path!r}: {exc}") from exc
    except OSError as exc:
        raise PathUnavailableError(
            "reparse boundary audit could not inspect path component "
            f"{path!r}: {exc}") from exc
    if stat_module.S_ISLNK(st.st_mode) or \
            getattr(st, "st_reparse_tag", 0) != 0:
        raise PathRedirectionError(
            "storage path component is a link/junction/mount point/"
            "reparse point; following it could redirect storage "
            "outside the explicitly selected local volume: "
            f"{path!r}")


def ensure_no_path_redirection(root_path, *, relative_parts=()):
    """Граница reparse-объектов для пути хранения (Correction R3-B).

    Проверяет ЛЮБОЕ имя компонента в пути хранения, которое код
    фактически адресует (создаёт/открывает/читает):
      * все компоненты КОРНЯ, начиная с первого именованного
        (Windows-канонические префиксы; сам drive-корень "X:\\" не
        проверяется — том уже проверен механизмом R2);
      * корень как задан (строка, которую операции адресуют как есть);
      * все префиксы КАЖДОГО нормативного подкаталога из
        relative_parts (накапливаются тем же os.path.join, которым
        вызывающие операции адресуют их на данной платформе).

    Повторяющиеся префиксы проверяются один раз. Отсутствующие
    компоненты пропускаются (не могут быть пройдены); обнаруженная
    переадресация — PathRedirectionError; ошибка инспекции —
    PathUnavailableError. Никаких действий с файловой системой, кроме
    lstat; никакой очистки/отката/альтернативного пути.

    Граница: проверка НЕ атомарна (TOCTOU — см. шапку модуля);
    redirect уровня буквы диска (subst) не обнаруживается.
    """
    drive_root, names = _windows_path_components(root_path)
    prefixes = []
    accumulated = drive_root
    for name in names:
        accumulated = ntpath.join(accumulated, name)
        prefixes.append(accumulated)
    prefixes.append(root_path)
    for parts in relative_parts:
        target = root_path
        for name in parts:
            target = os.path.join(target, name)
            prefixes.append(target)
    for path in dict.fromkeys(prefixes):
        _reject_if_reparse(path)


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
          4. (Correction R3-B) граница reparse-объектов:
             ensure_no_path_redirection — ни один компонент пути
             (корень, родительские компоненты) не является symlink,
             junction, точкой монтирования или иным reparse-объектом;
             иначе фактическое расположение хранилища может выйти за
             пределы выбранного локального тома, что лексическая
             NTFS-проверка R2 не обнаружит;
          5. NTFS-проверка тома через ensure_ntfs_volume (R2).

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
        # Correction R3-B: reparse boundary audit ДО проверки тома —
        # переадресованный путь не должен доходить до NTFS-проверки
        # по лексическому drive-корню.
        ensure_no_path_redirection(directory)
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
