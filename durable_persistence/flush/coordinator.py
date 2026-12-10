# durable_persistence/flush/coordinator.py
# SAMSUNG V4 CORE — H7.6 — R4 — FLUSHCOORDINATOR (ОРКЕСТРАЦИЯ ЦИКЛА)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §6 (документ 2) — порядок
#     цикла PRE-FLIGHT → PJ → EJ → AJ → METADATA → VERIFY-0 → ACK_COMMIT
#     (B-1; конвейеризация запрещена; следующий цикл — только после
#     завершения ACK_COMMIT предыдущего);
#   * H7_6_API_AND_DATA_CONTRACTS.md §3/§6 (документ 4) — API
#     координатора, закрытая модель ошибок;
#   * R4_IMPLEMENTATION_PLAN.md §4.2 (API), §8.1 (PRE-FLIGHT VALIDATION,
#     0B: единый блок обязательных проверок ДО фазы 1 в фиксированном
#     порядке п.1–8), §8.2 (фазы), §8.4 (незавершённый цикл / хвост),
#     §9 (модель ошибок), §3.4 п.1 (L-19 однописатель).
#
# Границы: координатор НЕ решает каденс (C-4 — glue, документ 5 §8); не
# делает recovery и recovery-классификацию хвоста (R5); не
# конвейеризует; системное время в API не принимается и не возвращается
# (документ 4 §0.3; B-2).

import os
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

from durable_persistence.storage.format_manifest import (
    MANIFEST_FILENAME,
    parse_manifest_bytes,
    validate_manifest_document,
)
from durable_persistence.flush.ack_store import AckStore
from durable_persistence.flush.boundaries import (
    JOURNAL_KEYS,
    ack_name,
    resolve_confirmed_state,
)
from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    PersistenceFormatError,
    SegmentOrderError,
    StorageUnavailableError,
    UnfinishedCycleError,
)
from durable_persistence.flush.journal_sources import (
    deep_frozen_suffix,
    validate_record_envelope,
)
from durable_persistence.flush.metadata_store import MetadataStore
from durable_persistence.flush.segment_store import SegmentStore
from durable_persistence.flush.verify0 import Verify0
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

__all__ = ["FlushCoordinator", "FlushResult"]


@dataclass(frozen=True)
class FlushResult:
    """Результат УСПЕШНОГО цикла (план §4.2): возвращается ТОЛЬКО после
    успешного возврата записи ACK (фаза 5b). До этого момента успех
    НЕ заявляется (документ 2 §6; документ 4 §2/§3)."""

    generation: int
    segments: Mapping[str, tuple]   # ключи pj/ej/aj; tuple[SegmentEnvelope]
    ack_name: str                   # "ack-<G:06d>.json"


def _verify_storage_passport(root):
    """Сверка паспорта при конструировании координатора (план §9:
    PersistenceFormatError — «отказ координатора при конструировании»).

    Паспорт читается и проверяется СУЩЕСТВУЮЩИМ публичным слоем R3
    (parse_manifest_bytes + validate_manifest_document — D4, поверхность
    R3 как есть). Отсутствие паспорта → StorageUnavailableError (домен);
    повреждение/несовместимая версия → PersistenceFormatError
    (H76-B-01N). Никакой записи, никакого исправления.
    """
    path = os.path.join(root.path, MANIFEST_FILENAME)
    if not os.path.isfile(path):
        raise StorageUnavailableError(
            "storage format passport is missing at coordinator "
            f"construction: {path!r} (H76-B-37N: first access to the "
            "domain fails)")
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        document = parse_manifest_bytes(raw)
        validate_manifest_document(document)
    except Exception as exc:
        raise PersistenceFormatError(
            "storage format passport is incompatible (H76-B-01N): "
            f"{exc}") from exc


