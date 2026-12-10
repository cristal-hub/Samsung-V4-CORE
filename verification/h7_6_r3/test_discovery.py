# verification/h7_6_r3/test_discovery.py
# SAMSUNG V4 CORE — H7.6 — R3 — обнаружение существующего хранилища
# (ТЗ R3 §7, §10.4)

import hashlib
import json
import os

import pytest

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
)
from durable_persistence.storage import (
    INITIALIZE_NEW,
    AlreadyInitializedError,
    ArtifactConflictError,
    MANIFEST_FILENAME,
    PathUnavailableError,
    StorageFormatInvalidError,
    StorageFormatMissingError,
    StorageRootNotFoundError,
    StructureInvalidError,
    UnsupportedVolumeError,
    FormatVersionUnsupportedError,
    ContentHashMismatchError,
    discover_storage,
    init_storage,
)
from durable_persistence.storage.format_manifest import (
    STORAGE_SCHEMA_VERSION_KEY,
    canonical_manifest_bytes,
)

pytestmark = pytest.mark.h7_6_r3


def _prepare_store(fake_api, storage_scope):
    path = storage_scope()
    init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
    return path


def _tree_state(root):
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


def _read_manifest(path):
    with open(os.path.join(path, MANIFEST_FILENAME), "rb") as fh:
        return fh.read()


