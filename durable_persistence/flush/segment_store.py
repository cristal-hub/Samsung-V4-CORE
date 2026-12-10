# durable_persistence/flush/segment_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — SEGMENTSTORE (ФАЗЫ 1–3 ЦИКЛА)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * Stage 0 STORAGE_DESIGN.md §3.2 — сегментная схема (в Mode N
#     применяется в сужении Q3: РОВНО 14 полей, БЕЗ
#     storage_created_at_utc — никаких time-полей);
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §1/§6/§9 (документ 2) —
#     расположение по D2, ровно один сегмент журнала на цикл, никакой
#     сортировки EJ, никаких time-полей/UUID/temp-файлов;
#   * R4_IMPLEMENTATION_PLAN.md §4.2 (API), §5.1 (D2), §6.1 (схема 14
#     полей), §6.5 (Q1: <n> внутри поколения, journal_local_generation —
#     сквозная нумерация), §7.1–7.2 (формулы), §8.1–8.3 (0B: pre-flight
#     до первой записи; defense-in-depth в SegmentStore; запись только
#     через R2).
#
# Границы: не создаёт каталогов (Stage 0 §3.1; durable_write_once шаг 0
# требует существования каталога — раскладка создана init R3-C); не
# пишет в слои; не интерпретирует payload; не создаёт сегмент при пустой
# дельте (решение принимает координатор ДО вызова); не добавляет
# time-полей (Q3); запись — ТОЛЬКО примитив R2 write-once (замена,
# усечение, переименование и временные файлы-посредники отсутствуют по
# построению; ТЗ R4 §6.2).

import os
from dataclasses import dataclass
from typing import Mapping, Sequence

from audit_ledger.dictionaries import LAYER_EXECUTION, LAYER_POSITION
from audit_ledger.journal import journal_record_identity_payload
from audit_ledger.reconcile import record_identity_for_digest
from durable_persistence.platform.durable_write_once import (
    durable_write_once,
)
from durable_persistence.storage.format_manifest import (
    JOURNALS_DIRNAME,
)
from durable_persistence.flush.boundaries import (
    DIGEST_LAYER_BY_KEY,
    FLUSH_PHASE_BY_KEY,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_ID_BY_KEY,
    JOURNAL_KEYS,
    ensure_component_directory,
    list_segment_names,
    parse_segment_name,
    read_confirmed_metadata_document,
    segment_name,
)
from durable_persistence.flush.serialization import canonical_bytes
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (
    jsonable_copy,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
)

__all__ = ["GENESIS", "SEGMENT_SCHEMA_VERSION", "SegmentEnvelope",
           "SegmentStore"]

# prev_segment_digest первого сегмента журнала (Stage 0 §3.2 п.6) —
# единый источник константы: boundaries.GENESIS (реэкспорт публичной
# поверхности).
from durable_persistence.flush.boundaries import GENESIS  # noqa: E402

SEGMENT_SCHEMA_VERSION = 1

# РОВНО 14 полей сегмента v1 Mode N (план §6.1; Q3: поле
# storage_created_at_utc ПОЛНОСТЬЮ ОТСУТСТВУЕТ; появление любого иного
# поля — отказ strict-парсера/схемы).
SEGMENT_FIELDS = (
    "segment_schema_version",
    "journal_id",
    "flush_phase",
    "journal_local_generation",
    "flush_generation",
    "first_record_index",
    "last_record_index",
    "record_count",
    "records",
    "first_record_sha256",
    "last_record_sha256",
    "segment_digest",
    "prev_segment_digest",
    "content_sha256",
)


@dataclass(frozen=True)
class SegmentEnvelope:
    """Огибающая записанного сегмента (план §4.2; документ 4 §2)."""

    journal: str            # "pj" | "ej" | "aj"
    generation: int
    segment_name: str
    first_record_index: int
    last_record_index: int
    record_count: int
    segment_digest: str
    prev_segment_digest: str


def _digest_layer(key):
    if key == "aj":
        return None
    return LAYER_POSITION if DIGEST_LAYER_BY_KEY[key] == "POSITION" \
        else LAYER_EXECUTION


def compute_segment_digest(key, records):
    """segment_digest по композиции digest() ИСТОЧНИКА (план §7.2;
    Stage 0 §3.2 п.5; формулы источников НЕ изменяются):
      * PJ/EJ — canonical_sha256(список six-field identity-форм);
      * AJ — canonical_sha256(список journal_record_identity_payload).
    """
    if key == "aj":
        return canonical_sha256(
            [journal_record_identity_payload(record) for record in records])
    layer = _digest_layer(key)
    return canonical_sha256(
        [record_identity_for_digest(layer, record) for record in records])


def _validate_generation(generation):
    if isinstance(generation, bool) or not isinstance(generation, int) \
            or generation < 1:
        raise ValueError(
            "generation must be a positive int (flush generation "
            f"starts at 1); got {generation!r}")


