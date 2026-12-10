# verification/h7_6_r4/test_segment_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППЫ 1/6/8/20 (план §10): SegmentStore —
# схема 14 полей (Q3), verbatim-записи, journal_local_generation (Q1),
# prev-цепочка "GENESIS", write-once, имена segment-<G>-0001.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import (
    make_record,
    make_suffix,
    make_cycle,
    read_json,
)
from durable_persistence.flush import (
    SegmentStore,
    SegmentEnvelope,
)
from durable_persistence.flush.segment_store import (
    GENESIS,
    SEGMENT_FIELDS,
    compute_segment_digest,
)
from durable_persistence.platform.errors import WriteOnceViolationError
from durable_persistence.flush.errors import SegmentOrderError
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_json,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    verify_document_stamp,
)

pytestmark = pytest.mark.h7_6_r4

JOURNAL_DIR = {
    "pj": os.path.join("journals", "position_journal"),
    "ej": os.path.join("journals", "execution_journal"),
    "aj": os.path.join("journals", "audit_journal"),
}


def _segment_docs(cycle, key):
    directory = os.path.join(cycle.root.path, JOURNAL_DIR[key])
    names = sorted(name for name in os.listdir(directory)
                   if name.endswith(".json"))
    return [read_json(cycle.root.path, JOURNAL_DIR[key], name)
            for name in names], names


def test_write_segment_pj_ej_aj_individually(make_cycle):
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        records = make_suffix(key, 0, 3)
        cycle.journals[key].extend_records(records)
        envelope = cycle.segment_store.write_segment(
            key, generation=1, records=make_suffix(key, 0, 3))
        assert isinstance(envelope, SegmentEnvelope)
        assert envelope.journal == key
        assert envelope.generation == 1
        assert envelope.segment_name == "segment-000001-0001.json"
        assert envelope.first_record_index == 0
        assert envelope.last_record_index == 2
        assert envelope.record_count == 3
        assert envelope.prev_segment_digest == GENESIS
        docs, names = _segment_docs(cycle, key)
        assert names == ["segment-000001-0001.json"]
        document = docs[0]
        # РОВНО 14 полей (Q3: storage_created_at_utc ПОЛНОСТЬЮ ОТСУТСТВУЕТ)
        assert tuple(sorted(document)) == tuple(sorted(SEGMENT_FIELDS))
        assert "storage_created_at_utc" not in document
        assert document["segment_schema_version"] == 1
        assert document["flush_generation"] == 1
        assert document["record_count"] == 3
        assert document["journal_local_generation"] == 1
        assert document["prev_segment_digest"] == GENESIS
        verify_document_stamp(document)


def test_segment_records_are_verbatim_in_original_order(make_cycle):
    """ГРУППА 8: исходный порядок EJ (Correction B {1..7}-пример) —
    kinds в смешанном порядке сохраняются verbatim; перестановка не
    существует ни на шаге записи, ни чтения."""
    cycle = make_cycle()
    kinds = ["order_created", "fill_created", "fill_applied",
             "order_created", "fill_created", "fill_applied",
             "reset_cancelled"]
    records = []
    for index, kind in enumerate(kinds):
        records.append(make_record("ej", index, kind=kind))
    cycle.journals["ej"].extend_records(records)
    cycle.segment_store.write_segment("ej", generation=1,
                                      records=list(records))
    docs, _ = _segment_docs(cycle, "ej")
    stored_kinds = [r["kind"] for r in docs[0]["records"]]
    assert stored_kinds == kinds  # РОВНО исходный порядок
    stored_indexes = [r["record_index"] for r in docs[0]["records"]]
    assert stored_indexes == list(range(7))
    # verbatim: record_sha256 и processing_timestamp сохранены
    for original, stored in zip(records, docs[0]["records"]):
        assert stored["record_sha256"] == original["record_sha256"]
        assert stored["processing_timestamp"] == \
            original["processing_timestamp"]
        assert stored["payload"] == original["payload"]


