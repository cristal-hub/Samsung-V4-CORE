# durable_persistence/flush/boundaries.py
# SAMSUNG V4 CORE — H7.6 — R4 — МОДЕЛЬ CONFIRMED-BOUNDARY И ИМЕНА АРТЕФАКТОВ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §1/§1.2 (документ 2) — закрытый
#     перечень имён артефактов Mode N; формат <G:06d>/<n:04d>;
#   * документ 2 §2/§3 — нулевая граница и carry-forward; для G=1 —
#     prev-связи null;
#   * R4_IMPLEMENTATION_PLAN.md §5.1 (D2) — физическое отображение:
#     сегменты в journals/<journal>/, metadata в metadata/, ack в acks/;
#     §6.5 (Q1) — семантика <n> и journal_local_generation; §6.6 (Q2) —
#     утверждённая форма нулевой границы; §8.1 п.3/п.7 (0B) — проверка
#     хвоста неподтверждённого поколения и резолюция подтверждённых
#     границ;
#   * ТЗ CORRECTION R4-A §5/§6 (ЗАДАЧИ C/D) — закрытые схемы metadata v1
#     и ACK v1 применяются также к ПРЕДУЩИМ ПОДТВЕРЖДЁННЫМ документам,
#     используемым для разрешения цепочки (read_confirmed_metadata_document,
#     resolve_confirmed_state, resolve_prev_segment_state).
#
# Модуль ТОЛЬКО читает и вычисляет: никаких записей, изменений,
# удалений, recovery-классификации (R5).

