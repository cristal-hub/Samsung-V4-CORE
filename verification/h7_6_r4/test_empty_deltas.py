# verification/h7_6_r4/test_empty_deltas.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППА 10 (план §10; §8.5): все допустимые
# комбинации пустых дельт (7) + запрет {∅,∅,∅} (Q4): стандартный
# ValueError ДО фазы 1, ноль эффектов, generation не увеличен, повторный
# flush легален.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import (
    advance_boundary,
    boundary_of,
    flush_delta,
    make_cycle,
    make_suffix,
    read_json,
    tree_snapshot,
)

pytestmark = pytest.mark.h7_6_r4


def test_empty_union_suffix_value_error_zero_effects(make_cycle):
    """{∅,∅,∅}: отказ ДО фазы 1 стандартным ValueError (Q4); НИКАКИХ
    новых публичных типов; ноль эффектов: нет сегментов/metadata/ACK;
    generation не увеличен; in-process флаг НЕ установлен; повторный
    flush после исправления входных данных ЛЕГАЛЕН."""
    cycle = make_cycle()
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ValueError):
        flush_delta(cycle)
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    assert cycle.coordinator.unfinished_cycle is False
    assert cycle.ack_store.read_head().last_ack_index == 0
    # повторный вызов после исправления входных данных легален
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 1))
    result = flush_delta(cycle)
    assert result.generation == 1  # generation НЕ «сгорел» при отказе


@pytest.mark.parametrize("nonempty", [
    ("pj",), ("ej",), ("aj",),
    ("pj", "ej"), ("pj", "aj"), ("ej", "aj"),
    ("pj", "ej", "aj"),
])
def test_all_seven_allowed_delta_combinations(make_cycle, nonempty):
    """Все 7 комбинаций §8.5 (символы: ! непустая, ∅ пустая):
    непустой suffix → ровно 1 сегмент; пустой → сегмента нет,
    carry-forward/нулевая граница по утверждённой форме Q2."""
    cycle = make_cycle()
    for key in nonempty:
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    result = flush_delta(cycle)
    assert result.generation == 1
    for key in ("pj", "ej", "aj"):
        envelopes = result.segments[key]
        if key in nonempty:
            assert len(envelopes) == 1
            assert envelopes[0].first_record_index == 0
            assert envelopes[0].last_record_index == 1
        else:
            assert envelopes == ()
    metadata = read_metadata(cycle)
    ack = read_ack(cycle, 1)
    for key in ("pj", "ej", "aj"):
        entry = metadata["journals"][key]
        if key in nonempty:
            assert len(entry["segments"]) == 1
            assert entry["last_record_index"] == 1
            assert entry["last_segment_digest"] == \
                result.segments[key][0].segment_digest
            assert ack["confirmed_boundary"][key] == {
                "last_record_index": 1,
                "last_segment_name":
                    result.segments[key][0].segment_name,
                "last_segment_digest":
                    result.segments[key][0].segment_digest,
            }
        else:
            # пустая дельта при G=1 → утверждённая нулевая граница Q2
            assert entry["segments"] == []
            assert entry["last_record_index"] == -1
            assert entry["last_segment_digest"] is None
            assert ack["confirmed_boundary"][key] == {
                "last_record_index": -1,
                "last_segment_name": None,
                "last_segment_digest": None,
            }


def read_metadata(cycle):
    return read_json(cycle.root.path, "metadata", "metadata-000001.json")


def read_ack(cycle, generation):
    return read_json(cycle.root.path, "acks", f"ack-{generation:06d}.json")


def test_carry_forward_across_generations_all_orders(make_cycle):
    """Пустая дельта НЕ продвигает границу журнала; carry-forward
    предыдущего значения (план §6.6/§8.5); фиктивные сегменты не
    создаются."""
    cycle = make_cycle()
    # G=1: pj
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    first = flush_delta(cycle)
    assert first.segments["pj"][0].last_record_index == 1
    # G=2: ej (pj пуст → carry-forward 1)
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 3))
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    metadata2 = read_json(cycle.root.path, "metadata",
                          "metadata-000002.json")
    pj = metadata2["journals"]["pj"]
    assert pj["segments"] == []
    assert pj["last_record_index"] == 1  # carry-forward
    assert pj["last_segment_digest"] == \
        first.segments["pj"][0].segment_digest
    # G=3: aj (pj и ej пусты → carry-forward)
    cycle.journals["aj"].extend_records(make_suffix("aj", 0, 1))
    third = flush_delta(
        cycle, last_confirmed=advance_boundary(boundary_of(first), second))
    metadata3 = read_json(cycle.root.path, "metadata",
                          "metadata-000003.json")
    assert metadata3["journals"]["pj"]["last_record_index"] == 1
    assert metadata3["journals"]["ej"]["last_record_index"] == 2
    assert metadata3["journals"]["aj"]["last_record_index"] == 0
    assert advance_boundary(
        advance_boundary(boundary_of(first), second), third) == \
        {"pj": 1, "ej": 2, "aj": 0}  # carry-forward в локальной границе
    # ack-цепочка: границы согласованы с metadata
    ack3 = read_json(cycle.root.path, "acks", "ack-000003.json")
    assert ack3["confirmed_boundary"]["pj"]["last_record_index"] == 1
    assert ack3["confirmed_boundary"]["ej"]["last_segment_name"] == \
        "segment-000002-0001.json"  # carry-forward имени сегмента EJ


def test_empty_call_never_unfinished_cycle_error(make_cycle):
    """Q4: для полностью пустого вызова НЕ UnfinishedCycleError и НЕ
    новый тип — стандартный ValueError; класс UnfinishedCycleError
    сохраняет исключительно исходный смысл."""
    cycle = make_cycle()
    from durable_persistence.flush.errors import UnfinishedCycleError
    with pytest.raises(ValueError) as excinfo:
        flush_delta(cycle)
    assert not isinstance(excinfo.value, UnfinishedCycleError)


def test_zero_boundary_journal_in_later_generation_q2(make_cycle):
    """Нулевая граница ОТДЕЛЬНОГО журнала в любом поколении (в т.ч. при
    непустых других) легальна и имеет утверждённую форму §6.6 (Q2)."""
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 1))
    first = flush_delta(cycle)  # aj остался с нулевой границей
    metadata1 = read_json(cycle.root.path, "metadata",
                          "metadata-000001.json")
    assert metadata1["journals"]["aj"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}
    cycle.journals["ej"].extend_records(make_suffix("ej", 0, 1))
    flush_delta(cycle, last_confirmed=boundary_of(first))
    metadata2 = read_json(cycle.root.path, "metadata",
                          "metadata-000002.json")
    # aj всё ещё ни разу не подтверждался — нулевая граница сохраняется
    assert metadata2["journals"]["aj"] == \
        {"segments": [], "last_record_index": -1,
         "last_segment_digest": None}
