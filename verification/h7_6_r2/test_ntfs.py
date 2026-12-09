# verification/h7_6_r2/test_ntfs.py
# SAMSUNG V4 CORE — H7.6 — R2 — T-W6: ПРОВЕРКА NTFS
# (GetVolumeInformation; документ 3 §4; ТЗ R2 §6)
#
# Проверки (детерминированные, seam GetVolumeInformation):
#   * NTFS → допуск;
#   * не-NTFS (FAT32/exFAT/ReFS/сетевые имена) → fail-closed StorageIOError;
#   * ошибка API → fail-closed StorageIOError;
#   * определение корня тома (drive-компонент);
#   * путь без тома → fail-closed;
#   * extended-length \\\?\-пути → fail-closed;
#   * production-порт на не-Windows хосте → fail-closed;
#   * РЕАЛЬНЫЙ GetVolumeInformation на Windows (windows_integration).
#
# ГРАНИЦА R2: полный init_storage — этап R3; здесь проверяется
# платформенная функция NTFS-контроля (T-W6 R2-обязанность).

import pytest

from durable_persistence.platform.errors import StorageIOError
from durable_persistence.platform.ntfs import (
    ensure_ntfs_volume,
    get_volume_file_system,
    volume_root_for,
)

pytestmark = pytest.mark.h7_6_r2

WIN_DIR = "C:\\storage\\segments"


class TestTW6NonNtfs:
    @pytest.mark.parametrize("fs_name", ["FAT32", "exFAT", "ReFS",
                                         "CDFS", "FAT", "NTFS-x"])
    def test_non_ntfs_is_refused(self, fake_api, fs_name):
        fake_api.fs_name = fs_name
        with pytest.raises(StorageIOError) as excinfo:
            ensure_ntfs_volume(WIN_DIR, api=fake_api)
        assert excinfo.value.step == "ntfs_check"
        assert fs_name in str(excinfo.value)

    def test_ntfs_is_allowed_exact(self, fake_api):
        fake_api.fs_name = "NTFS"
        assert ensure_ntfs_volume(WIN_DIR, api=fake_api) == "NTFS"
        assert fake_api.calls_of("get_volume_information_w")[0][1][
            "volume_root"] == "C:\\"

    def test_ntfs_case_insensitive_comparison(self, fake_api):
        # Сравнение имени ФС без учёта регистра (API-возвращаемая форма).
        fake_api.fs_name = "ntfs"
        assert ensure_ntfs_volume(WIN_DIR, api=fake_api) == "NTFS"

    def test_api_error_is_fail_closed(self, fake_api):
        fake_api.queue_failure("get_volume_information_w", 3)
        with pytest.raises(StorageIOError) as excinfo:
            ensure_ntfs_volume(WIN_DIR, api=fake_api)
        assert excinfo.value.win32_code == 3
        assert excinfo.value.api_name == "GetVolumeInformationW"

    def test_get_volume_file_system_returns_raw_name(self, fake_api):
        fake_api.fs_name = "FAT32"
        assert get_volume_file_system(WIN_DIR, api=fake_api) == "FAT32"


class TestVolumeRootResolution:
    def test_drive_component_resolved(self, fake_api):
        assert volume_root_for("C:\\storage") == "C:\\"
        assert volume_root_for("C:\\storage\\deep\\dir") == "C:\\"
        # Регистр диска сохраняется как в пути (API Windows
        # регистронезависим; скрытых трансформаций нет).
        assert volume_root_for("d:/x/y") == "d:\\"

    def test_relative_windows_path_resolves_via_current_drive_semantics(
            self, fake_api):
        # ntpath.abspath разрешает относительный путь относительно
        # текущего диска семантики Windows; для строки с диском
        # результат детерминирован.
        assert volume_root_for("C:storage") == "C:\\"

    def test_no_drive_is_fail_closed(self, fake_api):
        with pytest.raises(StorageIOError):
            volume_root_for("/unix/style/path")
        with pytest.raises(StorageIOError):
            volume_root_for("relative\\no\\drive")

    def test_extended_length_path_is_fail_closed(self, fake_api):
        with pytest.raises(StorageIOError):
            volume_root_for("\\\\?\\C:\\storage")

    def test_non_string_directory_is_fail_closed(self, fake_api):
        with pytest.raises(StorageIOError):
            volume_root_for(None)
        with pytest.raises(StorageIOError):
            volume_root_for("")


class TestPlatformGuard:
    def test_production_port_refuses_non_windows_host(self):
        # На не-Windows хосте production-адаптер fail-closed (без
        # скрытого fallback). На Windows этот тест проходит как
        # успешное создание адаптера (os.name == "nt").
        import os
        from durable_persistence.platform.windows_api import (
            WindowsKernel32Api,
        )
        if os.name == "nt":
            api = WindowsKernel32Api()
            assert api is not None
        else:
            with pytest.raises(StorageIOError) as excinfo:
                WindowsKernel32Api()
            assert excinfo.value.step == "platform_guard"

    def test_no_heuristic_substitution_documented(self):
        # ТЗ R2 §6: проверка НЕ подменяется эвристикой. AST-скан кода
        # ntfs-модуля: никакой эвристической логики не существует.
        import ast
        import inspect
        from durable_persistence.platform import ntfs
        tree = ast.parse(inspect.getsource(ntfs))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                names.add(node.attr)
            elif isinstance(node, ast.Name):
                names.add(node.id)
        heuristic_markers = {"splitext", "getsize", "stat", "st_size",
                             "endswith", "getfreebytes", "disk_usage"}
        assert not (names & heuristic_markers)
        # Имя ФС сравнивается только с NTFS-множеством.
        assert "_ALLOWED_FILE_SYSTEMS" in names


@pytest.mark.windows_integration
class TestRealWindowsVolume:
    def test_real_get_volume_information_repo_drive(self, real_windows_api):
        """РЕАЛЬНЫЙ API: имя ФС тома репозитория возвращается.

        Нормативное требование NTFS проверяется ensure_ntfs_volume на
        томе временного каталога (целевая машина — Windows + NTFS,
        OD-H76-8).
        """
        import tempfile
        directory = tempfile.mkdtemp()
        fs_name = get_volume_file_system(directory, api=real_windows_api)
        assert isinstance(fs_name, str) and fs_name

    def test_real_ensure_ntfs_on_repo_volume(self, real_windows_api):
        import tempfile
        directory = tempfile.mkdtemp()
        # Целевая конфигурация H7.6 — Windows + локальная NTFS;
        # на NTFS-томе проверка проходит, на не-NTFS — fail-closed
        # (что и требуется контрактом).
        normalized = ensure_ntfs_volume(directory, api=real_windows_api)
        assert normalized == "NTFS"
