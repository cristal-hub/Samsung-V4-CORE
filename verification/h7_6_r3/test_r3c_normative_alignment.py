# verification/h7_6_r3/test_r3c_normative_alignment.py
# SAMSUNG V4 CORE — H7.6 — R3-C — НОРМАТИВНОЕ ВЫРАВНИВАНИЕ ПАСПОРТА
# И РАСКЛАДКИ (ТЗ R3-C §1, §2, §5)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3-C §5): отдельный набор тестов Correction R3-C.
#   D1 — flush_order паспорта приведён к ратифицированному порядку
#        фаз Mode N: PJ → EJ → AJ (документ 2 §6, решение B-1;
#        Stage 0 H76-DV-1 rev. C; JOURNAL_OWNERSHIP §2.1).
#        journal_ids НЕ менялся (перечень журналов, не порядок фаз);
#        семиполевая схема §3.4, версия 1, stamp_algorithm,
#        canonicalizer и штамп H2 НЕ менялись.
#   D2 — раскладка каталогов дополнена ACK-каталогом "acks"
#        (точное расположение и наименование — документ 2 §1:
#        <storage_root>/acks/; Stage 0 §3.1 — то же); каталог
#        "incidents" — допустимая, НЕобязательная владельческая
#        область discovery (документ 2 §1/§1.2; документ 4 §2:
#        создаётся лениво первой incident-записью — init_storage
#        его НЕ создаёт). Никаких файлов в acks/incidents, никаких
#        заглушек будущих компонентов (R4–R9) не создаётся.
#
# Граница (ТЗ R3-C §2): наличие incidents/ НЕ означает реализации
# incident management в R3; содержимое acks/incidents discovery не
# инспектирует (шаблоны артефактов — предмет будущих этапов).

import json
import os

import pytest

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    CONTENT_SHA256_KEY,
    stamp_document,
)
from durable_persistence.storage import (
    INITIALIZE_NEW,
    AlreadyInitializedError,
    ArtifactConflictError,
    MANIFEST_FILENAME,
    StorageFormatInvalidError,
    FormatVersionUnsupportedError,
    ContentHashMismatchError,
    StructureInvalidError,
    discover_storage,
    init_storage,
)
from durable_persistence.storage.errors import (
    PathRedirectionError,
)
from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    CANONICALIZER,
    CANONICALIZER_KEY,
    FLUSH_ORDER,
    FLUSH_ORDER_KEY,
    INCIDENTS_DIRNAME,
    JOURNAL_IDS,
    JOURNAL_IDS_KEY,
    STAMP_ALGORITHM,
    STAMP_ALGORITHM_KEY,
    STORAGE_CREATED_AT_UTC_KEY,
    STORAGE_LAYOUT_DIRECTORIES,
    STORAGE_SCHEMA_VERSION_KEY,
    SUPPORTED_STORAGE_SCHEMA_VERSION,
    build_manifest_document,
    canonical_manifest_bytes,
    validate_manifest_document,
)

pytestmark = pytest.mark.h7_6_r3

# --- нормативные константы Correction R3-C -----------------------------------

# Ратифицированный порядок фаз Mode N (B-1; документ 2 §6;
# Stage 0 H76-DV-1 rev. C): PJ → EJ → AJ.
R3C_FLUSH_ORDER = ("POSITION_JOURNAL", "EXECUTION_JOURNAL",
                   "AUDIT_JOURNAL")
# Прежний порядок (поставлялся до R3-C) — НЕнормативен.
OLD_FLUSH_ORDER = ("EXECUTION_JOURNAL", "POSITION_JOURNAL",
                   "AUDIT_JOURNAL")

CREATED_AT = "2026-12-10T00:00:00Z"


def _stamped():
    return build_manifest_document(CREATED_AT)


def _init_store(fake_api, storage_scope):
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
                    os.path.getsize(full),
                    __import__("hashlib").sha256(
                        handle.read()).hexdigest())
    return state