import os
import re
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    JOURNALS_DIRNAME,
    METADATA_DIRNAME,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.flush.schemas import (
    METADATA_JOURNAL_ENTRY_FIELDS,
    validate_ack_schema,
    validate_metadata_schema,
    validate_segment_schema,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

__all__ = [
    "JOURNAL_KEYS",
    "JOURNAL_DIRECTORY_BY_KEY",
    "JOURNAL_ID_BY_KEY",
    "FLUSH_PHASE_BY_KEY",
    "DIGEST_LAYER_BY_KEY",
    "ZERO_RECORD_INDEX",
    "segment_name",
    "metadata_name",
    "ack_name",
    "parse_segment_name",
    "parse_metadata_name",
    "parse_ack_name",
    "zero_ack_boundary_entry",
    "zero_metadata_journal_entry",
    "JournalBoundary",
    "ConfirmedState",
    "ensure_component_directory",
    "list_segment_names",
    "resolve_confirmed_state",
    "read_confirmed_metadata_document",
]

# --- закрытые ключи журналов R4 (API) и их физические соответствия (D2) ---

JOURNAL_KEYS = ("pj", "ej", "aj")

# Алфавитно-канонический порядок ключей (для сверок составов Mapping:
# сортировка ключей — сверка СОСТАВА отображений, не переупорядочивание
# записей журналов).
SORTED_JOURNAL_KEYS = tuple(sorted(JOURNAL_KEYS))

JOURNAL_DIRECTORY_BY_KEY = {
    "pj": "position_journal",
    "ej": "execution_journal",
    "aj": "audit_journal",
}

JOURNAL_ID_BY_KEY = {
    "pj": "POSITION_JOURNAL",
    "ej": "EXECUTION_JOURNAL",
    "aj": "AUDIT_JOURNAL",
}

FLUSH_PHASE_BY_KEY = {
    "pj": "PJ",
    "ej": "EJ",
    "aj": "AJ",
}

# Композиция segment_digest — digest() ИСТОЧНИКА (план §7.2; Stage 0
# §3.2 п.5): PJ/EJ — six-field форма record_identity_for_digest
# (LAYER_POSITION/LAYER_EXECUTION), AJ — journal_record_identity_payload.
DIGEST_LAYER_BY_KEY = {
    "pj": "POSITION",
    "ej": "EXECUTION",
    "aj": None,  # AJ использует journal_record_identity_payload
}

# --- имена артефактов (закрытый перечень документа 2 §1.2; D2) ------------

SEGMENT_NAME_PATTERN = re.compile(r"^segment-(\d{6})-(\d{4})\.json$")
METADATA_NAME_PATTERN = re.compile(r"^metadata-(\d{6})\.json$")
ACK_NAME_PATTERN = re.compile(r"^ack-(\d{6})\.json$")


def segment_name(generation, index):
    """Имя сегмента: segment-<G:06d>-<n:04d>.json (Q1: R4 создаёт
    максимум один сегмент журнала за поколение; <n> — номер ВНУТРИ
    поколения)."""
    return f"segment-{generation:06d}-{index:04d}.json"


def metadata_name(generation):
    """Имя metadata: metadata-<G:06d>.json (документ 2 §1.2)."""
    return f"metadata-{generation:06d}.json"


def ack_name(generation):
    """Имя ACK: ack-<G:06d>.json (документ 2 §1.2)."""
    return f"ack-{generation:06d}.json"


def parse_segment_name(name):
    """Разбор имени сегмента → (generation, index) или None."""
    match = SEGMENT_NAME_PATTERN.match(name)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def parse_metadata_name(name):
    """Разбор имени metadata → generation или None."""
    match = METADATA_NAME_PATTERN.match(name)
    if match is None:
        return None
    return int(match.group(1))


def parse_ack_name(name):
    """Разбор имени ACK → generation или None."""
    match = ACK_NAME_PATTERN.match(name)
    if match is None:
        return None
    return int(match.group(1))


# --- нулевая граница (Q2, РЕШЕНО владельцем; план §6.6) --------------------

ZERO_RECORD_INDEX = -1


def zero_ack_boundary_entry():
    """Утверждённая форма нулевой границы в ACK confirmed_boundary
    (Q2): журнал без единого подтверждённого сегмента; фиктивные
    сегменты не создаются; "GENESIS" в metadata/ACK не используется."""
    return {
        "last_record_index": ZERO_RECORD_INDEX,
        "last_segment_name": None,
        "last_segment_digest": None,
    }


def zero_metadata_journal_entry():
    """Утверждённая форма нулевой границы в metadata (Q2)."""
    return {
        "segments": [],
        "last_record_index": ZERO_RECORD_INDEX,
        "last_segment_digest": None,
    }


# --- подтверждённое состояние головы цепочки -------------------------------

# prev_segment_digest первого сегмента журнала (Stage 0 §3.2 п.6);
# ЕДИНСТВЕННОЕ использование строки "GENESIS" в Mode N-артефактах
# (metadata/ACK используют null — Q2).
GENESIS = "GENESIS"


@dataclass(frozen=True)
class JournalBoundary:
    """Подтверждённая граница ОДНОГО журнала после цикла K
    (ack(K).confirmed_boundary.<j>; документ 2 §3)."""

    last_record_index: int
    last_segment_name: Optional[str]
    last_segment_digest: Optional[str]


@dataclass(frozen=True)
class ConfirmedState:
    """Подтверждённое состояние головы ACK-цепочки K = G-1 (план
    §8.1 п.7): границы трёх журналов + подтверждённый metadata(K)."""

    last_ack_index: int                       # K (0 — цепочка пуста)
    boundaries: Mapping[str, JournalBoundary]  # ключи pj/ej/aj
    metadata_document: Optional[Mapping]       # metadata(K) или None


def ensure_component_directory(root_path, *parts):
    """Fail-closed проверка существования нормативного каталога
    раскладки R3-C (первый доступ к домену). Каталог НЕ создаётся
    (Stage 0 §3.1: runtime-код H7.6 каталогов не создаёт); отсутствие —
    StorageUnavailableError домена (план §9)."""
    from durable_persistence.flush.errors import StorageUnavailableError

    target = os.path.join(root_path, *parts)
    if not os.path.isdir(target):
        raise StorageUnavailableError(
            "normative storage component is missing or is not a "
            f"directory: {target!r} (R3-C layout incomplete or "
            "damaged; no directory is created by runtime code)")
    return target


def list_segment_names(journal_dir):
    """Имена сегментных файлов журнала по закрытому шаблону
    (segment-<G:06d>-<n:04d>.json), только регулярные файлы,
    отсортированные лексикографически (фиксированная ширина полей —
    лексический порядок совпадает с числовым по (G, n))."""
    names = []
    for entry in sorted(os.listdir(journal_dir)):
        full = os.path.join(journal_dir, entry)
        if not os.path.isfile(full):
            continue
        if parse_segment_name(entry) is not None:
            names.append(entry)
    return tuple(names)


def _read_storage_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def read_confirmed_metadata_document(root_path, generation):
    """Чтение + строгий парс metadata(K) подтверждённого поколения
    (план §8.1 п.7: чтение подтверждённого артефакта ПРЕДЫДУЩЕГО
    поколения легитимно и не является recovery-чтением хвоста).

    Отказы (закрытая модель, план §9):
      * файл отсутствует → ConfirmedArtifactMissingError (ссылка
        подтверждённой цепочки не разрешается — сборка prev-связей);
      * парс/структура/hash не разрешаются → ChainCorruptionError.
    """
    from durable_persistence.flush.errors import ChainCorruptionError

    metadata_dir = ensure_component_directory(root_path, METADATA_DIRNAME)
    path = os.path.join(metadata_dir, metadata_name(generation))
    if not os.path.isfile(path):
        raise ChainCorruptionError(
            "confirmed metadata document is missing: "
            f"{path!r} (previous chain does not resolve — "
            "metadata(G-1) absent at G>1; plan §8.1 п.7 / §9)")
    try:
        document = parse_canonical_bytes(_read_storage_bytes(path))
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed metadata {metadata_name(generation)} does not "
            f"parse as strict canonical JSON: {exc}") from exc
    # ЗАКРЫТАЯ СХЕМА metadata v1 предыдущего подтверждённого документа
    # (ТЗ CORRECTION R4-A §5, ЗАДАЧА C: проверки применяются к предыдущему
    # подтверждённому metadata, используемому для разрешения цепочки —
    # pre-flight resolve_confirmed_state, сборка prev-связей, carry-forward).
    try:
        validate_metadata_schema(document)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed metadata {metadata_name(generation)} violates "
            f"the closed metadata v1 schema: {exc}") from exc
    if document.get("flush_generation") != generation:
        raise ChainCorruptionError(
            f"confirmed metadata {metadata_name(generation)} declares "
            f"flush_generation={document.get('flush_generation')!r}; "
            f"expected {generation}")
    return document