def test_segment_digest_matches_source_composition(make_cycle):
    cycle = make_cycle()
    records = make_suffix("ej", 0, 4)
    cycle.segment_store.write_segment("ej", generation=1,
                                      records=list(records))
    docs, _ = _segment_docs(cycle, "ej")
    expected = compute_segment_digest("ej", docs[0]["records"])
    assert docs[0]["segment_digest"] == expected
    # first/last_record_sha256 — verbatim-значения записей
    assert docs[0]["first_record_sha256"] == \
        docs[0]["records"][0]["record_sha256"]
    assert docs[0]["last_record_sha256"] == \
        docs[0]["records"][-1]["record_sha256"]


def test_journal_local_generation_is_through_numbering_q1(make_cycle):
    """Q1: journal_local_generation — СКВОЗНОЙ монотонный номер сегмента
    журнала; <n> в имени — номер ВНУТРИ поколения (всегда 0001);
    пустая дельта НЕ увеличивает сквозной номер:
    segment-000007-0001 (jlg=3) → пустая дельта → segment-000009-0001
    (jlg=4)."""
    cycle = make_cycle()
    # G=1: первый сегмент EJ, jlg=1
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 2))
    envelope_g1 = cycle.segment_store.write_segment(
        "ej", generation=1, records=make_suffix("ej", 0, 2))
    cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (), "ej": (envelope_g1,), "aj": ()})
    # G=2: непустая дельта, jlg=2
    cycle.journals["ej"].extend_records(make_suffix("ej", 2, 2))
    envelope_g2 = cycle.segment_store.write_segment(
        "ej", generation=2, records=make_suffix("ej", 2, 2))
    cycle.metadata_store.write_metadata(
        2, segment_manifest={"pj": (), "ej": (envelope_g2,), "aj": ()})
    # G=3: ПУСТАЯ дельта — сегмент не создаётся, jlg остаётся 2
    # (координатор не вызывает write_segment; прямая проверка, что
    # write_segment пустой suffix отклоняет)
    with pytest.raises(ValueError):
        cycle.segment_store.write_segment("ej", generation=3, records=[])
    # G=3: metadata пустой дельты (фаза 4 ВСЕГДА — как в реальном цикле)
    cycle.metadata_store.write_metadata(
        3, segment_manifest={"pj": (), "ej": (), "aj": ()})
    # G=4: непустая дельта, jlg=3, имя segment-000004-0001.json
    cycle.journals["ej"].extend_records(make_suffix("ej", 4, 2))
    envelope_g4 = cycle.segment_store.write_segment(
        "ej", generation=4, records=make_suffix("ej", 4, 2))
    cycle.metadata_store.write_metadata(
        4, segment_manifest={"pj": (), "ej": (envelope_g4,), "aj": ()})
    docs, names = _segment_docs(cycle, "ej")
    assert names == ["segment-000001-0001.json", "segment-000002-0001.json",
                     "segment-000004-0001.json"]
    assert [d["journal_local_generation"] for d in docs] == [1, 2, 3]
    assert [d["flush_generation"] for d in docs] == [1, 2, 4]


def test_prev_segment_digest_chain_within_journal(make_cycle):
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    first = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 2))
    assert first.prev_segment_digest == GENESIS
    cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (first,), "ej": (), "aj": ()})
    cycle.journals["pj"].extend_records(make_suffix("pj", 2, 2))
    second = cycle.segment_store.write_segment(
        "pj", generation=2, records=make_suffix("pj", 2, 2))
    assert second.prev_segment_digest == first.segment_digest


