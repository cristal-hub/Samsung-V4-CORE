# durable_persistence/recovery/segment_inventory.py
# SAMSUNG V4 CORE — H7.6 — R5 — ГЕЙТ N4: СЕГМЕНТЫ, ШТАМПЫ, DIGEST,
# RECORD_INDEX-НЕПРЕРЫВНОСТЬ, ГРАНИЦЫ, ИНВЕНТАРЬ ХВОСТА
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * документ 2 §7 N4 — все сегменты metadata-перечней существуют;
#     content-хеши/огибающие валидны (segment_digest,
#     prev_segment_digest, границы record_index); никакие сегменты вне
#     metadata-перечней не существуют за границей K; сегмент
#     отсутствует → H76-B-32N; digest/огибающая → H76-B-33N; артефакты
#     ПОСЛЕ ack K → неподтверждённый хвост → H76-B-31N;
#   * план §6.1 Шаг 3 (3a–3e), §6.3 (сквозная непрерывность 0..n−1
#     БЕЗ сортировки; нулевой журнал Q2), §6.5 (переиспользование),
#     §15 (карта отказов: дыра/дубль/перестановка record_index —
#     ChainCorruptionError-семантика INDEX_DISCONTINUITY, H76-B-14/22);
#   * Stage 0 STORAGE_DESIGN §3.2 (сегментная схема; GENESIS — первый
#     сегмент журнала); документ 2 §1.2 (частичные файлы: имя ≤ K →
#     H76-B-33N; имя > K → хвост H76-B-31N).
#
# Переиспользование: parse_canonical_bytes (R4-A),
# validate_segment_schema (R4-A schemas), verify_document_stamp (H2),
# compute_segment_digest/SEGMENT_FIELDS/GENESIS (R4 segment_store),
# validate_record_envelope (R4 journal_sources), list_segment_names/
# parse_segment_name/JournalBoundary-структуры (R4 boundaries).
#
# Границы: ТОЛЬКО чтение; порядок сегментов — по journal_local_
# generation/перечням (никакой сортировки записей для сокрытия
# дефектов); хвостовые артефакты НЕ читаются как история и НЕ
# верифицируются (план §5 правило 3); никаких новых исключений/кодов.

import os
from dataclasses import dataclass
from typing import Tuple