def resolve_confirmed_state(root_path, head):
    """Резолюция подтверждённого состояния головы ACK-цепочки
    (план §8.1 п.7; документ 2 §3).

    Вход: BoundaryHead из AckStore.read_head (голова K, её
    ack_content_sha256). Действия:
      * K == 0 → нулевые границы всех трёх журналов (Q2), metadata нет;
      * K > 0 → чтение ack(K) (существует по read_head), строгий парс,
        проверка тождества ack_index == flush_generation == K (документ
        2 §3), чтение metadata(K), bind: canonical_sha256(metadata(K))
        == ack.metadata_content_sha256 («hash не разрешается» —
        ChainCorruptionError), cross-check границы ack(K) против
        metadata(K).

    Отказы: ack(K) нечитаем/не парсится → ChainCorruptionError
    («голова ACK нечитаема»); metadata(K) отсутствует при K>1 →
    ChainCorruptionError (план §8.1 п.7).
    """
    from durable_persistence.flush.errors import ChainCorruptionError

    last_ack_index = head.last_ack_index
    if last_ack_index == 0:
        return ConfirmedState(
            last_ack_index=0,
            boundaries={
                key: JournalBoundary(**zero_ack_boundary_entry())
                for key in JOURNAL_KEYS
            },
            metadata_document=None,
        )

    acks_dir = ensure_component_directory(root_path, ACKS_DIRNAME)
    ack_path = os.path.join(acks_dir, ack_name(last_ack_index))
    if not os.path.isfile(ack_path):
        # read_head уже видел этот файл; отсутствие здесь — внешнее
        # вмешательство между проверками: fail-closed.
        raise ChainCorruptionError(
            "ack head disappeared between read_head and boundary "
            f"resolution: {ack_path!r}")
    try:
        ack_document = parse_canonical_bytes(_read_storage_bytes(ack_path))
    except ValueError as exc:
        raise ChainCorruptionError(
            f"ack head {ack_name(last_ack_index)} does not parse as "
            f"strict canonical JSON: {exc}") from exc
    # ЗАКРЫТАЯ СХЕМА ACK v1 головы подтверждённой цепочки (ТЗ CORRECTION
    # R4-A §6, ЗАДАЧА D п.3: resolve_confirmed_state; точное множество 6
    # полей, тождество ack_index == flush_generation == K, hex64-формы,
    # точный состав confirmed_boundary).
    try:
        validate_ack_schema(ack_document,
                            expected_generation=last_ack_index)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"ack head {ack_name(last_ack_index)} violates the closed "
            f"ack v1 schema: {exc}") from exc
    if ack_document.get("ack_index") != last_ack_index or \
            ack_document.get("flush_generation") != last_ack_index:
        raise ChainCorruptionError(
            f"ack head {ack_name(last_ack_index)} violates the "
            "ack_index == flush_generation identity (document 2 §3)")
    declared = ack_document.get("metadata_content_sha256")
    if not isinstance(declared, str) or len(declared) != 64:
        raise ChainCorruptionError(
            "ack head metadata_content_sha256 is not a SHA-256 hex64 "
            f"string: {declared!r}")

    metadata_document = read_confirmed_metadata_document(
        root_path, last_ack_index)
    actual_hash = canonical_sha256(metadata_document)
    if actual_hash != declared:
        raise ChainCorruptionError(
            f"confirmed boundary does not resolve: ack "
            f"{ack_name(last_ack_index)} binds "
            f"metadata_content_sha256={declared}, but the actual "
            f"metadata-{last_ack_index:06d}.json canonical content hash "
            f"is {actual_hash}")

    raw_boundaries = ack_document.get("confirmed_boundary")
    if not isinstance(raw_boundaries, Mapping) or \
            tuple(sorted(raw_boundaries)) != SORTED_JOURNAL_KEYS:
        raise ChainCorruptionError(
            f"ack head confirmed_boundary must map exactly "
            f"{JOURNAL_KEYS}; got {sorted(raw_boundaries) if isinstance(raw_boundaries, Mapping) else type(raw_boundaries).__name__}")
    boundaries = {}
    for key in JOURNAL_KEYS:
        entry = raw_boundaries[key]
        if not isinstance(entry, Mapping):
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}] must be a mapping")
        last_index = entry.get("last_record_index")
        segment_name_value = entry.get("last_segment_name")
        segment_digest = entry.get("last_segment_digest")
        if isinstance(last_index, bool) or not isinstance(last_index, int):
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_record_index must "
                f"be an int; got {last_index!r}")
        if segment_name_value is not None and \
                not isinstance(segment_name_value, str):
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_segment_name must "
                f"be a string or null; got {segment_name_value!r}")
        if segment_digest is not None and not isinstance(segment_digest, str):
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_segment_digest must "
                f"be a string or null; got {segment_digest!r}")
        meta_entry = metadata_document.get("journals", {}).get(key)
        if not isinstance(meta_entry, Mapping) or \
                meta_entry.get("last_record_index") != last_index:
            raise ChainCorruptionError(
                f"confirmed boundary of journal {key!r} disagrees with "
                f"metadata-{last_ack_index:06d}.journals.{key} "
                f"(last_record_index)")
        boundaries[key] = JournalBoundary(
            last_record_index=last_index,
            last_segment_name=segment_name_value,
            last_segment_digest=segment_digest,
        )
    return ConfirmedState(
        last_ack_index=last_ack_index,
        boundaries=boundaries,
        metadata_document=metadata_document,
    )