class FlushCoordinator:
    """Единственный писатель хранилища (L-19; S-02). РОВНО ОДИН цикл за
    раз; методы не реентерабельны; конкурентный доступ вне v1 (план
    §3.4 п.1)."""

    def __init__(self, root, *, segment_store: SegmentStore,
                 metadata_store: MetadataStore, ack_store: AckStore,
                 journal_sources, verify0: Optional[Verify0] = None) -> None:
        """root — проверенная модель StorageRoot (R3). verify0 —
        нормативная реализация; параметр для fault-injection тестов
        (инъекция порчи перед 5a)."""
        _verify_storage_passport(root)
        self._root = root
        self._segment_store = segment_store
        self._metadata_store = metadata_store
        self._ack_store = ack_store
        self._journal_sources = journal_sources
        self._verify0 = Verify0(root) if verify0 is None else verify0
        # In-process состояние незавершённого цикла (план §8.4 (а)):
        # ставится ТОЛЬКО при отказе ПОСЛЕ начала записи цикла;
        # pre-flight отказы флаг НЕ ставят (0B).
        self._unfinished_cycle = False

    @property
    def unfinished_cycle(self):
        """Диагностическое чтение in-process состояния (тест-документация
        §8.4; не меняет поведение)."""
        return self._unfinished_cycle

    # --- PRE-FLIGHT VALIDATION (0B; §8.1 п.1–8) -----------------------------

    def _preflight(self, suffix_pj, suffix_ej, suffix_aj):
        """Единый блок обязательных проверок ДО фазы 1 в фиксированном
        порядке §8.1 п.1–8. Отказ ЛЮБОЙ проверки: ноль эффектов — ни
        один сегмент/metadata/ACK не записан; generation не
        увеличивается; in-process флаг НЕ ставится; повторный flush
        после исправления входных данных ЛЕГАЛЕН (0B)."""
        # п.1. Непустой объединённый suffix (Q4; документ 2 §6
        # нормализация). Стандартный ValueError как нарушение
        # предусловия ВЫЗОВА; никаких новых публичных типов и
        # H76-кодов; generation НЕ увеличивается.
        suffixes = {
            "pj": suffix_pj,
            "ej": suffix_ej,
            "aj": suffix_aj,
        }
        if all(len(tuple(records)) == 0 for records in suffixes.values()):
            raise ValueError(
                "flush() requires a non-empty union suffix: PJ, EJ and "
                "AJ deltas are ALL empty (Q4; the first cycle with an "
                "empty suffix is impossible — document 2 §6). Standard "
                "ValueError as a call-precondition violation; no "
                "segment/metadata/ACK is written; generation is not "
                "incremented; UnfinishedCycleError is NOT used here")

        # п.2. Незавершённого цикла НЕТ у ЭТОГО экземпляра/процесса
        # (документ 4 §3; ТОЛЬКО исходный смысл: повторный flush поверх
        # незавершённого цикла).
        if self._unfinished_cycle:
            raise UnfinishedCycleError(
                "a previous flush cycle of this coordinator instance is "
                "unfinished (an exception occurred after the first "
                "artifact write); repeated flush over an unfinished "
                "cycle is forbidden (document 4 §3); storage-tail "
                "analysis is R5")

        # п.3. На диске НЕТ артефактов-кандидатов следующего
        # неподтверждённого поколения G (0A-2.2; после рестарта/нового
        # экземпляра). Проверка ТОЛЬКО СУЩЕСТВОВАНИЯ по именам, без
        # чтения содержимого для восстановления; ничего не
        # удаляется/не изменяется — recovery-разбор R5.
        head = self._ack_store.read_head()
        generation = head.last_ack_index + 1  # документ 2 §4; OD-NEW-1
        self._check_no_unconfirmed_tail(generation)

        # п.4. Фиксация ЕДИНОГО неизменяемого snapshot всех трёх suffix
        # (verbatim, deep-frozen). ВСЕ проверки п.5–7 и ВСЕ фазы 1–4
        # читают записи ТОЛЬКО из snapshot; никаких дочитываний из
        # изменяемых источников после фиксации.
        snapshot = {
            key: deep_frozen_suffix(records)
            for key, records in suffixes.items()
        }

        # п.5. Контрактная форма ВСЕХ записей PJ/EJ/AJ (8-полевая
        # огибающая, JOURNAL_OWNERSHIP §2) → стандартный ValueError.
        for key in JOURNAL_KEYS:
            for record in snapshot[key]:
                validate_record_envelope(record)

        # п.6. Исходный порядок и смежность record_index ВСЕХ трёх
        # suffix (M-04; не сортировать для маскировки ошибки) →
        # SegmentOrderError. Проверка выполняется для PJ, EJ и AJ
        # ОДИНАКОВО здесь, до фазы 1 (0B).
        for key in JOURNAL_KEYS:
            records = snapshot[key]
            if not records:
                continue
            first_index = records[0]["record_index"]
            for position, record in enumerate(records):
                if record["record_index"] != first_index + position:
                    raise SegmentOrderError(
                        "PRE-FLIGHT: record_index order/adjacency "
                        f"violated in the {key!r} suffix at position "
                        f"{position}: expected {first_index + position}, "
                        f"got {record['record_index']} (original order "
                        "is preserved; sorting is never applied)")

        # п.7. Согласованность границ suffix с последними подтверждёнными
        # границами (голова ack K = G-1 + metadata(K); чтение
        # подтверждённого артефакта ПРЕДЫДУЩЕГО поколения легитимно и
        # не является recovery-чтением хвоста п.3).
        confirmed = resolve_confirmed_state(self._root.path, head)
        for key in JOURNAL_KEYS:
            records = snapshot[key]
            if not records:
                # Пустой suffix границу цикла не двигает
                # (carry-forward, §6.6/§8.5) — проверка п.7 к нему не
                # применяется.
                continue
            expected_first = confirmed.boundaries[key].last_record_index + 1
            actual_first = records[0]["record_index"]
            if actual_first != expected_first:
                raise SegmentOrderError(
                    "PRE-FLIGHT: the {key!r} suffix boundary is "
                    "inconsistent with the last confirmed boundary: "
                    "first record_index {actual!r}, expected {expected!r} "
                    "(zero boundary -1 requires the suffix to start at "
                    "0)".format(key=key, actual=actual_first,
                                expected=expected_first))

        # п.7 (продолжение — резолюция prev-связей сегментных цепочек до
        # фазы 1; план §9: ChainCorruptionError — «НИЧЕГО записано,
        # отказ ДО фазы 1»): для каждого непустого suffix разрешается
        # (journal_local_generation, prev_segment_digest) с привязкой к
        # подтверждённому metadata(K); отказ — ChainCorruptionError с
        # нулём эффектов (флаг НЕ ставится).
        from durable_persistence.flush.boundaries import (
            resolve_prev_segment_state,
        )
        for key in JOURNAL_KEYS:
            if len(snapshot[key]) > 0:
                resolve_prev_segment_state(
                    self._root.path, key, generation,
                    confirmed_metadata=confirmed.metadata_document)

        return snapshot, generation, confirmed, head

    def _check_no_unconfirmed_tail(self, generation):
        """§8.1 п.3 (0A-2.2): существование по именам артефактов-
        кандидатов поколения G (сегменты/metadata/ack) при голове ACK
        K = G-1 → AckStateUnprovableError (H76-B-31N; RECOVERY_BLOCKED-
        класс N-02…N-15). Содержимое НЕ читается; ничего не
        удаляется/не исправляется/не переименовывается/не
        перезаписывается."""
        from durable_persistence.storage.format_manifest import (
            ACKS_DIRNAME,
            JOURNALS_DIRNAME,
            METADATA_DIRNAME,
        )
        from durable_persistence.flush.boundaries import (
            JOURNAL_DIRECTORY_BY_KEY,
            metadata_name,
            parse_segment_name,
        )

        root_path = self._root.path
        candidates = []
        for key in JOURNAL_KEYS:
            journal_dir = os.path.join(
                root_path, JOURNALS_DIRNAME,
                JOURNAL_DIRECTORY_BY_KEY[key])
            if os.path.isdir(journal_dir):
                for entry in os.listdir(journal_dir):
                    parsed = parse_segment_name(entry)
                    if parsed is not None and parsed[0] == generation:
                        candidates.append(
                            os.path.join(
                                JOURNALS_DIRNAME,
                                JOURNAL_DIRECTORY_BY_KEY[key], entry))
        metadata_dir = os.path.join(root_path, METADATA_DIRNAME)
        if os.path.isdir(metadata_dir) and \
                os.path.exists(
                    os.path.join(metadata_dir,
                                 metadata_name(generation))):
            candidates.append(
                os.path.join(METADATA_DIRNAME,
                             metadata_name(generation)))
        acks_dir = os.path.join(root_path, ACKS_DIRNAME)
        if os.path.isdir(acks_dir) and \
                os.path.exists(os.path.join(acks_dir,
                                            ack_name(generation))):
            candidates.append(os.path.join(ACKS_DIRNAME,
                                           ack_name(generation)))
        if candidates:
            raise AckStateUnprovableError(
                "PRE-FLIGHT: artifacts of the next unconfirmed "
                f"generation {generation} already exist (ack head "
                f"K={generation - 1}): {candidates} (H76-B-31N, "
                "unconfirmed tail; R4 performs NO recovery "
                "classification, reads NO contents for recovery, and "
                "deletes/renames/overwrites NOTHING — recovery analysis "
                "is R5, RECOVERY_BLOCKED class N-02..N-15)")

    # --- цикл -----------------------------------------------------------------

    def flush(self, *, suffix_pj: Sequence[Mapping],
              suffix_ej: Sequence[Mapping],
              suffix_aj: Sequence[Mapping]) -> FlushResult:
        """РОВНО ОДИН полный цикл §6 документа 2 (план §4.2).

        PRE-FLIGHT VALIDATION — единый блок обязательных проверок ДО
        фазы 1 (0B; fail-closed, ноль эффектов, порядок фиксирован
        §8.1 п.1–8):
          1) объединённый suffix непуст — иначе стандартный ValueError;
          2) незавершённого цикла НЕТ — иначе UnfinishedCycleError;
          3) на диске НЕТ артефактов-кандидатов поколения G — иначе
             AckStateUnprovableError; G = read_head().last_ack_index + 1;
          4) фиксация единого неизменяемого snapshot всех трёх suffix;
          5) контрактная форма ВСЕХ записей — иначе ValueError;
          6) исходный порядок и смежность record_index ВСЕХ трёх suffix
             — иначе SegmentOrderError;
          7) согласованность границ suffix с подтверждёнными границами —
             иначе SegmentOrderError / ChainCorruptionError;
          8) только после успешного прохождения всех проверок — фаза 1.

        Фазы (из snapshot п.4, без новых обязательных проверок входа —
        0B; SegmentStore — только defense-in-depth):
          Фаза 1 PJ → Фаза 2 EJ → Фаза 3 AJ → Фаза 4 METADATA (всегда)
          → Фаза 5a VERIFY-0 (перечитывание с диска) → Фаза 5b
          AckStore.commit_ack (ACK_COMMIT).

        Любое исключение ПОСЛЕ начала записи (первой записи артефакта
        фаз 1–5b) → цикл не завершён, in-process флаг ставится;
        повторный flush → UnfinishedCycleError (документ 4 §3). Отказ
        ЛЮБОЙ pre-flight проверки флаг НЕ ставит (0B). Возврат
        FlushResult ТОЛЬКО после успешного возврата записи ACK.
        """
        # PRE-FLIGHT (п.1–7): любые исключения здесь — до первой записи,
        # ноль эффектов, флаг НЕ ставится (0B).
        snapshot, generation, confirmed, head = self._preflight(
            suffix_pj, suffix_ej, suffix_aj)

        cycle_started = False
        try:
            # Фазы 1–3: PJ → EJ → AJ (порядок B-1/D1; пустой suffix →
            # сегмент НЕ создаётся; РОВНО ОДИН сегмент журнала на цикл).
            envelopes = {}
            for key in JOURNAL_KEYS:  # ("pj", "ej", "aj") — порядок фаз
                if len(snapshot[key]) > 0:
                    cycle_started = True  # начало записи: первая запись
                    # артефакта фаз 1–5b (fail-closed по факту попытки:
                    # частичный файл W-β возможен при любом исходе записи)
                    envelopes[key] = (
                        self._segment_store.write_segment(
                            key, generation=generation,
                            records=snapshot[key]),
                    )
                else:
                    envelopes[key] = ()

            # Фаза 4: METADATA (ВСЕГДА; metadata НЕ подтверждение).
            cycle_started = True
            metadata_document = self._metadata_store.write_metadata(
                generation,
                segment_manifest={key: envelopes[key]
                                  for key in JOURNAL_KEYS},
            )

            # Фаза 5a: VERIFY-0 — перечитывание С ДИСКА всех артефактов
            # фаз 1–4; отказ → VerifyFailedError → ACK НЕ пишется.
            cycle_started = True
            metadata_content_sha256 = canonical_sha256(metadata_document)
            expected_confirmed_boundary = {
                key: self._ack_boundary_entry(
                    key,
                    metadata_document,
                    confirmed.boundaries[key],
                )
                for key in JOURNAL_KEYS
            }
            expected_prev_ack_sha256 = head.ack_content_sha256
            self._verify0.verify(
                generation=generation,
                expected_metadata_content_sha256=metadata_content_sha256,
                expected_confirmed_boundary=expected_confirmed_boundary,
                expected_prev_ack_sha256=expected_prev_ack_sha256,
            )

            # Фаза 5b: ACK_COMMIT — ЕДИНСТВЕННАЯ точка подтверждения.
            cycle_started = True
            self._ack_store.commit_ack(
                generation,
                metadata_content_sha256=metadata_content_sha256,
                confirmed_boundary=expected_confirmed_boundary,
            )

            # Успех ТОЛЬКО после успешного возврата 5b (документ 2 §6;
            # документ 4 §2): FlushResult возвращается ТОЛЬКО здесь.
            self._unfinished_cycle = False
            return FlushResult(
                generation=generation,
                segments={key: envelopes[key] for key in JOURNAL_KEYS},
                ack_name=ack_name(generation),
            )
        except Exception:
            # Любое исключение ПОСЛЕ начала записи → цикл не завершён;
            # ACK не появился; флаг ставится (план §8.4 (а)); никакого
            # auto-retry/auto-recovery/авто-удаления частичного хвоста.
            if cycle_started:
                self._unfinished_cycle = True
            raise

    @staticmethod
    def _ack_boundary_entry(key, metadata_document, confirmed_boundary):
        """confirmed_boundary.<j> будущего ACK (документ 2 §3): границы
        после цикла G; согласована с metadata(G) (проверка VERIFY-0).

        Непустая дельта → сегмент цикла G; пустая дельта → carry-forward
        (last_segment_name из подтверждённой границы ack(K); план §6.6);
        нулевая граница (G=1, пустая дельта) → утверждённая форма Q2.
        """
        entry = metadata_document["journals"][key]
        segments = entry["segments"]
        if segments:
            return {
                "last_record_index": entry["last_record_index"],
                "last_segment_name": segments[0]["segment_name"],
                "last_segment_digest": entry["last_segment_digest"],
            }
        return {
            "last_record_index": entry["last_record_index"],
            "last_segment_name": confirmed_boundary.last_segment_name,
            "last_segment_digest": entry["last_segment_digest"],
        }
