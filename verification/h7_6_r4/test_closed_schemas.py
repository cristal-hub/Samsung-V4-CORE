# verification/h7_6_r4/test_closed_schemas.py
# SAMSUNG V4 CORE — H7.6 — R4 — CORRECTION R4-A §8.2–8.4: ЗАКРЫТЫЕ СХЕМЫ
# SEGMENT v1 (14 полей), METADATA v1 (4 поля), ACK v1 (6 полей) Mode N.
#
# Требования ТЗ R4-A:
#   * §8.2 (ЗАДАЧА B): сегмент с дополнительным полем и ПРАВИЛЬНО
#     пересчитанным H2-штампом отклоняется VERIFY-0; отсутствие
#     обязательного поля отклоняется; никакие time-поля/UUID/witness-
#     поля невозможны (точное множество 14 полей);
#   * §8.3 (ЗАДАЧА C): metadata с дополнительным полем отклоняется,
#     ДАЖЕ когда ожидаемый canonical content hash рассчитан для
#     изменённого документа; неизвестные/отсутствующие ключи в journals
#     и в записи журнала отклоняются; проверки применяются и к
#     предыдущему подтверждённому metadata;
#   * §8.4 (ЗАДАЧА D): ACK с дополнительным полем (в том числе с
#     рассчитанным для изменённого документа hash предыдущего ACK),
#     неверный ack_schema_version, отсутствующее/дополнительное поле,
#     лишний ключ в confirmed_boundary, дополнительное поле записи
#     границы, неверные типы — НИ ОДИН такой документ не принимается
#     как подтверждённое состояние.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import json
import os

import pytest

from verification.h7_6_r4.conftest import (
    boundary_of,
    flush_delta,
    make_cycle,
    make_suffix,
    tree_snapshot,
)
from durable_persistence.flush import Verify0
from durable_persistence.flush.ack_store import ACK_FIELDS as STORE_ACK_FIELDS
from durable_persistence.flush.boundaries import (
    FLUSH_PHASE_BY_KEY,
    JOURNAL_ID_BY_KEY,
    JOURNAL_KEYS,
    read_confirmed_metadata_document,
    resolve_confirmed_state,
    zero_ack_boundary_entry,
)
from durable_persistence.flush.errors import ChainCorruptionError, \
    VerifyFailedError
from durable_persistence.flush.metadata_store import (
    METADATA_FIELDS as STORE_METADATA_FIELDS,
)
from durable_persistence.flush.segment_store import SEGMENT_FIELDS
from durable_persistence.flush.schemas import (
    ACK_BOUNDARY_ENTRY_FIELDS,
    ACK_FIELDS,
    METADATA_FIELDS,
    METADATA_JOURNAL_ENTRY_FIELDS,
    METADATA_SEGMENT_ENTRY_FIELDS,
    SCHEMA_JOURNAL_KEYS,
    SEGMENT_FLUSH_PHASES,
    SEGMENT_JOURNAL_IDS,
    validate_ack_schema,
    validate_metadata_schema,
    validate_segment_schema,
)
from durable_persistence.flush.serialization import canonical_bytes, \
    parse_canonical_bytes
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
    verify_document_stamp,
)

pytestmark = pytest.mark.h7_6_r4

DIGEST = "a" * 64
NOT_HEX = "zz"  # не hex64


# --- инфраструктура ---------------------------------------------------------

def _read_document(root_path, *parts):
    path = os.path.join(root_path, *parts)
    with open(path, "rb") as handle:
        return json.loads(handle.read().decode("utf-8"))


def _rewrite_canonical(root_path, *parts, transform):
    """Перезапись артефакта каноническими байтами изменённого документа
    (внешнее вмешательство; байты ОСТАЮТСЯ каноническими — отказ
    происходит на СХЕМЕ, а не на строгости байтов)."""
    path = os.path.join(root_path, *parts)
    document = json.loads(open(path, "rb").read().decode("utf-8"))
    transform(document)
    with open(path, "wb") as handle:
        handle.write(canonical_bytes(document))
    return document


