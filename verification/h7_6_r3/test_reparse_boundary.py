# verification/h7_6_r3/test_reparse_boundary.py
# SAMSUNG V4 CORE — H7.6 — R3 — CORRECTION R3-B — ГРАНИЦА
# REPARSE-ОБЪЕКТОВ (SYMLINK / JUNCTION / MOUNT POINT / ДРУГИЕ)
# (ТЗ R3-B §5, §7, §8)
#
# НАЗНАЧЕНИЕ: детерминированные тесты fail-closed поведения R3-B:
# ни один компонент пути хранения не может быть переадресацией
# (symlink, junction, точка монтирования тома, любой иной
# reparse-объект); гонка проверка→создание ограничена повторной
# проверкой; отказ не изменяет существующие артефакты.
#
# ТРИ УРОВНЯ ПРОВЕРКИ (ТЗ R3-B §8: "A Linux fake test is not a
# substitute for real Windows reparse-point behavior"):
#   1. РЕАЛЬНЫЕ POSIX-ссылки (os.symlink, настоящая ФС) — реальное
#      поведение ветки stat.S_ISLNK на среде исполнителя (Linux);
#      на Windows-хосте класс пропускается с явной причиной
#      (семантику reparse-объектов Windows эти тесты НЕ заменяют).
#   2. SEAM-ИНЪЕКЦИЯ ДОКУМЕНТИРОВАННОЙ Windows-семантики:
#      подмена os.lstat (fault-injection seam в духе FakeWindowsApi R2)
#      возвращает stat-результат с документированными тегами
#      IO_REPARSE_TAG_MOUNT_POINT (junction/точка монтирования) и
#      другими ненулевыми тегами. Значения тегов — документированные
#      константы Windows SDK (Microsoft "Reparse Point Tags");
#      константы stat.IO_REPARSE_TAG_* в модуле stat существуют только
#      на Windows, поэтому на POSIX используются литеральные значения.
#   3. РЕАЛЬНЫЙ WINDOWS (маркер windows_integration, skipif
#      os.name != 'nt' с причиной REAL_WINDOWS_ONLY): настоящие
#      junction (cmd /c mklink /J — непривилегированная документиро-
#      ванная операция), настоящие symlink (os.symlink; при отсутствии
#      привилегии — SKIP с явной причиной), настоящая NTFS-проверка.
#      НА СРЕДЕ ИСПОЛНИТЕЛЯ (Linux) ЭТИ ТЕСТЫ НЕ ЗАПУСКАЛИСЬ —
#      статус NOT RUN (ТЗ R3-B §8), исполнение — прогон владельца
#      на Windows + локальная NTFS.
#
# СООТВЕТСТВИЕ ПУНКТАМ ТЗ R3-B §8 (нумерация владельца):
#   1  root is a symbolic link                — POSIX-реал. + Windows-реал.
#   2  parent component is a symbolic link    — POSIX-реал. + Windows-реал.
#   3  root is a junction                     — seam + Windows-реал.
#   4  parent component is a junction         — seam + Windows-реал.
#   5  normative child is a symbolic link     — POSIX-реал. + Windows-реал.
#   6  normative child is a junction          — seam + Windows-реал.
#   7  mount point / other reparse point      — seam (mount-point тег,
#      APPEXECLINK, cloud); реальная точка монтирования тома требует
#      отдельного тома — владельческая проверка (документировано в отчёте)
#   8  path resolves to another local volume  — seam (объект переадресации
#      отклоняется независимо от цели) + Windows-реал. (junction на
#      другой локальный том; при отсутствии второго тома — SKIP)
#   9  normal ordinary local NTFS accepted    — POSIX-реал. + Windows-реал.
#   10 discovery does not follow redirection  — POSIX-реал. + seam
#   11 init creates no data outside the root  — POSIX-реал. + детерминир.
#      симуляция подмены в окне проверка→создание
#   12 rejection modifies no existing artifacts — POSIX-реал.
#
# Замечание о subprocess в Windows-классе: создание junction средствами
# stdlib Python невозможно (os.symlink создаёт ТОЛЬКО symlink с тегом
# IO_REPARSE_TAG_SYMLINK); cmd /c mklink /J — документированная
# непривилегированная операция Windows, используется ИСКЛЮЧИТЕЛЬНО в
# тестовом классе real-Windows как фикстура создания объекта
# (production-код R3/R2 не затрагивается; зона структурных сканов —
# только durable_persistence/**, прецедент: conftest R2 использует
# threading). Выбор вынесен в отчёт R3-B для владельческого аудита.

