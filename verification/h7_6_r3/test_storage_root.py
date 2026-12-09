# verification/h7_6_r3/test_storage_root.py
# SAMSUNG V4 CORE — H7.6 — R3 — модель StorageRoot (ТЗ R3 §4, §10.1)
#
# Правка R3-A (2026-12-10): добавлен класс
# TestConstructionAndImmutability — прямой конструктор отклоняется
# (создание проверенной модели только через from_path(), внутренний
# механизм подтверждения), модель заморожена после создания.

import ntpath

import pytest

from durable_persistence.platform.errors import PersistenceError
from durable_persistence.platform.ntfs import volume_root_for
from durable_persistence.storage import (
    InvalidPathError,
    PathUnavailableError,
    StorageError,
    StorageRoot,
    UnsupportedVolumeError,
)
from durable_persistence.storage.root import (
    StorageRootConstructionError,
)

pytestmark = pytest.mark.h7_6_r3


class TestValidRoots:
    def test_valid_local_path(self, fake_api, storage_scope):
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        assert root.volume_root == "C:\\"
        assert root.file_system == "NTFS"

    def test_deep_directory_same_volume(self, fake_api, storage_scope):
        path = storage_scope() + "\\deep\\dir"
        root = StorageRoot.from_path(path, api=fake_api)
        assert root.volume_root == "C:\\"
        assert root.path == ntpath.normpath(path)

    def test_forward_slashes_normalized(self, fake_api):
        root = StorageRoot.from_path("C:/storage-x/y", api=fake_api)
        assert root.path == "C:\\storage-x\\y"
        assert root.volume_root == "C:\\"

    def test_drive_letter_case_preserved(self, fake_api):
        root = StorageRoot.from_path("d:/x/y", api=fake_api)
        assert root.volume_root == "d:\\"
        assert root.file_system == "NTFS"

    def test_path_stored_normalized_verbatim(self, fake_api,
                                             storage_scope):
        raw = storage_scope() + "\\a\\b\\"
        root = StorageRoot.from_path(raw, api=fake_api)
        assert root.path == ntpath.normpath(raw)
        # никакие компоненты не добавлены из окружения: normpath
        # исходной строки и результат совпадают байт-в-байт.

    def test_nonexistent_but_valid_path_accepted_by_model(
            self, fake_api, storage_scope):
        # Модель представляет проверенный ПУТЬ; существование корня
        # проверяют операции (init/discovery) — здесь только
        # контракт модели.
        root = StorageRoot.from_path(storage_scope("absent"),
                                     api=fake_api)
        assert root.volume_root == "C:\\"

    def test_model_has_no_trading_surface(self, fake_api, storage_scope):
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        assert not hasattr(root, "order")
        assert not hasattr(root, "execute")
        assert not hasattr(root, "submit")


class TestInvalidPaths:
    @pytest.mark.parametrize("bad", [None, 42, b"C:\\x", [], "", "   "])
    def test_wrong_type_or_empty(self, fake_api, bad):
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path(bad, api=fake_api)

    @pytest.mark.parametrize("bad", [
        "/unix/style/path",
        "relative\\no\\drive",
        ".",
        "..",
        "\\storage",
    ])
    def test_no_explicit_drive(self, fake_api, bad):
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path(bad, api=fake_api)

    def test_unc_network_path_rejected(self, fake_api):
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path("\\\\server\\share\\dir",
                                  api=fake_api)

    @pytest.mark.parametrize("bad", [
        "\\\\?\\C:\\storage",
        "//?/C:/storage",
        "\\\\.\\C:\\storage",
    ])
    def test_extended_and_device_paths_rejected(self, fake_api, bad):
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path(bad, api=fake_api)

    @pytest.mark.parametrize("bad", ["1:/x", "Ц:\\дир", "12:/x"])
    def test_drive_letter_must_be_single_ascii(self, fake_api, bad):
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path(bad, api=fake_api)

    def test_drive_relative_form_rejected_for_storage_root(
            self, fake_api):
        # Уточнение R3 (документировано в root.py): разрешение
        # "C:storage" зависит от текущего каталога диска — для
        # идентичности хранилища запрещено. Контракт R2 при этом
        # не меняется: volume_root_for по-прежнему возвращает
        # корень тома для drive-relative формы.
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path("C:storage", api=fake_api)
        assert volume_root_for("C:storage") == "C:\\"

    def test_mode_of_failure_preserves_cause(self, fake_api):
        with pytest.raises(InvalidPathError) as excinfo:
            StorageRoot.from_path("/unix/style/path", api=fake_api)
        assert excinfo.value.__cause__ is not None


