# durable_persistence/flush/ack_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — ACKSTORE: ГОЛОВА ACK-ЦЕПОЧКИ + ACK_COMMIT
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §3 (документ 2) — schema
#     ack_schema_version = 1; ack_index == flush_generation == G;
#     metadata_content_sha256; confirmed_boundary; prev_ack_sha256
#     (G=1 → null); witness_content_sha256 ОТСУТСТВУЕТ структурно;
#   * документ 2 §4/OD-NEW-1 — нумерация поколений = позиция ack-цепочки:
#     следующее поколение = last durable ack + 1;
#   * документ 2 §6 фаза 5b — ACK_COMMIT завершён ТОЛЬКО после успешного
#     возврата записи ack-<G>.json через durable_write_once;
#   * R4_IMPLEMENTATION_PLAN.md §4.2 (API), §7.2 (формулы), §9 (модель
#     ошибок: UnknownArtifactError — имена acks/ вне шаблона;
#     ChainCorruptionError — голова/prev не разрешаются;
#     ChainGapError — разрыв на уровне головы);
#   * ТЗ CORRECTION R4-A §6 (ЗАДАЧА D) — ЗАКРЫТАЯ схема ACK v1 проверяется
#     при ВСЕХ точках чтения ранее записанного ACK как подтверждённого
#     артефакта: read_head, чтение предыдущего ACK для prev_ack_sha256
#     (resolve_prev_ack_sha256 + commit_ack), resolve_confirmed_state,
#     VERIFY-0 и carry-forward (verify0); дополнительные поля не
#     принимаются даже при корректных остальных значениях; witness
#     не вводится.
#
# Границы: ACK пишется ТОЛЬКО после успешного VERIFY-0 (координатор,
# §8.6); AckStore не ретраит, не удаляет, не имитирует независимое
# подтверждение (Witness запрещён — B-3); полная непрерывность цепочки
# 1..K — гейт N2 (R5).

import os
from dataclasses import dataclass
from typing import Mapping, Optional

from durable_persistence.platform.durable_write_once import (
    durable_write_once,
)
from durable_persistence.storage.format_manifest import ACKS_DIRNAME
from durable_persistence.flush.boundaries import (
    JOURNAL_KEYS,
    SORTED_JOURNAL_KEYS,
    ack_name,
    ensure_component_directory,
    parse_ack_name,
)
from durable_persistence.flush.schemas import (
    ACK_BOUNDARY_ENTRY_FIELDS,
    ACK_FIELDS,
    validate_ack_schema,
)
from durable_persistence.flush.serialization import canonical_bytes, \
    parse_canonical_bytes
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

__all__ = ["ACK_SCHEMA_VERSION", "ACK_FIELDS", "BoundaryHead",
           "AckStore", "read_ack_document"]

ACK_SCHEMA_VERSION = 1

# РОВНО 6 полей верхнего уровня ACK v1 Mode N (документ 2 §3; план
# §6.3; ТЗ CORRECTION R4-A §6): witness_content_sha256 отсутствует
# СТРУКТУРНО; сентинел- и time-полей нет; собственного хеша в документе
# нет (без самоссылки). Перечень полей — ЕДИНЫЙ источник
# durable_persistence/flush/schemas.py (реэкспорт сохраняет публичную
# поверхность: ACK_FIELDS импортируется из этого модуля тестами и
# планом §4.2).

_BOUNDARY_ENTRY_FIELDS = ACK_BOUNDARY_ENTRY_FIELDS


@dataclass(frozen=True)
class BoundaryHead:
    """Голова ACK-цепочки (план §4.2)."""

    last_ack_index: int              # 0, если цепочка пуста (следующий G = 1)
    ack_name: Optional[str]          # имя головного ack-файла
    ack_content_sha256: Optional[str]


