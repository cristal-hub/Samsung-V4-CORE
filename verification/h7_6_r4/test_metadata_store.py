# verification/h7_6_r4/test_metadata_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — MetadataStore (фаза 4): схема документа 2
# §2, carry-forward, нулевая граница Q2, prev_metadata_sha256, цепочки
# (группы 10/11 плана §10).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import make_suffix, read_json
from durable_persistence.flush.errors import ChainCorruptionError
from durable_persistence.flush.metadata_store import (
    META_SCHEMA_VERSION,
    METADATA_FIELDS,
    MetadataStore,
)
from durable_persistence.platform.errors import WriteOnceViolationError

pytestmark = pytest.mark.h7_6_r4


def _metadata_dir(root_path):
    return os.path.join(root_path, "metadata")


def test_metadata_document_schema_exact_fields(make_cycle):
    """Схема metadata v1: ровно 4 поля верхнего уровня; journals — ровно
    pj/ej/aj; запись журнала — ровно {segments, last_record_index,
    last_segment_digest}; никаких time/witness-полей (документ 2 §2/§9)."""
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    envelope = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 2))
    document = cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (envelope,), "ej": (), "aj": ()})
    assert tuple(sorted(document)) == tuple(sorted(METADATA_FIELDS))
    assert document["meta_schema_version"] == META_SCHEMA_VERSION == 1
    assert document["flush_generation"] == 1
    assert document["prev_metadata_sha256"] is None  # G=1 → null
    assert tuple(sorted(document["journals"])) == ("aj", "ej", "pj")
    for entry in document["journals"].values():
        assert tuple(sorted(entry)) == \
            ("last_record_index", "last_segment_digest", "segments")
    # файл записан; БЕЗ штампа (документ 2 §2)
    stored = read_json(cycle.root.path, "metadata", "metadata-000001.json")
    assert stored == document
    assert "content_sha256" not in stored


def test_metadata_g1_zero_boundary_for_empty_journals_q2(make_cycle):
    """Q2: нулевая граница журнала без подтверждённых сегментов:
    {segments: [], last_record_index: -1, last_segment_digest: null};
    строка "GENESIS" в metadata НЕ используется; фиктивные сегменты не
    создаются."""
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 1))
    envelope = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 1))
    document = cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (envelope,), "ej": (), "aj": ()})
    assert document["journals"]["ej"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}
    assert document["journals"]["aj"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}
    serialized = read_json(cycle.root.path, "metadata",
                           "metadata-000001.json")
    assert "GENESIS" not in str(serialized)
    # pj: сегмент цикла в перечне
    pj_entry = document["journals"]["pj"]
    assert len(pj_entry["segments"]) == 1
    assert pj_entry["segments"][0]["segment_name"] == \
        "segment-000001-0001.json"
    assert pj_entry["last_record_index"] == 0


def test_metadata_carry_forward_for_empty_delta(make_cycle):
    """Пустая дельта: segments = []; last_record_index/
    last_segment_digest — перенос предыдущего значения (план §6.6)."""
    cycle = make_cycle()
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 2))
    envelope_g1 = cycle.segment_store.write_segment(
        "ej", generation=1, records=make_suffix("ej", 0, 2))
    cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (), "ej": (envelope_g1,), "aj": ()})
    # G=2: дельта только AJ; EJ пуст → carry-forward
    cycle.journals["aj"].extend_records(make_suffix("aj", 0, 1))
    envelope_aj = cycle.segment_store.write_segment(
        "aj", generation=2, records=make_suffix("aj", 0, 1))
    document = cycle.metadata_store.write_metadata(
        2, segment_manifest={"pj": (), "ej": (), "aj": (envelope_aj,)})
    ej_entry = document["journals"]["ej"]
    assert ej_entry["segments"] == []
    assert ej_entry["last_record_index"] == 1  # carry-forward
    assert ej_entry["last_segment_digest"] == envelope_g1.segment_digest
    # pj: нулевая граница переносится (журнал ни разу не подтверждался)
    assert document["journals"]["pj"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}
    assert document["prev_metadata_sha256"] is not None


