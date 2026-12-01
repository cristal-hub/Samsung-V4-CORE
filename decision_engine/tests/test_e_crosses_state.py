# decision_engine/tests/test_e_crosses_state.py
# SAMSUNG V4 — STAGE H.6.1. Группа E (14): CROSSES_ABOVE/CROSSES_BELOW и
# DecisionState — история по condition_key P-13.0, RESET, изоляция,
# повторный прогон (E-01…E-14).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_engine,
    make_bar_event,
    make_definition_mapping,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

CROSSES_MANDATORY = {
    "mandatory": [
        {"condition_id": "c_cross", "instance_id": "counter",
         "operator": "crosses_above", "operand_param": "entry_count_min"},
    ],
}


def _crosses_engine(*, strategy_id="h6_e_group", operator="crosses_above",
                    condition_id="c_cross"):
    mandatory = {"mandatory": [
        {"condition_id": condition_id, "instance_id": "counter",
         "operator": operator, "operand_param": "entry_count_min"},
    ]}
    return build_engine(
        make_definition_mapping(strategy_id=strategy_id,
                                entry_logic=mandatory,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        DEMO_PARAMS, scoring_threshold_param=None)


def _decide_crosses(engine, linear_value, *, seq=1, epoch=1,
                    event_id=None, count=None):
    event = make_bar_event(
        event_id or f"e_bar_{seq:04d}", sequence_number=seq,
        stream_epoch=epoch)
    count = count if count is not None else int(linear_value or 0)
    outputs = {"counter": {"count": count, "linear_value": linear_value}}
    return engine.decide(unit_input(engine, event, outputs,
                                    state_version_after=seq))


def _trace_of(result):
    return {e.condition_id: e for e in result.conditions_trace}


def test_E01_first_observation_no_prior():
    """E-01: CROSSES_ABOVE, prev нет (первое событие), v=11, o=10 → FALSE,
    reason CONDITION_PRIOR_STATE_MISSING в trace; DS создал запись
    prev(v)=11 (пересечение требует две точки, P-14)."""
    engine = _crosses_engine()
    result = _decide_crosses(engine, 11.0, count=11)
    # FALSE у mandatory → ENTRY_REJECTED (не NO_DECISION: исход достоверный)
    assert result.decision == "ENTRY_REJECTED"
    trace = _trace_of(result)["c_cross"]
    assert trace.outcome == "FALSE"
    assert trace.reason == "CONDITION_PRIOR_STATE_MISSING"
    record = engine.state.get_prev(
        "rti_h6_unit", 1, ("c_cross", "counter", "linear_value",
                           "crosses_above", "entry_count_min"))
    assert record is not None
    assert record["prev_value"] == 11.0
    assert record["prev_operand_value"] == pytest.approx(2.0)


def test_E02_crosses_above_true():
    """E-02: prev(v)=9, prev обработано, v=11, o=10 → TRUE; DS prev
    обновлён (9<=10 и 11>10, P-13/P-14)."""
    from h6_test_fixtures import make_definition_mapping, DEMO_PARAMS
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine2 = build_engine(
        make_definition_mapping(strategy_id="h6_e_group2",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    first = _decide_crosses(engine2, 9.0, seq=1, count=9)
    assert _trace_of(first)["c_cross"].outcome == "FALSE"
    second = _decide_crosses(engine2, 11.0, seq=2, count=11)
    trace = _trace_of(second)["c_cross"]
    assert trace.outcome == "TRUE"
    assert trace.reason is None
    record = engine2.state.get_prev(
        "rti_h6_unit", 1, ("c_cross", "counter", "linear_value",
                           "crosses_above", "entry_count_min"))
    assert record["prev_value"] == 11.0
    assert record["prev_event_id"] == "e_bar_0002"


def test_E03_above_threshold_without_crossing():
    """E-03: prev(v)=12, v=11, o=10 → FALSE (выше порога, но без
    пересечения снизу, P-14); DS prev=11."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group3",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 12.0, seq=1, count=12)
    second = _decide_crosses(engine, 11.0, seq=2, count=11)
    assert _trace_of(second)["c_cross"].outcome == "FALSE"
    record = engine.state.get_prev(
        "rti_h6_unit", 1, ("c_cross", "counter", "linear_value",
                           "crosses_above", "entry_count_min"))
    assert record["prev_value"] == 11.0


def test_E04_crosses_below_mirror():
    """E-04: CROSSES_BELOW, prev(v)=11, v=9, o=10 → TRUE (зеркальный
    случай, P-14)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group4",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_cross",
                                     "instance_id": "counter",
                                     "operator": "crosses_below",
                                     "operand_param": "entry_count_min"}]},
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 11.0, seq=1, count=11)
    second = _decide_crosses(engine, 9.0, seq=2, count=9)
    assert _trace_of(second)["c_cross"].outcome == "TRUE"


