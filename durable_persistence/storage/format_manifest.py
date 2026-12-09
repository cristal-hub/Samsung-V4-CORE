# durable_persistence/storage/format_manifest.py
# SAMSUNG V4 CORE — H7.6 — R3 — ПАСПОРТ ФОРМАТА ХРАНИЛИЩА
# storage_format.json (write-once при инициализации)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §5; Stage 0 STORAGE_DESIGN §3.4): паспорт — это
# описание ФОРМАТА хранилища, не журнал состояния и не источник
# истины о торговых событиях. По решению владельца (Q1) применяется
# ИСКЛЮЧИТЕЛЬНО нормативная схема §3.4, без добавления полей.
#
# НОРМАТИВНАЯ СХЕМА (Stage 0 §3.4, версия 1):
# {
#   "storage_schema_version": 1,
#   "journal_ids": ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
#                   "AUDIT_JOURNAL"],
#   "flush_order": ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
#                   "AUDIT_JOURNAL"],
#   "stamp_algorithm": "content_sha256 (H2 validators.persistence)",
#   "canonicalizer": "validators.canonical.canonical_json",
#   "storage_created_at_utc": "<метка владельца; вне identity>",
#   "content_sha256": "<64 hex; штамп целостности>"
# }
#
# Канонизация и штамп целостности — СУЩЕСТВУЮЩИЙ нормативный слой H2
# (пакет Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators; в
# нормативных документах обозначен как validators.canonical /
# validators.persistence): canonical_json (детерминированный JSON с
# запретом NaN/Infinity), stamp_document / verify_document_stamp
# (SHA-256 канонического JSON документа БЕЗ поля штампа). Канонизатор
# намеренно НЕ копируется (решение владельца Q6).
#
# Кодирование файла: канонический JSON + "\\n", UTF-8
# (прецедент H2 write-once документов и сегментов Stage 0 §3.2).
# Запись выполняется примитивом R2 durable_write_once; этот модуль
# только строит/разбирает/проверяет байты паспорта.
#
# Граница R3: паспорт не хранит изменяемого состояния журналов,
# позиций, ордеров, fills, состояния стратегии или результатов
# восстановления (ТЗ R3 §5.1).

import json