def _is_hex64(value):
    return isinstance(value, str) and len(value) == 64 and \
        all(ch in "0123456789abcdef" for ch in value)


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def read_ack_document(path):
    """Чтение + строгий парс ack-файла. Возврат (document, content_hash).

    Отказ парса — ValueError (вызывающий компонент переводит в закрытую
    модель по плану §9).
    """
    raw = _read_bytes(path)
    document = parse_canonical_bytes(raw)
    return document, canonical_sha256(document)


def _validate_boundary_entry(key, entry):
    if not isinstance(entry, Mapping):
        raise ValueError(
            f"confirmed_boundary[{key!r}] must be a mapping; got "
            f"{type(entry).__name__}")
    if frozenset(entry) != _BOUNDARY_ENTRY_FIELDS:
        raise ValueError(
            f"confirmed_boundary[{key!r}] must contain exactly "
            f"{sorted(_BOUNDARY_ENTRY_FIELDS)}; got {sorted(entry)}")
    last_index = entry["last_record_index"]
    if isinstance(last_index, bool) or not isinstance(last_index, int):
        raise ValueError(
            f"confirmed_boundary[{key!r}].last_record_index must be an "
            f"int; got {last_index!r}")
    for field in ("last_segment_name", "last_segment_digest"):
        value = entry[field]
        if value is not None and not isinstance(value, str):
            raise ValueError(
                f"confirmed_boundary[{key!r}].{field} must be a string "
                f"or null; got {value!r}")


