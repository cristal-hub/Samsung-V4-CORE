# durable_persistence/flush/schemas.py
# SAMSUNG V4 CORE — H7.6 — R4 — ЗАКРЫТЫЕ СХЕМЫ АРТЕФАКТОВ MODE N v1
# (CORRECTION R4-A: строгая проверка состава ключей и типов)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §2 (документ 2) — metadata v1:
#     РОВНО 4 поля верхнего уровня; journals — РОВНО ключи pj/ej/aj;
#     запись журнала — РОВНО {segments, last_record_index,
#     last_segment_digest}; запись сегмента в перечне — РОВНО
#     {segment_name, segment_digest, first_record_index,
#     last_record_index};
#   * документ 2 §3 — ACK v1: РОВНО 6 полей верхнего уровня;
#     confirmed_boundary — РОВНО ключи pj/ej/aj; запись границы — РОВНО
#     {last_record_index, last_segment_name, last_segment_digest};
#     witness_content_sha256 ОТСУТСТВУЕТ СТРУКТУРНО (B-1/B-3);
#   * Stage 0 STORAGE_DESIGN §3.2 в Mode N-сужении Q3 / план §6.1 —
#     segment v1: РОВНО 14 полей (storage_created_at_utc ПОЛНОСТЬЮ
#     отсутствует; никаких time-полей/UUID/witness-полей);
#   * план §6.2/§6.3/§6.5/§6.6 — типы, тождество
#     ack_index == flush_generation, prev-связи (G=1 → null), нулевая
#     граница Q2 и carry-forward;
#   * ТЗ CORRECTION R4-A §4/§5/§6 (ЗАДАЧИ B/C/D) — точная проверка
#     состава ключей и типов; никаких дополнительных полей даже при
#     корректных остальных значениях; проверки применяются и к
#     предыдущим подтверждённым документам.
#
# Границы модуля:
#   * ВНУТРЕННИЙ модуль R4 (ТЗ R4-A §2: «небольшой внутренний модуль
#     схем только внутри durable_persistence/flush/»); публичная
#     поверхность flush/__init__ НЕ расширяется;
#   * листовой модуль: НЕ импортирует другие модули flush-пакета
#     (исключает циклы импорта; константы полей сегмента передаются
#     вызывающим компонентом из segment_store.SEGMENT_FIELDS —
#     segment_store остаётся единственным источником перечня 14 полей);
#   * валидаторы ТОЛЬКО читают документ и поднимают ValueError с
#     точным описанием нарушения; перевод в закрытую модель ошибок
#     (ChainCorruptionError / VerifyFailedError) — обязанность
#     вызывающего компонента по плану §9 (никаких новых публичных
#     исключений — ТЗ R4-A §7);
#   * никакой записи, никакого исправления, никакого recovery;
#   * валидаторы калиброваны НА ТОЧНОЕ множество значений, которые
#     производят MetadataStore/AckStore/SegmentStore R4 (и только их):
#     они никогда не отвергают документ, записанный нормативным путём.

from typing import Mapping

__all__ = [
    "SCHEMA_JOURNAL_KEYS",
    "METADATA_FIELDS",
    "ACK_FIELDS",
    "METADATA_JOURNAL_ENTRY_FIELDS",
    "METADATA_SEGMENT_ENTRY_FIELDS",
    "ACK_BOUNDARY_ENTRY_FIELDS",
    "validate_segment_schema",
    "validate_metadata_schema",
    "validate_ack_schema",
]

# --- ключи журналов Mode N (сверка дрейфа с boundaries.JOURNAL_KEYS —
# --- тест test_closed_schemas; листовой модуль определяет их локально) --

SCHEMA_JOURNAL_KEYS = ("pj", "ej", "aj")

# --- закрытые словари значений сегмента (план §6.1 п.2/п.4) --------------

SEGMENT_JOURNAL_IDS = (
    "POSITION_JOURNAL",
    "EXECUTION_JOURNAL",
    "AUDIT_JOURNAL",
)
SEGMENT_FLUSH_PHASES = ("PJ", "EJ", "AJ")

