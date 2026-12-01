# decision_engine/tests/test_c_veto.py
# SAMSUNG V4 — STAGE H.6.1. Группа C (9): veto — OR, полная диагностика,
# политика INDETERMINATE Q-2 (C-01…C-09).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

from h6_test_fixtures import (
    DEMO_PARAMS,
    build_engine,
    make_bar_event,
    make_definition_mapping,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

MANDATORY_PASS = {
    "mandatory": [
        {"condition_id": "c_const", "instance_id": "const_value",
         "operator": "gt", "operand_param": "entry_value_min"},
    ],
}


def _outputs(const=5.0, count=3, linear=7.0, delta=0.0):
    return {"const_value": {"value": const},
            "counter": {"count": count, "linear_value": linear},
            "price_delta": {"delta": delta}}


def _decide(veto, outputs, *, params=None, mandatory=MANDATORY_PASS):
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_c_group",
                                entry_logic={
                                    **mandatory,
                                    "veto": veto,
                                }),
        params if params is not None else DEMO_PARAMS,
        scoring_threshold_param=None)
    event = make_bar_event("c_bar_0001", sequence_number=1)
    return engine, engine.decide(unit_input(engine, event, outputs))


def test_C01_veto_true_blocks():
    """C-01: 1 veto-условие TRUE → ENTRY_REJECTED, reason VETO_TRUE («любой
    истинный запрещает» [ПРИНЯТО], P-8)."""
    veto = [{"condition_id": "c_delta_low", "instance_id": "price_delta",
             "operator": "lt", "operand_param": "entry_delta_veto_min"}]
    engine, result = _decide(veto, _outputs(delta=-2.0))
    assert result.decision == "ENTRY_REJECTED"
    assert result.entry_part.status == "BLOCKED"
    assert [(r.code, r.node_id) for r in result.reasons] == [
        ("VETO_TRUE", "c_delta_low")]


def test_C02_veto_all_false():
    """C-02: 2 veto оба FALSE → veto пройден, блокировки нет (OR из FALSE
    = FALSE, P-8)."""
    veto = [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_const_low", "instance_id": "const_value",
         "operator": "lt", "operand_param": "entry_value_min"},
    ]
    engine, result = _decide(veto, _outputs(delta=0.5))
    assert result.decision == "ENTRY_CANDIDATE"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_delta_low"] == "FALSE"
    assert trace["c_const_low"] == "FALSE"


def test_C03_veto_true_plus_false_full_diagnostics():
    """C-03: veto TRUE + FALSE → ENTRY_REJECTED; в причинах сработавший
    TRUE; все узлы в trace (полная диагностика, P-8)."""
    veto = [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_const_low", "instance_id": "const_value",
         "operator": "lt", "operand_param": "entry_value_min"},
    ]
    engine, result = _decide(veto, _outputs(delta=-2.0))
    assert result.decision == "ENTRY_REJECTED"
    codes = [(r.code, r.node_id) for r in result.reasons]
    assert ("VETO_TRUE", "c_delta_low") in codes
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_delta_low"] == "TRUE"
    # Узел после сработавшего TRUE: short-circuit с пометкой (P-8)
    assert trace["c_const_low"] == "NOT_EVALUATED"


def test_C04_veto_true_plus_mandatory_false():
    """C-04: veto TRUE + mandatory FALSE → ENTRY_REJECTED с причиной
    MANDATORY_NOT_TRUE; veto зафиксирован в trace (порядок гейтов
    mandatory→veto fail-fast, итог тот же, P-10)."""
    mandatory_fail = {
        "mandatory": [
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"},
        ],
    }
    veto = [{"condition_id": "c_delta_low", "instance_id": "price_delta",
             "operator": "lt", "operand_param": "entry_delta_veto_min"}]
    engine, result = _decide(veto, _outputs(count=1, linear=3.0,
                                            delta=-0.5),
                             mandatory=mandatory_fail)
    assert result.decision == "ENTRY_REJECTED"
    assert [(r.code, r.node_id) for r in result.reasons] == [
        ("MANDATORY_NOT_TRUE", "c_count")]
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_count"] == "FALSE"
    assert trace["c_delta_low"] == "NOT_EVALUATED"