# ============================================================================
# D1 — MANIFEST: flush_order
# ============================================================================

class TestR3CD1FlushOrder:
    def test_flush_order_matches_ratified_mode_n(self):
        # ТЗ R3-C §1: FLUSH_ORDER == PJ → EJ → AJ.
        assert FLUSH_ORDER == R3C_FLUSH_ORDER
        document = _stamped()
        assert document[FLUSH_ORDER_KEY] == list(R3C_FLUSH_ORDER)

    def test_journal_ids_unchanged_by_r3c(self):
        # ТЗ R3-C §1: JOURNAL_IDS не изменился (перечень журналов,
        # НЕ порядок фаз; разные поля с разным назначением).
        assert JOURNAL_IDS == ("EXECUTION_JOURNAL", "POSITION_JOURNAL",
                               "AUDIT_JOURNAL")
        # и порядок фаз НЕ совпадает с перечнем журналов (PJ первый):
        assert FLUSH_ORDER != JOURNAL_IDS
        document = _stamped()
        assert document[JOURNAL_IDS_KEY] == list(JOURNAL_IDS)

    def test_seven_field_schema_and_version_unchanged(self):
        # ТЗ R3-C §0/§1: семиполевая схема, версия 1, штамповые поля —
        # без изменений.
        document = _stamped()
        assert frozenset(document) == frozenset({
            STORAGE_SCHEMA_VERSION_KEY, JOURNAL_IDS_KEY, FLUSH_ORDER_KEY,
            STAMP_ALGORITHM_KEY, CANONICALIZER_KEY,
            STORAGE_CREATED_AT_UTC_KEY, CONTENT_SHA256_KEY})
        assert document[STORAGE_SCHEMA_VERSION_KEY] == \
            SUPPORTED_STORAGE_SCHEMA_VERSION == 1
        assert document[STAMP_ALGORITHM_KEY] == STAMP_ALGORITHM
        assert document[CANONICALIZER_KEY] == CANONICALIZER
        assert document[STORAGE_CREATED_AT_UTC_KEY] == CREATED_AT

    def test_content_sha256_follows_h2_algorithm(self):
        # ТЗ R3-C §1: content_sha256 считается штатным алгоритмом H2
        # (SHA-256 канонического JSON документа БЕЗ поля штампа).
        document = _stamped()
        payload = dict(document)
        declared = payload.pop(CONTENT_SHA256_KEY)
        recomputed = stamp_document(payload)[CONTENT_SHA256_KEY]
        assert declared == recomputed
        assert len(declared) == 64

    def test_new_order_validates(self):
        assert validate_manifest_document(_stamped()) is True

    def test_old_flush_order_rejected(self):
        # ТЗ R3-C §5: старый порядок EJ → PJ → AJ отклоняется
        # (даже с пересчитанным штампом — значение не норма).
        document = dict(_stamped())
        document[FLUSH_ORDER_KEY] = list(OLD_FLUSH_ORDER)
        document = stamp_document(document)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    def test_flush_order_change_without_rehash_detected(self):
        # ТЗ R3-C §5: изменение flush_order БЕЗ пересчёта content_sha256
        # обнаруживается (несовпадение штампа).
        document = dict(_stamped())
        document[FLUSH_ORDER_KEY] = list(OLD_FLUSH_ORDER)
        # штамп НЕ пересчитан:
        with pytest.raises(ContentHashMismatchError):
            validate_manifest_document(document)

    def test_corrected_manifest_with_recomputed_stamp_passes(self):
        # ТЗ R3-C §5: пересчитанный корректный паспорт проходит
        # валидацию (исправление старого порядка + штамп H2).
        document = dict(_stamped())
        document[FLUSH_ORDER_KEY] = list(OLD_FLUSH_ORDER)
        document = stamp_document(document)
        assert document[CONTENT_SHA256_KEY] != _stamped()[
            CONTENT_SHA256_KEY]
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)
        corrected = dict(document)
        corrected[FLUSH_ORDER_KEY] = list(R3C_FLUSH_ORDER)
        corrected = stamp_document(corrected)
        assert validate_manifest_document(corrected) is True

    def test_unknown_fields_still_rejected(self):
        document = dict(_stamped())
        document["storage_id"] = "forbidden-extra-field"
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)
        document = dict(_stamped())
        document["profile"] = "MODE_N_V1"
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)
        document = dict(_stamped())
        document["ack_index"] = 1
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    def test_unsupported_version_still_rejected(self):
        document = dict(_stamped())
        document[STORAGE_SCHEMA_VERSION_KEY] = 2
        document = stamp_document(document)
        with pytest.raises(FormatVersionUnsupportedError):
            validate_manifest_document(document)

    def test_canonical_bytes_still_deterministic(self):
        first = canonical_manifest_bytes(_stamped())
        second = canonical_manifest_bytes(_stamped())
        assert first == second
        assert first.endswith(b"\n")
        parsed = json.loads(first.decode("utf-8"))
        assert parsed[FLUSH_ORDER_KEY] == list(R3C_FLUSH_ORDER)