from durable_persistence.storage.format_manifest import JOURNALS_DIRNAME
from durable_persistence.flush.boundaries import (
    FLUSH_PHASE_BY_KEY,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_ID_BY_KEY,
    JOURNAL_KEYS,
    ack_name,
    ensure_component_directory,
    list_segment_names,
    parse_segment_name,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.flush.schemas import validate_segment_schema
from durable_persistence.flush.journal_sources import (
    validate_record_envelope,
)
from durable_persistence.flush.segment_store import (
    GENESIS,
    SEGMENT_FIELDS,
    compute_segment_digest,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    verify_document_stamp,
)
from durable_persistence.recovery.errors import (
    ChainCorruptionError,
    PersistenceError,
)
from durable_persistence.recovery.results import GateCounters

__all__ = ["SegmentInventoryResult", "verify_segment_inventory"]


@dataclass(frozen=True)
class SegmentInventoryResult:
    """Результат гейта N4 (план §6.1 Шаг 3).

    per_journal_documents — проверенные сегменты подтверждённой
    истории по журналам: ключ → кортеж (имя, документ) в порядке
    перечней metadata 1..boundary_generation; segments_checked —
    всего проверенных сегментов; tail_segment_names — имена сегментов
    за границей (generation > boundary_generation; неподтверждённый
    хвост, содержимое НЕ верифицируется).
    """

    per_journal_documents: dict
    segments_checked: int
    tail_segment_names: Tuple[str, ...]


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def _fail(message):
    from durable_persistence.recovery.errors import ChainCorruptionError
    raise ChainCorruptionError(message)


def _fail_index(message):
    """Дыра/дубль/перестановка record_index (план §15:
    ChainCorruptionError-семантика INDEX_DISCONTINUITY; H76-B-14/22)."""
    from durable_persistence.recovery.errors import ChainCorruptionError
    raise ChainCorruptionError(
        f"{message} (INDEX_DISCONTINUITY; H76-B-14/22-семантика)")


def _verify_listed_segment(root_path, key, position, generation,
                           seg_entry, previous_document, journal_dir):
    """Полная N4-проверка одного перечисленного сегмента
    (план §6.1 Шаг 3a; чек-лист зеркален VERIFY-0 R4 — §8.6 — но
    читает ПОДТВЕРЖДЁННУЮ историю перечней 1..K)."""
    from durable_persistence.recovery.errors import (
        ChainCorruptionError,
        ConfirmedArtifactMissingError,
    )

    name = seg_entry["segment_name"]
    path = os.path.join(journal_dir, name)
    if not os.path.isfile(path):
        raise ConfirmedArtifactMissingError(
            f"confirmed segment {name!r} listed in "
            f"metadata-{generation:06d}.journals.{key}.segments is "
            f"missing: {path!r} (H76-B-32N; the confirmed chain does "
            "not resolve; DC-16-семантика)")
    parsed_name = parse_segment_name(name)
    if parsed_name is None or parsed_name[0] != generation:
        _fail(
            f"segment name {name!r} does not belong to the listing "
            f"generation {generation} (H76-B-33N)")
    try:
        raw = _read_bytes(path)
    except OSError as exc:
        _fail(f"segment {name!r} read failed (H76-B-33N): {exc}")
    try:
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        _fail(f"segment {name!r} does not parse as strict canonical "
              f"JSON (H76-B-33N): {exc}")
    try:
        validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)
    except ValueError as exc:
        _fail(f"segment {name!r} violates the closed segment v1 schema "
              f"(exactly {len(SEGMENT_FIELDS)} fields) (H76-B-33N): "
              f"{exc}")
    try:
        verify_document_stamp(document)
    except Exception as exc:
        _fail(f"segment {name!r} content_sha256 stamp does not verify "
              f"(tamper evidence, H2) (H76-B-33N): {exc}")
    if document["flush_generation"] != generation:
        _fail(f"segment {name!r} flush_generation "
              f"{document['flush_generation']!r} != listing generation "
              f"{generation} (H76-B-33N)")
    if document["journal_id"] != JOURNAL_ID_BY_KEY[key]:
        _fail(f"segment {name!r} journal_id "
              f"{document['journal_id']!r} != "
              f"{JOURNAL_ID_BY_KEY[key]!r} (H76-B-33N)")
    if document["flush_phase"] != FLUSH_PHASE_BY_KEY[key]:
        _fail(f"segment {name!r} flush_phase "
              f"{document['flush_phase']!r} != "
              f"{FLUSH_PHASE_BY_KEY[key]!r} (H76-B-33N)")

    records = document["records"]
    for record in records:
        try:
            validate_record_envelope(record)
        except ValueError as exc:
            _fail(f"segment {name!r} records must carry the exact "
                  f"8-field journal envelope (H76-B-33N): {exc}")
    first_index = records[0]["record_index"]
    last_index = records[-1]["record_index"]
    if document["record_count"] != len(records):
        _fail(f"segment {name!r} record_count "
              f"{document['record_count']!r} != len(records) "
              f"{len(records)} (H76-B-33N)")
    if document["first_record_index"] != first_index or \
            document["last_record_index"] != last_index:
        _fail(f"segment {name!r} first/last_record_index disagree with "
              f"its records (H76-B-33N)")
    for record_position, record in enumerate(records):
        expected_index = first_index + record_position
        if record["record_index"] != expected_index:
            _fail_index(
                f"segment {name!r} records are not adjacent in original "
                f"order: position {record_position} expected "
                f"record_index {expected_index}, got "
                f"{record['record_index']} (no sorting is ever applied "
                "to mask the error)")
    if document["first_record_sha256"] != records[0]["record_sha256"] \
            or document["last_record_sha256"] != \
            records[-1]["record_sha256"]:
        _fail(f"segment {name!r} first/last_record_sha256 disagree with "
              f"the verbatim record values (H76-B-33N)")

    recomputed = compute_segment_digest(key, records)
    if recomputed != document["segment_digest"]:
        _fail(f"segment {name!r} segment_digest mismatch: recomputed "
              f"{recomputed!r}, declared "
              f"{document['segment_digest']!r} (H76-B-33N)")
    if recomputed != seg_entry["segment_digest"]:
        _fail(f"segment {name!r} segment_digest mismatch with the "
              f"metadata-{generation:06d} listing: recomputed "
              f"{recomputed!r}, metadata "
              f"{seg_entry['segment_digest']!r} (H76-B-33N)")

    if position == 0:
        expected_prev = GENESIS
    else:
        expected_prev = previous_document["segment_digest"]
    if document["prev_segment_digest"] != expected_prev:
        _fail(f"segment {name!r} prev_segment_digest mismatch for "
              f"journal {key!r}: declared "
              f"{document['prev_segment_digest']!r}, expected "
              f"{expected_prev!r} (H76-B-33N)")
    if document["journal_local_generation"] != position + 1:
        _fail(f"segment {name!r} journal_local_generation "
              f"{document['journal_local_generation']!r} != "
              f"{position + 1} (the confirmed segment sequence of "
              f"journal {key!r} must be consecutive; Q1) (H76-B-33N)")

    if seg_entry["first_record_index"] != first_index or \
            seg_entry["last_record_index"] != last_index:
        _fail(f"metadata-{generation:06d}.journals.{key}.segments[0] "
              f"boundary disagrees with the actual segment {name!r} "
              f"(H76-B-33N)")
    if position == 0 and first_index != 0:
        _fail_index(
            f"first confirmed segment of journal {key!r} starts at "
            f"record_index {first_index}; the journal history must "
            "start at 0")
    if position > 0 and first_index != \
            previous_document["last_record_index"] + 1:
        _fail_index(
            f"segment {name!r} first_record_index {first_index} != "
            "previous confirmed segment last_record_index + 1 "
            f"({previous_document['last_record_index'] + 1}) for "
            f"journal {key!r}")
    return document