def test_metadata_prev_hash_binds_actual_file(make_cycle):
    """ГРУППА 11: prev_metadata_sha256 разрешается по фактическому файлу
    metadata(G-1); G=1 → null."""
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 1))
    env1 = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 1))
    doc1 = cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (env1,), "ej": (), "aj": ()})
    from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
        canonical_sha256)
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 1))
    env2 = cycle.segment_store.write_segment(
        "ej", generation=2, records=make_suffix("ej", 0, 1))
    doc2 = cycle.metadata_store.write_metadata(
        2, segment_manifest={"pj": (), "ej": (env2,), "aj": ()})
    assert doc2["prev_metadata_sha256"] == canonical_sha256(doc1)


def test_missing_previous_metadata_at_g_greater_one_chain_corruption(
        make_cycle):
    """ГРУППА 13: отсутствующий предыдущий metadata при G>1 →
    ChainCorruptionError; НИЧЕГО не записано (отказ сборки prev-связи)."""
    cycle = make_cycle()
    with pytest.raises(ChainCorruptionError):
        cycle.metadata_store.write_metadata(
            2, segment_manifest={"pj": (), "ej": (), "aj": ()})
    assert os.listdir(_metadata_dir(cycle.root.path)) == []


def test_segment_manifest_validation_value_error(make_cycle):
    cycle = make_cycle()
    with pytest.raises(ValueError):
        cycle.metadata_store.write_metadata(
            1, segment_manifest={"pj": (), "ej": ()})  # нет ключа aj
    with pytest.raises(ValueError):
        cycle.metadata_store.write_metadata(
            1, segment_manifest={"pj": (), "ej": (), "aj": (),
                                 "xx": ()})
    # >1 сегмента журнала за поколение — запрещено (D1)
    envelopes = tuple(
        type("E", (), {"journal": "pj", "segment_name": "s",
                       "segment_digest": "a" * 64,
                       "first_record_index": 0,
                       "last_record_index": 0})()
        for _ in range(2))
    with pytest.raises(ValueError):
        cycle.metadata_store.write_metadata(
            1, segment_manifest={"pj": envelopes, "ej": (), "aj": ()})


def test_metadata_write_once(make_cycle):
    """ГРУППА 6: имя metadata существует → WriteOnceViolationError;
    перезапись отсутствует."""
    cycle = make_cycle()
    envelope = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 1))
    manifest = {"pj": (envelope,), "ej": (), "aj": ()}
    cycle.metadata_store.write_metadata(1, segment_manifest=manifest)
    before = open(os.path.join(_metadata_dir(cycle.root.path),
                               "metadata-000001.json"), "rb").read()
    with pytest.raises(WriteOnceViolationError):
        cycle.metadata_store.write_metadata(1, segment_manifest=manifest)
    after = open(os.path.join(_metadata_dir(cycle.root.path),
                              "metadata-000001.json"), "rb").read()
    assert before == after


def test_metadata_invalid_generation_value_error(make_cycle):
    cycle = make_cycle()
    for bad in (0, -3, True, "2"):
        with pytest.raises(ValueError):
            cycle.metadata_store.write_metadata(
                bad, segment_manifest={"pj": (), "ej": (), "aj": ()})


def test_metadata_deterministic_bytes(make_cycle):
    """ГРУППА 5 (0A-2.1): одинаковый вход + одинаковое состояние цепочки
    + одинаковая generation + одинаковая конфигурация → канонические
    байты metadata совпадают."""
    from durable_persistence.flush.serialization import canonical_bytes
    documents = []
    for _ in range(2):
        cycle = make_cycle()
        cycle.journals["pj"].extend_records(make_suffix("pj", 0, 3))
        envelope = cycle.segment_store.write_segment(
            "pj", generation=1, records=make_suffix("pj", 0, 3))
        document = cycle.metadata_store.write_metadata(
            1, segment_manifest={"pj": (envelope,), "ej": (), "aj": ()})
        documents.append(canonical_bytes(document))
    assert documents[0] == documents[1]
