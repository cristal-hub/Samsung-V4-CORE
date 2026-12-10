# durable_persistence/flush/verify0.py
# SAMSUNG V4 CORE — H7.6 — R4 — VERIFY-0 (ФАЗА 5a, ПРЕДКОММИТНАЯ ПРОВЕРКА)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §6 фаза 5a (документ 2) — все
#     артефакты фаз 1-4 прочитаны ОБРАТНО С ДИСКА; хеши совпадают;
#     boundary-цифры согласованы; детекция подмены любого артефакта до
#     ACK;
#   * R4_IMPLEMENTATION_PLAN.md §8.6 — точный чек-лист VERIFY-0 (объём
#     R4; EXG-3/fill-пары/RESET — N6/R7, гейты N0–N7 — R5, per-record
#     record_sha256 — N5/R6 — ВНЕ объёма R4);
#   * план §9 — распределение ошибок: подмена/несовпадение →
#     VerifyFailedError; отсутствующий артефакт, на который ссылается
#     цепочка текущего цикла → ConfirmedArtifactMissingError.
#
# Границы: VERIFY-0 — чтения и вычисления, НОЛЬ записей (stop-условие
# 5 плана: реализуема без нарушения write-once); не является
# recovery-механизмом; ничего не исправляет и не удаляет.

import os
from typing import Mapping, Optional