import os
import stat as stat_module
import subprocess

import pytest

from durable_persistence.platform.errors import PersistenceError
from durable_persistence.storage import (
    INITIALIZE_NEW,
    discover_storage,
    init_storage,
)
from durable_persistence.storage.errors import (
    ArtifactConflictError,
    InvalidPathError,
    PathRedirectionError,
    PathUnavailableError,
)
from durable_persistence.storage.root import (
    StorageRoot,
    ensure_no_path_redirection,
)

pytestmark = pytest.mark.h7_6_r3

# Документированные значения тегов reparse-объектов Windows SDK
# (Microsoft, "Reparse Point Tags"; константы stat.IO_REPARSE_TAG_*
# доступны на Windows начиная с 3.8 — на POSIX их нет, литералы).
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003   # junction и точка монтирования
IO_REPARSE_TAG_SYMLINK = 0xA000000C
IO_REPARSE_TAG_APPEXECLINK = 0x8000001B
IO_REPARSE_TAG_CLOUD_1 = 0x9000001A       # фильтр-драйверный тег (OneDrive)

_POSIX_GATE = pytest.mark.skipif(
    os.name == "nt",
    reason="POSIX_REAL_SYMLINK_ONLY: на Windows класс пропускается; "
           "реальная Windows-семантика reparse-объектов покрывается "
           "классом TestRealWindowsReparseBoundary (ТЗ R3-B §8)",
)
_WINDOWS_GATE = pytest.mark.skipif(
    os.name != "nt",
    reason="REAL_WINDOWS_ONLY: junction/mount-point/symlink-семантика "
           "требует реального Windows + локальной NTFS (ТЗ R3-B §8); "
           "на среде исполнителя (Linux) НЕ ЗАПУСКАЛОСЬ — NOT RUN",
)


class _FakeReparseStat:
    """Минимальный stat-подобный результат для seam-инъекции.

    Производственный код (_reject_if_reparse) читает ТОЛЬКО st_mode
    и st_reparse_tag — инъекция точна по поверхности использования.
    """

    def __init__(self, st_mode, reparse_tag):
        self.st_mode = st_mode
        self.st_reparse_tag = reparse_tag


def _patch_reparse_lstat(monkeypatch, marker_substring, reparse_tag,
                         st_mode=None):
    """Fault-injection seam os.lstat: пути, содержащие marker_substring,
    получают stat-результат с reparse_tag; остальные — реальный lstat.

    Воспроизводит ДОКУМЕНТИРОВАННУЮ семантику Windows os.lstat:
    lstat не проходит reparse-объекты и возвращает их структуру с
    ненулевым st_reparse_tag (junction → S_IFDIR + MOUNT_POINT).
    """
    real_lstat = os.lstat
    mode = (stat_module.S_IFDIR | 0o755) if st_mode is None else st_mode

    def fake_lstat(path, *args, **kwargs):
        if marker_substring in str(path):
            return _FakeReparseStat(mode, reparse_tag)
        return real_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", fake_lstat)


