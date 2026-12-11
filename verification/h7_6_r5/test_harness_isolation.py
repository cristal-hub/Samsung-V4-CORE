# verification/h7_6_r5/test_harness_isolation.py
# SAMSUNG V4 CORE — H7.6 — R5 — АДРЕСНЫЕ ТЕСТЫ ИЗОЛЯЦИИ HARNESS
# (H76-TEST-HARNESS-CORRECTION-01 §5; прецедент R3/R4)
#
# НАЗНАЧЕНИЕ: подтвердить исправление Windows-изоляции фикстуры
# storage_scope и вложенных фабрик make_storage/make_cycle (conftest
# R5) и сохранение POSIX-модели Windows-стиль путей. Тесты проверяют
# РЕАЛЬНОЕ физическое расположение файлов (os.listdir/lstat/чтение),
# а не только сравнение строк путей:
#   1. корень хранилища физически внутри tmp_path теста (обе
#      платформы, каждая в своей модели);
#   2. два контекста не получают один и тот же физический каталог;
#   3. повторная инициализация нового контекста не встречает
#      артефакты предыдущего (прежний дефект Windows: общий
#      каталог C:\r5-storage-N между тестами и запусками);
#   4. на Windows корень — корректный абсолютный Windows-путь
#      (явный ASCII-диск + явный корень тома);
#   5. StorageRoot.volume_root соответствует диску пути (на Windows —
#      фактическому диску изолированной области tmp_path);
#   6. на POSIX модель Windows-стиль путей сохранена без изменений;
#      вложенные фабрики (make_storage/make_cycle) наследуют ту же
#      физическую изоляцию;
#   7. переадресация (реальный POSIX-symlink) по-прежнему
#      обнаруживается через модель путей harness — изоляция не
#      маскирует reparse-границу; на Windows компоненты корня
#      физически чисты (lstat: не ссылка, нулевой reparse-тег);
#   8. ошибка инициализации не обходится удалением/очисткой
#      существующих артефактов (снимок дерева до/после).
#
# Проверки 4/5-Windows/7-Windows исполняются ТОЛЬКО на Windows
# (явная причина WINDOWS_ONLY); на среде исполнителя (Linux) они NOT
# RUN и НЕ являются Windows-приёмкой. Граница маркировки: это
# harness-тесты фикстур conftest (маркер этапа h7_6_r5), а не
# windows_integration (реальный kernel32 не задействован).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import ntpath
import os
import stat as stat_module

import pytest

from durable_persistence.storage import (
    INITIALIZE_NEW,
    AlreadyInitializedError,
    init_storage,
)
from durable_persistence.storage.errors import PathRedirectionError

pytestmark = pytest.mark.h7_6_r5

_WINDOWS = os.name == "nt"
_POSIX = os.name == "posix"

_WINDOWS_ONLY = pytest.mark.skipif(
    not _WINDOWS,
    reason="WINDOWS_ONLY: физическая изоляция АБСОЛЮТНЫХ путей "
           "проверяется на реальном Windows; на среде исполнителя "
           "(Linux) NOT RUN и не является Windows-приёмкой",
)
_POSIX_ONLY = pytest.mark.skipif(
    not _POSIX,
    reason="POSIX_ONLY: Windows-стиль строки — относительные имена "
           "POSIX; проверяется на среде исполнителя (Linux)",
)


def _physical_root(tmp_path, root_string):
    """Физический каталог корня хранилища внутри tmp_path.

    Единая формула для обеих платформ: на POSIX корень — ОДНО имя
    ("C:\\r5-storage-1": '\\' — обычный символ имени); на Windows —
    последний компонент абсолютного пути "<tmp_path>\\r5-storage-1".
    os.path.basename возвращает ровно его на обеих платформах.
    """
    return os.path.join(str(tmp_path), os.path.basename(root_string))


def _tree_state(root_dir):
    """Снимок физического дерева каталога: относительный путь →
    'dir' | содержимое файла. Для проверки отсутствия очистки."""
    state = {}
    for base, dirs, files in os.walk(root_dir):
        dirs.sort()
        rel = os.path.relpath(base, root_dir)
        if rel != ".":
            state[rel] = "dir"
        for name in sorted(files):
            full = os.path.join(base, name)
            with open(full, "rb") as handle:
                state[os.path.join(rel, name)] = handle.read()
    return state