def _expected_verify_args(root_path, generation):
    """Ожидаемые значения verify() по ФАКТИЧЕСКИМ файлам на диске (прецедент
    test_verify0_is_read_only; пересчитывает привязки будущего ACK)."""
    from types import SimpleNamespace

    from durable_persistence.flush.ack_store import AckStore
    metadata_document = _read_document(root_path, "metadata",
                                       f"metadata-{generation:06d}.json")
    if generation > 1:
        head = AckStore(SimpleNamespace(path=root_path)).read_head()
        confirmed = resolve_confirmed_state(root_path, head)
        prev_ack_document = _read_document(
            root_path, "acks", f"ack-{generation - 1:06d}.json")
        prev_hash = canonical_sha256(prev_ack_document)
    else:
        confirmed = None
        prev_hash = None
    expected_boundary = {}
    for key in JOURNAL_KEYS:
        entry = metadata_document["journals"][key]
        segments = entry["segments"]
        carried = (confirmed.boundaries[key].last_segment_name
                   if confirmed is not None else None)
        expected_boundary[key] = {
            "last_record_index": entry["last_record_index"],
            "last_segment_name": (segments[0]["segment_name"]
                                  if segments else carried),
            "last_segment_digest": entry["last_segment_digest"],
        }
    return {
        "expected_metadata_content_sha256":
            canonical_sha256(metadata_document),
        "expected_confirmed_boundary": expected_boundary,
        "expected_prev_ack_sha256": prev_hash,
    }


def _two_generation_cycle(make_cycle):
    """Хранилище с подтверждённым G=1 (все журналы) и материалом G=2."""
    cycle = make_cycle()
    for key in JOURNAL_KEYS:
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)
    for key in JOURNAL_KEYS:
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))
    return cycle, first


# --- дрейф-гварды: единые источники перечней полей --------------------------

def test_schema_field_constants_match_store_constants():
    """Перечни полей в schemas.py и в store-модулях ИДЕНТИЧНЫ (единственный
    источник; дрейф исключён)."""
    assert METADATA_FIELDS == STORE_METADATA_FIELDS
    assert ACK_FIELDS == STORE_ACK_FIELDS
    assert tuple(SCHEMA_JOURNAL_KEYS) == JOURNAL_KEYS


def test_segment_fields_are_exactly_the_fourteen_normative_fields():
    """Перечень segment_store.SEGMENT_FIELDS — РОВНО 14 нормативных полей
    в нормативном составе (Q3: storage_created_at_utc отсутствует)."""
    assert len(SEGMENT_FIELDS) == 14
    assert set(SEGMENT_FIELDS) == {
        "segment_schema_version", "journal_id", "flush_phase",
        "journal_local_generation", "flush_generation",
        "first_record_index", "last_record_index", "record_count",
        "records", "first_record_sha256", "last_record_sha256",
        "segment_digest", "prev_segment_digest", "content_sha256",
    }
    assert "storage_created_at_utc" not in SEGMENT_FIELDS
    assert "witness_content_sha256" not in SEGMENT_FIELDS


def test_closed_enums_match_boundaries_dictionaries():
    assert set(SEGMENT_JOURNAL_IDS) == set(JOURNAL_ID_BY_KEY.values())
    assert set(SEGMENT_FLUSH_PHASES) == set(FLUSH_PHASE_BY_KEY.values())
    assert len(SEGMENT_JOURNAL_IDS) == len(set(SEGMENT_JOURNAL_IDS))
    assert len(SEGMENT_FLUSH_PHASES) == len(set(SEGMENT_FLUSH_PHASES))


def test_entry_field_sets_are_closed():
    assert METADATA_JOURNAL_ENTRY_FIELDS == frozenset({
        "segments", "last_record_index", "last_segment_digest"})
    assert METADATA_SEGMENT_ENTRY_FIELDS == frozenset({
        "segment_name", "segment_digest", "first_record_index",
        "last_record_index"})
    assert ACK_BOUNDARY_ENTRY_FIELDS == frozenset({
        "last_record_index", "last_segment_name", "last_segment_digest"})


# --- ПОЗИТИВ: реальные документы проходят закрытые схемы --------------------

def test_real_cycle_documents_pass_closed_schemas(make_cycle):
    cycle, first = _two_generation_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    for generation in (1, 2):
        metadata = _read_document(
            cycle.root.path, "metadata", f"metadata-{generation:06d}.json")
        validate_metadata_schema(metadata)  # не поднимает
        ack = _read_document(cycle.root.path, "acks",
                             f"ack-{generation:06d}.json")
        validate_ack_schema(ack, expected_generation=generation)
    for key, directory in (("pj", "position_journal"),
                           ("ej", "execution_journal"),
                           ("aj", "audit_journal")):
        document = _read_document(
            cycle.root.path, "journals", directory,
            "segment-000001-0001.json")
        validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)


# ===========================================================================
# §8.2 — ЗАКРЫТАЯ СХЕМА SEGMENT v1 (VERIFY-0 отклоняет ДО содержательных
# проверок; штамп и прочие хеши могут быть корректно пересчитаны)
# ===========================================================================

SEGMENT_PATH = ("journals", "execution_journal",
                "segment-000002-0001.json")


def _tampering_verify0(cycle, tamper):
    from verification.h7_6_r4.test_verify0 import TamperingVerify0
    return cycle.coordinator.__class__(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=TamperingVerify0(cycle.root, tamper),
    )


