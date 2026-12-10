# durable_persistence/storage/discovery.py
# SAMSUNG V4 CORE — H7.6 — R3 — ОБНАРУЖЕНИЕ СУЩЕСТВУЮЩЕГО ХРАНИЛИЩА
# (discover_storage)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §7): операция обнаружения ТОЛЬКО читает и проверяет
# существующее состояние. Она не создаёт, не исправляет, не изменяет:
#   * не исправляет найденные проблемы;
#   * не создаёт новый идентификатор хранилища;
#   * не меняет паспорт;
#   * не удаляет и не переименовывает файлы;
#   * не выбирает автоматически другой путь;
#   * не выполняет автоматический INITIALIZE_NEW;
#   * не выполняет попыток восстановления (восстановление — будущий
#     отдельный этап; соответствующая семантика фиксируется только в
#     отчёте этапа, не в коде).
#
# Fail-closed (ТЗ R3 §7.2): при любой неоднозначности StorageRoot не
# выдаётся как успешно обнаруженный; система получает типизированную
# ошибку. Автоматического fallback нет.
#
# Проверяемые сценарии (ТЗ R3 §7.1): валидный паспорт + ожидаемая
# структура; отсутствие паспорта; повреждённый паспорт; неизвестная
# версия формата; несовпадение нормативных значений схемы; частичная
# инициализация; неизвестные конфликтующие артефакты.
#
# Граница инспекции структуры: проверяются записи КОРНЯ и записи
# каталога journals; содержимое каталогов журналов, metadata и
# snapshots не инспектируется — это семантика будущих этапов (R4–R5),
# и discovery R3 не начинает их реализацию.
#
# Correction R3-B (2026-12-10) — граница reparse-объектов:
#   os.path.isdir() проходит ссылки (документировано), поэтому без
#   отдельной проверки discovery мог бы читать структуру ЧЕРЕЗ
#   переадресацию (symlink/junction/точка монтирования/иной
#   reparse-объект) и принимать redirected-структуру как валидную.
#   С R3-B: модель StorageRoot (from_path) отклоняет переадресацию в
#   компонентах корня; ДО любых isdir/listdir/чтений нормативных
#   подкаталогов выполняется ensure_no_path_redirection для ВСЕХ
#   нормативных каталогов (journals + три журнала, metadata,
#   snapshots) — переадресованный нормативный каталог отклоняется
#   типизированным PathRedirectionError до любого обращения через
#   него. Discovery по-прежнему ТОЛЬКО читает и проверяет: никаких
#   исправлений, записей, удаления/переименования; никакого
#   альтернативного пути.

import os

from durable_persistence.storage.errors import (
    ArtifactConflictError,
    PathUnavailableError,
    StorageFormatMissingError,
    StorageRootNotFoundError,
    StructureInvalidError,
)
from durable_persistence.storage.format_manifest import (
    JOURNALS_ALLOWED_ENTRIES,
    JOURNALS_DIRNAME,
    MANIFEST_FILENAME,
    METADATA_DIRNAME,
    ROOT_ALLOWED_ENTRIES,
    SNAPSHOTS_DIRNAME,
    STORAGE_CREATED_AT_UTC_KEY,
    STORAGE_LAYOUT_DIRECTORIES,
    STORAGE_SCHEMA_VERSION_KEY,
    parse_manifest_bytes,
    validate_manifest_document,
)
from durable_persistence.storage.root import (
    StorageRoot,
    ensure_no_path_redirection,
)

__all__ = ["DiscoveredStorage", "discover_storage"]


class DiscoveredStorage:
    """Результат успешного обнаружения (только чтение).

    Атрибуты:
      storage_root          — проверенная модель корня (StorageRoot);
      schema_version        — storage_schema_version паспорта;
      storage_created_at_utc — метка создания паспорта;
      manifest              — проверенный документ паспорта (копия;
                              владелец ссылки не должен изменять).
    """

    __slots__ = ("_storage_root", "_schema_version",
                 "_storage_created_at_utc", "_manifest")

    def __init__(self, storage_root, schema_version,
                 storage_created_at_utc, manifest):
        object.__setattr__(self, "_storage_root", storage_root)
        object.__setattr__(self, "_schema_version", schema_version)
        object.__setattr__(self, "_storage_created_at_utc",
                           storage_created_at_utc)
        object.__setattr__(self, "_manifest", manifest)

    @property
    def storage_root(self):
        return self._storage_root

    @property
    def schema_version(self):
        return self._schema_version

    @property
    def storage_created_at_utc(self):
        return self._storage_created_at_utc

    @property
    def manifest(self):
        return dict(self._manifest)

    def __repr__(self):
        return (f"DiscoveredStorage(storage_root={self._storage_root!r}, "
                f"schema_version={self._schema_version!r})")