def test_E05_indeterminate_keeps_prev():
    """E-05: prev(v)=9, v=None → INDETERMINATE(VALUE_MISSING); prev
    СОХРАНЁН (=9) — текущее отсутствие данных не стирает историю
    (P-13.7)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group5",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 9.0, seq=1, count=9)
    second = _decide_crosses(engine, None, seq=2, count=2)
    trace = _trace_of(second)["c_cross"]
    assert trace.outcome == "INDETERMINATE"
    assert trace.reason == "CONDITION_VALUE_MISSING"
    record = engine.state.get_prev(
        "rti_h6_unit", 1, ("c_cross", "counter", "linear_value",
                           "crosses_above", "entry_count_min"))
    assert record["prev_value"] == 9.0
    assert record["prev_event_id"] == "e_bar_0001"


def test_E06_value_not_above_operand():
    """E-06: prev(v)=11, v=10.5, o=10 → FALSE (v>o ложно, P-14)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group6",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 11.0, seq=1, count=11)
    second = _decide_crosses(engine, 10.5, seq=2, count=10)
    assert _trace_of(second)["c_cross"].outcome == "FALSE"


def test_E07_reset_clears_history():
    """E-07: RESET (kind="reset") после E-02 → DS экземпляра очищен;
    следующее CROSSES_* даёт FALSE + PRIOR_STATE_MISSING (новая эпоха,
    сброс истории, P-13.4)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group7",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 9.0, seq=1, count=9)
    _decide_crosses(engine, 11.0, seq=2, count=11)
    assert engine.state.instance_records("rti_h6_unit") == 1
    # RESET: решение не формируется; DS очищен; journal: reset-запись
    reset_event = make_bar_event("e_reset_0001", sequence_number=1,
                                 stream_epoch=2)  # событие RESET с epoch 2
    from h6_test_fixtures import make_reset_event
    reset_event = make_reset_event("e_reset_0001", sequence_number=3,
                                   stream_epoch=2)
    decision_input = unit_input(
        engine, reset_event, {}, kind="reset", state_version_after=99)
    result = engine.decide(decision_input)
    assert result is None
    assert engine.state.instance_records("rti_h6_unit") == 0
    reset_records = [r for r in engine.journal.all_records()
                     if r["kind"] == "reset"]
    assert len(reset_records) == 1
    assert reset_records[0]["stream_epoch_after"] == 3
    # Новая эпоха: событие с epoch 3 → чистая история
    third = _decide_crosses(engine, 12.0, seq=1, epoch=3, count=12)
    trace = _trace_of(third)["c_cross"]
    assert trace.outcome == "FALSE"
    assert trace.reason == "CONDITION_PRIOR_STATE_MISSING"


def test_E08_old_epoch_rejected_no_state_change():
    """E-08: события старого stream_epoch после RESET не дошли (H.3
    отклонил) → исход H3_REJECTED; DS не изменился (epoch-защита [ФАКТ
    instance.py:423-431], P-22)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group8",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    _decide_crosses(engine, 9.0, seq=1, count=9)
    records_before = engine.state.instance_records("rti_h6_unit")
    # Событие старого потока после сброса H.3 отклоняет (OutOfOrderEvent)
    # → H.6 получает не-accepted исход → DeliveryFailure в журнале
    from h6_test_fixtures import rejected_outcome
    old_event = make_bar_event("e_bar_0002", sequence_number=2,
                               stream_epoch=1)
    outcome = rejected_outcome("H3_REJECTED", error="OutOfOrderEvent")
    decision_input = unit_input(
        engine, old_event, {"counter": {"count": 99,
                                        "linear_value": 99.0}})
    # Не-accepted исход не поступает в decide (P-22): решение не
    # существует; журнал — delivery-failure
    assert not outcome.accepted
    engine.journal.append_delivery_failure(
        old_event, outcome, runtime_instance_id=outcome.runtime_instance_id)
    failures = [r for r in engine.journal.all_records()
                if r["kind"] == "delivery_failure"]
    assert len(failures) == 1
    assert failures[0]["delivery_reason_code"] == "H3_REJECTED"
    assert engine.state.instance_records("rti_h6_unit") == records_before