# ============================================================================
# D2 — INITIALIZATION: acks/ в раскладке; incidents/ не создаётся
# ============================================================================

class TestR3CD2InitAcksDirectory:
    def test_init_creates_acks_directory(self, fake_api, storage_scope):
        # ТЗ R3-C §5: создание acks/.
        path = _init_store(fake_api, storage_scope)
        assert os.path.isdir(os.path.join(path, ACKS_DIRNAME))

    def test_exact_normative_location_and_name(self, fake_api,
                                               storage_scope):
        # ТЗ R3-C §2: точное нормативное расположение и наименование —
        # <storage_root>/acks/ (документ 2 §1); никаких альтернативных
        # названий и дополнительных уровней вложенности.
        path = _init_store(fake_api, storage_scope)
        assert os.path.isdir(os.path.join(path, "acks"))
        # имя ровно "acks" — регистрозависимые альтернативы отсутствуют:
        entries = os.listdir(path)
        assert "ACKS" not in entries and "Ack" not in entries
        # никаких вложенных acks (например, acks/acks) нет:
        assert os.listdir(os.path.join(path, "acks")) == []

    def test_acks_position_in_layout_constant(self):
        # Нормативный порядок перечисления Stage 0 §3.1: journals →
        # metadata → acks → snapshots; acks — корневой компонент.
        assert STORAGE_LAYOUT_DIRECTORIES[-1] == ("snapshots",)
        assert (ACKS_DIRNAME,) in STORAGE_LAYOUT_DIRECTORIES
        metadata_index = STORAGE_LAYOUT_DIRECTORIES.index(("metadata",))
        acks_index = STORAGE_LAYOUT_DIRECTORIES.index((ACKS_DIRNAME,))
        snapshots_index = STORAGE_LAYOUT_DIRECTORIES.index(("snapshots",))
        assert metadata_index < acks_index < snapshots_index
        assert STORAGE_LAYOUT_DIRECTORIES.count((ACKS_DIRNAME,)) == 1

    def test_full_mandatory_directory_set_created(self, fake_api,
                                                  storage_scope):
        # ТЗ R3-C §5: полный набор обязательных каталогов.
        path = _init_store(fake_api, storage_scope)
        assert sorted(os.listdir(path)) == sorted([
            MANIFEST_FILENAME, "journals", "metadata", ACKS_DIRNAME,
            "snapshots"])
        for dirname in ("journals", "metadata", ACKS_DIRNAME,
                        "snapshots"):
            assert os.path.isdir(os.path.join(path, dirname))
        assert sorted(os.listdir(os.path.join(path, "journals"))) == \
            ["audit_journal", "execution_journal", "position_journal"]

    def test_incidents_not_created_automatically(self, fake_api,
                                                 storage_scope):
        # ТЗ R3-C §2/§5: incidents/ НЕ создаётся автоматически
        # (документ 4 §2: ленивое создание первой incident-записью).
        path = _init_store(fake_api, storage_scope)
        assert INCIDENTS_DIRNAME not in os.listdir(path)
        assert not os.path.exists(os.path.join(path, INCIDENTS_DIRNAME))

    def test_no_future_artifact_stubs_anywhere(self, fake_api,
                                               storage_scope):
        # ТЗ R3-C §2/§5: никаких заглушек будущих стадий — единственный
        # файл в дереве после инициализации — паспорт; никаких
        # ack-файлов, metadata-файлов, incident-файлов, сегментов.
        path = _init_store(fake_api, storage_scope)
        all_files = []
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames.sort()
            all_files.extend(filenames)
        assert all_files == [MANIFEST_FILENAME]

    def test_preexisting_acks_directory_refused(self, fake_api,
                                                storage_scope):
        # ТЗ R3-C §5: отказ при непустом корне — в том числе при
        # существующем каталоге acks (известный артефакт H7.6).
        path = storage_scope()
        os.makedirs(os.path.join(path, ACKS_DIRNAME))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(path) == [ACKS_DIRNAME]

    def test_preexisting_incidents_directory_refused(self, fake_api,
                                                     storage_scope):
        # incidents — тоже существующая запись корня: инициализация
        # отказывает (корень обязан быть пустым), ничего не изменяется.
        path = storage_scope()
        os.makedirs(os.path.join(path, INCIDENTS_DIRNAME))
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        assert os.listdir(path) == [INCIDENTS_DIRNAME]

    def test_layout_failure_keeps_partial_state_fail_closed(
            self, fake_api, storage_scope, monkeypatch):
        # ТЗ R3-C §5: сохранение fail-closed поведения и поведения при
        # частичной инициализации (отказ на acks: созданное сохраняется,
        # никакого отката/удаления/повтора; паспорт не записан).
        path = storage_scope()
        real_makedirs = os.makedirs

        def flaky_makedirs(target, *args, **kwargs):
            if target.endswith(ACKS_DIRNAME):
                raise OSError("injected layout failure at acks")
            return real_makedirs(target, *args, **kwargs)

        monkeypatch.setattr(os, "makedirs", flaky_makedirs)
        with pytest.raises(Exception):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        # частично созданная раскладка сохранена как есть (§6.3):
        assert sorted(os.listdir(path)) == ["journals", "metadata"]
        assert sorted(os.listdir(os.path.join(
            path, "journals"))) == ["audit_journal",
                                    "execution_journal",
                                    "position_journal"]
        assert not os.path.exists(os.path.join(path, ACKS_DIRNAME))
        assert not os.path.exists(os.path.join(path, "snapshots"))
        assert not os.path.exists(os.path.join(path, MANIFEST_FILENAME))
        # последующий явный вызов отказывает по конфликту:
        with pytest.raises(ArtifactConflictError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)

    def test_manifest_recorded_only_after_full_layout(self, fake_api,
                                                      storage_scope):
        # ТЗ R3-C §2: паспорт записывается только после создания и
        # проверки нормативной структуры; последовательность R2 —
        # ровно один write-once цикл паспорта.
        path = _init_store(fake_api, storage_scope)
        # все каталоги раскладки существуют к моменту записи паспорта —
        # подтверждается успехом последующего discovery:
        discover_storage(path, api=fake_api)