def verify_segment_inventory(root_path, ack_documents, metadata_documents,
                             *, boundary_generation):
    """Гейт N4 (план §6.1 Шаг 3a–3e; документ 2 §7 N4).

    ack_documents — ack-документы 1..boundary_generation (у каскада
    кандидата N-07(в) — включая документ кандидата);
    metadata_documents — metadata-документы тех же поколений;
    boundary_generation — подтверждённая граница K (или поколение
    валидированного кандидата).

    Проверки:
      3a. каждый сегмент перечней metadata(1..boundary) существует
          (H76-B-32N), strict parse + закрытая схема + штамп H2 +
          согласованность journal_id/flush_phase/поколений + пересчёт
          segment_digest (композиция digest() ИСТОЧНИКА) +
          prev_segment_digest-цепочка (первый — "GENESIS") +
          journal_local_generation ( consecutive, Q1);
      3b. сквозная непрерывность record_index журнала 0..n−1 без
          дыр/дублей/перестановок (INDEX_DISCONTINUITY,
          H76-B-14/22-семантика; БЕЗ сортировки);
      3c. финальные границы == confirmed_boundary последнего ack
          (несовпадение → H76-B-33N; нулевой журнал — форма Q2);
      3e. сегменты за границей (generation > boundary_generation) →
          tail_segment_names (неподтверждённый хвост; содержимое НЕ
          верифицируется); сегменты ВНУТРИ границы вне перечней →
          ChainCorruptionError (H76-B-33N).

    ТОЛЬКО чтение; порядок — по перечням metadata (никакой сортировки
    записей для сокрытия дефектов).
    """
    per_journal_documents = {}
    segments_checked = [0]
    tail_names = []
    try:
        return _verify_all_journals(root_path, ack_documents,
                                    metadata_documents, boundary_generation,
                                    per_journal_documents, segments_checked,
                                    tail_names)
    except PersistenceError as exc:
        if not hasattr(exc, "recovery_progress"):
            exc.recovery_progress = GateCounters(
                acks_checked=len(ack_documents),
                metadata_checked=len(metadata_documents),
                segments_checked=segments_checked[0])
        raise


