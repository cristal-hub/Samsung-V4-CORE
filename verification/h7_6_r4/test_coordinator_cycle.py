# verification/h7_6_r4/test_coordinator_cycle.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППЫ 1/2/3/5/8/11/12/19 (план §10):
# полный цикл PJ→EJ→AJ→METADATA→VERIFY-0→ACK_COMMIT; ACK последний;
# FlushResult только после ACK; цепочки поколений; детерминированность;
# ≥50 последовательных поколений.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import json
import os

import pytest

from verification.h7_6_r4.conftest import (
    advance_boundary,
    boundary_of,
    flush_delta,
    make_cycle,
    make_suffix,
    read_json,
)
from durable_persistence.flush import FlushResult
from durable_persistence.flush.serialization import canonical_bytes
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

pytestmark = pytest.mark.h7_6_r4


def test_full_cycle_all_three_suffixes(make_cycle):
    """ГРУППА 2 (A-01): полный цикл при трёх непустых suffix; ACK
    появляется последним; FlushResult возвращён только после ACK."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 3))
    result = flush_delta(cycle)
    assert isinstance(result, FlushResult)
    assert result.generation == 1
    assert result.ack_name == "ack-000001.json"
    assert result.segments["pj"][0].segment_name == \
        "segment-000001-0001.json"
    assert result.segments["ej"][0].segment_name == \
        "segment-000001-0001.json"
    assert result.segments["aj"][0].segment_name == \
        "segment-000001-0001.json"
    # артефакты на диске: ровно по одному на журнал + metadata + ack
    for key, directory in (("pj", "position_journal"),
                           ("ej", "execution_journal"),
                           ("aj", "audit_journal")):
        assert os.listdir(os.path.join(cycle.root.path, "journals",
                                       directory)) == \
            ["segment-000001-0001.json"]
    assert os.listdir(os.path.join(cycle.root.path, "metadata")) == \
        ["metadata-000001.json"]
    assert os.listdir(os.path.join(cycle.root.path, "acks")) == \
        ["ack-000001.json"]
    assert cycle.coordinator.unfinished_cycle is False


def test_ack_is_written_last_and_is_only_confirmation(make_cycle):
    """ГРУППА 3 (A-01/A-02 R4-доля): ровно один ack-<G> за цикл;
    metadata не подтверждение; порядок фаз проверяется СОСТАВОМ
    артефактов (не mtime — B-2; документ 2 §9 п.2): до ACK верификации
    ack не существует; ack ссылается на metadata и границы цикла."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    result = flush_delta(cycle)
    ack = read_json(cycle.root.path, "acks", "ack-000001.json")
    metadata = read_json(cycle.root.path, "metadata",
                         "metadata-000001.json")
    # ack_index == flush_generation == G (тождество гейта N2)
    assert ack["ack_index"] == ack["flush_generation"] == 1
    # metadata_content_sha256 = canonical content hash РОВНО этого metadata
    assert ack["metadata_content_sha256"] == \
        canonical_sha256(metadata)
    # границы ACK == границы metadata(G) (побайтово-логическая
    # идентичность значений)
    for key in ("pj", "ej", "aj"):
        entry = metadata["journals"][key]
        segments = entry["segments"]
        assert ack["confirmed_boundary"][key] == {
            "last_record_index": entry["last_record_index"],
            "last_segment_name": (segments[0]["segment_name"]
                                  if segments else None),
            "last_segment_digest": entry["last_segment_digest"],
        }
    # flush после ACK: граница продвинулась
    assert boundary_of(result) == {"pj": 1, "ej": 1, "aj": 1}


def test_cycle_with_one_nonempty_suffix(make_cycle):
    """ГРУППА 2/ТЗ 13.1: успешный цикл с одним непустым suffix
    (carry-forward остальных); metadata создаётся всегда."""
    cycle = make_cycle()
    cycle.journals["aj"].extend_records(make_suffix("aj", 0, 2))
    result = flush_delta(cycle)
    assert result.segments["pj"] == () and result.segments["ej"] == ()
    metadata = read_json(cycle.root.path, "metadata",
                         "metadata-000001.json")
    assert metadata["journals"]["pj"]["segments"] == []
    assert metadata["journals"]["pj"]["last_record_index"] == -1  # Q2
    assert metadata["journals"]["aj"]["last_record_index"] == 1
    ack = read_json(cycle.root.path, "acks", "ack-000001.json")
    assert ack["confirmed_boundary"]["pj"] == \
        {"last_record_index": -1, "last_segment_name": None,
         "last_segment_digest": None}