class TestPhysicalIsolation:
    def test_root_is_physically_inside_test_tmp_area(
            self, fake_api, storage_scope, tmp_path):
        # §5.1 (обе платформы): manifest хранилища физически
        # находится внутри tmp_path данного теста — проверяется
        # РЕАЛЬНОЕ расположение файлов, а не сравнение строк.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        physical = _physical_root(tmp_path, path)
        assert os.path.isdir(physical)
        assert os.path.isfile(
            os.path.join(physical, "storage_format.json"))
        assert os.path.abspath(physical).startswith(str(tmp_path))

    def test_nested_factories_inherit_physical_isolation(
            self, make_cycle, tmp_path):
        # §5.1/§5.6: вложенные фабрики make_storage/make_cycle
        # наследуют ту же физическую изоляцию: корень цикла — внутри
        # tmp_path теста; manifest и каталоги раскладки существуют
        # физически.
        cycle = make_cycle()
        physical = _physical_root(tmp_path, cycle.root_path)
        assert os.path.isdir(physical)
        assert os.path.isfile(
            os.path.join(physical, "storage_format.json"))
        assert os.path.isdir(os.path.join(physical, "journals"))
        assert os.path.abspath(physical).startswith(str(tmp_path))

    def test_two_contexts_get_distinct_physical_roots(
            self, make_storage, tmp_path):
        # §5.2: два контекста одного теста не получают один и тот же
        # физический каталог; оба хранилища инициализируются без
        # конфликта, manifest'ы лежат в разных физических каталогах.
        first = make_storage("ctx")
        second = make_storage("ctx")
        assert first.path != second.path
        phys_first = _physical_root(tmp_path, first.path)
        phys_second = _physical_root(tmp_path, second.path)
        assert phys_first != phys_second
        assert os.path.isfile(
            os.path.join(phys_first, "storage_format.json"))
        assert os.path.isfile(
            os.path.join(phys_second, "storage_format.json"))

    def test_reinit_in_new_context_does_not_meet_old_artifacts(
            self, fake_api, storage_scope, tmp_path):
        # §5.3: прежний дефект Windows — повторное использование того
        # же физического каталога (C:\r5-storage-1) между тестами и
        # запусками давало AlreadyInitializedError на артефактах
        # ПРЕЖНЕГО прогона. Исправленная стратегия: тот же name в
        # том же тесте даёт НОВЫЙ физический каталог — повторная
        # инициализация успешна и артефакты предыдущего контекста
        # не встречаются.
        first = storage_scope()
        init_storage(first, mode=INITIALIZE_NEW, api=fake_api)
        second = storage_scope()  # тот же name, следующий counter
        init_storage(second, mode=INITIALIZE_NEW, api=fake_api)
        phys_first = _physical_root(tmp_path, first)
        phys_second = _physical_root(tmp_path, second)
        assert phys_first != phys_second
        assert os.path.isfile(
            os.path.join(phys_second, "storage_format.json"))

    @_WINDOWS_ONLY
    def test_windows_root_is_absolute_with_drive_root(
            self, make_storage):
        # §5.4 (Windows): корень остаётся корректным абсолютным
        # Windows-путём: явный ASCII-диск, явный корень тома.
        root = make_storage()
        drive, tail = ntpath.splitdrive(root.path)
        assert len(drive) == 2 and drive[1] == ":"
        assert drive[0].isascii() and drive[0].isalpha()
        assert tail.startswith("\\")
        assert ntpath.isabs(root.path)
        assert root.path.startswith(drive + "\\")

    def test_storage_root_volume_root_matches_path_drive(
            self, make_storage, tmp_path):
        # §5.5: volume_root — диск пути (лексический контракт
        # StorageRoot сохранён); на Windows диск пути совпадает с
        # ФАКТИЧЕСКИМ диском изолированной области tmp_path.
        root = make_storage()
        assert root.volume_root == \
            ntpath.splitdrive(root.path)[0] + "\\"
        if _WINDOWS:
            assert ntpath.splitdrive(root.path)[0] == \
                os.path.splitdrive(str(tmp_path))[0]

    @_POSIX_ONLY
    def test_posix_windows_style_name_model_preserved(
            self, make_storage, tmp_path):
        # §5.6 (POSIX): Windows-стиль строки остаются Windows-стиль
        # ИМЕНАМИ, разрешаемыми внутри tmp_path; существующая модель
        # fault-injection seam сохранена без изменений (без
        # трансляции разделителей и без подмены путей).
        root = make_storage()
        assert root.path.startswith("C:\\")
        assert "/" not in root.path
        assert os.path.isdir(os.path.join(str(tmp_path), root.path))

    @_POSIX_ONLY
    def test_symlink_redirection_still_detected_through_harness(
            self, fake_api, storage_scope, tmp_path):
        # §5.7 (POSIX): переадресация обнаруживается через модель
        # путей harness: реальный symlink на месте корня хранилища
        # отклоняется R3-B (PathRedirectionError) — изоляция не
        # маскирует reparse-границу и не подменяет проверяемый путь;
        # цель переадресации не получает артефактов.
        path = storage_scope()
        target = tmp_path / "redirection-target"
        target.mkdir()
        os.symlink(str(target), os.path.join(str(tmp_path), path))
        with pytest.raises(PathRedirectionError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert list(target.iterdir()) == []

    @_WINDOWS_ONLY
    def test_windows_root_components_have_no_reparse_tags(
            self, make_storage, tmp_path):
        # §5.7 (Windows): компоненты физического корня — обычные
        # объекты (os.lstat: не ссылка, нулевой st_reparse_tag):
        # изолированная область не создаёт переадресаций, и
        # reparse/junction-тесты проверяют именно переадресацию, а не
        # случайное совпадение имён.
        root = make_storage()
        physical = _physical_root(tmp_path, root.path)
        current = str(tmp_path)
        for name in os.path.relpath(physical, current).split(os.sep):
            current = os.path.join(current, name)
            st = os.lstat(current)
            assert not stat_module.S_ISLNK(st.st_mode), current
            assert getattr(st, "st_reparse_tag", 0) == 0, current

    def test_init_error_does_not_clean_existing_artifacts(
            self, fake_api, storage_scope, tmp_path):
        # §5.8: ошибка инициализации не обходится удалением или
        # очисткой существующих артефактов: повторный INITIALIZE_NEW
        # по тому же корню отклоняется, дерево хранилища до/после —
        # байт-в-байт идентично, manifest сохранён.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        physical = _physical_root(tmp_path, path)
        before = _tree_state(physical)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert _tree_state(physical) == before
        assert os.path.isfile(
            os.path.join(physical, "storage_format.json"))