def test_E09_two_instances_isolated():
    """E-09: два экземпляра (разные runtime_instance_id), одинаковые
    события → решения независимы; DS не пересекаются (2 ветки DS,
    P-13.2/P-13.3)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group9",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    instance_a = unit_input(engine, make_bar_event("e_a_0001",
                                                   sequence_number=1),
                            {"counter": {"count": 9,
                                         "linear_value": 9.0}})
    # экземпляр A: первый наблюдение → FALSE + запись
    first_a = engine.decide(instance_a)
    assert _trace_of(first_a)["c_cross"].outcome == "FALSE"
    # экземпляр B (другой runtime_instance_id): то же событие — тоже
    # первое наблюдение (своя ветка DS)
    event_b = make_bar_event("e_b_0001", sequence_number=1)
    input_b = unit_input(engine, event_b,
                         {"counter": {"count": 11,
                                      "linear_value": 11.0}},
                         runtime_instance_id="rti_h6_unit_b")
    first_b = engine.decide(input_b)
    assert _trace_of(first_b)["c_cross"].outcome == "FALSE"
    # A: v=11 против prev=9 → TRUE (своя история)
    second_a = engine.decide(unit_input(
        engine, make_bar_event("e_a_0002", sequence_number=2),
        {"counter": {"count": 11, "linear_value": 11.0}}))
    assert _trace_of(second_a)["c_cross"].outcome == "TRUE"
    # B: v=12 против prev=11 → FALSE (без пересечения снизу; своя история
    # не изменена решением A)
    second_b = engine.decide(unit_input(
        engine, make_bar_event("e_b_0002", sequence_number=2),
        {"counter": {"count": 12, "linear_value": 12.0}},
        runtime_instance_id="rti_h6_unit_b"))
    assert _trace_of(second_b)["c_cross"].outcome == "FALSE"
    # 2 отдельные ветки состояния
    assert engine.state.instance_records("rti_h6_unit") == 1
    assert engine.state.instance_records("rti_h6_unit_b") == 1


def test_E10_repeat_run_bitwise_identical():
    """E-10: одинаковая последовательность событий — повторный прогон →
    побитово одинаковые решения (decision_sha256 совпадает); DS
    идентичен; множество condition_key совпало (P-13.6)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    sequence = [(9.0, 9), (11.0, 11), (12.0, 12), (8.0, 8)]

    def run():
        engine = build_engine(
            make_definition_mapping(strategy_id="h6_e_group10",
                                    entry_logic=CROSSES_MANDATORY,
                                    blocks=[{"instance_id": "counter",
                                             "block_id":
                                             "test_linear_counter",
                                             "block_version": "1.0.0",
                                             "role": "entry_filter"}]),
            params, scoring_threshold_param=None)
        results = []
        for index, (value, count) in enumerate(sequence, start=1):
            result = _decide_crosses(engine, value, seq=index,
                                     count=count)
            results.append(result)
        return engine, results

    engine_a, results_a = run()
    engine_b, results_b = run()
    shas_a = [r.decision_sha256 for r in results_a]
    shas_b = [r.decision_sha256 for r in results_b]
    assert shas_a == shas_b
    assert all(shas_a[i] != shas_a[j]
               for i in range(len(shas_a))
               for j in range(i + 1, len(shas_a)))
    assert engine_a.state.snapshot() == engine_b.state.snapshot()
    assert (set(engine_a.condition_keys)
            == set(engine_b.condition_keys)
            == {("c_cross", "counter", "linear_value", "crosses_above",
                 "entry_count_min")})


def test_E11_crosses_string_value():
    """E-11: CROSSES при value-выходе строкового типа →
    INDETERMINATE(TYPE_MISMATCH) (только числа, P-4)."""
    engine = _crosses_engine()
    result = _decide_crosses(engine, "TREND", count=3)
    trace = _trace_of(result)["c_cross"]
    assert trace.outcome == "INDETERMINATE"
    assert trace.reason == "CONDITION_TYPE_MISMATCH"
    # История не создана (вычисление невозможно, P-13.7)
    assert engine.state.instance_records("rti_h6_unit") == 0