def resolve_prev_segment_state(root_path, key, generation,
                               confirmed_metadata=None):
    """Резолюция состояния сегментной цепочки журнала для сборки
    сегмента поколения G: (journal_local_generation, prev_segment_digest).

    Q1 (план §6.5): journal_local_generation = предыдущий номер сегмента
    журнала + 1 (или 1); prev_segment_digest — segment_digest
    фактического предыдущего сегмента ЭТОГО журнала (поколения < G),
    иначе "GENESIS" (Stage 0 §3.2 п.6).

    Привязка к ПОДТВЕРЖДЁННОМУ состоянию (план §8.1 п.7): при G>1
    подтверждённый digest последнего сегмента журнала берётся из
    metadata(G-1).journals.<key>.last_segment_digest; фактический
    предыдущий сегмент обязан существовать и совпадать с ним
    (несовпадение/отсутствие/лишние сегменты без подтверждённой границы
    → ChainCorruptionError — «сборка prev-связей», план §9). Вызов в
    PRE-FLIGHT (до фазы 1) даёт отказ с НУЛЁМ эффектов; вызов в
    SegmentStore — defense-in-depth повторная резолюция по факту.

    confirmed_metadata — уже прочитанный документ metadata(G-1)
    (координатор/VERIFY-0); при None читается с диска строго.
    """
    from durable_persistence.flush.errors import ChainCorruptionError

    journal_dir = ensure_component_directory(
        root_path, JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[key])
    previous_name = None
    for name in list_segment_names(journal_dir):
        parsed = parse_segment_name(name)
        if parsed is not None and parsed[0] < generation:
            previous_name = name  # лексический максимум = последний

    if generation == 1:
        # Голова ACK пуста (следующий G = 1); кандидаты поколения 1
        # отвергнуты pre-flight п.3 → предыдущих сегментов быть не может.
        if previous_name is not None:
            raise ChainCorruptionError(
                f"journal {key!r} contains segment files although the "
                "ack chain head is empty (no confirmed boundary); "
                "previous chain does not resolve")
        return 1, GENESIS

    if confirmed_metadata is None:
        confirmed_metadata = read_confirmed_metadata_document(
            root_path, generation - 1)
    journals = confirmed_metadata.get("journals")
    if not isinstance(journals, Mapping) or \
            tuple(sorted(journals)) != SORTED_JOURNAL_KEYS:
        raise ChainCorruptionError(
            f"confirmed metadata-{generation - 1:06d}.json journals must "
            f"map exactly {SORTED_JOURNAL_KEYS}")
    entry = journals[key]
    if not isinstance(entry, Mapping) or \
            frozenset(entry) != frozenset({
                "segments", "last_record_index", "last_segment_digest"}):
        raise ChainCorruptionError(
            f"confirmed metadata-{generation - 1:06d}.journals.{key} "
            "violates the metadata v1 journal entry schema")
    confirmed_digest = entry["last_segment_digest"]
    if confirmed_digest is None:
        # Журнал ни разу не подтверждался (нулевая граница, Q2):
        # предыдущих сегментов быть не должно; "GENESIS".
        if previous_name is not None:
            raise ChainCorruptionError(
                f"journal {key!r} has segment files below generation "
                f"{generation} without a confirmed segment digest in "
                f"metadata-{generation - 1:06d}.journals.{key} "
                "(previous chain does not resolve)")
        return 1, GENESIS
    if previous_name is None:
        raise ChainCorruptionError(
            f"confirmed segment of journal {key!r} referenced by "
            f"metadata-{generation - 1:06d}.journals.{key} "
            f"(last_segment_digest={confirmed_digest}) is missing on "
            "disk; the previous chain does not resolve (H76-B-33N)")
    path = os.path.join(journal_dir, previous_name)
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"previous segment {previous_name} of journal {key!r} does "
            f"not resolve (strict canonical JSON): {exc}") from exc
    # ЗАКРЫТАЯ СХЕМА segment v1 Mode N предыдущего ПОДТВЕРЖДЁННОГО
    # сегмента цепочки (ТЗ CORRECTION R4-A §4/§11: предыдущие
    # подтверждённые документы проходят те же строгие проверки).
    # Ленивый импорт перечня 14 полей: segment_store импортирует
    # boundaries (запрет цикла импорта на верхнем уровне).
    from durable_persistence.flush.segment_store import SEGMENT_FIELDS
    try:
        validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"previous segment {previous_name} of journal {key!r} "
            f"violates the closed segment v1 schema: {exc}") from exc
    local_generation = document.get("journal_local_generation")
    if isinstance(local_generation, bool) or \
            not isinstance(local_generation, int) or local_generation < 1:
        raise ChainCorruptionError(
            f"previous segment {previous_name} of journal {key!r} has "
            f"invalid journal_local_generation: {local_generation!r}")
    prev_digest = document.get("segment_digest")
    if not isinstance(prev_digest, str) or len(prev_digest) != 64:
        raise ChainCorruptionError(
            f"previous segment {previous_name} of journal {key!r} has "
            f"invalid segment_digest: {prev_digest!r}")
    if prev_digest != confirmed_digest:
        raise ChainCorruptionError(
            f"prev_segment_digest does not resolve for journal {key!r}: "
            f"actual latest segment {previous_name} has digest "
            f"{prev_digest}, confirmed boundary of "
            f"metadata-{generation - 1:06d} requires {confirmed_digest}")
    return local_generation + 1, prev_digest