def test_segment_extra_field_rejected_with_correctly_recomputed_stamp(
        make_cycle):
    """§8.2: неизвестное поле + ЗАНОВО сформированный корректный H2-штамп
    → VERIFY-0 отклоняет документ ПО СХЕМЕ (штамп валиден, отказ — именно
    закрытая схема); ACK не записывается; цикл незавершён."""
    cycle, first = _two_generation_cycle(make_cycle)

    def tamper():
        document = _rewrite_canonical(
            cycle.root.path, *SEGMENT_PATH,
            transform=lambda d: d.__setitem__("note", "extra"))
        # штамп пересчитан ПРАВИЛЬНО для изменённого документа:
        restamped = stamp_document(document)
        assert verify_document_stamp(restamped) == \
            restamped["content_sha256"]
        with open(os.path.join(cycle.root.path, *SEGMENT_PATH),
                  "wb") as handle:
            handle.write(canonical_bytes(restamped))

    cycle.coordinator = _tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError, match="closed segment v1 schema"):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    acks = os.listdir(os.path.join(cycle.root.path, "acks"))
    assert "ack-000002.json" not in acks
    assert cycle.coordinator.unfinished_cycle is True
    # подмена сохранена (никакой починки)
    assert _read_document(cycle.root.path, *SEGMENT_PATH)["note"] == "extra"


def test_segment_missing_required_field_rejected_with_recomputed_stamp(
        make_cycle):
    """§8.2: отсутствие обязательного поля (journal_local_generation) —
    даже с корректно пересчитанным штампом → отказ схемы."""
    cycle, first = _two_generation_cycle(make_cycle)

    def tamper():
        def transform(document):
            document.pop("journal_local_generation")
        document = _rewrite_canonical(
            cycle.root.path, *SEGMENT_PATH, transform=transform)
        restamped = stamp_document(document)
        with open(os.path.join(cycle.root.path, *SEGMENT_PATH),
                  "wb") as handle:
            handle.write(canonical_bytes(restamped))

    cycle.coordinator = _tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError, match="closed segment v1 schema"):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert "ack-000002.json" not in os.listdir(
        os.path.join(cycle.root.path, "acks"))


def test_segment_time_field_storage_created_at_utc_rejected(make_cycle):
    """§8.2/Q3: появление time-поля storage_created_at_utc в сегменте —
    отказ закрытой схемы (точное множество 14 полей)."""
    cycle, first = _two_generation_cycle(make_cycle)

    def tamper():
        document = _rewrite_canonical(
            cycle.root.path, *SEGMENT_PATH,
            transform=lambda d: d.__setitem__(
                "storage_created_at_utc", "2026-12-10T00:00:00Z"))
        restamped = stamp_document(document)
        with open(os.path.join(cycle.root.path, *SEGMENT_PATH),
                  "wb") as handle:
            handle.write(canonical_bytes(restamped))

    cycle.coordinator = _tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError, match="closed segment v1 schema"):
        flush_delta(cycle, last_confirmed=boundary_of(first))


def test_segment_witness_like_field_rejected(make_cycle):
    """§8.2/§9: witness-подобное поле в сегменте невозможно (B-3)."""
    cycle, first = _two_generation_cycle(make_cycle)

    def tamper():
        document = _rewrite_canonical(
            cycle.root.path, *SEGMENT_PATH,
            transform=lambda d: d.__setitem__(
                "witness_content_sha256", DIGEST))
        restamped = stamp_document(document)
        with open(os.path.join(cycle.root.path, *SEGMENT_PATH),
                  "wb") as handle:
            handle.write(canonical_bytes(restamped))

    cycle.coordinator = _tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError, match="closed segment v1 schema"):
        flush_delta(cycle, last_confirmed=boundary_of(first))


def test_segment_record_envelope_extra_field_rejected_with_recomputed_stamp(
        make_cycle):
    """§8.2: дополнительное поле ВНУТРИ verbatim-записи нарушает
    8-полевую огибающую JOURNAL_OWNERSHIP §2 → отказ."""
    cycle, first = _two_generation_cycle(make_cycle)

    def tamper():
        def transform(document):
            document["records"][0]["extra"] = 1
        document = _rewrite_canonical(
            cycle.root.path, *SEGMENT_PATH, transform=transform)
        restamped = stamp_document(document)
        with open(os.path.join(cycle.root.path, *SEGMENT_PATH),
                  "wb") as handle:
            handle.write(canonical_bytes(restamped))

    cycle.coordinator = _tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError, match="8-field journal envelope"):
        flush_delta(cycle, last_confirmed=boundary_of(first))