class TestSuccessfulDiscovery:
    def test_valid_store_discovered(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        found = discover_storage(path, api=fake_api)
        assert found.schema_version == 1
        assert found.storage_root.volume_root == "C:\\"
        assert found.storage_root.file_system == "NTFS"
        assert found.manifest[STORAGE_SCHEMA_VERSION_KEY] == 1
        # manifest — копия; мутация копии не влияет на хранилище:
        found.manifest["injected"] = True
        with open(os.path.join(path, MANIFEST_FILENAME), "rb") as fh:
            raw = fh.read()
        assert b"injected" not in raw

    def test_created_at_matches_manifest(self, fake_api,
                                         storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        found = discover_storage(path, api=fake_api)
        document = json.loads(
            _read_manifest(path).decode("utf-8"))
        assert found.storage_created_at_utc == \
            document["storage_created_at_utc"]

    def test_forward_slash_input_normalized(self, fake_api,
                                            storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        posix_style = path.replace("\\", "/")
        found = discover_storage(posix_style, api=fake_api)
        assert found.schema_version == 1

    def test_no_side_effects_byte_identical_state(
            self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        before = _tree_state(path)
        # защитный якорь: состояние непусто и соответствует раскладке
        # (Correction R3-C: acks входит в обязательную раскладку)
        assert before["."] == (
            ["acks", "journals", "metadata", "snapshots"],
            [MANIFEST_FILENAME])
        calls_after_init = fake_api.sequence()
        discover_storage(path, api=fake_api)
        assert _tree_state(path) == before
        # discovery добавляет только том-проверку; операций записи нет:
        assert fake_api.sequence()[len(calls_after_init):] == [
            "get_volume_information_w"]

    def test_no_side_effects_on_failure(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(b"corrupted")
        before = _tree_state(path)
        assert before["."][1] == [MANIFEST_FILENAME]
        with pytest.raises(StorageFormatInvalidError):
            discover_storage(path, api=fake_api)
        assert _tree_state(path) == before


class TestMissingPassport:
    def test_empty_directory_refused_no_auto_init(
            self, fake_api, storage_scope):
        path = storage_scope()
        os.mkdir(path)
        with pytest.raises(StorageFormatMissingError):
            discover_storage(path, api=fake_api)
        assert os.listdir(path) == []
        assert fake_api.create_calls == 0

    def test_layout_without_manifest_refused(self, fake_api,
                                             storage_scope):
        path = storage_scope()
        os.makedirs(os.path.join(path, "journals",
                                 "execution_journal"))
        os.makedirs(os.path.join(path, "metadata"))
        os.makedirs(os.path.join(path, "snapshots"))
        with pytest.raises(StorageFormatMissingError):
            discover_storage(path, api=fake_api)

    def test_root_absent_refused(self, fake_api, storage_scope):
        with pytest.raises(StorageRootNotFoundError):
            discover_storage(storage_scope("absent"), api=fake_api)

    def test_root_is_file_refused(self, fake_api, storage_scope):
        path = storage_scope()
        with open(path, "wb") as fh:
            fh.write(b"x")
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)


class TestCorruptedPassport:
    def test_garbage_bytes_refused(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(b"\x00\x01\x02 not json")
        with pytest.raises(StorageFormatInvalidError):
            discover_storage(path, api=fake_api)

    def test_empty_manifest_file_refused(self, fake_api,
                                         storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(b"")
        with pytest.raises(StorageFormatInvalidError):
            discover_storage(path, api=fake_api)

    def test_tampered_content_refused(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        raw = _read_manifest(path)
        document = json.loads(raw.decode("utf-8"))
        document["storage_created_at_utc"] = "2026-12-10T00:00:00Z"
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write((json.dumps(document)
                      + "\n").encode("utf-8"))
        with pytest.raises(ContentHashMismatchError):
            discover_storage(path, api=fake_api)

    def test_unknown_version_refused(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        document = json.loads(
            _read_manifest(path).decode("utf-8"))
        document[STORAGE_SCHEMA_VERSION_KEY] = 2
        document = stamp_document(document)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(canonical_manifest_bytes(document))
        with pytest.raises(FormatVersionUnsupportedError):
            discover_storage(path, api=fake_api)

    def test_wrong_schema_values_refused(self, fake_api,
                                         storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        document = json.loads(
            _read_manifest(path).decode("utf-8"))
        document["stamp_algorithm"] = "unknown-algorithm"
        document = stamp_document(document)
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(canonical_manifest_bytes(document))
        with pytest.raises(StorageFormatInvalidError):
            discover_storage(path, api=fake_api)

    def test_discovery_does_not_repair(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        corrupted = b"corrupted bytes stay as they are"
        with open(os.path.join(path, MANIFEST_FILENAME), "wb") as fh:
            fh.write(corrupted)
        with pytest.raises(StorageFormatInvalidError):
            discover_storage(path, api=fake_api)
        assert _read_manifest(path) == corrupted


class TestStructureFailures:
    def test_partial_initialization_missing_metadata(
            self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        os.rmdir(os.path.join(path, "metadata"))
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)

    def test_missing_journal_directory_refused(
            self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        os.rmdir(os.path.join(path, "journals", "audit_journal"))
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)

    def test_unknown_root_artifact_refused_and_kept(
            self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        stranger = os.path.join(path, "unknown-artifact.bin")
        with open(stranger, "wb") as fh:
            fh.write(b"unknown")
        with pytest.raises(ArtifactConflictError):
            discover_storage(path, api=fake_api)
        assert os.path.exists(stranger)

    def test_unknown_journal_entry_refused(self, fake_api,
                                           storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        extra = os.path.join(path, "journals", "mystery_journal")
        os.mkdir(extra)
        with pytest.raises(ArtifactConflictError):
            discover_storage(path, api=fake_api)

    def test_manifest_as_directory_refused(self, fake_api,
                                           storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        # паспорт заменяется каталогом с тем же именем (тестовая
        # подмена; discovery обязан отказать на чтении).
        os.remove(os.path.join(path, MANIFEST_FILENAME))
        os.mkdir(os.path.join(path, MANIFEST_FILENAME))
        with pytest.raises(PathUnavailableError):
            discover_storage(path, api=fake_api)


class TestVolumeRefusal:
    def test_non_ntfs_refused(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        before = _tree_state(path)
        fake_api.fs_name = "ReFS"
        with pytest.raises(UnsupportedVolumeError):
            discover_storage(path, api=fake_api)
        assert _tree_state(path) == before

    def test_volume_failure_refused(self, fake_api, storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        fake_api.queue_failure("get_volume_information_w", 5)
        with pytest.raises(PathUnavailableError):
            discover_storage(path, api=fake_api)


class TestNoAutomaticInit:
    def test_discovery_never_initializes(self, fake_api, storage_scope):
        # Ни один сценарий отказа не приводит к INITIALIZE_NEW,
        # ни к каким побочным записям.
        path = storage_scope()
        os.mkdir(path)
        with pytest.raises(StorageFormatMissingError):
            discover_storage(path, api=fake_api)
        assert os.listdir(path) == []
        with pytest.raises(StorageRootNotFoundError):
            discover_storage(storage_scope("absent"), api=fake_api)
        assert fake_api.create_calls == 0
        assert fake_api.sequence() == ["get_volume_information_w",
                                       "get_volume_information_w"]


class TestDiscoveryRoundtripWithReinit:
    def test_discovery_does_not_unlock_reinit(self, fake_api,
                                              storage_scope):
        path = _prepare_store(fake_api, storage_scope)
        discover_storage(path, api=fake_api)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