class AckStore:
    """ACK-хранилище: голова цепочки + write-once запись ACK (план
    §4.2; документ 4 §2). ACK — ЕДИНСТВЕННАЯ точка подтверждения цикла
    (B-1); пишется ТОЛЬКО после успешного VERIFY-0 (координатор)."""

    def __init__(self, root, *, api=None) -> None:
        """root — проверенная модель StorageRoot (R3); api —
        fault-injection seam, прозрачно в R2 (прецедент R3)."""
        self._root = root
        self._api = api

    def _acks_directory(self):
        return ensure_component_directory(self._root.path, ACKS_DIRNAME)

    def read_head(self) -> BoundaryHead:
        """Голова ACK-цепочки из фактических имён acks/ (план §4.2;
        документ 2 §4/OD-NEW-1).

        * каталог acks/ отсутствует → StorageUnavailableError (домен);
        * имена вне шаблона ack-<G:06d>.json / не-файлы /
          witness-подобные имена → UnknownArtifactError (H76-B-28N);
        * пустая цепочка → BoundaryHead(0, None, None);
        * голова K: строгий парс, тождество ack_index ==
          flush_generation == K, ack_content_sha256 = canonical content
          hash загруженного canonical-представления (документ 2 §3);
          нечитаемая голова → ChainCorruptionError;
        * разрыв, видимый на уровне головы: K>1 при отсутствующем
          ack-(K-1) → ChainGapError (H76-B-33N; полная непрерывность
          1..K — гейт N2, R5).
        """
        from durable_persistence.flush.errors import (
            ChainCorruptionError,
            ChainGapError,
            UnknownArtifactError,
        )

        acks_dir = self._acks_directory()
        indices = []
        for entry in sorted(os.listdir(acks_dir)):
            full = os.path.join(acks_dir, entry)
            index = parse_ack_name(entry)
            if index is None or not os.path.isfile(full):
                raise UnknownArtifactError(
                    "acks/ contains a name outside the closed template "
                    f"ack-<G:06d>.json (or a non-file entry): {entry!r} "
                    "(H76-B-28N; no automatic removal; inventory is the "
                    "owner's; full path inventory — gate N0, R5)")
            indices.append(index)
        if not indices:
            return BoundaryHead(last_ack_index=0, ack_name=None,
                                ack_content_sha256=None)
        head_index = max(indices)
        head_path = os.path.join(acks_dir, ack_name(head_index))
        try:
            document, content_hash = read_ack_document(head_path)
        except ValueError as exc:
            raise ChainCorruptionError(
                f"ack head {ack_name(head_index)} does not resolve "
                f"(strict canonical JSON): {exc}") from exc
        if document.get("ack_index") != head_index or \
                document.get("flush_generation") != head_index:
            raise ChainCorruptionError(
                f"ack head {ack_name(head_index)} violates the "
                "ack_index == flush_generation identity (document 2 §3)")
        if head_index > 1:
            previous_path = os.path.join(acks_dir,
                                         ack_name(head_index - 1))
            if not os.path.isfile(previous_path):
                raise ChainGapError(
                    "ack chain gap visible at the head level: "
                    f"{ack_name(head_index)} exists but "
                    f"{ack_name(head_index - 1)} is missing "
                    "(H76-B-33N; full chain continuity — gate N2, R5)")
        # ЗАКРЫТАЯ СХЕМА ACK v1 головы (ТЗ CORRECTION R4-A §6, ЗАДАЧА D
        # п.1: AckStore.read_head): точное множество РОВНО 6 полей,
        # ack_schema_version == 1, тождество ack_index == flush_generation
        # == head_index (проверка ниже дублирует его как defense-in-depth),
        # hex64-формы prev-связей (null при G=1), точный состав
        # confirmed_boundary и типы значений. Дополнительные поля (включая
        # witness-подобные) не принимаются даже при корректных остальных
        # значениях. Разрыв серии проверен ВЫШЕ по именам (без чтения
        # содержимого).
        try:
            validate_ack_schema(document, expected_generation=head_index)
        except ValueError as exc:
            raise ChainCorruptionError(
                f"ack head {ack_name(head_index)} violates the closed "
                f"ack v1 schema: {exc}") from exc
        return BoundaryHead(
            last_ack_index=head_index,
            ack_name=ack_name(head_index),
            ack_content_sha256=content_hash,
        )

    def resolve_prev_ack_sha256(self, generation):
        """prev_ack_sha256 для готовящегося ACK поколения G:
        canonical content hash ФАКТИЧЕСКОГО файла ack-<G-1>.json; G=1 →
        null (план §7.2; документ 2 §3). Используется координатором как
        ожидаемое значение для VERIFY-0 и AckStore при сборке.
        """
        from durable_persistence.flush.errors import ChainCorruptionError

        if generation == 1:
            return None
        acks_dir = self._acks_directory()
        previous_path = os.path.join(acks_dir,
                                     ack_name(generation - 1))
        if not os.path.isfile(previous_path):
            raise ChainCorruptionError(
                f"previous ack {ack_name(generation - 1)} is missing; "
                "the previous chain does not resolve (H76-B-33N)")
        try:
            document, content_hash = read_ack_document(previous_path)
        except ValueError as exc:
            raise ChainCorruptionError(
                f"previous ack {ack_name(generation - 1)} does not "
                f"resolve (strict canonical JSON): {exc}") from exc
        # ЗАКРЫТАЯ СХЕМА ACK v1 предыдущего подтверждённого ACK (ТЗ
        # CORRECTION R4-A §6, ЗАДАЧА D п.2: чтение предыдущего ACK для
        # prev_ack_sha256).
        try:
            validate_ack_schema(document,
                                expected_generation=generation - 1)
        except ValueError as exc:
            raise ChainCorruptionError(
                f"previous ack {ack_name(generation - 1)} violates the "
                f"closed ack v1 schema: {exc}") from exc
        return content_hash

    def commit_ack(self, generation, *, metadata_content_sha256,
                   confirmed_boundary) -> Mapping:
        """Фаза 5b — ACK_COMMIT (план §4.2; документ 4 §2; документ 2
        §3/§6).

        VERIFY-0 выполняется ДО вызова (координатор, §8.6); отказ
        VERIFY-0 → VerifyFailedError → цикл fail-closed, ACK не
        записывается.

        Тождество ack_index == flush_generation == generation
        фиксируется при сборке (документ 2 §3). Записывает
        acks/ack-<G:06d>.json через R2 durable_write_once. Успех ⇔
        ACK_COMMIT завершён: до успешного возврата запись ACK успех
        цикла НЕ заявляется, FlushResult не возвращается, следующий
        цикл не начинается (B-1).
        """
        from durable_persistence.flush.errors import ChainCorruptionError

        if isinstance(generation, bool) or \
                not isinstance(generation, int) or generation < 1:
            raise ValueError(
                "generation must be a positive int; got {generation!r}"
                .format(generation=generation))
        if not _is_hex64(metadata_content_sha256):
            raise ValueError(
                "metadata_content_sha256 must be a SHA-256 hex64 "
                f"string; got {metadata_content_sha256!r}")
        if not isinstance(confirmed_boundary, Mapping) or \
                tuple(sorted(confirmed_boundary)) != SORTED_JOURNAL_KEYS:
            raise ValueError(
                "confirmed_boundary must map exactly "
                f"{JOURNAL_KEYS}; got "
                f"{sorted(confirmed_boundary) if isinstance(confirmed_boundary, Mapping) else type(confirmed_boundary).__name__}")
        boundary = {}
        for key in JOURNAL_KEYS:
            entry = confirmed_boundary[key]
            _validate_boundary_entry(key, entry)
            boundary[key] = {
                "last_record_index": entry["last_record_index"],
                "last_segment_name": entry["last_segment_name"],
                "last_segment_digest": entry["last_segment_digest"],
            }

        if generation == 1:
            prev_ack_sha256 = None
        else:
            acks_dir = self._acks_directory()
            previous_path = os.path.join(acks_dir,
                                         ack_name(generation - 1))
            if not os.path.isfile(previous_path):
                raise ChainCorruptionError(
                    f"previous ack {ack_name(generation - 1)} is "
                    "missing at ACK assembly; the previous chain does "
                    "not resolve (H76-B-33N)")
            try:
                prev_document, prev_ack_sha256 = \
                    read_ack_document(previous_path)
            except ValueError as exc:
                raise ChainCorruptionError(
                    f"previous ack {ack_name(generation - 1)} does not "
                    f"resolve (strict canonical JSON): {exc}") from exc
            # ЗАКРЫТАЯ СХЕМА ACK v1 предыдущего подтверждённого ACK (ТЗ
            # CORRECTION R4-A §6, ЗАДАЧА D п.2: чтение предыдущего ACK
            # при сборке ACK_COMMIT).
            try:
                validate_ack_schema(prev_document,
                                    expected_generation=generation - 1)
            except ValueError as exc:
                raise ChainCorruptionError(
                    f"previous ack {ack_name(generation - 1)} violates "
                    f"the closed ack v1 schema: {exc}") from exc

        document = {
            "ack_schema_version": ACK_SCHEMA_VERSION,
            "ack_index": generation,
            "flush_generation": generation,
            "metadata_content_sha256": metadata_content_sha256,
            "confirmed_boundary": boundary,
            "prev_ack_sha256": prev_ack_sha256,
        }
        # Defense-in-depth (ТЗ CORRECTION R4-A §6): собранный ACK обязан
        # удовлетворять ЗАКРЫТОЙ схеме ACK v1 ДО записи — R4 никогда не
        # записывает schema-невалидный ACK (отказ сборки — стандартный
        # ValueError предусловия вызова; запись НЕ выполняется).
        try:
            validate_ack_schema(document, expected_generation=generation)
        except ValueError as exc:
            raise ValueError(
                "assembled ACK violates the closed ack v1 schema; nothing "
                f"is written: {exc}") from exc
        payload = canonical_bytes(document)
        acks_dir = self._acks_directory()
        durable_write_once(
            acks_dir, ack_name(generation), payload, _api=self._api)
        return document