def test_cycle_with_two_nonempty_suffixes(make_cycle):
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    cycle.journals["aj"].extend_records(make_suffix("aj", 0, 1))
    result = flush_delta(cycle)
    assert len(result.segments["pj"]) == 1
    assert result.segments["ej"] == ()
    assert len(result.segments["aj"]) == 1
    metadata = read_json(cycle.root.path, "metadata",
                         "metadata-000001.json")
    assert metadata["journals"]["ej"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}


def test_multiple_generations_chain_integrity(make_cycle):
    """ГРУППЫ 11/12/19: цепочка нескольких поколений; prev-хеши
    разрешаются по фактическим файлам; границы монотонны; carry-forward
    и нулевые границы корректны."""
    cycle = make_cycle()
    confirmed = {"pj": -1, "ej": -1, "aj": -1}
    for generation in range(1, 6):
        # детерминированный паттерн дельт
        if generation % 2 == 1:
            cycle.journals["pj"].extend_records(
                make_suffix("pj", confirmed["pj"] + 1, 2))
        if generation % 3 != 0:
            cycle.journals["ej"].extend_records(
                make_suffix("ej", confirmed["ej"] + 1, 1))
        if generation in (2, 5):
            cycle.journals["aj"].extend_records(
                make_suffix("aj", confirmed["aj"] + 1, 3))
        result = flush_delta(cycle, last_confirmed=dict(confirmed))
        assert result.generation == generation
        confirmed = advance_boundary(confirmed, result)
    # цепочка metadata: prev_metadata_sha256 == hash предыдущего файла
    previous_hash = None
    for generation in range(1, 6):
        document = read_json(cycle.root.path, "metadata",
                             f"metadata-{generation:06d}.json")
        assert document["prev_metadata_sha256"] == previous_hash
        assert document["flush_generation"] == generation
        previous_hash = canonical_sha256(document)
    # цепочка ACK: prev_ack_sha256 == hash предыдущего ack
    previous_hash = None
    for generation in range(1, 6):
        document = read_json(cycle.root.path, "acks",
                             f"ack-{generation:06d}.json")
        assert document["prev_ack_sha256"] == previous_hash
        assert document["ack_index"] == generation
        previous_hash = canonical_sha256(document)
    # сегментные цепочки внутри каждого журнала (prev_segment_digest)
    for key, directory in (("pj", "position_journal"),
                           ("ej", "execution_journal"),
                           ("aj", "audit_journal")):
        names = sorted(os.listdir(os.path.join(cycle.root.path, "journals",
                                               directory)))
        previous_digest = "GENESIS"
        for name in names:
            document = read_json(cycle.root.path, "journals", directory,
                                 name)
            assert document["prev_segment_digest"] == previous_digest
            previous_digest = document["segment_digest"]
    # границы монотонны и согласованы с ack-цепочкой
    # (pj: поколения 1/3/5 по 2 записи → последний индекс 5;
    #  ej: поколения 1/2/4/5 по 1 записи → 3; aj: поколения 2/5 по 3 → 5)
    assert confirmed == {"pj": 5, "ej": 3, "aj": 5}
    final_ack = read_json(cycle.root.path, "acks", "ack-000005.json")
    assert {key: entry["last_record_index"]
            for key, entry in final_ack["confirmed_boundary"].items()} == \
        {"pj": 5, "ej": 3, "aj": 5}


def test_determinism_identical_input_and_state(make_cycle):
    """ГРУППА 5 (0A-2.1): сравниваются ТОЛЬКО артефакты, построенные
    ПРИ ИДЕНТИЧНЫХ условиях: одинаковый вход; одинаковое состояние
    предыдущей подтверждённой цепочки; одинаковая generation; одинаковая
    конфигурация → канонические байты совпадают (изолированные
    хранилища). Сравнивать байты РАЗНЫХ поколений запрещено (различия
    законны)."""
    runs = []
    for _ in range(2):
        cycle = make_cycle()
        raws = []
        for key in ("pj", "ej", "aj"):
            cycle.journals[key].extend_records(make_suffix(key, 0, 3))
        result = flush_delta(cycle)
        for key, directory in (("pj", "position_journal"),
                               ("ej", "execution_journal"),
                               ("aj", "audit_journal")):
            raws.append(open(os.path.join(
                cycle.root.path, "journals", directory,
                result.segments[key][0].segment_name), "rb").read())
        raws.append(open(os.path.join(cycle.root.path, "metadata",
                                      "metadata-000001.json"), "rb").read())
        raws.append(open(os.path.join(cycle.root.path, "acks",
                                      "ack-000001.json"), "rb").read())
        runs.append(raws)
    assert runs[0] == runs[1]  # полный набор артефактов байт-в-байт
    assert len(runs[0]) == 5


