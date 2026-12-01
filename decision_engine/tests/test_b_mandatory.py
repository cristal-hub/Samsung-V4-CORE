# decision_engine/tests/test_b_mandatory.py
# SAMSUNG V4 — STAGE H.6.1. Группа B (9): mandatory — AND, группы,
# INDETERMINATE (B-01…B-09).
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

MANDATORY_TWO = {
    "mandatory": [
        {"condition_id": "c_const", "instance_id": "const_value",
         "operator": "gt", "operand_param": "entry_value_min"},
        {"condition_id": "c_count", "instance_id": "counter",
         "operator": "ge", "operand_param": "entry_count_min"},
    ],
}


def _outputs(const=5.0, count=3, linear=7.0, delta=None):
    return {"const_value": {"value": const},
            "counter": {"count": count, "linear_value": linear},
            "price_delta": {"delta": delta}}


def _decide(mandatory, outputs, *, params=None):
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_b_group",
                                entry_logic=mandatory),
        params if params is not None else DEMO_PARAMS,
        scoring_threshold_param=None)
    event = make_bar_event("b_bar_0001", sequence_number=1)
    decision_input = unit_input(engine, event, outputs)
    return engine, engine.decide(decision_input)


def test_B01_mandatory_all_true():
    """B-01: 2 mandatory-условия оба TRUE → entry PASSED, trace оба TRUE
    (конъюнкция [ПРИНЯТО], P-7)."""
    engine, result = _decide(MANDATORY_TWO, _outputs())
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.entry_part.status == "PASSED"
    assert [r.code for r in result.reasons] == ["ENTRY_GATES_PASSED"]
    outcomes = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert outcomes == {"c_const": "TRUE", "c_count": "TRUE"}


def test_B02_mandatory_one_false():
    """B-02: один FALSE → ENTRY_REJECTED, reason MANDATORY_NOT_TRUE с
    condition_id ложного узла (P-7)."""
    engine, result = _decide(MANDATORY_TWO, _outputs(count=1, linear=3.0))
    assert result.decision == "ENTRY_REJECTED"
    assert result.entry_part.status == "BLOCKED"
    reasons = [(r.code, r.node_id) for r in result.reasons]
    assert ("MANDATORY_NOT_TRUE", "c_count") in reasons
    outcomes = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert outcomes["c_count"] == "FALSE"


def test_B03_mandatory_true_plus_indeterminate():
    """B-03: TRUE + INDETERMINATE → NO_DECISION, entry INDETERMINATE,
    reason ENTRY_INDETERMINATE (не REJECTED и не CANDIDATE, P-7/P-3)."""
    engine, result = _decide(MANDATORY_TWO,
                             _outputs(count=None, linear=None))
    assert result.decision == "NO_DECISION"
    assert result.entry_part.status == "INDETERMINATE"
    assert [r.code for r in result.reasons] == ["ENTRY_INDETERMINATE"]
    trace = {e.condition_id: e for e in result.conditions_trace}
    assert trace["c_count"].outcome == "INDETERMINATE"
    assert trace["c_count"].reason == "CONDITION_VALUE_MISSING"


def test_B04_group_and_two_false():
    """B-04: группа AND(TRUE, FALSE) в mandatory → ENTRY_REJECTED (группа
    вычисляется трёхзначной логикой Клини, P-3/P-7)."""
    mandatory = {"mandatory": [
        {"group_id": "g_and", "type": "and", "children": [
            {"condition_id": "c_const", "instance_id": "const_value",
             "operator": "gt", "operand_param": "entry_value_min"},
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"},
        ]},
    ]}
    engine, result = _decide(mandatory, _outputs(count=1, linear=3.0))
    assert result.decision == "ENTRY_REJECTED"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace == {"c_const": "TRUE", "c_count": "FALSE"}


def test_B05_group_or_true_dominates():
    """B-05: группа OR(FALSE, TRUE) в mandatory → узел группы TRUE (TRUE
    доминирует, P-3; оба узла вычислены и в trace)."""
    mandatory = {"mandatory": [
        {"group_id": "g_or", "type": "or", "children": [
            {"condition_id": "c_const", "instance_id": "const_value",
             "operator": "lt", "operand_param": "entry_value_min"},
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"},
        ]},
    ]}
    engine, result = _decide(mandatory, _outputs())
    assert result.decision == "ENTRY_CANDIDATE"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_count"] == "TRUE"
    assert trace["c_const"] == "FALSE"


def test_B06_group_and_true_indeterminate():
    """B-06: группа AND(TRUE, INDETERMINATE) → INDETERMINATE (Клини:
    INDETERMINATE доминирует при отсутствии FALSE, P-3)."""
    mandatory = {"mandatory": [
        {"group_id": "g_and", "type": "and", "children": [
            {"condition_id": "c_const", "instance_id": "const_value",
             "operator": "gt", "operand_param": "entry_value_min"},
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"},
        ]},
    ]}
    engine, result = _decide(mandatory, _outputs(count=None, linear=None))
    assert result.decision == "NO_DECISION"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_const"] == "TRUE"
    assert trace["c_count"] == "INDETERMINATE"