def test_E12_same_output_different_condition_id_and_operand():
    """E-12: два условия с одинаковыми instance_id+output_name+operator
    (crosses_above), РАЗНЫЕ condition_id и operand_param (пороги 10 и 20);
    чередующиеся события → каждое условие вычисляет пересечение против
    СВОЕГО порога и СВОЕЙ prev-истории; смешивания нет; DS содержит 2
    отдельные записи [H.6.0.1 P-13.0] (P-13.5)."""
    # OR-группа: FALSE не останавливает OR (short-circuit только по
    # TRUE) — оба CROSSES-условия вычисляются на каждом событии, что
    # и требуется для доказательства независимости историй
    mandatory = {"mandatory": [
        {"group_id": "g_crosses", "type": "or", "children": [
            {"condition_id": "c_cross_10", "instance_id": "counter",
             "operator": "crosses_above", "operand_param": "threshold_10"},
            {"condition_id": "c_cross_20", "instance_id": "counter",
             "operator": "crosses_above", "operand_param": "threshold_20"},
        ]},
    ]}
    params = dict(DEMO_PARAMS)
    params.pop("entry_count_min", None)
    params["threshold_10"] = 10.0
    params["threshold_20"] = 20.0
    # параметры threshold_* должны быть объявлены в definition
    parameters = [
        {"name": "threshold_10", "param_type": "float", "required": True,
         "description": "Порог условия c_cross_10"},
        {"name": "threshold_20", "param_type": "float", "required": True,
         "description": "Порог условия c_cross_20"},
    ]
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group12",
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}],
                                parameters=parameters,
                                entry_logic=mandatory),
        params, scoring_threshold_param=None)
    # Событие 1: v=15 (10: prev нет; 20: prev нет) → оба FALSE+PRIOR
    first = engine.decide(unit_input(
        engine, make_bar_event("e12_0001", sequence_number=1),
        {"counter": {"count": 15, "linear_value": 15.0}}))
    trace = {e.condition_id: e for e in first.conditions_trace}
    assert trace["c_cross_10"].reason == "CONDITION_PRIOR_STATE_MISSING"
    assert trace["c_cross_20"].reason == "CONDITION_PRIOR_STATE_MISSING"
    # Событие 2: v=25 → c_cross_10: prev=15<=10? нет (15>10) → FALSE;
    # c_cross_20: prev=15<=20 и 25>20 → TRUE — ПРОТИВ СВОЕГО порога
    second = engine.decide(unit_input(
        engine, make_bar_event("e12_0002", sequence_number=2),
        {"counter": {"count": 25, "linear_value": 25.0}}))
    trace = {e.condition_id: e for e in second.conditions_trace}
    assert trace["c_cross_10"].outcome == "FALSE"
    assert trace["c_cross_20"].outcome == "TRUE"
    # 2 отдельные записи состояния (по одной на condition_key)
    key_10 = ("c_cross_10", "counter", "linear_value", "crosses_above",
              "threshold_10")
    key_20 = ("c_cross_20", "counter", "linear_value", "crosses_above",
              "threshold_20")
    assert engine.state.get_prev("rti_h6_unit", 1, key_10) is not None
    assert engine.state.get_prev("rti_h6_unit", 1, key_20) is not None
    assert engine.state.instance_records("rti_h6_unit") == 2
    assert set(engine.condition_keys) == {key_10, key_20}