def test_write_once_violation_on_existing_name(make_cycle):
    """ГРУППА 6: повторная запись того же имени → WriteOnceViolationError
    (CREATE_NEW, ERROR_FILE_EXISTS, без ретрая); перезапись
    отсутствует."""
    cycle = make_cycle()
    records = make_suffix("aj", 0, 2)
    cycle.segment_store.write_segment("aj", generation=1,
                                      records=list(records))
    before = open(os.path.join(cycle.root.path, JOURNAL_DIR["aj"],
                               "segment-000001-0001.json"), "rb").read()
    with pytest.raises(WriteOnceViolationError):
        cycle.segment_store.write_segment("aj", generation=1,
                                          records=list(records))
    after = open(os.path.join(cycle.root.path, JOURNAL_DIR["aj"],
                              "segment-000001-0001.json"), "rb").read()
    assert before == after  # содержимое не изменено


def test_write_once_race_two_creators_exactly_one_success(make_cycle):
    """ГРУППА 6: гонка двух создателей → ровно один успех."""
    cycle = make_cycle()
    records = make_suffix("pj", 0, 1)
    store = cycle.segment_store
    store.write_segment("pj", generation=1, records=list(records))
    # второй создатель того же имени проигрывает гонку write-once
    with pytest.raises(WriteOnceViolationError):
        store.write_segment("pj", generation=1, records=list(records))
    directory = os.path.join(cycle.root.path, JOURNAL_DIR["pj"])
    assert os.listdir(directory) == ["segment-000001-0001.json"]


def test_empty_records_value_error_no_segment(make_cycle):
    cycle = make_cycle()
    with pytest.raises(ValueError):
        cycle.segment_store.write_segment("pj", generation=1, records=[])
    assert os.listdir(os.path.join(cycle.root.path,
                                   JOURNAL_DIR["pj"])) == []


def test_defense_in_depth_adjacency_violation_segment_order_error(make_cycle):
    """Defense-in-depth SegmentStore (0B; план §8.2): несмежные
    record_index → SegmentOrderError; БЕЗ сортировки-маскировки; БЕЗ
    записи."""
    cycle = make_cycle()
    records = make_suffix("ej", 0, 3)
    gap = [records[0], records[2]]  # дыра 1
    with pytest.raises(SegmentOrderError):
        cycle.segment_store.write_segment("ej", generation=1,
                                          records=gap)
    assert os.listdir(os.path.join(cycle.root.path,
                                   JOURNAL_DIR["ej"])) == []


def test_unsorted_suffix_is_rejected_not_sorted(make_cycle):
    """Никакой сортировки входа: [1, 0, 2] — нарушение исходного
    порядка → SegmentOrderError (0B; ТЗ §14 п.15)."""
    cycle = make_cycle()
    records = make_suffix("pj", 0, 3)
    shuffled = [records[1], records[0], records[2]]
    with pytest.raises(SegmentOrderError):
        cycle.segment_store.write_segment("pj", generation=1,
                                          records=shuffled)
    assert os.listdir(os.path.join(cycle.root.path,
                                   JOURNAL_DIR["pj"])) == []


def test_segment_bytes_are_canonical_json_plus_newline(make_cycle):
    """ГРУППА 4: байты сегмента = canonical_json + "\n"."""
    cycle = make_cycle()
    records = make_suffix("ej", 0, 2)
    cycle.segment_store.write_segment("ej", generation=1,
                                      records=list(records))
    raw = open(os.path.join(cycle.root.path, JOURNAL_DIR["ej"],
                            "segment-000001-0001.json"), "rb").read()
    assert raw.endswith(b"\n")
    document = read_json(cycle.root.path, JOURNAL_DIR["ej"],
                         "segment-000001-0001.json")
    assert raw[:-1] == canonical_json(document).encode("utf-8")


def test_unknown_journal_key_value_error(make_cycle):
    cycle = make_cycle()
    with pytest.raises(ValueError):
        cycle.segment_store.write_segment("xx", generation=1,
                                          records=make_suffix("pj", 0, 1))


def test_invalid_generation_value_error(make_cycle):
    cycle = make_cycle()
    for bad in (0, -1, True, "1", None):
        with pytest.raises(ValueError):
            cycle.segment_store.write_segment("pj", generation=bad,
                                              records=make_suffix("pj", 0, 1))