def discover_storage(directory, *, api=None):
    """Обнаружить и проверить существующее хранилище (только чтение).

    Шаги (все fail-closed, без побочных записей):
      1. путь и том — через модель StorageRoot (R2); с Correction
         R3-B модель также отклоняет переадресацию в любом
         компоненте пути корня (symlink/junction/точка монтирования/
         иначе reparse-объект);
      2. корень существует и является каталогом;
      3. паспорт существует в корне; отсутствует — отказ;
      4. записи корня входят в допустимый набор; прочие — конфликт;
      5. (Correction R3-B) граница reparse-объектов для ВСЕХ
         нормативных каталогов (journals + три журнала, metadata,
         snapshots) ДО любых обращений через них: переадресованный
         нормативный каталог — PathRedirectionError;
      6. нормативные каталоги существуют и являются каталогами
         (неполнота — частичная инициализация — отказ);
      7. записи каталога journals входят в допустимый набор;
      8. паспорт читается и проходит строгую проверку схемы §3.4
         (версия РАНЬШЕ содержательных проверок; штамп H2; точные
         нормативные значения полей).

    Аргумент api — fault-injection seam тестов (прозрачно передаётся
    в R2), по умолчанию — production-адаптер R2.

    Возвращает DiscoveredStorage. Побочных записей нет: после
    обнаружения состояние хранилища байт-идентично исходному
    (проверяется негативным набором).
    """
    root = StorageRoot.from_path(directory, api=api)

    if not os.path.exists(root.path):
        raise StorageRootNotFoundError(
            f"storage root does not exist: {root.path!r}")
    if not os.path.isdir(root.path):
        raise StructureInvalidError(
            f"storage root path is not a directory: {root.path!r}")

    try:
        entries = sorted(os.listdir(root.path))
    except OSError as exc:
        raise PathUnavailableError(
            f"storage root listing failed for {root.path!r}: "
            f"{exc}") from exc

    if MANIFEST_FILENAME not in entries:
        raise StorageFormatMissingError(
            f"storage format manifest {MANIFEST_FILENAME} is absent "
            f"in {root.path!r}; discovery refuses and does not "
            "initialize automatically (spec §7.2)")

    unexpected_root = [entry for entry in entries
                       if entry not in ROOT_ALLOWED_ENTRIES]
    if unexpected_root:
        raise ArtifactConflictError(
            "unknown conflicting artifacts in storage root: "
            f"{unexpected_root}; discovery does not modify them "
            "(spec §7.1)")

    # Correction R3-B: граница reparse-объектов для ВСЕХ нормативных
    # каталогов — ДО любых isdir/listdir/чтений через них. Без этой
    # проверки discovery принимал бы redirected-структуру
    # (os.path.isdir проходит ссылки). Отсутствующие каталоги
    # пропускаются здесь и обрабатываются нормативным путём ниже
    # (частичная инициализация); обнаруженная переадресация —
    # PathRedirectionError.
    ensure_no_path_redirection(
        root.path,
        relative_parts=tuple(STORAGE_LAYOUT_DIRECTORIES),
    )

    for dirname in (JOURNALS_DIRNAME, METADATA_DIRNAME, SNAPSHOTS_DIRNAME):
        target = os.path.join(root.path, dirname)
        if not os.path.isdir(target):
            raise StructureInvalidError(
                f"expected storage directory {dirname!r} is missing "
                f"or not a directory in {root.path!r} (partial "
                "initialization or damaged layout; spec §7.1)")

    journals_path = os.path.join(root.path, JOURNALS_DIRNAME)
    try:
        journal_entries = sorted(os.listdir(journals_path))
    except OSError as exc:
        raise PathUnavailableError(
            f"journals directory listing failed for {journals_path!r}: "
            f"{exc}") from exc
    unexpected_journals = [entry for entry in journal_entries
                           if entry not in JOURNALS_ALLOWED_ENTRIES]
    if unexpected_journals:
        raise ArtifactConflictError(
            "unknown conflicting artifacts in journals directory: "
            f"{unexpected_journals}; discovery does not modify them "
            "(spec §7.1)")
    for dirname in JOURNALS_ALLOWED_ENTRIES:
        target = os.path.join(journals_path, dirname)
        if not os.path.isdir(target):
            raise StructureInvalidError(
                f"expected journal directory {dirname!r} is missing "
                f"or not a directory in {journals_path!r} (partial "
                "initialization; spec §7.1)")

    manifest_path = os.path.join(root.path, MANIFEST_FILENAME)
    try:
        with open(manifest_path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise PathUnavailableError(
            f"manifest read failed for {manifest_path!r}: "
            f"{exc}") from exc

    document = parse_manifest_bytes(raw)
    validate_manifest_document(document)

    return DiscoveredStorage(
        storage_root=root,
        schema_version=document[STORAGE_SCHEMA_VERSION_KEY],
        storage_created_at_utc=document[STORAGE_CREATED_AT_UTC_KEY],
        manifest=document,
    )
