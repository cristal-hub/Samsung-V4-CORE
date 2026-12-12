# verification/h7_6_r3/test_initialization.py
# SAMSUNG V4 CORE — H7.6 — R3 — явная инициализация INITIALIZE_NEW
# (ТЗ R3 §6, §10.3)

import hashlib
import os

import pytest

from durable_persistence.platform.windows_api import CREATE_NEW
from durable_persistence.storage import (
    INITIALIZE_NEW,
    AlreadyInitializedError,
    ArtifactConflictError,
    MANIFEST_FILENAME,
    OperationModeError,
    PathUnavailableError,
    StorageRoot,
    UnsupportedVolumeError,
    ManifestWriteError,
    discover_storage,
    init_storage,
)

pytestmark = pytest.mark.h7_6_r3


def _tree_state(root):
    """Полное состояние дерева: {относительный путь: sha256} +
    список записей каждого каталога (детерминированная сводка).
    Отсутствующий корень — жёсткая ошибка (никаких пустых
    сравнений)."""
    os.listdir(root)  # fail loudly, если корень отсутствует
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        rel = os.path.relpath(dirpath, root)
        state[rel] = sorted(dirnames), sorted(filenames)
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            with open(full, "rb") as handle:
                state[os.path.join(rel, fn)] = (
                    hashlib.sha256(handle.read()).hexdigest(),)
    return state


class TestSuccessfulInit:
    def test_explicit_initialize_new_creates_normative_layout(
            self, fake_api, storage_scope):
        path = storage_scope()
        root = init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert isinstance(root, StorageRoot)
        assert sorted(os.listdir(path)) == [
            "acks", "journals", "metadata", "snapshots",
            MANIFEST_FILENAME]
        assert sorted(os.listdir(os.path.join(path, "journals"))) == [
            "audit_journal", "execution_journal", "position_journal"]
        for journal in ("audit_journal", "execution_journal",
                        "position_journal"):
            assert os.listdir(os.path.join(path, "journals",
                                           journal)) == []
        assert os.listdir(os.path.join(path, "metadata")) == []
        # Correction R3-C: ACK-каталог создаётся пустым (никаких
        # ack-файлов при инициализации);
        assert os.listdir(os.path.join(path, "acks")) == []
        assert os.listdir(os.path.join(path, "snapshots")) == []

    def test_no_journal_file_stubs_created(self, fake_api,
                                           storage_scope):
        # ТЗ R3 §3, §9: файлы-заглушки журналов не создаются;
        # R4–R9 не реализуются даже в виде пустых файлов.
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        for dirpath, _dirnames, filenames in os.walk(path):
            for fn in filenames:
                assert fn == MANIFEST_FILENAME, (dirpath, fn)

    def test_manifest_written_via_r2_sequence_exactly_once(
            self, fake_api, storage_scope):
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert fake_api.sequence() == [
            "get_volume_information_w",
            "create_file_w",
            "write_file",
            "flush_file_buffers",
            "close_handle",
        ]
        # паспорт создаётся нормативной последовательностью R2
        # (CREATE_NEW write-once), ровно один раз; точные значения
        # параметров CreateFileW фиксирует набор R2 (test_write_once).
        create = fake_api.calls_of("create_file_w")[0][1]
        assert create["creation_disposition"] == CREATE_NEW
        assert create["share_mode"] == 0
        assert fake_api.create_calls == 1

    def test_discovery_succeeds_immediately_after_init(
            self, fake_api, storage_scope):
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        found = discover_storage(path, api=fake_api)
        assert found.schema_version == 1


class TestExplicitModeRequired:
    def test_mode_is_keyword_only_required(self, fake_api,
                                           storage_scope):
        path = storage_scope()
        with pytest.raises(TypeError):
            init_storage(path, api=fake_api)

    @pytest.mark.parametrize("mode", [
        None, "", "INITIALIZE", "initialize_new", "INITIALIZE_NEW ",
        "AUTO", 42,
    ])
    def test_wrong_mode_refused_before_any_side_effect(
            self, fake_api, storage_scope, mode):
        path = storage_scope()
        with pytest.raises(OperationModeError):
            init_storage(path, mode=mode, api=fake_api)
        assert not os.path.exists(path)
        assert fake_api.calls == []

    def test_mode_check_precedes_path_validation(self, fake_api):
        with pytest.raises(OperationModeError):
            init_storage("/unix/no/drive", mode="WRONG",
                         api=fake_api)


class TestReInitialization:
    def test_second_init_refused_and_store_unchanged(
            self, fake_api, storage_scope):
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        before = _tree_state(path)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert _tree_state(path) == before

    def test_refused_even_if_manifest_looks_valid(
            self, fake_api, storage_scope):
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # паспорт корректен и проверяем discovery — повторная
        # инициализация всё равно запрещена (ТЗ §6.2).
        discover_storage(path, api=fake_api)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)

    def test_preexisting_manifest_only_refused(
            self, fake_api, storage_scope):
        path = storage_scope()
        os.mkdir(path)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(b"{}\n")
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(path) == [MANIFEST_FILENAME]

    def test_create_new_race_refused(self, fake_api, storage_scope):
        # Гонка создателей: имя занялось между проверкой и записью —
        # CREATE_NEW отказ 80 → AlreadyInitializedError.
        path = storage_scope()
        os.mkdir(path)
        fake_api.queue_failure("create_file_w", 80)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # раскладка уже создана и сохраняется как есть (§6.3);
        # паспорта нет; никакого отката (Correction R3-C: acks входит
        # в раскладку):
        assert sorted(os.listdir(path)) == [
            "acks", "journals", "metadata", "snapshots"]
        assert not os.path.exists(os.path.join(path,
                                               MANIFEST_FILENAME))
        assert fake_api.create_calls == 1