def test_segment_schema_type_matrix_direct_validator():
    """§8.2: матрица типов/значений segment v1 на уровне валидатора:
    segment_schema_version == 1; bool НЕ маскирует int; generation-счётчики
    положительные int; digest-поля hex64; prev_segment_digest — GENESIS
    или hex64; закрытые словари journal_id/flush_phase."""
    base = {
        "segment_schema_version": 1,
        "journal_id": "EXECUTION_JOURNAL",
        "flush_phase": "EJ",
        "journal_local_generation": 3,
        "flush_generation": 7,
        "first_record_index": 120,
        "last_record_index": 121,
        "record_count": 2,
        "records": [{"record_index": 120}, {"record_index": 121}],
        "first_record_sha256": DIGEST,
        "last_record_sha256": "b" * 64,
        "segment_digest": "c" * 64,
        "prev_segment_digest": "d" * 64,
        "content_sha256": "e" * 64,
    }
    validate_segment_schema(base, segment_fields=SEGMENT_FIELDS)  # OK
    # GENESIS для первого сегмента журнала — допустим:
    genesis = dict(base, prev_segment_digest="GENESIS")
    validate_segment_schema(genesis, segment_fields=SEGMENT_FIELDS)

    def broken(**changes):
        document = json.loads(json.dumps(base))
        document.update(changes)
        return document

    for document in (
        broken(segment_schema_version=2),
        broken(segment_schema_version=True),        # bool не маскирует 1
        broken(segment_schema_version="1"),
        broken(journal_id="SOMETHING_ELSE"),
        broken(flush_phase="XX"),
        broken(journal_local_generation=True),      # bool не маскирует 1
        broken(journal_local_generation=0),
        broken(journal_local_generation=-1),
        broken(flush_generation=True),
        broken(flush_generation=0),
        broken(first_record_index=True),
        broken(first_record_index=-5),
        broken(last_record_index=None),
        broken(record_count=True),                  # bool не маскирует 1
        broken(record_count=0),
        broken(records=[]),
        broken(records="not-a-list"),
        broken(records=[{"record_index": 120}, "not-an-object"]),
        broken(first_record_sha256=NOT_HEX),
        broken(last_record_sha256=123),
        broken(segment_digest=None),
        broken(prev_segment_digest="GENESIS2"),
        broken(prev_segment_digest=42),
        broken(content_sha256=NOT_HEX),
    ):
        with pytest.raises(ValueError):
            validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)

    # точное множество 14 полей: любое лишнее/пропущенное поле — отказ
    extra = dict(base)
    extra["witness"] = 1
    with pytest.raises(ValueError, match="closed schema|exactly"):
        validate_segment_schema(extra, segment_fields=SEGMENT_FIELDS)
    missing = dict(base)
    missing.pop("prev_segment_digest")
    with pytest.raises(ValueError, match="missing"):
        validate_segment_schema(missing, segment_fields=SEGMENT_FIELDS)
    with pytest.raises(ValueError, match="exactly"):
        validate_segment_schema(base, segment_fields=SEGMENT_FIELDS[:-1])


# ===========================================================================
# §8.3 — ЗАКРЫТАЯ СХЕМА METADATA v1 (новый metadata в VERIFY-0 И предыдущий
# подтверждённый metadata при разрешении цепочки)
# ===========================================================================

def test_metadata_extra_field_rejected_even_with_recomputed_content_hash(
        make_cycle):
    """§8.3 (ключевой сценарий): metadata с дополнительным полем и
    РАССЧАННЫМ ДЛЯ ИЗМЕНЁННОГО ДОКУМЕНТА ожидаемым canonical content hash —
    VERIFY-0 всё равно отклоняет ПО СХЕМЕ (hash-привязка согласована,
    отказ — именно закрытая схема)."""
    cycle, first = _two_generation_cycle(make_cycle)
    # полный цикл G=2: артефакты фаз 1-4 на диске (перечитываются VERIFY-0)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    # Ожидаемые значения по ЧИСТОМУ состоянию:
    args = _expected_verify_args(cycle.root.path, 2)

    def tamper():
        _rewrite_canonical(
            cycle.root.path, "metadata", "metadata-000002.json",
            transform=lambda d: d.__setitem__("profile", "extra"))

    tamper()
    tampered = _read_document(cycle.root.path, "metadata",
                              "metadata-000002.json")
    # Ожидаемые значения согласованы с изменённым документом: hash
    # metadata_content_sha256 рассчитан ИМЕННО для изменённого документа,
    # границы — из неизменных journals изменённого документа.
    args["expected_metadata_content_sha256"] = canonical_sha256(tampered)
    args["expected_confirmed_boundary"] = _boundary_from_document(tampered)
    with pytest.raises(VerifyFailedError,
                       match="closed metadata v1 schema"):
        Verify0(cycle.root).verify(generation=2, **args)