def test_B07_nesting_depth_4():
    """B-07: максимальная достижимая вложенность схемы — 3 уровня групп с
    условиями на глубине 4 (MAX_LOGIC_DEPTH=4 [ФАКТ model.py:88]; узлы
    глубины 5 принятым валидатором отклоняются) — вычисление корректно."""
    inner_and = {"group_id": "g_and_inner", "type": "and", "children": [
        {"condition_id": "c_const", "instance_id": "const_value",
         "operator": "gt", "operand_param": "entry_value_min"},
        {"condition_id": "c_count", "instance_id": "counter",
         "operator": "ge", "operand_param": "entry_count_min"},
    ]}
    outer_or = {"group_id": "g_or_outer", "type": "or", "children": [
        {"condition_id": "c_const_low", "instance_id": "const_value",
         "operator": "lt", "operand_param": "entry_value_min"},
        inner_and,
    ]}
    mandatory = {"mandatory": [
        {"group_id": "g_and_outer", "type": "and", "children": [
            outer_or,
            {"condition_id": "c_const2", "instance_id": "const_value",
             "operator": "ge", "operand_param": "entry_value_min"},
        ]},
    ]}
    engine, result = _decide(mandatory, _outputs())
    # OR(FALSE, AND(TRUE, TRUE)) = TRUE; AND(TRUE, TRUE) = TRUE
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.entry_part.status == "PASSED"
    trace = {e.condition_id: e.outcome for e in result.conditions_trace}
    assert trace["c_count"] == "TRUE"
    assert trace["c_const_low"] == "FALSE"


def test_B08_mandatory_absent():
    """B-08: mandatory отсутствует (есть только scoring) → mandatory-гейт
    пропущен NOT_EVALUATED (поле опционально [ФАКТ], P-7)."""
    scoring_only = {"scoring_groups": [
        {"group_id": "g_counter",
         "conditions": [{"condition_id": "c_count_enough",
                         "instance_id": "counter", "operator": "ge",
                         "operand_param": "entry_count_min"}],
         "weight_param": "weight_counter"},
    ]}
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_b08",
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}],
                                parameters=[
                                    {"name": "entry_count_min",
                                     "param_type": "float",
                                     "required": True,
                                     "description": "p"},
                                    {"name": "weight_counter",
                                     "param_type": "float",
                                     "minimum": 0.0, "required": True,
                                     "description": "p"},
                                    {"name": "score_threshold",
                                     "param_type": "float",
                                     "required": True,
                                     "description": "p"}],
                                entry_logic=scoring_only),
        {"counter.slope": 2.0, "counter.intercept": 1.0,
         "entry_count_min": 2.0, "weight_counter": 2.0,
         "score_threshold": 1.5},
        scoring_threshold_param="score_threshold")
    event = make_bar_event("b8_bar_0001", sequence_number=1)
    outputs = {"counter": {"count": 3, "linear_value": 7.0}}
    result = engine.decide(unit_input(engine, event, outputs))
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.entry_part.status == "PASSED"
    assert result.score == pytest.approx(2.0)
    assert result.threshold == pytest.approx(1.5)
    evaluation = engine._entry_evaluator.evaluate(
        engine._definition.entry_logic,
        resolved_outputs=engine._effective_condition_outputs,
        block_outputs=outputs,
        normalized_params=engine.normalized_params, state_view=None,
        threshold_value=engine._threshold_value)
    assert evaluation.gate_statuses["mandatory"] == "NOT_EVALUATED"


def test_B09_short_circuit_and():
    """B-09: short-circuit AND — первый FALSE, второй НЕ вычислен →
    ENTRY_REJECTED; второй узел помечен NOT_EVALUATED; trace полон (P-6)."""
    mandatory = {"mandatory": [
        {"condition_id": "c_const_low", "instance_id": "const_value",
         "operator": "lt", "operand_param": "entry_value_min"},
        {"condition_id": "c_count", "instance_id": "counter",
         "operator": "ge", "operand_param": "entry_count_min"},
    ]}
    engine, result = _decide(mandatory, _outputs())
    assert result.decision == "ENTRY_REJECTED"
    entries = list(result.conditions_trace)
    assert entries[0].condition_id == "c_const_low"
    assert entries[0].outcome == "FALSE"
    assert entries[1].condition_id == "c_count"
    assert entries[1].outcome == "NOT_EVALUATED"
    assert entries[1].reason == "NOT_EVALUATED"
    assert len(entries) == 2