from durable_persistence.storage.errors import (
    ContentHashMismatchError,
    FormatVersionUnsupportedError,
    StorageFormatInvalidError,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_json,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.errors import (
    H2Error,
    PersistenceError as H2PersistenceError,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.ids import (
    require_iso_utc,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    CONTENT_SHA256_KEY,
    stamp_document,
    verify_document_stamp,
)

__all__ = [
    "MANIFEST_FILENAME",
    "STORAGE_SCHEMA_VERSION_KEY",
    "JOURNAL_IDS_KEY",
    "FLUSH_ORDER_KEY",
    "STAMP_ALGORITHM_KEY",
    "CANONICALIZER_KEY",
    "STORAGE_CREATED_AT_UTC_KEY",
    "SUPPORTED_STORAGE_SCHEMA_VERSION",
    "JOURNAL_IDS",
    "FLUSH_ORDER",
    "STAMP_ALGORITHM",
    "CANONICALIZER",
    "STORAGE_LAYOUT_DIRECTORIES",
    "ROOT_ALLOWED_ENTRIES",
    "JOURNALS_DIRNAME",
    "JOURNAL_DIRECTORIES",
    "JOURNALS_ALLOWED_ENTRIES",
    "METADATA_DIRNAME",
    "SNAPSHOTS_DIRNAME",
    "build_manifest_document",
    "canonical_manifest_bytes",
    "parse_manifest_bytes",
    "validate_manifest_document",
]

# --- нормативные поля схемы §3.4 --------------------------------------------

MANIFEST_FILENAME = "storage_format.json"

STORAGE_SCHEMA_VERSION_KEY = "storage_schema_version"
JOURNAL_IDS_KEY = "journal_ids"
FLUSH_ORDER_KEY = "flush_order"
STAMP_ALGORITHM_KEY = "stamp_algorithm"
CANONICALIZER_KEY = "canonicalizer"
STORAGE_CREATED_AT_UTC_KEY = "storage_created_at_utc"
# имя поля штампа целостности — нормативная константа H2
# (CONTENT_SHA256_KEY == "content_sha256")

SUPPORTED_STORAGE_SCHEMA_VERSION = 1

JOURNAL_IDS = ("EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL")
FLUSH_ORDER = ("EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL")
STAMP_ALGORITHM = "content_sha256 (H2 validators.persistence)"
CANONICALIZER = "validators.canonical.canonical_json"

_REQUIRED_KEYS = frozenset({
    STORAGE_SCHEMA_VERSION_KEY,
    JOURNAL_IDS_KEY,
    FLUSH_ORDER_KEY,
    STAMP_ALGORITHM_KEY,
    CANONICALIZER_KEY,
    STORAGE_CREATED_AT_UTC_KEY,
    CONTENT_SHA256_KEY,
})

# --- нормативная раскладка каталогов (Stage 0 §3.1, schema v1) ---------------
# По решению владельца (Q2) явная команда INITIALIZE_NEW создаёт полную
# нормативную структуру ДАННЫХ; реализация будущих модулей (R4–R9) и
# файлы-заглушки журналов не создаются. Runtime-код R3 каталоги не
# создаёт: создание — только в initialize.py по явной команде.

JOURNALS_DIRNAME = "journals"
METADATA_DIRNAME = "metadata"
SNAPSHOTS_DIRNAME = "snapshots"

EXECUTION_JOURNAL_DIRNAME = "execution_journal"
POSITION_JOURNAL_DIRNAME = "position_journal"
AUDIT_JOURNAL_DIRNAME = "audit_journal"

JOURNAL_DIRECTORIES = (
    EXECUTION_JOURNAL_DIRNAME,
    POSITION_JOURNAL_DIRNAME,
    AUDIT_JOURNAL_DIRNAME,
)

# Порядок создания каталогов инициализации (строго один раз каждый).
STORAGE_LAYOUT_DIRECTORIES = (
    (JOURNALS_DIRNAME,),
    (JOURNALS_DIRNAME, EXECUTION_JOURNAL_DIRNAME),
    (JOURNALS_DIRNAME, POSITION_JOURNAL_DIRNAME),
    (JOURNALS_DIRNAME, AUDIT_JOURNAL_DIRNAME),
    (METADATA_DIRNAME,),
    (SNAPSHOTS_DIRNAME,),
)

# Допустимые записи корня хранилища при обнаружении (прочие —
# конфликтующие артефакты; discovery их не исправляет).
ROOT_ALLOWED_ENTRIES = frozenset({
    MANIFEST_FILENAME,
    JOURNALS_DIRNAME,
    METADATA_DIRNAME,
    SNAPSHOTS_DIRNAME,
})

# Допустимые записи каталога journals при обнаружении.
JOURNALS_ALLOWED_ENTRIES = frozenset(JOURNAL_DIRECTORIES)


# --- построение паспорта ------------------------------------------------------

def build_manifest_document(storage_created_at_utc):
    """Нормативный документ §3.4 со штампом целостности H2.

    Штамп content_sha256 вычисляется СТРОГО по нормативному алгоритму
    H2 (stamp_document): SHA-256 канонического JSON отображения БЕЗ
    поля штампа. Аргумент — ISO-8601 UTC метка с суффиксом "Z"
    (валидация — нормативный require_iso_utc слоя H2); метка
    владельца, вне identity-хешей (Stage 0 §3.1).
    """
    require_iso_utc(storage_created_at_utc, "storage_created_at_utc")
    document = {
        STORAGE_SCHEMA_VERSION_KEY: SUPPORTED_STORAGE_SCHEMA_VERSION,
        JOURNAL_IDS_KEY: list(JOURNAL_IDS),
        FLUSH_ORDER_KEY: list(FLUSH_ORDER),
        STAMP_ALGORITHM_KEY: STAMP_ALGORITHM,
        CANONICALIZER_KEY: CANONICALIZER,
        STORAGE_CREATED_AT_UTC_KEY: storage_created_at_utc,
    }
    return stamp_document(document)


def canonical_manifest_bytes(stamped_document):
    """Канонические байты паспорта: canonical_json + "\\n", UTF-8."""
    return (canonical_json(stamped_document) + "\n").encode("utf-8")


# --- разбор и строгая проверка -------------------------------------------------

def _reject_json_constant(name):
    """Запрет NaN/Infinity в тексте паспорта (детерминированная
    сериализация невозможна — конвенция H2)."""
    raise StorageFormatInvalidError(
        f"manifest contains non-deterministic JSON constant {name!r}; "
        "NaN/Infinity are forbidden (H2 canonical convention)")


def _object_pairs_no_duplicates(pairs):
    """Строгий разбор: дубликаты ключей JSON-объекта — отказ
    (ТЗ R3 §10.2; тихое схлопывание дубликатов недопустимо)."""
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise StorageFormatInvalidError(
                f"manifest contains duplicate JSON key {key!r}")
        seen[key] = value
    return seen


def parse_manifest_bytes(raw):
    """Строгий разбор байтов паспорта: UTF-8, JSON-объект, запрет
    NaN/Infinity и дубликатов ключей. Любое нарушение — отказ."""
    if not isinstance(raw, (bytes, bytearray)):
        raise StorageFormatInvalidError(
            "manifest bytes must be bytes; got "
            f"{type(raw).__name__}")
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise StorageFormatInvalidError(
            f"manifest is not valid UTF-8: {exc}") from exc
    if not text.strip():
        raise StorageFormatInvalidError(
            "manifest file is empty")
    try:
        document = json.loads(
            text,
            object_pairs_hook=_object_pairs_no_duplicates,
            parse_constant=_reject_json_constant,
        )
    except StorageFormatInvalidError:
        raise
    except ValueError as exc:
        raise StorageFormatInvalidError(
            f"manifest is not valid JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise StorageFormatInvalidError(
            "manifest must be a JSON object; got "
            f"{type(document).__name__}")
    return document


def validate_manifest_document(document):
    """Строгая проверка документа паспорта по схеме §3.4.

    Порядок (норматив SCHEMA_VERSIONING §2: проверка версии
    выполняется РАНЬШЕ ЛЮБЫХ других проверок, включая проверку
    точного набора ключей — правка R3-A):
      1. документ — отображение;
      2. наличие ключа storage_schema_version;
      3. версия — положительное целое (bool исключён);
         не-целое/bool/нулевое/отрицательное — повреждение;
      4. версия выше поддерживаемой — НЕМЕДЛЕННО
         FormatVersionUnsupportedError, ДО проверки набора ключей,
         штампа и содержательных полей (никакой best-effort
         интерпретации неизвестных версий);
      5. точный набор ключей (без пропусков и без неизвестных
         полей) — строгая схема версии 1 не ослабляется;
      6. штамп целостности content_sha256 по нормативному
         алгоритму H2;
      7. значения полей (journal_ids, flush_order, stamp_algorithm,
         canonicalizer, storage_created_at_utc) — точное совпадение
         с нормативными константами версии 1.
    """
    if not isinstance(document, dict):
        raise StorageFormatInvalidError(
            "manifest document must be a mapping; got "
            f"{type(document).__name__}")
    if STORAGE_SCHEMA_VERSION_KEY not in document:
        raise StorageFormatInvalidError(
            f"{STORAGE_SCHEMA_VERSION_KEY}: required key is missing; "
            "version gating precedes all schema and content checks")
    version = document[STORAGE_SCHEMA_VERSION_KEY]
    if isinstance(version, bool) or not isinstance(version, int):
        raise StorageFormatInvalidError(
            f"{STORAGE_SCHEMA_VERSION_KEY}: integer required; got "
            f"{version!r}")
    if version <= 0:
        raise StorageFormatInvalidError(
            f"{STORAGE_SCHEMA_VERSION_KEY}: non-positive version is "
            f"treated as damage: {version!r}")
    if version > SUPPORTED_STORAGE_SCHEMA_VERSION:
        raise FormatVersionUnsupportedError(
            f"{STORAGE_SCHEMA_VERSION_KEY} {version} is higher than "
            f"supported {SUPPORTED_STORAGE_SCHEMA_VERSION}; no "
            "best-effort interpretation of unknown versions")

    keys = frozenset(document)
    missing = sorted(_REQUIRED_KEYS - keys)
    unknown = sorted(keys - _REQUIRED_KEYS)
    if missing or unknown:
        raise StorageFormatInvalidError(
            "manifest violates the strict schema: "
            f"missing={missing} unknown={unknown}")

    declared = document[CONTENT_SHA256_KEY]
    if not isinstance(declared, str) or len(declared) != 64:
        raise StorageFormatInvalidError(
            f"{CONTENT_SHA256_KEY}: SHA-256 hexdigest string of "
            f"length 64 required; got {declared!r}")
    try:
        verify_document_stamp(document)
    except H2PersistenceError as exc:
        raise ContentHashMismatchError(
            "manifest content_sha256 does not match its canonical "
            f"content (normative H2 algorithm): {exc}") from exc

    for key, expected in (
        (JOURNAL_IDS_KEY, JOURNAL_IDS),
        (FLUSH_ORDER_KEY, FLUSH_ORDER),
    ):
        value = document[key]
        if not isinstance(value, list) or tuple(value) != expected:
            raise StorageFormatInvalidError(
                f"{key}: normative value {list(expected)} required; "
                f"got {value!r}")
    for key, expected in (
        (STAMP_ALGORITHM_KEY, STAMP_ALGORITHM),
        (CANONICALIZER_KEY, CANONICALIZER),
    ):
        value = document[key]
        if not isinstance(value, str) or value != expected:
            raise StorageFormatInvalidError(
                f"{key}: normative value {expected!r} required; got "
                f"{value!r}")
    try:
        require_iso_utc(document[STORAGE_CREATED_AT_UTC_KEY],
                        STORAGE_CREATED_AT_UTC_KEY)
    except H2Error as exc:
        raise StorageFormatInvalidError(
            f"{STORAGE_CREATED_AT_UTC_KEY}: {exc}") from exc
    return True