def _boundary_from_document(metadata_document):
    expected_boundary = {}
    for key in JOURNAL_KEYS:
        entry = metadata_document["journals"][key]
        segments = entry["segments"]
        expected_boundary[key] = {
            "last_record_index": entry["last_record_index"],
            "last_segment_name": (segments[0]["segment_name"]
                                  if segments else None),
            "last_segment_digest": entry["last_segment_digest"],
        }
    return expected_boundary


def test_previous_confirmed_metadata_extra_field_rejected_in_chain_resolution(
        make_cycle):
    """§8.3: ПОДТВЕРЖДЁННЫЙ metadata(G-1) с дополнительным полем не
    разрешается как подтверждённое состояние: pre-flight резолюция →
    ChainCorruptionError ДО фазы 1; ноль эффектов; флаг НЕ ставится."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d.__setitem__("extra", True))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ChainCorruptionError,
                       match="closed metadata v1 schema"):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    assert cycle.coordinator.unfinished_cycle is False


def test_previous_metadata_schema_checked_in_all_chain_read_paths(make_cycle):
    """Схема предыдущего подтверждённого metadata проверяется в ВСЕХ точках
    чтения: read_confirmed_metadata_document (pre-flight границ), сборка
    prev-связи metadata_store, resolve_prev_segment_state."""
    from types import SimpleNamespace

    from durable_persistence.flush.boundaries import \
        resolve_prev_segment_state
    from durable_persistence.flush.metadata_store import MetadataStore

    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d.__setitem__("junk", 1))

    root = SimpleNamespace(path=cycle.root.path)
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 1)
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        MetadataStore(root).write_metadata(
            2, segment_manifest={"pj": (), "ej": (), "aj": ()})
    for key in JOURNAL_KEYS:
        # resolve_prev_segment_state при confirmed_metadata=None читает
        # подтверждённый metadata(G-1) строго (с закрытой схемой):
        with pytest.raises(ChainCorruptionError,
                           match="closed metadata v1"):
            resolve_prev_segment_state(cycle.root.path, key, 2)


def test_metadata_journal_keys_unknown_or_missing_rejected(make_cycle):
    """§8.3: неизвестный/отсутствующий ключ в journals отклоняется."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d["journals"].__setitem__(
            "xj", {"segments": [], "last_record_index": -1,
                   "last_segment_digest": None}))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 1)

    cycle2, first2 = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle2.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d["journals"].pop("aj"))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle2.root.path, 1)


def test_metadata_journal_entry_extra_or_missing_field_rejected(make_cycle):
    """§8.3: запись журнала с лишним/отсутствующим полем отклоняется."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d["journals"]["pj"].__setitem__(
            "carry_source", 1))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 1)

    cycle2, first2 = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle2.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d["journals"]["pj"].pop("last_segment_digest"))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle2.root.path, 1)


def test_metadata_segment_entry_extra_field_rejected(make_cycle):
    """§8.3: запись сегмента в перечне с лишним полем отклоняется."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000001.json",
        transform=lambda d: d["journals"]["pj"]["segments"][0].__setitem__(
            "content_sha256", DIGEST))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 1)


def test_metadata_wrong_types_rejected(make_cycle):
    """§8.3: матрица типов metadata v1: bool НЕ маскирует int; нулевая
    граница Q2 согласована (last_record_index == -1 ⟺ digest null);
    prev_metadata_sha256 — null при G=1; segments — максимум 1 запись
    (D1)."""

    def assert_rejected(transform, match="closed metadata v1"):
        cycle2, first2 = _two_generation_cycle(make_cycle)
        _rewrite_canonical(
            cycle2.root.path, "metadata", "metadata-000001.json",
            transform=transform)
        with pytest.raises(ChainCorruptionError, match=match):
            read_confirmed_metadata_document(cycle2.root.path, 1)

    def assert_rejected_zero_boundary(transform,
                                      match="closed metadata v1"):
        """G=1, в котором AJ пуст (нулевая граница Q2)."""
        cycle2 = make_cycle()
        cycle2.journals["pj"].extend_records(make_suffix("pj", 0, 2))
        cycle2.journals["ej"].extend_records(make_suffix("ej", 0, 2))
        flush_delta(cycle2)
        _rewrite_canonical(
            cycle2.root.path, "metadata", "metadata-000001.json",
            transform=transform)
        with pytest.raises(ChainCorruptionError, match=match):
            read_confirmed_metadata_document(cycle2.root.path, 1)

    assert_rejected(lambda d: d.__setitem__("flush_generation", True))
    assert_rejected(lambda d: d.__setitem__("meta_schema_version", True))
    assert_rejected(lambda d: d.__setitem__("meta_schema_version", 2))
    assert_rejected(
        lambda d: d.__setitem__("prev_metadata_sha256", DIGEST))
    assert_rejected(
        lambda d: d["journals"]["pj"].__setitem__("last_record_index",
                                                  True))
    assert_rejected(
        lambda d: d["journals"]["pj"].__setitem__("last_record_index",
                                                  "0"))
    assert_rejected(
        lambda d: d["journals"]["pj"].__setitem__("last_segment_digest",
                                                  None))
    # нулевая граница AJ (Q2): digest обязан быть null:
    assert_rejected_zero_boundary(
        lambda d: d["journals"]["aj"].__setitem__("last_segment_digest",
                                                  DIGEST))
    # нулевая граница AJ (Q2): -1 с перечнем сегментов противоречиво:
    assert_rejected_zero_boundary(
        lambda d: d["journals"]["aj"].__setitem__("last_record_index",
                                                  0))
    assert_rejected(
        lambda d: d["journals"]["pj"].__setitem__(
            "segments",
            d["journals"]["pj"]["segments"] * 2))