# --- metadata v1: РОВНО 4 поля верхнего уровня (документ 2 §2) -----------

METADATA_FIELDS = (
    "meta_schema_version",
    "flush_generation",
    "prev_metadata_sha256",
    "journals",
)

# запись журнала в metadata — РОВНО 3 поля
METADATA_JOURNAL_ENTRY_FIELDS = frozenset({
    "segments", "last_record_index", "last_segment_digest",
})

# запись сегмента в перечне — РОВНО 4 поля
METADATA_SEGMENT_ENTRY_FIELDS = frozenset({
    "segment_name", "segment_digest", "first_record_index",
    "last_record_index",
})

# --- ACK v1: РОВНО 6 полей верхнего уровня (документ 2 §3) ---------------

ACK_FIELDS = (
    "ack_schema_version",
    "ack_index",
    "flush_generation",
    "metadata_content_sha256",
    "confirmed_boundary",
    "prev_ack_sha256",
)

# запись границы — РОВНО 3 поля
ACK_BOUNDARY_ENTRY_FIELDS = frozenset({
    "last_record_index", "last_segment_name", "last_segment_digest",
})

# GENESIS — единственное не-hex64 допустимое значение
# prev_segment_digest сегмента (Stage 0 §3.2 п.6; в metadata/ACK не
# используется — Q2)
_GENESIS = "GENESIS"

_HEX_DIGITS = frozenset("0123456789abcdef")