def _verify_all_journals(root_path, ack_documents, metadata_documents,
                         boundary_generation, per_journal_documents,
                         segments_checked, tail_names):
    """segments_checked — одноэлементный список-счётчик (прогресс
    доступен обёртке при отказе)."""
    for key in JOURNAL_KEYS:
        journal_dir = ensure_component_directory(
            root_path, JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[key])
        listed = []
        for position, metadata_document in enumerate(metadata_documents):
            generation = position + 1
            entry = metadata_document["journals"][key]
            segments = entry["segments"]
            if segments:
                if entry["last_record_index"] != \
                        segments[0]["last_record_index"] or \
                        entry["last_segment_digest"] != \
                        segments[0]["segment_digest"]:
                    _fail(
                        f"metadata-{generation:06d}.journals.{key} "
                        "entry disagrees with its own segment listing "
                        "(H76-B-33N)")
                listed.append((generation, segments[0]))
        on_disk = list_segment_names(journal_dir)
        listed_names = set()
        verified = []
        previous_document = None
        for position, (generation, seg_entry) in enumerate(listed):
            name = seg_entry["segment_name"]
            listed_names.add(name)
            document = _verify_listed_segment(
                root_path, key, position, generation, seg_entry,
                previous_document, journal_dir)
            verified.append((name, document))
            previous_document = document
        for name in on_disk:
            if name in listed_names:
                continue
            parsed = parse_segment_name(name)
            segment_generation = parsed[0] if parsed is not None else None
            if segment_generation is not None and \
                    segment_generation <= boundary_generation:
                _fail(
                    f"journal {key!r} contains segment {name!r} within "
                    f"the confirmed range (generation "
                    f"{segment_generation} ≤ boundary "
                    f"{boundary_generation}) that is not listed in any "
                    "confirmed metadata (H76-B-33N)")
            tail_names.append(f"{JOURNALS_DIRNAME}/"
                              f"{JOURNAL_DIRECTORY_BY_KEY[key]}/{name}")
        per_journal_documents[key] = tuple(verified)
        segments_checked[0] += len(verified)

        if not ack_documents:
            # K=0: подтверждённых ack нет; перечней нет (computed —
            # нулевая форма Q2); сегменты на диске за границей 0
            # классифицированы выше как хвост.
            per_journal_documents[key] = tuple(verified)
            segments_checked[0] += len(verified)
            continue
        final_ack = ack_documents[-1]
        ack_boundary = final_ack["confirmed_boundary"][key]
        if verified:
            last_name, last_document = verified[-1]
            computed = (last_document["last_record_index"],
                        last_name,
                        last_document["segment_digest"])
        else:
            computed = (-1, None, None)
        actual = (ack_boundary["last_record_index"],
                  ack_boundary["last_segment_name"],
                  ack_boundary["last_segment_digest"])
        if computed != actual:
            raise ChainCorruptionError(
                f"journal {key!r} final boundary disagrees with the "
                f"confirmed_boundary of {ack_name(boundary_generation)}"
                f": computed {computed!r}, confirmed {actual!r} "
                "(H76-B-33N; zero boundary Q2 for journals without "
                "confirmed segments)")
    return SegmentInventoryResult(
        per_journal_documents=per_journal_documents,
        segments_checked=segments_checked[0],
        tail_segment_names=tuple(sorted(tail_names)),
    )