def test_metadata_prev_hash_form_at_g_greater_one(make_cycle):
    """§8.3: prev_metadata_sha256 при G>1 обязан быть hex64."""
    cycle, first = _two_generation_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    _rewrite_canonical(
        cycle.root.path, "metadata", "metadata-000002.json",
        transform=lambda d: d.__setitem__("prev_metadata_sha256", "zz"))
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 2)


def test_metadata_zero_boundary_contradicting_segment_listing_rejected(
        make_cycle):
    """§8.3: перечень сегмента при нулевой границе (last_record_index == -1)
    противоречив и отклоняется (Q2-согласованность)."""
    cycle, first = _two_generation_cycle(make_cycle)

    def transform(document):
        entry = document["journals"]["pj"]
        segment_entry = dict(entry["segments"][0])
        document["journals"]["pj"] = {
            "segments": [segment_entry],
            "last_record_index": -1,
            "last_segment_digest": None,
        }
    _rewrite_canonical(cycle.root.path, "metadata", "metadata-000001.json",
                       transform=transform)
    with pytest.raises(ChainCorruptionError, match="closed metadata v1"):
        read_confirmed_metadata_document(cycle.root.path, 1)


# ===========================================================================
# §8.4 — ЗАКРЫТАЯ СХЕМА ACK v1 (все точки использования ранее записанного
# ACK как подтверждённого артефакта)
# ===========================================================================

def test_ack_extra_field_rejected_at_read_head(make_cycle):
    """§8.4: ACK с дополнительным полем (включая witness-подобное) не
    принимается: read_head → ChainCorruptionError."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "acks", "ack-000001.json",
        transform=lambda d: d.__setitem__(
            "witness_content_sha256", DIGEST))
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle.ack_store.read_head()


def test_ack_extra_field_rejected_even_when_prev_hash_recomputed(make_cycle):
    """§8.4 (ключевой сценарий): hash предыдущего ACK рассчитан УЖЕ для
    изменённого документа — VERIFY-0 всё равно отклоняет ПО СХЕМЕ."""
    cycle, first = _two_generation_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    # Ожидаемые значения по ЧИСТОМУ состоянию:
    args = _expected_verify_args(cycle.root.path, 2)

    def tamper():
        _rewrite_canonical(
            cycle.root.path, "acks", "ack-000001.json",
            transform=lambda d: d.__setitem__("witness_extra", 1))

    tamper()
    tampered_ack = _read_document(cycle.root.path, "acks",
                                  "ack-000001.json")
    # prev_ack_sha256 рассчитан для ИЗМЕНЁННОГО документа ACK:
    args["expected_prev_ack_sha256"] = canonical_sha256(tampered_ack)
    with pytest.raises(VerifyFailedError, match="closed ack v1 schema"):
        Verify0(cycle.root).verify(generation=2, **args)


def test_ack_missing_required_field_rejected(make_cycle):
    """§8.4: отсутствующее обязательное поле → не подтверждённое
    состояние."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "acks", "ack-000001.json",
        transform=lambda d: d.pop("prev_ack_sha256"))
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle.ack_store.read_head()


def test_ack_wrong_schema_version_rejected(make_cycle):
    """§8.4: неверный ack_schema_version (int-иные значения, bool-маскировка)
    → отказ."""
    cycle, first = _two_generation_cycle(make_cycle)
    for wrong in (2, True, "1", None):
        cycle3, first3 = _two_generation_cycle(make_cycle)
        _rewrite_canonical(
            cycle3.root.path, "acks", "ack-000001.json",
            transform=lambda d, value=wrong: d.__setitem__(
                "ack_schema_version", value))
        with pytest.raises(ChainCorruptionError,
                           match="closed ack v1 schema"):
            cycle3.ack_store.read_head()