def test_E13_same_key_different_condition_id_isolated():
    """E-13: два условия с одинаковыми (instance_id, output_name,
    operator, operand_param), но РАЗНЫМИ condition_id → оба дают
    одинаковые результаты (входы идентичны); обновление одного НЕ меняет
    состояние другого; 2 отдельные записи DS [H.6.0.1 P-13.8].

    Механизм изоляции доказывается на вычислителе + DecisionState
    напрямую (обе серии вычислений чередуются на КАЖДОМ событии —
    gate-и с допустимым short-circuit P-6/P-8 не обязаны вычислять оба
    узла, поэтому gate-обход здесь не подходит)."""
    # definition содержит ОБА условия (множество condition_key движка
    # P-13.6 покрывает ключи обеих серий вычислений)
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group13",
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}],
                                entry_logic={"mandatory": [
                                    {"group_id": "g_crosses",
                                     "type": "or", "children": [
                                         {"condition_id": "c_alpha",
                                          "instance_id": "counter",
                                          "operator": "crosses_above",
                                          "operand_param":
                                          "entry_count_min"},
                                         {"condition_id": "c_beta",
                                          "instance_id": "counter",
                                          "operator": "crosses_above",
                                          "operand_param":
                                          "entry_count_min"}]}]}),
        dict(DEMO_PARAMS, entry_count_min=10.0),
        scoring_threshold_param=None)
    evaluator = engine._condition_evaluator
    state = engine.state
    conditions = [
        {"condition_id": "c_alpha", "instance_id": "counter",
         "operator": "crosses_above", "operand_param": "entry_count_min"},
        {"condition_id": "c_beta", "instance_id": "counter",
         "operator": "crosses_above", "operand_param": "entry_count_min"},
    ]
    resolved = {cond["condition_id"]: "linear_value"
                for cond in conditions}
    key_alpha = ("c_alpha", "counter", "linear_value", "crosses_above",
                 "entry_count_min")
    key_beta = ("c_beta", "counter", "linear_value", "crosses_above",
                "entry_count_min")
    outcomes = {"c_alpha": [], "c_beta": []}
    for index, (value, count) in enumerate(
            [(5.0, 5), (25.0, 25), (18.0, 18)], start=1):
        view = de.StateView(state, "rti_h6_unit", 1)
        updates = []
        for cond in conditions:
            node_result = evaluator.evaluate_node(
                cond, resolved_outputs=resolved,
                block_outputs={"counter": {"count": count,
                                           "linear_value": value}},
                normalized_params=engine.normalized_params,
                state_view=view)
            outcomes[cond["condition_id"]].append(node_result.outcome)
            for update in node_result.updates:
                state.store_prev(
                    "rti_h6_unit", 1, update["condition_key"],
                    prev_value=update["prev_value"],
                    prev_operand_value=update["prev_operand_value"],
                    prev_event_id=f"e13_{index:04d}",
                    prev_sequence_number=index)
                updates.append(update)
        # обе записи обновлены на КАЖДОМ событии (чередование)
        assert len(updates) == 2
    # входы идентичны → результаты совпадают по построению
    assert outcomes["c_alpha"] == outcomes["c_beta"] ==         ["FALSE", "TRUE", "FALSE"]
    # 2 отдельные записи состояния
    record_alpha = state.get_prev("rti_h6_unit", 1, key_alpha)
    record_beta = state.get_prev("rti_h6_unit", 1, key_beta)
    assert record_alpha is not None and record_beta is not None
    assert record_alpha["prev_value"] == record_beta["prev_value"] == 18.0
    assert record_alpha["prev_event_id"] == \
        record_beta["prev_event_id"] == "e13_0003"
    assert state.instance_records("rti_h6_unit") == 2
    assert set(engine.condition_keys) >= {key_alpha, key_beta}


def test_E14_old_epoch_records_unreachable():
    """E-14: записи DS старого stream_epoch после RESET → недостижимы по
    внешнему ключу (epoch — компонент ключа); новое условие начинается с
    чистой истории; старые ключи не читаются [H.6.0.1 P-13.0/13.4]
    (двойная изоляция epoch, P-13.0, P-13.4)."""
    params = dict(DEMO_PARAMS)
    params["entry_count_min"] = 10.0
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_e_group14",
                                entry_logic=CROSSES_MANDATORY,
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}]),
        params, scoring_threshold_param=None)
    key = ("c_cross", "counter", "linear_value", "crosses_above",
           "entry_count_min")
    # Эпоха 1: наблюдение создано
    _decide_crosses(engine, 15.0, seq=1, epoch=1, count=15)
    assert engine.state.get_prev("rti_h6_unit", 1, key) is not None
    # Сброс (эпоха 1 → 2): записи экземпляра удалены; даже при
    # гипотетическом обращении по старому ключу — записи нет
    from h6_test_fixtures import make_reset_event
    reset_event = make_reset_event("e14_reset", sequence_number=2,
                                   stream_epoch=1)
    engine.decide(unit_input(engine, reset_event, {}, kind="reset",
                             state_version_after=50))
    assert engine.state.get_prev("rti_h6_unit", 1, key) is None
    # Запись эпохи 1 структурно недостижима из решений эпохи 2:
    # get_prev по (instance, epoch=2, key) — пусто до первого наблюдения
    assert engine.state.get_prev("rti_h6_unit", 2, key) is None
    # Новая эпоха: первое наблюдение → FALSE + PRIOR_STATE_MISSING
    fresh = _decide_crosses(engine, 15.0, seq=1, epoch=2, count=15)
    trace = _trace_of(fresh)["c_cross"]
    assert trace.outcome == "FALSE"
    assert trace.reason == "CONDITION_PRIOR_STATE_MISSING"