class SegmentStore:
    """Запись сегментов трёх журналов (фазы 1–3; план §4.2).

    Пишет РОВНО ОДИН сегмент журнала за вызов через R2
    durable_write_once (CreateFileW(CREATE_NEW) → WriteFile →
    FlushFileBuffers → CloseHandle; без ретрая на ERROR_FILE_EXISTS).
    Существующие ошибки R2 (WriteOnceViolationError/StorageIOError)
    передаются как есть (закрытая модель документа 4 §6).
    """

    def __init__(self, root, *, api=None) -> None:
        """root — проверенная модель StorageRoot (R3); api —
        fault-injection seam, прозрачно в R2 (прецедент R3)."""
        self._root = root
        self._api = api

    def _journal_directory(self, key):
        return ensure_component_directory(
            self._root.path, JOURNALS_DIRNAME,
            JOURNAL_DIRECTORY_BY_KEY[key])

    def _resolve_journal_state(self, key, generation):
        """Состояние журнала для сборки сегмента (Q1; план §4.2/§6.5):
        journal_local_generation = предыдущий номер сегмента журнала + 1
        (или 1); prev_segment_digest — из фактического предыдущего
        сегмента ЭТОГО журнала (поколения < G; Stage 0 §3.2 п.6), иначе
        "GENESIS".

        Defense-in-depth повторная резолюция по факту: обязательная
        резолюция выполнена координатором в PRE-FLIGHT §8.1 п.7
        (resolve_prev_segment_state — до первой записи, ноль эффектов
        при отказе); здесь та же привязка к подтверждённому
        metadata(G-1) — расхождение/повреждение между pre-flight и
        фазой 1 → ChainCorruptionError («сборка prev-связей», план §9;
        fail-closed отказ ЦИКЛА).
        """
        from durable_persistence.flush.boundaries import (
            resolve_prev_segment_state,
        )
        return resolve_prev_segment_state(
            self._root.path, key, generation)

    def write_segment(self, journal, *, generation, records):
        """Фаза 1/2/3 (план §4.2; документ 4 §2).

        records — verbatim deep-frozen Mapping-формы (snapshot
        координатора, §8.1 п.4). ОБЯЗАТЕЛЬНАЯ проверка формы/порядка/
        границ ВСЕХ suffix выполнена координатором в PRE-FLIGHT
        VALIDATION до фазы 1 (0B §8.1 п.5–7); ниже — ТОЛЬКО
        defense-in-depth повторная проверка локальных инвариантов
        (не сортирует, не фильтрует).

        Отказы:
          * пустая records → ValueError контракта вызова (сегмент не
            создаётся — решение empty-дельте принимает координатор ДО
            вызова);
          * несмежные record_index → SegmentOrderError
            (defense-in-depth, H76-B-21N);
          * имя существует → WriteOnceViolationError
            (ERROR_FILE_EXISTS, без ретрая);
          * IO/disk-full → StorageIOError (fail-closed отказ ЦИКЛА до
            ACK).

        Пустая дельта журнала НЕ создаёт сегмент (Stage 0 §3.2 п.9;
        документ 2 §6) — координатор не вызывает write_segment с пустым
        suffix.
        """
        from durable_persistence.flush.errors import SegmentOrderError
        from durable_persistence.flush.journal_sources import (
            validate_record_envelope,
        )

        if journal not in JOURNAL_KEYS:
            raise ValueError(
                f"journal must be one of 'pj'|'ej'|'aj'; got {journal!r}")
        _validate_generation(generation)
        if not isinstance(records, Sequence) or \
                isinstance(records, (str, bytes)):
            raise ValueError(
                "records must be a Sequence of verbatim journal record "
                f"mappings; got {type(records).__name__}")
        record_items = list(records)
        if not record_items:
            raise ValueError(
                "records must be non-empty: an empty journal delta "
                "creates NO segment (decision belongs to the "
                "coordinator before the call; Stage 0 §3.2 п.9)")

        # --- defense-in-depth: локальные инварианты входа (0B; план
        # §8.2 — новых обязательных проверок входа в фазах 1–3 нет,
        # обязательная проверка всех suffix выполнена pre-flight) ------
        for record in record_items:
            validate_record_envelope(record)
        for position, record in enumerate(record_items):
            if record["record_index"] != \
                    record_items[0]["record_index"] + position:
                raise SegmentOrderError(
                    "record_index adjacency violated inside the "
                    f"{journal!r} suffix at position {position}: "
                    f"expected "
                    f"{record_items[0]['record_index'] + position}, got "
                    f"{record['record_index']} (no sorting is ever "
                    "applied to mask the error)")

        # --- состояние журнала по фактическим файлам (Q1) ---------------
        journal_local_generation, prev_segment_digest = \
            self._resolve_journal_state(journal, generation)

        # --- verbatim-записи (jsonable_copy разворачивает deep-frozen
        # контейнеры; содержимое и порядок без изменений) ----------------
        verbatim = [jsonable_copy(record) for record in record_items]
        first_index = verbatim[0]["record_index"]
        last_index = verbatim[-1]["record_index"]

        document = {
            "segment_schema_version": SEGMENT_SCHEMA_VERSION,
            "journal_id": JOURNAL_ID_BY_KEY[journal],
            "flush_phase": FLUSH_PHASE_BY_KEY[journal],
            "journal_local_generation": journal_local_generation,
            "flush_generation": generation,
            "first_record_index": first_index,
            "last_record_index": last_index,
            "record_count": len(verbatim),
            "records": verbatim,
            "first_record_sha256": verbatim[0]["record_sha256"],
            "last_record_sha256": verbatim[-1]["record_sha256"],
            "segment_digest": compute_segment_digest(journal, verbatim),
            "prev_segment_digest": prev_segment_digest,
        }
        # content_sha256 — штамп H2 stamp_document (tamper-evidence
        # файла, Stage 0 §3.2 п.7; план §7.2).
        stamped = stamp_document(document)
        payload = canonical_bytes(stamped)

        journal_dir = self._journal_directory(journal)
        name = segment_name(generation, 1)
        durable_write_once(journal_dir, name, payload, _api=self._api)

        return SegmentEnvelope(
            journal=journal,
            generation=generation,
            segment_name=name,
            first_record_index=first_index,
            last_record_index=last_index,
            record_count=len(verbatim),
            segment_digest=document["segment_digest"],
            prev_segment_digest=prev_segment_digest,
        )