def test_ack_identity_mismatch_rejected(make_cycle):
    """§8.4: ack_index != flush_generation != поколению файла → отказ
    (ChainCorruptionError; тождество документ 2 §3)."""
    cycle, first = _two_generation_cycle(make_cycle)
    _rewrite_canonical(
        cycle.root.path, "acks", "ack-000001.json",
        transform=lambda d: d.__setitem__("ack_index", 2))
    with pytest.raises(ChainCorruptionError,
                       match="ack_index == flush_generation|closed ack v1"):
        cycle.ack_store.read_head()


def test_ack_boundary_extra_journal_key_rejected(make_cycle):
    """§8.4: лишний ключ в confirmed_boundary → отказ."""
    cycle, first = _two_generation_cycle(make_cycle)

    def transform(document):
        document["confirmed_boundary"]["xj"] = {
            "last_record_index": 0, "last_segment_name": None,
            "last_segment_digest": None}
    _rewrite_canonical(cycle.root.path, "acks", "ack-000001.json",
                       transform=transform)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle.ack_store.read_head()


def test_ack_boundary_entry_extra_field_rejected(make_cycle):
    """§8.4: дополнительное поле в записи границы → отказ."""
    cycle, first = _two_generation_cycle(make_cycle)

    def transform(document):
        document["confirmed_boundary"]["pj"]["witness"] = DIGEST
    _rewrite_canonical(cycle.root.path, "acks", "ack-000001.json",
                       transform=transform)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle.ack_store.read_head()


def test_ack_boundary_and_hash_types_rejected(make_cycle):
    """§8.4: неверные типы значений: last_record_index — int (bool не
    допускается); last_segment_name/digest — строка или null по правилам
    Q2/carry-forward; metadata_content_sha256/prev_ack_sha256 — hex64
    (null только при G=1)."""
    variants = [
        lambda d: d["confirmed_boundary"]["pj"].__setitem__(
            "last_record_index", True),
        lambda d: d["confirmed_boundary"]["pj"].__setitem__(
            "last_record_index", "0"),
        lambda d: d["confirmed_boundary"]["pj"].__setitem__(
            "last_segment_name", 5),
        lambda d: d["confirmed_boundary"]["pj"].__setitem__(
            "last_segment_digest", NOT_HEX),
        lambda d: d["confirmed_boundary"]["pj"].__setitem__(
            "last_segment_name", None),
        lambda d: d["confirmed_boundary"]["aj"].__setitem__(
            "last_segment_name", 5),  # не строка (тип нарушен)
        lambda d: d.__setitem__("metadata_content_sha256", NOT_HEX),
        lambda d: d.__setitem__("prev_ack_sha256", NOT_HEX),
        lambda d: d.__setitem__("prev_ack_sha256", DIGEST),  # G=1 → null
    ]
    for index, transform in enumerate(variants):
        cycle_x, first_x = _two_generation_cycle(make_cycle)
        _rewrite_canonical(cycle_x.root.path, "acks", "ack-000001.json",
                           transform=transform)
        with pytest.raises(ChainCorruptionError,
                           match="closed ack v1 schema"):
            cycle_x.ack_store.read_head()


def test_ack_prev_null_rule_at_g_greater_one(make_cycle):
    """§8.4: prev_ack_sha256 при G>1 обязан быть hex64 (null не допускается)
    — проверяется при чтении ack-000002 как предыдущего/головного."""
    cycle, first = _two_generation_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    _rewrite_canonical(
        cycle.root.path, "acks", "ack-000002.json",
        transform=lambda d: d.__setitem__("prev_ack_sha256", None))
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle.ack_store.read_head()