def test_C05_veto_true_dominates_indeterminate():
    """C-05: veto TRUE + INDETERMINATE → ENTRY_REJECTED (OR: TRUE
    доминирует над INDETERMINATE, P-3/P-8)."""
    veto = [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_delta_missing", "instance_id": "price_delta",
         "operator": "is_true"},
    ]
    engine, result = _decide(veto, _outputs(delta=-2.0))
    assert result.decision == "ENTRY_REJECTED"
    assert [(r.code, r.node_id) for r in result.reasons] == [
        ("VETO_TRUE", "c_delta_low")]


def test_C06_veto_false_plus_indeterminate_abstains():
    """C-06: veto FALSE + INDETERMINATE (нет TRUE) → NO_DECISION,
    ENTRY_INDETERMINATE [ЗАФИКСИРОВАНО Q-2]: воздержание — не блокирует
    и не разрешает (P-8)."""
    veto = [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_delta_missing", "instance_id": "price_delta",
         "operator": "is_true"},
    ]
    engine, result = _decide(veto, _outputs(delta=0.5))
    assert result.decision == "NO_DECISION"
    assert result.entry_part.status == "INDETERMINATE"
    assert [r.code for r in result.reasons] == ["ENTRY_INDETERMINATE"]


def test_C07_veto_absent():
    """C-07: veto отсутствует в entry_logic → гейт пропущен (поле
    опционально [ФАКТ], P-8)."""
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_c07",
                                entry_logic={
                                    "mandatory": MANDATORY_PASS[
                                        "mandatory"]}),
        scoring_threshold_param=None)
    event = make_bar_event("c07_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, _outputs()))
    assert result.decision == "ENTRY_CANDIDATE"
    evaluation = engine._entry_evaluator.evaluate(
        engine._definition.entry_logic,
        resolved_outputs=engine._effective_condition_outputs,
        block_outputs=_outputs(), normalized_params=engine.normalized_params,
        state_view=None, threshold_value=None)
    assert evaluation.gate_statuses["veto"] == "NOT_EVALUATED"


def test_C08_veto_group_or_indeterminate_inside():
    """C-08: veto-узел — группа OR с INDETERMINATE внутри и FALSE снаружи →
    INDETERMINATE (рекурсивная трёхзначная логика, P-3)."""
    veto = [{"group_id": "g_veto", "type": "or", "children": [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_delta_missing",
         "instance_id": "price_delta", "operator": "is_true"},
    ]}]
    engine, result = _decide(veto, _outputs(delta=0.5))
    assert result.decision == "NO_DECISION"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_delta_low"] == "FALSE"
    assert trace["c_delta_missing"] == "INDETERMINATE"


def test_C09_veto_indeterminate_diagnostics_preserved():
    """C-09: veto FALSE + INDETERMINATE → NO_DECISION; trace содержит
    veto-узел с исходом INDETERMINATE и его причиной (VALUE_MISSING/
    TYPE_MISMATCH) [ЗАФИКСИРОВАНО Q-2]: диагностическая информация
    сохраняется в результате (P-8, P-26)."""
    veto = [
        {"condition_id": "c_delta_low", "instance_id": "price_delta",
         "operator": "lt", "operand_param": "entry_delta_veto_min"},
        {"condition_id": "c_count_missing", "instance_id": "counter",
         "operator": "is_true"},
    ]
    # count=None → VALUE_MISSING на is_true (отсутствующий результат)
    engine, result = _decide(veto, _outputs(delta=0.5, count=None,
                                            linear=None))
    assert result.decision == "NO_DECISION"
    trace = {e.condition_id: e for e in result.conditions_trace}
    indeterminate = trace["c_count_missing"]
    assert indeterminate.outcome == "INDETERMINATE"
    assert indeterminate.reason == "CONDITION_VALUE_MISSING"
    assert indeterminate.value is None
    # FALSE-узел тоже сохранён с исходом и значением
    false_node = trace["c_delta_low"]
    assert false_node.outcome == "FALSE"
    assert false_node.value == pytest.approx(0.5)