# ============================================================================
# D2 — DISCOVERY: acks обязателен; incidents допустима и необязательна
# ============================================================================

class TestR3CD2DiscoveryAcksIncidents:
    def test_full_structure_discovered(self, fake_api, storage_scope):
        # ТЗ R3-C §5: успешное обнаружение полной структуры.
        path = _init_store(fake_api, storage_scope)
        found = discover_storage(path, api=fake_api)
        assert found.schema_version == 1
        assert found.manifest[FLUSH_ORDER_KEY] == list(R3C_FLUSH_ORDER)

    def test_discovery_succeeds_without_optional_incidents(
            self, fake_api, storage_scope):
        # ТЗ R3-C §5: успешное обнаружение при отсутствии необязательной
        # incidents/.
        path = _init_store(fake_api, storage_scope)
        assert INCIDENTS_DIRNAME not in os.listdir(path)
        found = discover_storage(path, api=fake_api)
        assert found.schema_version == 1

    def test_existing_incidents_directory_accepted_and_untouched(
            self, fake_api, storage_scope):
        # ТЗ R3-C §5: корректная обработка существующей incidents/;
        # содержимое не инспектируется и не изменяется; никаких
        # автоматических исправлений.
        path = _init_store(fake_api, storage_scope)
        incidents = os.path.join(path, INCIDENTS_DIRNAME)
        os.mkdir(incidents)
        with open(os.path.join(incidents, "incident-000001.json"),
                  "wb") as fh:
            fh.write(b'{"incident": "owner-runbook-area"}\n')
        before = _tree_state(path)
        found = discover_storage(path, api=fake_api)
        assert found.schema_version == 1
        assert _tree_state(path) == before

    def test_incidents_content_not_inspected(self, fake_api,
                                             storage_scope):
        # Граница R3-C: discovery НЕ реализует incident management и
        # НЕ валидирует шаблоны внутри incidents/ (содержимое каталогов
        # журналов, metadata, acks, snapshots, incidents не
        # инспектируется — будущие этапы).
        path = _init_store(fake_api, storage_scope)
        incidents = os.path.join(path, INCIDENTS_DIRNAME)
        os.mkdir(incidents)
        with open(os.path.join(incidents, "任意-имя.bin"),
                  "wb") as fh:
            fh.write(b"arbitrary owner bytes")
        assert discover_storage(path, api=fake_api).schema_version == 1

    def test_incidents_as_file_rejected(self, fake_api, storage_scope):
        # Файл с именем incidents — НЕ нормативный каталог: отказ
        # fail-closed, объект не изменяется.
        path = _init_store(fake_api, storage_scope)
        fake_incidents = os.path.join(path, INCIDENTS_DIRNAME)
        with open(fake_incidents, "wb") as fh:
            fh.write(b"a file, not the owner area")
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)
        with open(fake_incidents, "rb") as fh:
            assert fh.read() == b"a file, not the owner area"

    def test_missing_acks_directory_rejected(self, fake_api,
                                             storage_scope):
        # ТЗ R3-C §5: отказ при отсутствии обязательного каталога
        # (acks отсутствует — частичная инициализация/повреждение).
        path = _init_store(fake_api, storage_scope)
        os.rmdir(os.path.join(path, ACKS_DIRNAME))
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)

    def test_missing_metadata_directory_still_rejected(
            self, fake_api, storage_scope):
        # Прежняя проверка обязательных каталогов не ослаблена.
        path = _init_store(fake_api, storage_scope)
        os.rmdir(os.path.join(path, "metadata"))
        with pytest.raises(StructureInvalidError):
            discover_storage(path, api=fake_api)

    def test_unknown_root_entry_still_rejected(self, fake_api,
                                               storage_scope):
        # ТЗ R3-C §5: отказ при неизвестной записи корня.
        path = _init_store(fake_api, storage_scope)
        stranger = os.path.join(path, "unknown-artifact.bin")
        with open(stranger, "wb") as fh:
            fh.write(b"unknown")
        with pytest.raises(ArtifactConflictError):
            discover_storage(path, api=fake_api)
        assert os.path.exists(stranger)

    def test_acks_symlink_rejected_reparse_boundary(self, fake_api,
                                                    storage_scope):
        # ТЗ R3-C §5: сохранение reparse-point защиты R3-B — теперь и
        # для обязательного каталога acks (POSIX: реальная ссылка;
        # junction/точка монтирования — REAL_WINDOWS_ONLY набор R3-B).
        path = _init_store(fake_api, storage_scope)
        outside = storage_scope("elsewhere-acks")
        os.mkdir(outside)
        os.rmdir(os.path.join(path, ACKS_DIRNAME))
        os.symlink(outside, os.path.join(path, ACKS_DIRNAME))
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)
        assert os.listdir(outside) == []  # через ссылку не читали

    def test_incidents_symlink_rejected_reparse_boundary(
            self, fake_api, storage_scope):
        # ТЗ R3-C §5: discovery не переходит по reparse points —
        # ссылка на месте необязательной incidents отклоняется ДО
        # любого обращения (отсутствующий/не-каталожный компонент не
        # читается).
        path = _init_store(fake_api, storage_scope)
        outside = storage_scope("elsewhere-incidents")
        os.mkdir(outside)
        os.mkdir(os.path.join(path, INCIDENTS_DIRNAME))
        os.rmdir(os.path.join(path, INCIDENTS_DIRNAME))
        os.symlink(outside, os.path.join(path, INCIDENTS_DIRNAME))
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)
        assert os.listdir(outside) == []  # через ссылку не читали

    def test_dangling_incidents_symlink_rejected(self, fake_api,
                                                 storage_scope):
        # Висячая ссылка на месте incidents: lstat-граница R3-B
        # отклоняет её до isdir-проверки (fail-closed).
        path = _init_store(fake_api, storage_scope)
        dangling = os.path.join(path, INCIDENTS_DIRNAME)
        os.symlink(os.path.join(path, "does-not-exist"), dangling)
        with pytest.raises(PathRedirectionError):
            discover_storage(path, api=fake_api)

    def test_no_side_effects_full_layout_with_incidents(
            self, fake_api, storage_scope):
        # ТЗ R3-C §5: отсутствие побочных изменений на диске —
        # состояние байт-идентично до/после обнаружения.
        path = _init_store(fake_api, storage_scope)
        os.mkdir(os.path.join(path, INCIDENTS_DIRNAME))
        before = _tree_state(path)
        assert before["."] == (
            ["acks", "incidents", "journals", "metadata", "snapshots"],
            [MANIFEST_FILENAME])
        discover_storage(path, api=fake_api)
        assert _tree_state(path) == before

    def test_discovery_does_not_create_incidents(self, fake_api,
                                                 storage_scope):
        # Discovery не создаёт каталоги: после отказа и после успеха
        # incidents/ не появляется.
        path = _init_store(fake_api, storage_scope)
        discover_storage(path, api=fake_api)
        assert INCIDENTS_DIRNAME not in os.listdir(path)
        empty = storage_scope("empty-store")
        os.mkdir(empty)
        with pytest.raises(Exception):
            discover_storage(empty, api=fake_api)
        assert os.listdir(empty) == []

    def test_reinit_still_refused_after_discovery(self, fake_api,
                                                  storage_scope):
        # Поведение существующих API не изменено, кроме проверки новой
        # нормативной структуры (ТЗ R3-C §3).
        path = _init_store(fake_api, storage_scope)
        discover_storage(path, api=fake_api)
        with pytest.raises(AlreadyInitializedError):
            init_storage(path, mode=INITIALIZE_NEW, api=fake_api)


# ============================================================================
# СВЕДЕННЫЙ КОНТРОЛЬ: раскладка + паспорт вместе
# ============================================================================

class TestR3CFullAlignment:
    def test_init_discovery_roundtrip_new_normative_state(
            self, fake_api, storage_scope):
        path = _init_store(fake_api, storage_scope)
        found = discover_storage(path, api=fake_api)
        assert found.manifest[FLUSH_ORDER_KEY] == list(R3C_FLUSH_ORDER)
        assert found.manifest[JOURNAL_IDS_KEY] == list(JOURNAL_IDS)
        assert found.manifest[STORAGE_SCHEMA_VERSION_KEY] == 1
        assert sorted(os.listdir(path)) == sorted([
            MANIFEST_FILENAME, "journals", "metadata", ACKS_DIRNAME,
            "snapshots"])