def test_ack_schema_checked_in_all_confirmed_state_read_paths(make_cycle):
    """§8.4: схема ACK проверяется во ВСЕХ точках использования ранее
    записанного ACK: AckStore.read_head, AckStore.resolve_prev_ack_sha256,
    AckStore.commit_ack (чтение предыдущего), resolve_confirmed_state,
    flush() (pre-flight)."""
    from types import SimpleNamespace

    from durable_persistence.flush.ack_store import AckStore, BoundaryHead

    def transform(document):
        document["extra_field"] = True

    # read_head:
    cycle_a, _ = _two_generation_cycle(make_cycle)
    _rewrite_canonical(cycle_a.root.path, "acks", "ack-000001.json",
                       transform=transform)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle_a.ack_store.read_head()

    # resolve_prev_ack_sha256 (чтение предыдущего ACK для prev-связи):
    cycle_b, _ = _two_generation_cycle(make_cycle)
    _rewrite_canonical(cycle_b.root.path, "acks", "ack-000001.json",
                       transform=transform)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle_b.ack_store.resolve_prev_ack_sha256(2)

    # resolve_confirmed_state (резолюция подтверждённого состояния):
    cycle_c, _ = _two_generation_cycle(make_cycle)
    _rewrite_canonical(cycle_c.root.path, "acks", "ack-000001.json",
                       transform=transform)
    head = BoundaryHead(last_ack_index=1, ack_name="ack-000001.json",
                        ack_content_sha256=DIGEST)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        resolve_confirmed_state(cycle_c.root.path, head)

    # flush() (pre-flight п.3 read_head; ноль эффектов; флаг НЕ ставится):
    cycle_d, first_d = _two_generation_cycle(make_cycle)
    _rewrite_canonical(cycle_d.root.path, "acks", "ack-000001.json",
                       transform=transform)
    before = tree_snapshot(cycle_d.root.path)
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        flush_delta(cycle_d, last_confirmed=boundary_of(first_d))
    assert tree_snapshot(cycle_d.root.path) == before  # ноль эффектов
    assert cycle_d.coordinator.unfinished_cycle is False

    # commit_ack читает предыдущий ACK при сборке (G>1):
    cycle_e, _ = _two_generation_cycle(make_cycle)
    _rewrite_canonical(cycle_e.root.path, "acks", "ack-000001.json",
                       transform=transform)
    boundary = {key: dict(zero_ack_boundary_entry())
                for key in JOURNAL_KEYS}
    with pytest.raises(ChainCorruptionError, match="closed ack v1 schema"):
        cycle_e.ack_store.commit_ack(
            2, metadata_content_sha256=DIGEST, confirmed_boundary=boundary)


def test_ack_schema_checked_at_verify0_prev_ack(make_cycle):
    """§8.4: предыдущий ACK в VERIFY-0 проходит закрытую схему."""
    cycle, first = _two_generation_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    args = _expected_verify_args(cycle.root.path, 2)

    def transform(document):
        document["confirmed_boundary"].pop("ej")
    _rewrite_canonical(cycle.root.path, "acks", "ack-000001.json",
                       transform=transform)
    # prev-ACK на диске изменён; expected_prev_ack из изменённого файла:
    tampered_ack = _read_document(cycle.root.path, "acks",
                                  "ack-000001.json")
    args["expected_prev_ack_sha256"] = canonical_sha256(tampered_ack)
    with pytest.raises(VerifyFailedError, match="closed ack v1 schema"):
        Verify0(cycle.root).verify(generation=2, **args)


def test_commit_ack_write_side_rejects_schema_violating_boundary(make_cycle):
    """§8.4 (write-side defense-in-depth): собранный ACK с границей,
    нарушающей Q2-согласованность (last_record_index >= 0 при null-имени),
    НЕ записывается (ValueError до durable_write_once); хранилище без
    изменений."""
    cycle = make_cycle()
    boundary = {key: dict(zero_ack_boundary_entry() if key == "aj" else {
        "last_record_index": 5,
        "last_segment_name": "segment-000001-0001.json",
        "last_segment_digest": DIGEST}) for key in JOURNAL_KEYS}
    # pj: индекс >= 0 с null-именем — нарушение Q2-согласованности:
    boundary["pj"]["last_segment_name"] = None
    with pytest.raises(ValueError):
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256=DIGEST, confirmed_boundary=boundary)
    assert os.listdir(os.path.join(cycle.root.path, "acks")) == []


def test_ack_none_of_broken_documents_become_confirmed_state(make_cycle):
    """§8.4 (сводка): НИ ОДИН schema-нарушающий ACK не принимается как
    подтверждённое состояние ни в одной точке потребления."""
    mutations = [
        ("extra top-level field",
         lambda d: d.__setitem__("junk", 1)),
        ("missing confirmed_boundary",
         lambda d: d.pop("confirmed_boundary")),
        ("boundary entry missing field",
         lambda d: d["confirmed_boundary"]["ej"].pop("last_segment_digest")),
        ("ack_schema_version = 1.0",
         lambda d: d.__setitem__("ack_schema_version", 1.0)),
    ]
    for description, transform in mutations:
        cycle_x, first_x = _two_generation_cycle(make_cycle)
        _rewrite_canonical(cycle_x.root.path, "acks", "ack-000001.json",
                           transform=transform)
        with pytest.raises(ChainCorruptionError,
                           match="closed ack v1 schema"):
            cycle_x.ack_store.read_head()
        with pytest.raises((ChainCorruptionError,)):
            cycle_x.ack_store.resolve_prev_ack_sha256(2)
        before = tree_snapshot(cycle_x.root.path)
        with pytest.raises(ChainCorruptionError):
            flush_delta(cycle_x, last_confirmed=boundary_of(first_x))
        assert tree_snapshot(cycle_x.root.path) == before
        assert cycle_x.coordinator.unfinished_cycle is False