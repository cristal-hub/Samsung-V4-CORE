# durable_persistence/flush/metadata_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — METADATASTORE (ФАЗА 4 ЦИКЛА)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §2 (документ 2) — schema
#     meta_schema_version = 1; metadata — МАНИФЕСТ, НЕ подтверждение;
#     НЕ содержит ссылок на ACK (ацикличность §5) и witness-полей;
#   * документ 2 §6 фаза 4 — перечень СЕГМЕНТОВ ЦИКЛА G (НЕ cumulative);
#     пустая дельта → segments = [], boundary — carry-forward;
#   * R4_IMPLEMENTATION_PLAN.md §4.2 (API), §6.2 (полная схема + пример),
#     §6.6 (carry-forward и нулевая граница Q2), §8.2 (фаза 4 ВСЕГДА);
#   * ТЗ CORRECTION R4-A §5 (ЗАДАЧА C) — ЗАКРЫТАЯ схема metadata v1:
#     РОВНО 4 поля верхнего уровня; journals — РОВНО pj/ej/aj; запись
#     журнала — РОВНО {segments, last_record_index,
#     last_segment_digest}; запись сегмента — РОВНО {segment_name,
#     segment_digest, first_record_index, last_record_index}; точная
#     проверка состава ключей и типов (единый источник —
#     durable_persistence/flush/schemas.py); никакие дополнительные
#     поля не принимаются даже при корректных остальных значениях.
#
# Границы: prev_metadata_sha256 — canonical content hash ФАКТИЧЕСКОГО
# файла metadata-<G-1>.json (G>1); G=1 → null (НЕ строка "GENESIS" —
# Q2); фиктивные сегменты не создаются; запись — ТОЛЬКО durable_write_once.

import os
from typing import Mapping

from durable_persistence.platform.durable_write_once import (
    durable_write_once,
)
from durable_persistence.storage.format_manifest import METADATA_DIRNAME
from durable_persistence.flush.boundaries import (
    JOURNAL_KEYS,
    SORTED_JOURNAL_KEYS,
    ensure_component_directory,
    metadata_name,
    read_confirmed_metadata_document,
    zero_metadata_journal_entry,
)
from durable_persistence.flush.schemas import (
    METADATA_FIELDS,
    METADATA_JOURNAL_ENTRY_FIELDS,
    validate_metadata_schema,
)
from durable_persistence.flush.serialization import canonical_bytes

__all__ = ["META_SCHEMA_VERSION", "METADATA_FIELDS", "MetadataStore"]

META_SCHEMA_VERSION = 1

# РОВНО 4 поля верхнего уровня metadata v1 Mode N (документ 2 §2; план
# §6.2; ТЗ CORRECTION R4-A §5); journals — ровно ключи pj/ej/aj; запись
# журнала — ровно {segments, last_record_index, last_segment_digest};
# никаких time/profile/witness-полей (документ 2 §9 п.1–2). Перечень
# полей — ЕДИНЫЙ источник durable_persistence/flush/schemas.py
# (реэкспорт сохраняет публичную поверхность: METADATA_FIELDS
# импортируется из этого модуля тестами и планом §4.2).


def _validate_generation(generation):
    if isinstance(generation, bool) or not isinstance(generation, int) \
            or generation < 1:
        raise ValueError(
            "generation must be a positive int (flush generation "
            f"starts at 1); got {generation!r}")