def test_flush_result_returned_only_after_ack(make_cycle):
    """FlushResult возвращается ТОЛЬКО после успешного возврата записи
    ACK: к моменту возврата ack-файл существует и его hash разрешается."""
    cycle = make_cycle()
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 2))
    result = flush_delta(cycle)
    acks = os.listdir(os.path.join(cycle.root.path, "acks"))
    assert acks == [result.ack_name]
    document = read_json(cycle.root.path, "acks", result.ack_name)
    assert document["ack_index"] == result.generation


def test_long_run_fifty_generations(make_cycle):
    """ГРУППА 19 (документ 6 §R4 acceptance): ≥50 последовательных
    поколений; монотонность generation; корректность локальных счётчиков
    журналов; целостность цепочек; отсутствие overwrite; отсутствие
    скрытого накопления неучтённых артефактов."""
    cycle = make_cycle()
    confirmed = {"pj": -1, "ej": -1, "aj": -1}
    expected_local = {"pj": 0, "ej": 0, "aj": 0}
    for generation in range(1, 51):
        extended = False
        if generation % 2 == 1:
            cycle.journals["pj"].extend_records(
                make_suffix("pj", confirmed["pj"] + 1, 1))
            extended = True
        if generation % 3 != 0:
            cycle.journals["ej"].extend_records(
                make_suffix("ej", confirmed["ej"] + 1, 1))
            extended = True
        if generation % 5 == 0:
            cycle.journals["aj"].extend_records(
                make_suffix("aj", confirmed["aj"] + 1, 1))
            extended = True
        if not extended:
            # объединённый suffix непуст (Q4): каждый цикл пишет хотя бы
            # один журнал
            cycle.journals["ej"].extend_records(
                make_suffix("ej", confirmed["ej"] + 1, 1))
        result = flush_delta(cycle, last_confirmed=dict(confirmed))
        assert result.generation == generation  # монотонность G
        for key in ("pj", "ej", "aj"):
            envelopes = result.segments[key]
            if envelopes:
                expected_local[key] += 1
                # <n> всегда 0001 (Q1); сквозной номер — в поле
                assert envelopes[0].segment_name.endswith("-0001.json")
        confirmed = advance_boundary(confirmed, result)
    # файлы: ровно ожидаемые количества, БЕЗ скрытых артефактов
    for key, directory in (("pj", "position_journal"),
                           ("ej", "execution_journal"),
                           ("aj", "audit_journal")):
        names = os.listdir(os.path.join(cycle.root.path, "journals",
                                        directory))
        assert len(names) == expected_local[key]
        assert len(names) == len(set(names))  # без overwrite/дублей
        # сквозная нумерация журнала: journal_local_generation == 1..N
        local = []
        for name in sorted(names):
            document = read_json(cycle.root.path, "journals", directory,
                                 name)
            local.append(document["journal_local_generation"])
        assert local == list(range(1, expected_local[key] + 1))
    assert len(os.listdir(os.path.join(cycle.root.path, "metadata"))) == 50
    assert len(os.listdir(os.path.join(cycle.root.path, "acks"))) == 50
    # итоговые границы: pj 25 записей (нечётные), ej 34+7=41 (не кратные
    # трём плюс «страховка» Q4 на кратных 6), aj 10 (кратные пяти)
    assert confirmed == {"pj": 24, "ej": 40, "aj": 9}
    assert cycle.coordinator.unfinished_cycle is False


def test_flush_returns_new_generation_from_ack_head(make_cycle):
    """G = read_head().last_ack_index + 1 (документ 2 §4; OD-NEW-1):
    новый экземпляр координатора продолжает нумерацию от фактического
    состояния acks/."""
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    first = flush_delta(cycle)
    assert first.generation == 1
    # новый экземпляр (симуляция рестарта) продолжает с G=2
    fresh_coordinator = cycle.coordinator.__class__(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
    )
    cycle.coordinator = fresh_coordinator
    cycle.journals["pj"].extend_records(make_suffix("pj", 2, 2))
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    assert second.segments["pj"][0].prev_segment_digest == \
        first.segments["pj"][0].segment_digest