class TestVolumeChecks:
    def test_non_ntfs_volume_rejected(self, fake_api, storage_scope):
        fake_api.fs_name = "FAT32"
        with pytest.raises(UnsupportedVolumeError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_exfat_volume_rejected(self, fake_api, storage_scope):
        fake_api.fs_name = "exFAT"
        with pytest.raises(UnsupportedVolumeError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_volume_api_failure_mapped(self, fake_api, storage_scope):
        fake_api.queue_failure("get_volume_information_w", 21)
        with pytest.raises(PathUnavailableError):
            StorageRoot.from_path(storage_scope(), api=fake_api)

    def test_ntfs_checked_through_r2_exactly_once(
            self, fake_api, storage_scope):
        # Проверка тома выполняется ТОЛЬКО через R2
        # (ensure_ntfs_volume) и ровно один раз: обход R2
        # (альтернативный вызов GetVolumeInformation) отсутствует.
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        assert fake_api.sequence() == ["get_volume_information_w"]
        assert fake_api.calls_of("get_volume_information_w")[
            0][1]["volume_root"] == root.volume_root


class TestNoImplicitCwdSelection:
    def test_same_string_same_model_under_different_cwd(
            self, fake_api, tmp_path, monkeypatch):
        raw = "C:\\storage-cwd-check"
        monkeypatch.chdir(tmp_path)
        first = StorageRoot.from_path(raw, api=fake_api)
        other = tmp_path / "other"
        other.mkdir()
        monkeypatch.chdir(other)
        second = StorageRoot.from_path(raw, api=fake_api)
        assert first.path == second.path
        assert first.volume_root == second.volume_root
        assert first.file_system == second.file_system

    def test_relative_input_never_accepted(self, fake_api):
        # Класс форм без диска уже отклоняется; никакое значение
        # относительного пути не может стать корнем хранилища.
        with pytest.raises(InvalidPathError):
            StorageRoot.from_path("storage-dir", api=fake_api)


class TestConstructionAndImmutability:
    """Правка R3-A: конструктор с внутренним подтверждением +
    иммутабельность модели после создания."""

    def test_direct_constructor_rejected(self, fake_api):
        # Прямой конструктор НЕ создаёт непроверенную модель:
        # fail-closed отказ; при этом ни одного обращения к R2 API
        # не происходит (обход проверки тома невозможен).
        with pytest.raises(StorageRootConstructionError):
            StorageRoot("C:\\storage-direct", "C:\\", "NTFS")
        assert fake_api.sequence() == []

    def test_direct_constructor_rejected_with_kwargs(self, fake_api):
        with pytest.raises(StorageRootConstructionError):
            StorageRoot(path="C:\\storage-direct",
                        volume_root="C:\\",
                        file_system="NTFS")
        assert fake_api.sequence() == []

    def test_construction_error_is_typed_storage_error(self):
        # Типизированная иерархия (ТЗ R3 §4.1): новый класс наследует
        # StorageError (слой R3) и базовый класс persistence-слоя H7.6;
        # защищённая поверхность R2 не изменяется.
        assert issubclass(StorageRootConstructionError, StorageError)
        assert issubclass(StorageRootConstructionError,
                          PersistenceError)

    def test_from_path_continues_to_build_verified_model(
            self, fake_api, storage_scope):
        # Единственный публичный вход продолжает работать: полная
        # проверка пути и тома через R2, затем корректная модель.
        raw = storage_scope()
        root = StorageRoot.from_path(raw, api=fake_api)
        assert isinstance(root, StorageRoot)
        assert root.path == ntpath.normpath(raw)
        assert root.volume_root == "C:\\"
        assert root.file_system == "NTFS"
        assert fake_api.sequence() == ["get_volume_information_w"]

    @pytest.mark.parametrize("attr", [
        "path", "volume_root", "file_system",
    ])
    def test_public_attributes_immutable(self, fake_api,
                                         storage_scope, attr):
        # Публичные атрибуты заморожены: setattr и delattr невозможны.
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        with pytest.raises(AttributeError):
            setattr(root, attr, "tampered")
        with pytest.raises(AttributeError):
            delattr(root, attr)

    @pytest.mark.parametrize("attr", [
        "_path", "_volume_root", "_file_system",
    ])
    def test_internal_attributes_immutable(self, fake_api,
                                           storage_scope, attr):
        # Внутренние слоты также заморожены: setattr/delattr невозможны
        # (иммутабельность не ограничивается публичными свойствами).
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        with pytest.raises(AttributeError):
            setattr(root, attr, "tampered")
        with pytest.raises(AttributeError):
            delattr(root, attr)

    def test_values_unchanged_after_mutation_attempts(
            self, fake_api, storage_scope):
        # После неудачных попыток изменения значения остаются ровно
        # теми, что зафиксированы при построении.
        raw = storage_scope()
        root = StorageRoot.from_path(raw, api=fake_api)
        for attr in ("path", "volume_root", "file_system",
                     "_path", "_volume_root", "_file_system"):
            with pytest.raises(AttributeError):
                setattr(root, attr, "tampered")
            with pytest.raises(AttributeError):
                delattr(root, attr)
        assert root.path == ntpath.normpath(raw)
        assert root.volume_root == "C:\\"
        assert root.file_system == "NTFS"

    def test_new_attributes_not_allowed(self, fake_api, storage_scope):
        # __slots__ + заморозка: новый атрибут добавить нельзя.
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        with pytest.raises(AttributeError):
            root.any_new_attribute = "tampered"

    def test_mutation_failure_does_not_call_filesystem(
            self, fake_api, storage_scope):
        # Попытка мутации — чисто объектный отказ AttributeError;
        # никаких обращений к файловой системе/R2 сверх построения.
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        assert fake_api.sequence() == ["get_volume_information_w"]
        with pytest.raises(AttributeError):
            root.path = "D:\\other"
        assert fake_api.sequence() == ["get_volume_information_w"]

    def test_existing_public_surface_intact(self, fake_api,
                                            storage_scope):
        # Существующий публичный контракт не изменён: чтение атрибутов,
        # repr и отсутствие торговых поверхностей — как прежде.
        root = StorageRoot.from_path(storage_scope(), api=fake_api)
        assert repr(root).startswith("StorageRoot(path=")
        assert not hasattr(root, "order")
        assert not hasattr(root, "execute")
        assert not hasattr(root, "submit")