class MetadataStore:
    """Сборка и write-once запись metadata-<G>.json (фаза 4; план
    §4.2). Metadata НЕ является подтверждением (документ 2 §2)."""

    def __init__(self, root, *, api=None) -> None:
        """root — проверенная модель StorageRoot (R3); api —
        fault-injection seam, прозрачно в R2 (прецедент R3)."""
        self._root = root
        self._api = api

    def _metadata_directory(self):
        return ensure_component_directory(self._root.path, METADATA_DIRNAME)

    def write_metadata(self, generation, *, segment_manifest) -> Mapping:
        """Фаза 4 (план §4.2; документ 2 §2/§6 фаза 4).

        segment_manifest — перечень сегментов ЦИКЛА G по трём журналам:
        Mapping с ключами ровно pj/ej/aj, значения — последовательности
        SegmentEnvelope (0 или 1 элемент на журнал при D1; >1 —
        ValueError: R4 создаёт максимум один сегмент каждого журнала за
        поколение).

        Собирает metadata-<G>.json:
          * prev_metadata_sha256 — canonical content hash фактического
            файла metadata-<G-1>.json; G>1 и файл отсутствует →
            ChainCorruptionError; G=1 → null (документ 2 §2);
          * для непустой дельты: segments = [огибающая сегмента],
            last_record_index/last_segment_digest — от сегмента цикла;
          * для пустой дельты: segments = [] и carry-forward границ из
            metadata(G-1) (план §6.6); для G=1 — утверждённая нулевая
            граница Q2 ({last_record_index: -1, last_segment_digest:
            null}); фиктивные сегменты НЕ создаются; строка "GENESIS"
            НЕ используется.

        Запись — ТОЛЬКО durable_write_once; возвращает собранный
        документ (БЕЗ штампа — документ 2 §2; план §6.2).
        """
        from durable_persistence.flush.errors import ChainCorruptionError
        from durable_persistence.flush.segment_store import SegmentEnvelope

        _validate_generation(generation)
        if not isinstance(segment_manifest, Mapping) or \
                tuple(sorted(segment_manifest)) != SORTED_JOURNAL_KEYS:
            raise ValueError(
                "segment_manifest must map exactly ('ej', 'aj', 'pj') "
                f"journal keys; got {sorted(segment_manifest) if isinstance(segment_manifest, Mapping) else type(segment_manifest).__name__}")

        # --- prev-связь по фактическому файлу (план §4.2; документ 2
        # §2) --------------------------------------------------------------
        if generation == 1:
            prev_metadata_sha256 = None
            previous_document = None
        else:
            previous_document = read_confirmed_metadata_document(
                self._root.path, generation - 1)
            prev_journals = previous_document.get("journals")
            if not isinstance(prev_journals, Mapping) or \
                    tuple(sorted(prev_journals)) != SORTED_JOURNAL_KEYS:
                raise ChainCorruptionError(
                    f"confirmed metadata-{generation - 1:06d}.json "
                    f"journals must map exactly {JOURNAL_KEYS}")
            from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical \
                import canonical_sha256
            prev_metadata_sha256 = canonical_sha256(previous_document)

        journals = {}
        for key in JOURNAL_KEYS:
            envelopes = tuple(segment_manifest[key])
            for envelope in envelopes:
                if not isinstance(envelope, SegmentEnvelope):
                    raise ValueError(
                        f"segment_manifest[{key!r}] must contain "
                        f"SegmentEnvelope items; got "
                        f"{type(envelope).__name__}")
                if envelope.journal != key:
                    raise ValueError(
                        f"segment_manifest[{key!r}] envelope belongs to "
                        f"journal {envelope.journal!r}")
            if len(envelopes) > 1:
                raise ValueError(
                    "R4 creates at most ONE segment per journal per "
                    f"generation (D1); got {len(envelopes)} for "
                    f"{key!r}")
            if len(envelopes) == 1:
                envelope = envelopes[0]
                journals[key] = {
                    "segments": [{
                        "segment_name": envelope.segment_name,
                        "segment_digest": envelope.segment_digest,
                        "first_record_index": envelope.first_record_index,
                        "last_record_index": envelope.last_record_index,
                    }],
                    "last_record_index": envelope.last_record_index,
                    "last_segment_digest": envelope.segment_digest,
                }
                continue
            # Пустая дельта: сегмент НЕ создаётся; carry-forward либо
            # нулевая граница (план §6.6; Q2).
            if previous_document is not None:
                previous_entry = previous_document["journals"][key]
                if not isinstance(previous_entry, Mapping) or \
                        frozenset(previous_entry) != \
                        METADATA_JOURNAL_ENTRY_FIELDS:
                    raise ChainCorruptionError(
                        f"confirmed metadata-{generation - 1:06d}.json "
                        f"journals.{key} violates the metadata v1 "
                        "journal entry schema")
                journals[key] = {
                    "segments": [],
                    "last_record_index":
                        previous_entry["last_record_index"],
                    "last_segment_digest":
                        previous_entry["last_segment_digest"],
                }
            else:
                journals[key] = zero_metadata_journal_entry()

        document = {
            "meta_schema_version": META_SCHEMA_VERSION,
            "flush_generation": generation,
            "prev_metadata_sha256": prev_metadata_sha256,
            "journals": journals,
        }
        # Defense-in-depth (ТЗ CORRECTION R4-A §5): собранный metadata
        # обязан удовлетворять ЗАКРЫТОЙ схеме metadata v1 ДО записи — R4
        # никогда не записывает schema-невалидный metadata (отказ сборки —
        # стандартный ValueError; запись НЕ выполняется).
        try:
            validate_metadata_schema(document)
        except ValueError as exc:
            raise ValueError(
                "assembled metadata violates the closed metadata v1 "
                f"schema; nothing is written: {exc}") from exc
        payload = canonical_bytes(document)
        metadata_dir = self._metadata_directory()
        durable_write_once(
            metadata_dir, metadata_name(generation), payload,
            _api=self._api)
        return document