def _snapshot(root):
    """Снимок состояния дерева хранилища (для проверки неизменности
    артефактов при отказе): записи каталогов, ссылки (тип+цель),
    файлы (длина). Ссылки не раскрываются — никакой обход через них."""

    def capture(dirpath, state):
        rel = os.path.relpath(dirpath, root)
        record = []
        for name in sorted(os.listdir(dirpath)):
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                record.append((name, "link", os.readlink(full)))
            elif os.path.isdir(full):
                record.append((name, "dir", None))
            else:
                with open(full, "rb") as handle:
                    record.append((name, "file", len(handle.read())))
        state[rel] = record
        for name in sorted(os.listdir(dirpath)):
            full = os.path.join(dirpath, name)
            if os.path.isdir(full) and not os.path.islink(full):
                capture(full, state)

    state = {}
    capture(root, state)
    return state


# ---------------------------------------------------------------------------
# Уровень 1: РЕАЛЬНЫЕ POSIX-ссылки (исполнитель — Linux)
# ---------------------------------------------------------------------------
@_POSIX_GATE
class TestRealSymlinkRejectionPosix:
    """Реальные os.symlink-объекты на реальной ФС (POSIX-ветка
    детекции: stat.S_ISLNK)."""

    def test_root_is_symlink_rejected_by_from_path(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.1: root is a symbolic link.
        outside = storage_scope("outside-target")
        os.mkdir(outside)
        link = storage_scope("linked-root")
        os.symlink(outside, link)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(link, api=fake_api)
        assert fake_api.sequence() == []  # до NTFS-проверки R2

    def test_init_rejects_symlink_root_and_creates_nothing(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.1 + §8.11: init не создаёт данные за переадресацией.
        outside = storage_scope("outside-target")
        os.mkdir(outside)
        link = storage_scope("linked-root")
        os.symlink(outside, link)
        with pytest.raises(PathRedirectionError):
            init_storage(link, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(outside) == []
        assert os.path.islink(link)          # артефакт не удалён

    def test_discovery_rejects_symlink_root_without_following(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.10: discovery не следует по переадресации.
        # Цель-ссылки ПУСТА: если бы discovery прошёл по ссылке, отказ
        # был бы StorageRootNotFoundError/StorageFormatMissingError;
        # типизированный PathRedirectionError доказывает отказ ДО
        # любого обращения через переадресацию.
        outside = storage_scope("empty-target")
        os.mkdir(outside)
        link = storage_scope("linked-root")
        os.symlink(outside, link)
        with pytest.raises(PathRedirectionError):
            discover_storage(link, api=fake_api)

    def test_parent_component_is_symlink_rejected(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.2: родительский компонент — ссылка. Windows-
        # канонический префикс корня "C:\j-N\storage" — это первый
        # компонент "C:\j-N" (ntpath.join); на POSIX это отдельное
        # имя-запись, в котором создаётся РЕАЛЬНАЯ ссылка.
        parent = storage_scope("j")
        outside = storage_scope("outside-parent")
        os.mkdir(outside)
        os.symlink(outside, parent)
        with pytest.raises(PathRedirectionError):
            init_storage(parent + "\\storage", mode=INITIALIZE_NEW,
                         api=fake_api)
        assert os.listdir(outside) == []

    def test_normative_child_is_symlink_discovery_rejected(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.5 + §8.10: нормативный каталог (metadata) — ссылка;
        # discovery отклоняет ДО чтения через неё.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        outside = storage_scope("elsewhere")
        os.mkdir(outside)
        os.rmdir(os.path.join(path, "metadata"))
        os.symlink(outside, os.path.join(path, "metadata"))
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)
        assert os.listdir(outside) == []     # ничего не прочитано/создано

    def test_normative_journal_child_is_symlink_discovery_rejected(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.5: вложенный нормативный каталог
        # journals/execution_journal — ссылка.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        outside = storage_scope("elsewhere")
        os.mkdir(outside)
        target = os.path.join(path, "journals", "execution_journal")
        os.rmdir(target)
        os.symlink(outside, target)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)

    def test_preexisting_child_link_init_rejects_artifact_conflict(
            self, fake_api, storage_scope):
        # Существующий ДО инициализации нормативный каталог-ссылка:
        # создание раскладки через ссылку невозможно (CREATE-new
        # семантика makedirs) — типизированный конфликт; через ссылку
        # ничего не создаётся.
        path = storage_scope()
        os.mkdir(path)
        outside = storage_scope("elsewhere")
        os.mkdir(outside)
        os.symlink(outside, os.path.join(path, "journals"))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(outside) == []

    def test_discovery_rejection_modifies_no_artifacts(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.12: отказ не удаляет/не переименовывает/не
        # изменяет существующие артефакты.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        outside = storage_scope("elsewhere")
        os.mkdir(outside)
        os.rmdir(os.path.join(path, "snapshots"))
        os.symlink(outside, os.path.join(path, "snapshots"))
        before = _snapshot(path)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)
        assert _snapshot(path) == before

    def test_init_rejection_modifies_no_artifacts(
            self, fake_api, storage_scope):
        # ТЗ R3-B §8.12: отказ инициализации (корень-ссылка) не
        # изменяет артефакты: ссылка и цель сохраняются как есть.
        outside = storage_scope("outside-target")
        os.mkdir(outside)
        with open(os.path.join(outside, "preexisting.txt"), "w") as fh:
            fh.write("keep")
        link = storage_scope("linked-root")
        os.symlink(outside, link)
        before = _snapshot(".")
        with pytest.raises(PathRedirectionError):
            init_storage(link, mode=INITIALIZE_NEW, api=fake_api)
        assert _snapshot(".") == before
        assert os.listdir(outside) == ["preexisting.txt"]


# ---------------------------------------------------------------------------
# Уровень 2: SEAM-ИНЪЕКЦИЯ документированной Windows-семантики тегов
# (платформонезависимо; значения тегов — Windows SDK)
# ---------------------------------------------------------------------------
class TestSeamInjectedReparseTags:
    """Подмена os.lstat возвращает документированную Windows-структуру
    stat-результата reparse-объекта (st_reparse_tag != 0). Проверяет
    ЛОГИКУ ноль-тега (перечень констант НЕ исчерпывающий) и
    Windows-канонические префиксы ntpath."""

    def test_root_is_junction_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.3: корень — junction (IO_REPARSE_TAG_MOUNT_POINT,
        # st_mode S_IFDIR — os.path.isdir прошёл бы, islink НЕ видит).
        _patch_reparse_lstat(monkeypatch, "storage", 
                             IO_REPARSE_TAG_MOUNT_POINT)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(storage_scope(), api=fake_api)
        assert fake_api.sequence() == []

    def test_parent_component_is_junction_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.4: родительский компонент — junction.
        _patch_reparse_lstat(monkeypatch, "j-",
                             IO_REPARSE_TAG_MOUNT_POINT)
        path = storage_scope("j") + "\\storage"
        with pytest.raises(PathRedirectionError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)

    def test_normative_child_is_junction_discovery_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.6: нормативный каталог — junction.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        _patch_reparse_lstat(monkeypatch, "metadata",
                             IO_REPARSE_TAG_MOUNT_POINT)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)

    def test_mount_point_tag_rejected_at_journals_child(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.7: точка монтирования тома — тот же тег
        # IO_REPARSE_TAG_MOUNT_POINT, та же механика детекции.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        _patch_reparse_lstat(monkeypatch, "journals",
                             IO_REPARSE_TAG_MOUNT_POINT)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)

    def test_unexpected_reparse_tag_appexeclink_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.7: НЕОЖИДАННЫЙ reparse-объект (APPEXECLINK):
        # отказ по ЛЮБОМУ ненулевому тегу, не по перечню констант.
        _patch_reparse_lstat(monkeypatch, "storage",
                             IO_REPARSE_TAG_APPEXECLINK)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_unexpected_reparse_tag_cloud_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.7: фильтр-драйверный тег (CLOUD/OneDrive-подобный):
        # документированный перечень stat.IO_REPARSE_TAG_* явно
        # НЕ исчерпывающий — детекция по ноль-тегу.
        _patch_reparse_lstat(monkeypatch, "storage",
                             IO_REPARSE_TAG_CLOUD_1)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_symlink_tag_on_windows_style_prefix_rejected(
            self, fake_api, storage_scope, monkeypatch):
        # Тег SYMLINK (0xA000000C) отклоняется МЕХАНИЗМОМ ТЕГА
        # (st_reparse_tag), а не только веткой stat.S_ISLNK.
        _patch_reparse_lstat(monkeypatch, "storage",
                             IO_REPARSE_TAG_SYMLINK)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_redirection_object_rejected_regardless_of_target(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.8: объект переадресации отклоняется НЕЗАВИСИМО от
        # его цели: детекция выполняется по самому компоненту
        # (os.lstat не проходит reparse-объекты), поэтому путь,
        # РАЗРЕШАЮЩИЙСЯ на другой локальный том, отклоняется ровно так
        # же, как переадресация внутри тома. Цель инъекцией не
        # моделируется — она не участвует в детекции (это и есть
        # fail-closed свойство); реальный другой том — Windows-класс.
        _patch_reparse_lstat(monkeypatch, "j-",
                             IO_REPARSE_TAG_MOUNT_POINT)
        path = storage_scope("j") + "\\storage"
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(path, api=fake_api)
        assert fake_api.sequence() == []

    def test_discovery_does_not_follow_redirected_structure(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.10 (seam-вариант): junction на journals — отказ
        # ДО listdir/isdir/чтения паспорта через переадресацию.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        _patch_reparse_lstat(monkeypatch, "journals",
                             IO_REPARSE_TAG_MOUNT_POINT)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)

    def test_rejection_precedes_ntfs_volume_check(
            self, fake_api, storage_scope, monkeypatch):
        # Порядок from_path (R3-B §6 шапки root.py): граница
        # reparse-объектов ДО NTFS-проверки R2; переадресованный путь
        # не доходит до GetVolumeInformationW.
        _patch_reparse_lstat(monkeypatch, "storage",
                             IO_REPARSE_TAG_MOUNT_POINT)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(storage_scope(), api=fake_api)
        assert fake_api.sequence() == []

    def test_normal_paths_remain_accepted_while_seam_active(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.9: обычные пути принимаются и при активном seam
        # (инъекция срабатывает ТОЛЬКО на помеченном имени).
        _patch_reparse_lstat(monkeypatch, "marker-not-in-path",
                             IO_REPARSE_TAG_MOUNT_POINT)
        path = storage_scope()
        root = init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert root.volume_root == "C:\\"
        discovered = discover_storage(path, api=fake_api)
        assert discovered.storage_root.path == root.path

    def test_clean_multi_component_root_accepted(
            self, fake_api, storage_scope, monkeypatch):
        # Многокомпонентный корень без переадресаций проходит границу.
        _patch_reparse_lstat(monkeypatch, "marker-not-in-path",
                             IO_REPARSE_TAG_MOUNT_POINT)
        path = storage_scope() + "\\deep\\dir"
        root = StorageRoot.from_path(path, api=fake_api)
        assert root.path.endswith("\\deep\\dir")


# ---------------------------------------------------------------------------
# Уровень 2 (unit): контракт хелпера ensure_no_path_redirection
# ---------------------------------------------------------------------------
class TestAuditHelperUnit:
    def test_error_hierarchy_typed(self):
        # Типизированная иерархия (ТЗ R3 §4.1): R3-B класс наследует
        # InvalidPathError → StorageError → PersistenceError.
        assert issubclass(PathRedirectionError, InvalidPathError)
        assert issubclass(PathRedirectionError, PersistenceError)

    def test_missing_components_are_skipped(self, fake_api):
        # Отсутствующий компонент не является переадресацией (его
        # нельзя пройти) — отказ НЕ поднимается (init-сценарий).
        ensure_no_path_redirection("C:\\absent-root\\deep\\dir")

    def test_lstat_oserror_is_path_unavailable(self, monkeypatch):
        # Неопределённость инспекции не маскируется успехом.
        def failing_lstat(path, *args, **kwargs):
            raise PermissionError(13, "simulated denial")

        monkeypatch.setattr(os, "lstat", failing_lstat)
        with pytest.raises(PathUnavailableError):
            ensure_no_path_redirection("C:\\denied\\storage")

    def test_platform_invalid_characters_are_invalid_path(
            self, fake_api):
        # NUL-байт в пути — InvalidPathError (недопустимый путь), не
        # молчаливый успех и не OSError-обмотка. Компонент с NUL не
        # может существовать — ValueError от os.lstat Fail-closed.
        nul_path = "C:\\bad\\comp" + chr(0) + "nant"
        with pytest.raises(InvalidPathError):
            ensure_no_path_redirection(nul_path)

    def test_relative_parts_prefixes_are_audited(
            self, fake_api, storage_scope):
        # Хелпер проверяет префиксы КАЖДОГО подкаталога из
        # relative_parts (накопление тем же os.path.join, которым
        # операции адресуют их на платформе).
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        outside = storage_scope("elsewhere")
        os.mkdir(outside)
        os.rmdir(os.path.join(path, "metadata"))
        os.symlink(outside, os.path.join(path, "metadata"))
        with pytest.raises(PathRedirectionError):
            ensure_no_path_redirection(
                path,
                relative_parts=(("journals",), ("metadata",),
                                ("snapshots",)),
            )

    def test_duplicate_prefixes_inspected_once(
            self, fake_api, storage_scope, monkeypatch):
        # Повторяющиеся префиксы инспектируются ровно один раз
        # (дедупликация сохраняет порядок обхода).
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        inspected = []
        real_lstat = os.lstat

        def counting_lstat(p, *args, **kwargs):
            inspected.append(str(p))
            return real_lstat(p, *args, **kwargs)

        monkeypatch.setattr(os, "lstat", counting_lstat)
        ensure_no_path_redirection(
            path,
            relative_parts=tuple(
                (("journals",), ("journals", "execution_journal"))),
        )
        assert len(inspected) == len(set(inspected))


# ---------------------------------------------------------------------------
# Уровень 1+2: детерминированная симуляция гонки проверка→создание
# (ТЗ R3-B §5 "race or substitution ... to the extent safely testable")
# ---------------------------------------------------------------------------
@_POSIX_GATE
class TestRaceSubstitutionDeterministic:
    """Детерминированная инъекция подмены компонента в окне между
    проверкой и созданием (без времени/сна — подмена выполняется
    обёрткой os.makedirs сразу после создания каталога)."""

    def test_race_substitution_detected_before_manifest_write(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-B §8.11: инициализация не создаёт данные за пределами
        # выбранного корня. Подмена journals на ссылку сразу после её
        # создания обнаруживается ПЕРВОЙ пост-проверкой; паспорт не
        # пишется; цель-ссылка остаётся ПУСТОЙ; артефакты (ссылка)
        # сохраняются как есть — никакой очистки/отката (§6.3).
        path = storage_scope("race-root")
        os.mkdir(path)                      # корень существует и пуст
        outside = storage_scope("race-outside")
        os.mkdir(outside)
        journals_rel = os.path.join(path, "journals")
        real_makedirs = os.makedirs

        def substituting_makedirs(name, *args, **kwargs):
            result = real_makedirs(name, *args, **kwargs)
            if os.path.abspath(name) == os.path.abspath(journals_rel):
                os.rmdir(name)
                os.symlink(outside, name)   # подмена в окне гонки
            return result

        monkeypatch.setattr(os, "makedirs", substituting_makedirs)
        with pytest.raises(PathRedirectionError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # Паспорт НЕ создан за переадресацией.
        assert not os.path.exists(
            os.path.join(path, "storage_format.json"))
        # Данные НЕ созданы за пределами выбранного корня.
        assert os.listdir(outside) == []
        # Подменённый артефакт сохранён как есть (без очистки).
        assert os.path.islink(journals_rel)
        # Корень сохранён как есть.
        assert sorted(os.listdir(path)) == ["journals"]

    def test_substitution_to_existing_name_rejected_as_conflict(
            self, fake_api, storage_scope):
        # Подмена компонента на УЖЕ СУЩЕСТВУЮЩЕЕ имя (в т.ч. ссылка)
        # до создания — отказ конфликтом (семантика create-new
        # os.makedirs); через переадресацию ничего не создаётся.
        path = storage_scope("conflict-root")
        os.mkdir(path)
        outside = storage_scope("conflict-outside")
        os.mkdir(outside)
        os.symlink(outside, os.path.join(path, "journals"))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(outside) == []


# ---------------------------------------------------------------------------
# Уровень 3: РЕАЛЬНЫЙ WINDOWS (маркер windows_integration)
# На среде исполнителя (Linux) — NOT RUN; исполнение — прогон владельца.
# ---------------------------------------------------------------------------
@pytest.mark.windows_integration
@_WINDOWS_GATE
class TestRealWindowsReparseBoundary:
    """Реальные junction/symlink на реальном Windows + локальная NTFS.

    Создание фикстур:
      * junction — cmd /c mklink /J (документированная
        непривилегированная операция; stdlib не умеет создавать
        junction) — см. замечание в шапке файла;
      * symlink — os.symlink(target_is_directory=True); при отсутствии
        привилегии/Developer Mode — SKIP с явной причиной;
      * том — tmp_path хоста; для тестов приёмки том обязан быть NTFS
        (иначе SKIP с явной причиной — NTFS-проверка остаётся в R2).
    """

    def _skip_unless_ntfs_volume(self):
        from durable_persistence.platform.ntfs import ensure_ntfs_volume
        try:
            ensure_ntfs_volume(os.getcwd())
        except Exception as exc:  # noqa: BLE001 — skip, не отказ
            pytest.skip(f"STORAGE_VOLUME_NOT_ALLOWED: {exc}")

    def _make_junction(self, link, target):
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            pytest.skip(
                "JUNCTION_CREATION_UNAVAILABLE: "
                f"{(result.stderr or result.stdout).strip()}")

    def _make_dir_symlink(self, link, target):
        try:
            os.symlink(str(target), str(link), target_is_directory=True)
        except OSError as exc:
            pytest.skip(f"SYMLINK_PRIVILEGE_UNAVAILABLE: {exc}")

    def test_reparse_premise_lstat_tags_and_islink_gap(self, tmp_path):
        # Премиса детекции на реальном Windows: os.lstat возвращает
        # ненулевые st_reparse_tag для junction и symlink;
        # os.path.islink() junction НЕ различает (документированный
        # разрыв — обоснование R3-B); os.path.isdir() ПРОХОДИТ
        # junction (обоснование недостаточности isdir).
        real = tmp_path / "real-dir"
        real.mkdir()
        junction = tmp_path / "junc"
        self._make_junction(junction, real)
        st = os.lstat(str(junction))
        assert st.st_reparse_tag == \
            stat_module.IO_REPARSE_TAG_MOUNT_POINT
        assert os.path.islink(str(junction)) is False
        assert os.path.isdir(str(junction)) is True

        link = tmp_path / "dlink"
        self._make_dir_symlink(link, real)
        st = os.lstat(str(link))
        assert st.st_reparse_tag == stat_module.IO_REPARSE_TAG_SYMLINK
        assert os.path.islink(str(link)) is True

    def test_root_is_junction_rejected(self, fake_api, tmp_path):
        # ТЗ R3-B §8.3: реальный junction в корне хранения.
        real = tmp_path / "real-root"
        real.mkdir()
        junction = tmp_path / "junc-root"
        self._make_junction(junction, real)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(str(junction), api=fake_api)
        with pytest.raises(PathRedirectionError):
            init_storage(str(junction), mode=INITIALIZE_NEW,
                         api=fake_api)
        assert list(real.iterdir()) == []

    def test_parent_component_is_junction_rejected(
            self, fake_api, tmp_path):
        # ТЗ R3-B §8.4: junction в родительском компоненте.
        real = tmp_path / "real-parent"
        real.mkdir()
        junction = tmp_path / "junc-parent"
        self._make_junction(junction, real)
        with pytest.raises(PathRedirectionError):
            init_storage(str(junction / "storage"),
                         mode=INITIALIZE_NEW, api=fake_api)
        assert list(real.iterdir()) == []

    def test_normative_child_is_junction_discovery_rejected(
            self, fake_api, tmp_path):
        # ТЗ R3-B §8.6: junction на месте нормативного каталога.
        self._skip_unless_ntfs_volume()
        store = tmp_path / "store"
        init_storage(str(store), mode=INITIALIZE_NEW, api=fake_api)
        real = tmp_path / "real-child"
        real.mkdir()
        junction = store / "metadata"
        junction.rmdir()
        self._make_junction(junction, real)
        with pytest.raises(PathRedirectionError):
            discover_storage(str(store), api=fake_api)
        assert list(real.iterdir()) == []

    def test_root_is_symlink_rejected(self, fake_api, tmp_path):
        # ТЗ R3-B §8.1: реальный symlink в корне хранения.
        real = tmp_path / "real-root"
        real.mkdir()
        link = tmp_path / "link-root"
        self._make_dir_symlink(link, real)
        with pytest.raises(PathRedirectionError):
            StorageRoot.from_path(str(link), api=fake_api)
        assert list(real.iterdir()) == []

    def test_normative_child_is_symlink_discovery_rejected(
            self, fake_api, tmp_path):
        # ТЗ R3-B §8.5: реальный symlink на месте нормативного каталога.
        self._skip_unless_ntfs_volume()
        store = tmp_path / "store"
        init_storage(str(store), mode=INITIALIZE_NEW, api=fake_api)
        real = tmp_path / "real-child"
        real.mkdir()
        link = store / "snapshots"
        link.rmdir()
        self._make_dir_symlink(link, real)
        with pytest.raises(PathRedirectionError):
            discover_storage(str(store), api=fake_api)

    def test_path_resolving_to_another_volume_rejected(
            self, fake_api, tmp_path):
        # ТЗ R3-B §8.8: junction с целью на ДРУГОМ локальном томе.
        # Объект переадресации отклоняется по самому компоненту — цель
        # в детекции не участвует. Второй локальный том: первый
        # существующий диск, отличный от диска tmp_path; при
        # отсутствии — SKIP с явной причиной.
        other_drive = None
        own_drive = str(tmp_path)[0].upper()
        for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
            if letter == own_drive:
                continue
            if os.path.exists(f"{letter}:\\"):
                other_drive = letter
                break
        if other_drive is None:
            pytest.skip(
                "SECOND_LOCAL_VOLUME_UNAVAILABLE: другой локальный "
                "том не найден — проверка другого тома выполняется "
                "владельцем на конфигурации с двумя томами")
        real = tmp_path / "real-parent"
        real.mkdir()
        junction = tmp_path / "junc-cross"
        # Цель на другом томе; junction может висящим (dangling).
        self._make_junction(
            junction, f"{other_drive}:\\r3b-cross-volume-target")
        with pytest.raises(PathRedirectionError):
            init_storage(str(junction / "storage"),
                         mode=INITIALIZE_NEW, api=fake_api)
        assert list(real.iterdir()) == []

    def test_normal_ntfs_path_accepted(self, fake_api, tmp_path):
        # ТЗ R3-B §8.9: обычный путь на реальной локальной NTFS
        # принимается (полный путь: реальная NTFS-проверка R2 + граница
        # reparse-объектов R3-B).
        self._skip_unless_ntfs_volume()
        store = tmp_path / "clean-store"
        root = init_storage(str(store), mode=INITIALIZE_NEW,
                            api=fake_api)
        assert root.volume_root.startswith(str(tmp_path)[0])
        discovered = discover_storage(str(store), api=fake_api)
        assert discovered.storage_root.path == root.path