def _is_int(value):
    """int БЕЗ bool (bool — подкласс int; True == 1 маскировкой типов
    не допускается — ТЗ R4-A §6: «last_record_index — int, bool не
    допускается»)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_hex64(value):
    return isinstance(value, str) and len(value) == 64 and \
        all(ch in _HEX_DIGITS for ch in value)


def _fail(message):
    raise ValueError(message)


def _require_mapping(value, where):
    if not isinstance(value, Mapping):
        _fail(f"{where} must be a JSON object; got "
              f"{type(value).__name__}")


def _require_exact_keys(value, expected, where):
    actual = frozenset(value)
    if actual != expected:
        missing = sorted(expected - actual)
        unknown = sorted(actual - expected)
        _fail(
            f"{where} must contain exactly {sorted(expected)}; "
            f"missing={missing} unknown={unknown} (closed schema: no "
            "extra fields are accepted even with otherwise correct "
            "values)")


# --- segment v1: РОВНО 14 полей (ТЗ R4-A §4, ЗАДАЧА B) --------------------

def validate_segment_schema(document, *, segment_fields):
    """Закрытая схема segment v1 Mode N: точное множество ключей
    segment_fields (РОВНО 14 — перечень segment_store.SEGMENT_FIELDS),
    segment_schema_version == 1, корректные типы и положительные
    generation-счётчики, закрытые словари journal_id/flush_phase,
    типы границ/хешей (план §6.1; Q3 — никаких time-полей).

    Нарушение — ValueError; вызывающий компонент переводит в закрытую
    модель по плану §9. Проверка состава records (verbatim-огибающая)
    остаётся в Verify0 (JOURNAL_OWNERSHIP §2) — здесь только верхний
    уровень документа.
    """
    where = "segment"
    _require_mapping(document, where)
    _require_exact_keys(document, frozenset(segment_fields), where)

    version = document["segment_schema_version"]
    if not _is_int(version) or version != 1:
        _fail(f"{where}.segment_schema_version must be exactly 1 (int); "
              f"got {version!r}")

    journal_id = document["journal_id"]
    if not isinstance(journal_id, str) or \
            journal_id not in SEGMENT_JOURNAL_IDS:
        _fail(f"{where}.journal_id must be one of "
              f"{list(SEGMENT_JOURNAL_IDS)}; got {journal_id!r}")

    flush_phase = document["flush_phase"]
    if not isinstance(flush_phase, str) or \
            flush_phase not in SEGMENT_FLUSH_PHASES:
        _fail(f"{where}.flush_phase must be one of "
              f"{list(SEGMENT_FLUSH_PHASES)}; got {flush_phase!r}")

    for field in ("journal_local_generation", "flush_generation"):
        value = document[field]
        if not _is_int(value) or value < 1:
            _fail(f"{where}.{field} must be a positive int (generation "
                  f"counters start at 1; bool is not allowed); got "
                  f"{value!r}")

    for field in ("first_record_index", "last_record_index"):
        value = document[field]
        if not _is_int(value) or value < 0:
            _fail(f"{where}.{field} must be a non-negative int; got "
                  f"{value!r}")

    record_count = document["record_count"]
    if not _is_int(record_count) or record_count < 1:
        _fail(f"{where}.record_count must be a positive int (a segment "
              f"always carries at least one record); got {record_count!r}")

    records = document["records"]
    if not isinstance(records, list) or not records:
        _fail(f"{where}.records must be a non-empty list of verbatim "
              "journal records")
    for position, record in enumerate(records):
        if not isinstance(record, Mapping):
            _fail(f"{where}.records[{position}] must be a JSON object; "
                  f"got {type(record).__name__}")

    for field in ("first_record_sha256", "last_record_sha256",
                  "segment_digest"):
        value = document[field]
        if not _is_hex64(value):
            _fail(f"{where}.{field} must be a SHA-256 hex64 string; got "
                  f"{value!r}")

    prev_digest = document["prev_segment_digest"]
    if not isinstance(prev_digest, str) or \
            (prev_digest != _GENESIS and not _is_hex64(prev_digest)):
        _fail(f"{where}.prev_segment_digest must be the string "
              f"{_GENESIS!r} or a SHA-256 hex64 string; got "
              f"{prev_digest!r}")

    content = document["content_sha256"]
    if not _is_hex64(content):
        _fail(f"{where}.content_sha256 must be a SHA-256 hex64 string "
              f"(H2 stamp); got {content!r}")


# --- metadata v1: РОВНО 4 поля (ТЗ R4-A §5, ЗАДАЧА C) ---------------------

def validate_metadata_schema(document):
    """Закрытая схема metadata v1 Mode N (документ 2 §2; план §6.2/§6.6).

    Проверяется точный состав ключей и типов ВСЕХ уровней:
      * верхний уровень — РОВНО METADATA_FIELDS (4);
      * meta_schema_version == 1 (int, bool исключён);
      * flush_generation — положительный int;
      * prev_metadata_sha256 — null при G=1, hex64 при G>1;
      * journals — РОВНО ключи pj/ej/aj;
      * запись журнала — РОВНО {segments, last_record_index,
        last_segment_digest}; segments — список 0/1 элементов (D1);
        last_record_index — int (bool исключён) >= -1;
        last_segment_digest — null тогда и только тогда, когда граница
        нулевая (last_record_index == -1) — утверждённая форма Q2,
        иначе hex64 (carry-forward/сегмент цикла);
      * запись сегмента в перечне — РОВНО
        {segment_name, segment_digest, first_record_index,
        last_segment_digest-не входит}; segment_name — str;
        segment_digest — hex64; first/last_record_index — int >= 0.

    Применяется К РОВНО ТЕМ ЖЕ документам, которые производит
    MetadataStore (включая carry-forward и нулевую границу Q2);
    дополнительные поля не принимаются даже при корректных остальных
    значениях (ТЗ R4-A §5).
    """
    where = "metadata"
    _require_mapping(document, where)
    _require_exact_keys(document, frozenset(METADATA_FIELDS), where)

    version = document["meta_schema_version"]
    if not _is_int(version) or version != 1:
        _fail(f"{where}.meta_schema_version must be exactly 1 (int); "
              f"got {version!r}")

    generation = document["flush_generation"]
    if not _is_int(generation) or generation < 1:
        _fail(f"{where}.flush_generation must be a positive int; got "
              f"{generation!r}")

    prev_hash = document["prev_metadata_sha256"]
    if generation == 1:
        if prev_hash is not None:
            _fail(f"{where}.prev_metadata_sha256 must be null at G=1; "
                  f"got {prev_hash!r}")
    elif not _is_hex64(prev_hash):
        _fail(f"{where}.prev_metadata_sha256 must be a SHA-256 hex64 "
              f"string at G>1; got {prev_hash!r}")

    journals = document["journals"]
    _require_mapping(journals, f"{where}.journals")
    _require_exact_keys(
        journals, frozenset(SCHEMA_JOURNAL_KEYS), f"{where}.journals")

    for key in SCHEMA_JOURNAL_KEYS:
        _validate_metadata_journal_entry(
            journals[key], f"{where}.journals.{key}")


def _validate_metadata_journal_entry(entry, where):
    _require_mapping(entry, where)
    _require_exact_keys(
        entry, METADATA_JOURNAL_ENTRY_FIELDS, where)

    last_record_index = entry["last_record_index"]
    if not _is_int(last_record_index) or last_record_index < -1:
        _fail(f"{where}.last_record_index must be an int >= -1 (bool is "
              f"not allowed; -1 is the approved zero boundary Q2); got "
              f"{last_record_index!r}")

    last_segment_digest = entry["last_segment_digest"]
    if last_record_index == -1:
        if last_segment_digest is not None:
            _fail(f"{where}.last_segment_digest must be null for the "
                  f"zero boundary (last_record_index == -1, Q2); got "
                  f"{last_segment_digest!r}")
    elif not _is_hex64(last_segment_digest):
        _fail(f"{where}.last_segment_digest must be a SHA-256 hex64 "
              f"string when the journal has confirmed records; got "
              f"{last_segment_digest!r}")

    segments = entry["segments"]
    if not isinstance(segments, list):
        _fail(f"{where}.segments must be a list (0 or 1 entries, D1); "
              f"got {type(segments).__name__}")
    if len(segments) > 1:
        _fail(f"{where}.segments must contain at most ONE entry (R4 "
              f"writes at most one segment per journal per generation, "
              f"D1); got {len(segments)}")
    if segments and last_record_index == -1:
        _fail(f"{where}: a listed segment contradicts the zero boundary "
              f"(last_record_index == -1, Q2)")
    for position, segment_entry in enumerate(segments):
        _validate_metadata_segment_entry(
            segment_entry, f"{where}.segments[{position}]")


def _validate_metadata_segment_entry(segment_entry, where):
    _require_mapping(segment_entry, where)
    _require_exact_keys(
        segment_entry, METADATA_SEGMENT_ENTRY_FIELDS, where)

    segment_name = segment_entry["segment_name"]
    if not isinstance(segment_name, str) or not segment_name:
        _fail(f"{where}.segment_name must be a non-empty string; got "
              f"{segment_name!r}")

    segment_digest = segment_entry["segment_digest"]
    if not _is_hex64(segment_digest):
        _fail(f"{where}.segment_digest must be a SHA-256 hex64 string; "
              f"got {segment_digest!r}")

    for field in ("first_record_index", "last_record_index"):
        value = segment_entry[field]
        if not _is_int(value) or value < 0:
            _fail(f"{where}.{field} must be a non-negative int; got "
                  f"{value!r}")


# --- ACK v1: РОВНО 6 полей (ТЗ R4-A §6, ЗАДАЧА D) --------------------------

def validate_ack_schema(document, *, expected_generation):
    """Закрытая схема ACK v1 Mode N (документ 2 §3; план §6.3).

    expected_generation — поколение, которому ОБЯЗАН принадлежать
    документ (голова ACK-цепочки при read_head/resolve_confirmed_state;
    G-1 для предыдущего подтверждённого ACK).

    Проверяется точный состав ключей и типов:
      * верхний уровень — РОВНО ACK_FIELDS (6); witness_content_sha256
        и любые иные дополнительные поля не принимаются (B-1/B-3;
        ТЗ R4-A §6 «Не вводить witness»);
      * ack_schema_version == 1 (int, bool исключён);
      * ack_index == flush_generation == expected_generation
        (тождество документ 2 §3);
      * metadata_content_sha256 — hex64;
      * prev_ack_sha256 — null при G=1, hex64 при G>1;
      * confirmed_boundary — РОВНО ключи pj/ej/aj;
      * запись границы — РОВНО {last_record_index, last_segment_name,
        last_segment_digest}; last_record_index — int (bool исключён)
        >= -1; last_segment_name/last_segment_digest — null тогда и
        только тогда, когда граница нулевая (Q2), иначе строки
        (digest — hex64).

    Применяется К РОВНО ТЕМ ЖЕ документам, которые производит
    AckStore.commit_ack; дополнительные поля не принимаются даже при
    корректных остальных значениях (ТЗ R4-A §6).
    """
    where = "ack"
    _require_mapping(document, where)
    _require_exact_keys(document, frozenset(ACK_FIELDS), where)

    if not _is_int(expected_generation) or expected_generation < 1:
        _fail(f"internal: expected_generation must be a positive int; "
              f"got {expected_generation!r}")

    version = document["ack_schema_version"]
    if not _is_int(version) or version != 1:
        _fail(f"{where}.ack_schema_version must be exactly 1 (int); "
              f"got {version!r}")

    for field in ("ack_index", "flush_generation"):
        value = document[field]
        if not _is_int(value) or value != expected_generation:
            _fail(f"{where}.{field} must equal {expected_generation} "
                  f"(ack_index == flush_generation == G, document 2 §3); "
                  f"got {value!r}")

    metadata_hash = document["metadata_content_sha256"]
    if not _is_hex64(metadata_hash):
        _fail(f"{where}.metadata_content_sha256 must be a SHA-256 hex64 "
              f"string; got {metadata_hash!r}")

    prev_hash = document["prev_ack_sha256"]
    if expected_generation == 1:
        if prev_hash is not None:
            _fail(f"{where}.prev_ack_sha256 must be null at G=1; got "
                  f"{prev_hash!r}")
    elif not _is_hex64(prev_hash):
        _fail(f"{where}.prev_ack_sha256 must be a SHA-256 hex64 string "
              f"at G>1; got {prev_hash!r}")

    boundary = document["confirmed_boundary"]
    _require_mapping(boundary, f"{where}.confirmed_boundary")
    _require_exact_keys(
        boundary, frozenset(SCHEMA_JOURNAL_KEYS),
        f"{where}.confirmed_boundary")

    for key in SCHEMA_JOURNAL_KEYS:
        _validate_ack_boundary_entry(
            boundary[key], f"{where}.confirmed_boundary.{key}")


def _validate_ack_boundary_entry(entry, where):
    _require_mapping(entry, where)
    _require_exact_keys(entry, ACK_BOUNDARY_ENTRY_FIELDS, where)

    last_record_index = entry["last_record_index"]
    if not _is_int(last_record_index) or last_record_index < -1:
        _fail(f"{where}.last_record_index must be an int >= -1 (bool is "
              f"not allowed; -1 is the approved zero boundary Q2); got "
              f"{last_record_index!r}")

    zero_boundary = last_record_index == -1
    for field in ("last_segment_name", "last_segment_digest"):
        value = entry[field]
        if zero_boundary:
            if value is not None:
                _fail(f"{where}.{field} must be null for the zero "
                      f"boundary (last_record_index == -1, Q2); got "
                      f"{value!r}")
        elif field == "last_segment_name":
            if not isinstance(value, str) or not value:
                _fail(f"{where}.{field} must be a non-empty string when "
                      f"the journal has confirmed records; got {value!r}")
        elif not _is_hex64(value):
            _fail(f"{where}.{field} must be a SHA-256 hex64 string when "
                  f"the journal has confirmed records; got {value!r}")