class TestConflictRefusal:
    def test_known_artifact_journals_present(self, fake_api,
                                             storage_scope):
        path = storage_scope()
        os.makedirs(os.path.join(path, "journals",
                                 "execution_journal"))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert sorted(os.listdir(path)) == ["journals"]

    def test_unknown_conflicting_file_refused_and_kept(
            self, fake_api, storage_scope):
        path = storage_scope()
        os.mkdir(path)
        stranger = os.path.join(path, "stranger.txt")
        with open(stranger, "wb") as fh:
            fh.write(b"keep me")
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # никаких удалений/переименований/перезаписей:
        assert os.listdir(path) == ["stranger.txt"]
        with open(stranger, "rb") as fh:
            assert fh.read() == b"keep me"

    def test_partial_directory_refused(self, fake_api, storage_scope):
        path = storage_scope()
        os.makedirs(os.path.join(path, "journals",
                                 "position_journal"))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)

    def test_root_is_file_refused(self, fake_api, storage_scope):
        path = storage_scope()
        with open(path, "wb") as fh:
            fh.write(b"a file occupies the root name")
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        with open(path, "rb") as fh:
            assert fh.read() == b"a file occupies the root name"


class TestVolumeRefusal:
    def test_non_ntfs_refused_nothing_created(self, fake_api,
                                              storage_scope):
        path = storage_scope()
        fake_api.fs_name = "FAT32"
        with pytest.raises(UnsupportedVolumeError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert not os.path.exists(path)

    def test_volume_api_failure_nothing_created(self, fake_api,
                                                storage_scope):
        path = storage_scope()
        fake_api.queue_failure("get_volume_information_w", 21)
        with pytest.raises(PathUnavailableError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert not os.path.exists(path)


class TestWriteFailures:
    def test_partial_write_keeps_artifact_and_blocks_reinit(
            self, fake_api, storage_scope):
        path = storage_scope()
        fake_api.queue_failure("write_file", ("partial", 5))
        with pytest.raises(ManifestWriteError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        manifest = os.path.join(path, MANIFEST_FILENAME)
        # частичный файл сохранён как есть (R2: авто-удаление
        # запрещено; R3: никакой очистки — ТЗ §6.3):
        assert os.path.exists(manifest)
        with open(manifest, "rb") as fh:
            assert len(fh.read()) == 5
        # последующая инициализация обнаруживает конфликт и отказывает:
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # автоматического повтора не было:
        assert fake_api.create_calls == 1

    def test_flush_failure_typed_no_retry(self, fake_api,
                                          storage_scope):
        path = storage_scope()
        fake_api.queue_failure("flush_file_buffers", 5)
        with pytest.raises(ManifestWriteError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert fake_api.create_calls == 1
        assert os.path.exists(os.path.join(path, MANIFEST_FILENAME))

    def test_close_failure_typed_no_retry(self, fake_api,
                                          storage_scope):
        path = storage_scope()
        fake_api.queue_failure("close_handle", 6)
        with pytest.raises(ManifestWriteError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert fake_api.create_calls == 1

    def test_layout_failure_keeps_created_directories(
            self, fake_api, storage_scope, monkeypatch):
        # Отказ создания раскладки: частичная инициализация без
        # отката (ТЗ §6.3); последующий вызов откажет по конфликту.
        path = storage_scope()
        real_makedirs = os.makedirs

        def flaky_makedirs(target, *args, **kwargs):
            # Инъекция по целевому каталогу: рекурсивные вызовы
            # os.makedirs для промежуточных компонентов не попадают
            # в условие, счётчик не искажается.
            if target.endswith("position_journal"):
                raise OSError("injected layout failure")
            return real_makedirs(target, *args, **kwargs)

        monkeypatch.setattr(os, "makedirs", flaky_makedirs)
        with pytest.raises(PathUnavailableError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert not os.path.exists(os.path.join(path,
                                               MANIFEST_FILENAME))
        # частично созданная раскладка сохранена (§6.3, без отката):
        # создано только до отказа (journals + execution_journal);
        # metadata/snapshots не созданы, откат не выполнялся:
        assert sorted(os.listdir(path)) == ["journals"]
        assert sorted(os.listdir(os.path.join(
            path, "journals"))) == ["execution_journal"]
        assert os.listdir(os.path.join(
            path, "journals", "execution_journal")) == []
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)


@pytest.mark.windows_integration
@pytest.mark.skipif(os.name != "nt", reason="REAL_WINDOWS_ONLY")
class TestRealWindowsIntegration:
    """Реальные Windows + локальная NTFS — исполнение владельцем."""

    def test_real_windows_init_and_discovery(self, tmp_path):
        root_path = os.path.join(str(tmp_path), "storage")
        root = init_storage(root_path, mode=INITIALIZE_NEW)
        assert root.file_system == "NTFS"
        found = discover_storage(root_path)
        assert found.schema_version == 1
        assert found.storage_root.volume_root.startswith("C:") or \
            found.storage_root.volume_root[0:2].isalpha()
        # Коррекция R7-A: фактический листинг сортируется, ожидание
        # приводится к тому же порядку (независимое от порядка точное
        # сравнение); состав РОВНО пять записей сохранён.
        assert sorted(os.listdir(root_path)) == sorted([
            MANIFEST_FILENAME, "acks", "journals", "metadata",
            "snapshots"])