from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    JOURNALS_DIRNAME,
    METADATA_DIRNAME,
)
from durable_persistence.flush.boundaries import (
    FLUSH_PHASE_BY_KEY,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_ID_BY_KEY,
    JOURNAL_KEYS,
    SORTED_JOURNAL_KEYS,
    ack_name,
    ensure_component_directory,
    list_segment_names,
    metadata_name,
    parse_segment_name,
    zero_ack_boundary_entry,
    zero_metadata_journal_entry,
)
from durable_persistence.flush.errors import (
    ChainCorruptionError,
    ConfirmedArtifactMissingError,
    VerifyFailedError,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.flush.segment_store import (
    GENESIS,
    SEGMENT_FIELDS,
    SEGMENT_SCHEMA_VERSION,
    compute_segment_digest,
)
from durable_persistence.flush.journal_sources import (
    validate_record_envelope,
)
from durable_persistence.flush.schemas import (
    METADATA_JOURNAL_ENTRY_FIELDS,
    METADATA_SEGMENT_ENTRY_FIELDS,
    validate_ack_schema,
    validate_metadata_schema,
    validate_segment_schema,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    verify_document_stamp,
)

__all__ = ["Verify0"]

# Закрытые составы полей схем Mode N v1 (CORRECTION R4-A) — единый
# источник: durable_persistence/flush/schemas.py (листовой модуль);
# 8-полевая огибающая записи — JOURNAL_OWNERSHIP §2 (journal_sources,
# validate_record_envelope). Перечень 14 полей сегмента —
# segment_store.SEGMENT_FIELDS (импортирован выше; segment_store —
# единственный источник перечня).


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def _require_file(path, description):
    if not os.path.isfile(path):
        raise ConfirmedArtifactMissingError(
            f"{description} is missing: {path!r} (an artifact referenced "
            "by the current cycle's chain does not exist; H76-B-32N)")
    return _read_bytes(path)


class Verify0:
    """VERIFY-0 — обязательная предкоммитная проверка перед записью ACK
    (фаза 5a; план §8.6).

    Проверка читает записанные артефакты С ДИСКА и НЕ доверяет объектам,
    использованным для их создания (ТЗ R4 §10). Любой отказ → отказ
    цикла: ACK не записывается, ничего не исправляется/не удаляется
    (план §9).
    """

    def __init__(self, root) -> None:
        self._root = root

    # --- публичная точка -------------------------------------------------------

    def verify(self, *, generation, expected_metadata_content_sha256,
               expected_confirmed_boundary, expected_prev_ack_sha256):
        """Полный чек-лист §8.6 для поколения G.

        Ожидаемые значения передаются координатором (собранные до 5a
        документы будущего ACK); VERIFY-0 НЕ доверяет им как факту —
        каждое сверяется с фактическими байтами на диске:
          * expected_metadata_content_sha256 — future-ACK привязка к
            metadata(G) (пересчитывается из дискового metadata(G));
          * expected_confirmed_boundary — согласованность будущего ACK
            с metadata(G) и carry-forward (пересчитывается);
          * expected_prev_ack_sha256 — prev-связь будущего ACK
            (пересчитывается из дискового ack-<G-1>.json).

        §8.6 п.7: ЛЮБОЙ отказ проверки → VerifyFailedError (отсутствие
        артефакта, на который ссылается цепочка текущего цикла, —
        ConfirmedArtifactMissingError, план §9); IO/неожиданный отказ —
        тоже VerifyFailedError (причина сохранена); ACK не записывается,
        ничего не исправляется и не удаляется.
        """
        try:
            self._verify(
                generation=generation,
                expected_metadata_content_sha256=(
                    expected_metadata_content_sha256),
                expected_confirmed_boundary=expected_confirmed_boundary,
                expected_prev_ack_sha256=expected_prev_ack_sha256,
            )
        except (VerifyFailedError, ConfirmedArtifactMissingError):
            raise
        except Exception as exc:  # fail-closed: любой отказ 5a — отказ
            raise VerifyFailedError(
                f"VERIFY-0 failed at generation {generation}: "
                f"unexpected failure during re-read/recompute: {exc!r}"
            ) from exc

    def _fail(self, message):
        raise VerifyFailedError(f"VERIFY-0 failed at generation "
                                f"{self._generation}: {message}")

    # --- реализация чек-листа ---------------------------------------------------

    def _verify(self, *, generation, expected_metadata_content_sha256,
                expected_confirmed_boundary, expected_prev_ack_sha256):
        self._generation = generation
        if isinstance(generation, bool) or \
                not isinstance(generation, int) or generation < 1:
            raise VerifyFailedError(
                f"VERIFY-0 called with invalid generation {generation!r}")

        # 1. metadata(G): существование + строгий парс (байты =
        #    canonical + "\n" — внутри parse_canonical_bytes).
        metadata_dir = ensure_component_directory(
            self._root.path, METADATA_DIRNAME)
        metadata_path = os.path.join(metadata_dir,
                                     metadata_name(generation))
        raw = _require_file(metadata_path,
                            f"metadata {metadata_name(generation)} of the "
                            "current cycle")
        try:
            metadata_document = parse_canonical_bytes(raw)
        except ValueError as exc:
            self._fail(f"metadata does not parse as strict canonical "
                       f"JSON: {exc}")

        # ЗАКРЫТАЯ СХЕМА metadata v1 (ТЗ CORRECTION R4-A §5, ЗАДАЧА C):
        # точное множество ключей РОВНО 4 поля верхнего уровня, точные
        # составы journals / записей журналов / записей сегментов и типы
        # — ДО любой дальнейшей проверки документа. Дополнительные поля
        # не принимаются даже при корректных остальных значениях.
        try:
            validate_metadata_schema(metadata_document)
        except ValueError as exc:
            self._fail(f"metadata violates the closed metadata v1 "
                       f"schema: {exc}")

        # 6. Принадлежность циклу: flush_generation == G.
        if metadata_document.get("meta_schema_version") != 1:
            self._fail(
                "metadata meta_schema_version must be 1; got "
                f"{metadata_document.get('meta_schema_version')!r}")
        if metadata_document.get("flush_generation") != generation:
            self._fail(
                "metadata flush_generation must equal the cycle "
                f"generation {generation}; got "
                f"{metadata_document.get('flush_generation')!r}")

        # 5. Связь metadata(G) → metadata(G-1): prev_metadata_sha256 ==
        #    фактический hash metadata(G-1) (или null при G=1).
        prev_link = metadata_document.get("prev_metadata_sha256")
        if generation == 1:
            if prev_link is not None:
                self._fail(
                    f"prev_metadata_sha256 must be null at G=1; got "
                    f"{prev_link!r}")
            previous_metadata = None
        else:
            previous_metadata = self._read_previous_metadata(generation)
            actual_prev_hash = canonical_sha256(previous_metadata)
            if prev_link != actual_prev_hash:
                self._fail(
                    "prev_metadata_sha256 does not match the actual "
                    f"canonical content hash of "
                    f"metadata-{generation - 1:06d}.json: declared "
                    f"{prev_link!r}, actual {actual_prev_hash!r}")

        # Согласованность будущего ACK с metadata(G): hash загруженного
        # canonical-представления == metadata_content_sha256 будущего
        # ACK (документ 2 §3; подмена metadata после фазы 4 обнаружена).
        actual_metadata_hash = canonical_sha256(metadata_document)
        if actual_metadata_hash != expected_metadata_content_sha256:
            self._fail(
                "metadata(G) canonical content hash does not match the "
                f"metadata_content_sha256 prepared for the future ACK: "
                f"actual {actual_metadata_hash!r}, expected "
                f"{expected_metadata_content_sha256!r}")

        journals = metadata_document.get("journals")
        if not isinstance(journals, Mapping) or \
                tuple(sorted(journals)) != SORTED_JOURNAL_KEYS:
            self._fail(
                f"metadata journals must map exactly {JOURNAL_KEYS}")

        # 2-4. Сегменты цикла: существование (по перечню metadata),
        #      строгий парс, штамп H2, пересчёт segment_digest, границы,
        #      carry-forward, prev_segment_digest-цепочка.
        for key in JOURNAL_KEYS:
            self._verify_journal(
                key=key,
                entry=journals[key],
                generation=generation,
                previous_metadata=previous_metadata,
            )

        # 4/5. Согласованность будущего ACK с metadata(G) и carry-forward
        #      (пересчёт с диска: metadata(G) + ack(G-1)).
        self._verify_future_ack_boundary(
            generation=generation,
            journals=journals,
            expected_confirmed_boundary=expected_confirmed_boundary,
        )

        # 5. Связь будущего ACK → ack(G-1): prev_ack_sha256 ==
        #    ack_content_sha256(G-1) (или null при G=1); проверка
        #    предыдущей ACK-цепочки на уровне головы.
        self._verify_prev_ack(
            generation=generation,
            expected_prev_ack_sha256=expected_prev_ack_sha256,
        )

    # --- предыдущее поколение ---------------------------------------------------

    def _read_previous_metadata(self, generation):
        metadata_dir = ensure_component_directory(
            self._root.path, METADATA_DIRNAME)
        path = os.path.join(metadata_dir,
                            metadata_name(generation - 1))
        raw = _require_file(
            path, f"confirmed metadata {metadata_name(generation - 1)} "
            "referenced by prev_metadata_sha256")
        try:
            document = parse_canonical_bytes(raw)
        except ValueError as exc:
            self._fail(
                f"confirmed metadata {metadata_name(generation - 1)} "
                f"does not parse as strict canonical JSON: {exc}")
        # ЗАКРЫТАЯ СХЕМА metadata v1 для ПРЕДЫДУЩЕГО подтверждённого
        # документа (ТЗ CORRECTION R4-A §5: проверки применяются не
        # только к новому metadata в VERIFY-0, но и к предыдущему
        # подтверждённому metadata, используемому для разрешения цепочки).
        try:
            validate_metadata_schema(document)
        except ValueError as exc:
            self._fail(
                f"confirmed metadata {metadata_name(generation - 1)} "
                f"violates the closed metadata v1 schema: {exc}")
        if document.get("flush_generation") != generation - 1:
            self._fail(
                f"confirmed metadata {metadata_name(generation - 1)} "
                "declares flush_generation="
                f"{document.get('flush_generation')!r}")
        return document

    def _verify_journal(self, *, key, entry, generation,
                        previous_metadata):
        if not isinstance(entry, Mapping) or \
                frozenset(entry) != METADATA_JOURNAL_ENTRY_FIELDS:
            self._fail(
                f"metadata journals.{key} must contain exactly "
                f"{sorted(METADATA_JOURNAL_ENTRY_FIELDS)}")
        segments = entry["segments"]
        if not isinstance(segments, list):
            self._fail(f"metadata journals.{key}.segments must be a list")
        if len(segments) > 1:
            self._fail(
                "R4 writes at most ONE segment per journal per "
                f"generation (D1); metadata journals.{key}.segments has "
                f"{len(segments)} entries")

        if not segments:
            # Пустая дельта: carry-forward либо нулевая граница
            # (план §8.6 п.4; §6.6; фиктивных сегментов не существует).
            self._verify_carry_forward(
                key=key, entry=entry, generation=generation,
                previous_metadata=previous_metadata)
            return

        segment_entry = segments[0]
        if not isinstance(segment_entry, Mapping) or \
                frozenset(segment_entry) != METADATA_SEGMENT_ENTRY_FIELDS:
            self._fail(
                f"metadata journals.{key}.segments[0] must contain "
                f"exactly {sorted(METADATA_SEGMENT_ENTRY_FIELDS)}")

        # 1. Существование + строгий парс сегмента (с диска).
        journal_dir = ensure_component_directory(
            self._root.path, JOURNALS_DIRNAME,
            JOURNAL_DIRECTORY_BY_KEY[key])
        segment_path = os.path.join(
            journal_dir, segment_entry["segment_name"])
        raw = _require_file(
            segment_path,
            f"segment {segment_entry['segment_name']!r} listed in "
            f"metadata journals.{key}.segments")
        try:
            document = parse_canonical_bytes(raw)
        except ValueError as exc:
            self._fail(f"segment does not parse as strict canonical "
                       f"JSON: {exc}")

        # ЗАКРЫТАЯ СХЕМА segment v1 Mode N (ТЗ CORRECTION R4-A §4,
        # ЗАДАЧА B) — ДО любой дальнейшей проверки документа: точное
        # множество ключей РОВНО SEGMENT_FIELDS (14), отсутствие любых
        # дополнительных/пропущенных полей (включая любые time-поля —
        # Q3: отсутствие storage_created_at_utc вытекает из точного
        # множества), segment_schema_version == 1, корректные типы и
        # положительные значения generation-счётчиков, закрытые словари
        # journal_id/flush_phase, типы границ и digest-полей.
        try:
            validate_segment_schema(document,
                                    segment_fields=SEGMENT_FIELDS)
        except ValueError as exc:
            self._fail(f"segment violates the closed segment v1 schema "
                       f"(exactly {len(SEGMENT_FIELDS)} fields): {exc}")

        # 2. Штамп H2 каждого сегмента (tamper-evidence файла).
        try:
            verify_document_stamp(document)
        except Exception as exc:
            self._fail(f"segment content_sha256 stamp does not verify "
                       f"(tamper evidence): {exc}")

        # 6. Принадлежность циклу; 4. соответствие поколению/журналу.
        if document.get("segment_schema_version") != SEGMENT_SCHEMA_VERSION:
            self._fail(
                "segment segment_schema_version must be "
                f"{SEGMENT_SCHEMA_VERSION}; got "
                f"{document.get('segment_schema_version')!r}")
        if document.get("flush_generation") != generation:
            self._fail(
                f"segment flush_generation must equal {generation}; got "
                f"{document.get('flush_generation')!r}")
        if document.get("journal_id") != JOURNAL_ID_BY_KEY[key]:
            self._fail(
                f"segment journal_id must be "
                f"{JOURNAL_ID_BY_KEY[key]!r}; got "
                f"{document.get('journal_id')!r}")
        if document.get("flush_phase") != FLUSH_PHASE_BY_KEY[key]:
            self._fail(
                f"segment flush_phase must be "
                f"{FLUSH_PHASE_BY_KEY[key]!r}; got "
                f"{document.get('flush_phase')!r}")
        # Q3/документ 2 §9 п.2: никакие time-поля невозможны СТРУКТУРНО —
        # точное множество ключей SEGMENT_FIELDS (закрытая схема выше)
        # не содержит ни storage_created_at_utc, ни иных time/UUID/
        # witness-полей; любое дополнительное поле отклонено схемой.

        records = document.get("records")
        if not isinstance(records, list) or not records:
            self._fail("segment records must be a non-empty list of "
                       "verbatim journal records")
        for record in records:
            # 8-полевая verbatim-огибающая (JOURNAL_OWNERSHIP §2) —
            # точный состав + типы значений (record_index — int без bool,
            # kind/source — str, record_sha256 — hex64, payload — JSON)
            # (ТЗ CORRECTION R4-A §4: закрытая схема сегмента).
            try:
                validate_record_envelope(record)
            except ValueError as exc:
                self._fail(
                    "segment records must carry the exact 8-field "
                    f"journal envelope (JOURNAL_OWNERSHIP §2): {exc}")
        first_index = records[0]["record_index"]
        last_index = records[-1]["record_index"]
        if document.get("record_count") != len(records):
            self._fail(
                f"segment record_count {document.get('record_count')!r} "
                f"!= len(records) {len(records)}")
        if document.get("first_record_index") != first_index or \
                document.get("last_record_index") != last_index:
            self._fail(
                "segment first/last_record_index disagree with its "
                "records")
        for position, record in enumerate(records):
            expected_index = first_index + position
            if record["record_index"] != expected_index:
                self._fail(
                    "segment records are not adjacent in original order: "
                    f"position {position} expected record_index "
                    f"{expected_index}, got {record['record_index']}")
        if document.get("first_record_sha256") != \
                records[0]["record_sha256"] or \
                document.get("last_record_sha256") != \
                records[-1]["record_sha256"]:
            self._fail(
                "segment first/last_record_sha256 disagree with the "
                "verbatim record values")

        # 3. Пересчёт segment_digest по композиции digest() ИСТОЧНИКА.
        recomputed = compute_segment_digest(key, records)
        if recomputed != document.get("segment_digest"):
            self._fail(
                f"segment_digest mismatch: recomputed {recomputed!r}, "
                f"declared {document.get('segment_digest')!r}")
        if recomputed != segment_entry["segment_digest"]:
            self._fail(
                f"segment_digest mismatch with the metadata listing: "
                f"recomputed {recomputed!r}, metadata "
                f"{segment_entry['segment_digest']!r}")

        # 3/7. prev_segment_digest-цепочка: разрешение предыдущего
        #      сегмента ЭТОГО журнала по фактическим файлам (G>1) либо
        #      "GENESIS" (Stage 0 §3.2 п.6).
        expected_prev = self._resolve_previous_segment_digest(
            key=key, generation=generation,
            previous_metadata=previous_metadata)
        if document.get("prev_segment_digest") != expected_prev:
            self._fail(
                f"prev_segment_digest mismatch for journal {key!r}: "
                f"declared {document.get('prev_segment_digest')!r}, "
                f"expected {expected_prev!r}")

        # 4. Boundary-сверка сегмента против metadata(G).
        if segment_entry["first_record_index"] != first_index or \
                segment_entry["last_record_index"] != last_index:
            self._fail(
                f"metadata journals.{key}.segments[0] boundary disagrees "
                "with the actual segment document")
        if entry["last_record_index"] != last_index:
            self._fail(
                f"metadata journals.{key}.last_record_index must equal "
                f"the cycle segment last_record_index ({last_index}); "
                f"got {entry['last_record_index']!r}")
        if entry["last_segment_digest"] != recomputed:
            self._fail(
                f"metadata journals.{key}.last_segment_digest must "
                f"equal the cycle segment digest; got "
                f"{entry['last_segment_digest']!r}")

        # 4. first_record_index == last_confirmed + 1 (или 0 при нулевой
        #    границе) — по ФАКТИЧЕСКОМУ metadata(G-1).
        if previous_metadata is None:
            last_confirmed = -1
        else:
            prev_entry = previous_metadata.get("journals", {}).get(key)
            if not isinstance(prev_entry, Mapping) or \
                    frozenset(prev_entry) != METADATA_JOURNAL_ENTRY_FIELDS:
                self._fail(
                    f"confirmed metadata-{generation - 1:06d}.journals."
                    f"{key} violates the metadata v1 journal entry "
                    "schema")
            last_confirmed = prev_entry["last_record_index"]
        if first_index != last_confirmed + 1:
            self._fail(
                f"segment first_record_index {first_index} must be "
                f"last_confirmed + 1 ({last_confirmed + 1}) for journal "
                f"{key!r}")

    def _verify_carry_forward(self, *, key, entry, generation,
                              previous_metadata):
        if generation == 1:
            expected = zero_metadata_journal_entry()
            if entry["last_record_index"] != \
                    expected["last_record_index"] or \
                    entry["last_segment_digest"] != \
                    expected["last_segment_digest"]:
                self._fail(
                    f"journal {key!r} has an empty delta at G=1; the "
                    "approved zero boundary form (Q2) is "
                    f"{expected}, got last_record_index="
                    f"{entry['last_record_index']!r}, "
                    f"last_segment_digest="
                    f"{entry['last_segment_digest']!r}")
            return
        if previous_metadata is None:  # структурно недостижимо
            self._fail("internal: G>1 without confirmed metadata(G-1)")
        prev_entry = previous_metadata.get("journals", {}).get(key)
        if not isinstance(prev_entry, Mapping) or \
                frozenset(prev_entry) != METADATA_JOURNAL_ENTRY_FIELDS:
            self._fail(
                f"confirmed metadata-{generation - 1:06d}.journals.{key} "
                "violates the metadata v1 journal entry schema")
        if entry["last_record_index"] != prev_entry["last_record_index"]:
            self._fail(
                f"carry-forward mismatch for journal {key!r}: "
                f"metadata(G).last_record_index "
                f"{entry['last_record_index']!r} != metadata(G-1) "
                f"{prev_entry['last_record_index']!r}")
        if entry["last_segment_digest"] != \
                prev_entry["last_segment_digest"]:
            self._fail(
                f"carry-forward mismatch for journal {key!r}: "
                f"metadata(G).last_segment_digest "
                f"{entry['last_segment_digest']!r} != metadata(G-1) "
                f"{prev_entry['last_segment_digest']!r}")

    def _resolve_previous_segment_digest(self, *, key, generation,
                                         previous_metadata=None):
        """segment_digest последнего сегмента журнала поколений < G по
        фактическим файлам (или "GENESIS") — привязка к подтверждённому
        metadata(G-1) (план §8.6 п.3: разрешение предыдущего сегмента
        журнала при G>1). Любой отказ резолюции — отказ VERIFY-0
        (связь не разрешается); отсутствие подтверждённого сегмента —
        ConfirmedArtifactMissingError."""
        from durable_persistence.flush.boundaries import (
            resolve_prev_segment_state,
        )
        try:
            _, expected_prev = resolve_prev_segment_state(
                self._root.path, key, generation,
                confirmed_metadata=previous_metadata)
        except ConfirmedArtifactMissingError:
            raise
        except ChainCorruptionError as exc:
            self._fail(
                f"prev_segment_digest chain link of journal {key!r} does "
                f"not resolve: {exc}")
        return expected_prev

    # --- будущий ACK -------------------------------------------------------------

    def _verify_future_ack_boundary(self, *, generation, journals,
                                    expected_confirmed_boundary):
        """Согласованность будущего ACK с metadata(G) (план §8.6 п.4,
        последний пункт; ТЗ §10 п.13): confirmed_boundary будущего ACK
        побайтово-логически совпадает со значениями metadata(G) и
        carry-forward из ack(G-1) (пересчитано с диска)."""
        carried = self._carried_segment_names(generation)
        recomputed = {}
        for key in JOURNAL_KEYS:
            entry = journals[key]
            segments = entry["segments"]
            if segments:
                last_segment_name = segments[0]["segment_name"]
            else:
                last_segment_name = carried[key]
            recomputed[key] = {
                "last_record_index": entry["last_record_index"],
                "last_segment_name": last_segment_name,
                "last_segment_digest": entry["last_segment_digest"],
            }
        if not isinstance(expected_confirmed_boundary, Mapping) or \
                tuple(sorted(expected_confirmed_boundary)) != SORTED_JOURNAL_KEYS:
            self._fail(
                f"expected confirmed_boundary must map exactly "
                f"{JOURNAL_KEYS}")
        for key in JOURNAL_KEYS:
            expected_entry = expected_confirmed_boundary[key]
            if not isinstance(expected_entry, Mapping) or \
                    frozenset(expected_entry) != \
                    frozenset(recomputed[key]):
                self._fail(
                    f"future ACK confirmed_boundary[{key!r}] must "
                    f"contain exactly {sorted(recomputed[key])}")
            for field, value in recomputed[key].items():
                if expected_entry[field] != value:
                    self._fail(
                        f"future ACK confirmed_boundary[{key!r}].{field} "
                        f"disagrees with metadata(G)/carry-forward: "
                        f"prepared {expected_entry[field]!r}, recomputed "
                        f"{value!r}")

    def _carried_segment_names(self, generation):
        """last_segment_name для журналов с пустой дельтой: carry-forward
        из ack(G-1).confirmed_boundary (нулевая граница → None, Q2).
        Чтение подтверждённого ack(G-1) — легитимная резолюция
        подтверждённого состояния (не recovery-чтение хвоста)."""
        if generation == 1:
            return {key: None for key in JOURNAL_KEYS}
        acks_dir = ensure_component_directory(
            self._root.path, ACKS_DIRNAME)
        path = os.path.join(acks_dir, ack_name(generation - 1))
        raw = _require_file(
            path,
            f"confirmed ack {ack_name(generation - 1)} referenced by "
            "the previous chain")
        try:
            document = parse_canonical_bytes(raw)
        except ValueError as exc:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} does not "
                f"parse as strict canonical JSON: {exc}")
        # ЗАКРЫТАЯ СХЕМА ACK v1 предыдущего подтверждённого ACK
        # (ТЗ CORRECTION R4-A §6, ЗАДАЧА D: все точки, где R4 использует
        # ранее записанный ACK как подтверждённый артефакт).
        try:
            validate_ack_schema(document,
                                expected_generation=generation - 1)
        except ValueError as exc:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} violates the "
                f"closed ack v1 schema: {exc}")
        boundary = document.get("confirmed_boundary")
        if not isinstance(boundary, Mapping) or \
                tuple(sorted(boundary)) != SORTED_JOURNAL_KEYS:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} "
                f"confirmed_boundary must map exactly {JOURNAL_KEYS}")
        carried = {}
        for key in JOURNAL_KEYS:
            entry = boundary[key]
            if not isinstance(entry, Mapping):
                self._fail(
                    f"confirmed ack confirmed_boundary[{key!r}] must be "
                    "a mapping")
            carried[key] = entry.get("last_segment_name")
        return carried

    def _verify_prev_ack(self, *, generation, expected_prev_ack_sha256):
        if generation == 1:
            if expected_prev_ack_sha256 is not None:
                self._fail(
                    "expected prev_ack_sha256 must be null at G=1; got "
                    f"{expected_prev_ack_sha256!r}")
            return
        acks_dir = ensure_component_directory(self._root.path, ACKS_DIRNAME)
        path = os.path.join(acks_dir, ack_name(generation - 1))
        raw = _require_file(
            path,
            f"confirmed ack {ack_name(generation - 1)} referenced by "
            "prev_ack_sha256")
        try:
            document = parse_canonical_bytes(raw)
        except ValueError as exc:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} does not "
                f"parse as strict canonical JSON: {exc}")
        # ЗАКРЫТАЯ СХЕМА ACK v1 предыдущего подтверждённого ACK
        # (ТЗ CORRECTION R4-A §6, ЗАДАЧА D п.4: проверка предыдущего ACK
        # в VERIFY-0; точное множество 6 полей, тождество
        # ack_index == flush_generation == G-1, hex64-формы prev-связей,
        # точный состав confirmed_boundary и типов значений).
        try:
            validate_ack_schema(document,
                                expected_generation=generation - 1)
        except ValueError as exc:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} violates the "
                f"closed ack v1 schema: {exc}")
        if document.get("ack_index") != generation - 1 or \
                document.get("flush_generation") != generation - 1:
            self._fail(
                f"confirmed ack {ack_name(generation - 1)} violates the "
                "ack_index == flush_generation identity (document 2 §3)")
        actual_hash = canonical_sha256(document)
        if actual_hash != expected_prev_ack_sha256:
            self._fail(
                "prev_ack_sha256 prepared for the future ACK does not "
                f"match the actual canonical content hash of "
                f"ack-{generation - 1:06d}.json: actual "
                f"{actual_hash!r}, expected "
                f"{expected_prev_ack_sha256!r}")
