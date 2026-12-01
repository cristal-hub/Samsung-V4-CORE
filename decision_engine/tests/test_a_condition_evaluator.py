# decision_engine/tests/test_a_condition_evaluator.py
# SAMSUNG V4 — STAGE H.6.1. Группа A (25): ConditionEvaluator — все 10
# операторов × типы/missing/NaN/детерминизм (чистая функция, A-01…A-25).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import math

import pytest

import decision_engine as de
from decision_engine.condition_evaluator import (
    FALSE,
    INDETERMINATE,
    TRUE,
    ConditionEvaluator,
)

pytestmark = pytest.mark.infrastructure


def _condition(condition_id="c1", instance_id="b1", operator="is_true",
               operand_param=None):
    mapping = {"condition_id": condition_id, "instance_id": instance_id,
               "operator": operator}
    if operand_param is not None:
        mapping["operand_param"] = operand_param
    return mapping


def _evaluate(condition, value, operand=None, prev_record=None,
              output_name="out", normalized_params=None):
    evaluator = ConditionEvaluator()
    block_outputs = {condition["instance_id"]: {output_name: value}}
    params = dict(normalized_params or {})
    if operand is not None and condition.get("operand_param"):
        params[condition["operand_param"]] = operand
    return evaluator.evaluate_condition(
        condition, output_name=output_name, block_outputs=block_outputs,
        normalized_params=params, prev_record=prev_record)


# --- IS_TRUE / IS_FALSE --------------------------------------------------------


def test_A01_is_true_v_true():
    """A-01: IS_TRUE, v=True → TRUE (базовый случай bool, P-4)."""
    evaluation = _evaluate(_condition(operator="is_true"), True)
    assert evaluation.outcome == TRUE
    assert evaluation.entry.reason is None
    assert evaluation.entry.value is True


def test_A02_is_true_v_false():
    """A-02: IS_TRUE, v=False → FALSE (инверсия базового случая)."""
    evaluation = _evaluate(_condition(operator="is_true"), False)
    assert evaluation.outcome == FALSE
    assert evaluation.entry.reason is None


def test_A03_is_true_v_none():
    """A-03: IS_TRUE, v=None → INDETERMINATE(VALUE_MISSING) — отсутствующий
    результат не трактуется как bool (P-4, fail-closed §6.10)."""
    evaluation = _evaluate(_condition(operator="is_true"), None)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_VALUE_MISSING"


def test_A04_is_true_v_number():
    """A-04: IS_TRUE, v=1.0 → INDETERMINATE(TYPE_MISMATCH) — bool-оператор
    не принимает числа (P-4)."""
    evaluation = _evaluate(_condition(operator="is_true"), 1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_TYPE_MISMATCH"


def test_A05_is_false_v_false():
    """A-05: IS_FALSE, v=False → TRUE (симметрия IS_TRUE, P-4)."""
    evaluation = _evaluate(_condition(operator="is_false"), False)
    assert evaluation.outcome == TRUE
    assert evaluation.entry.reason is None


def test_A06_is_true_with_operand_rejected_at_config():
    """A-06: IS_TRUE с operand_param → конфигурация отклонена
    (DecisionConfigError до исполнения) — оператор не принимает operand
    [ФАКТ-схема model.py:577-583].

    Уровень H.2: from_mapping отклоняет такое условие (DefinitionError,
    fail-closed принятой схемы). Уровень H.6: guard консистентности
    оператора/операнда в конфигурации движка отклоняет документ,
    построенный БЕЗ повторной валидации схемы, — DecisionConfigError
    ПРИ КОНСТРУИРОВАНИИ, до любых вычислений."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from h6_test_fixtures import (build_specification_registry,
                                  make_profile_mapping, DEMO_PARAMS,
                                  DEMO_BLOCKS, DEMO_PARAMETERS)
    bad_condition = {
        "condition_id": "c_bad", "instance_id": "const_value",
        "operator": "is_true", "operand_param": "entry_value_min",
    }
    bad_mapping = {
        "schema_version": "strategy_definition_v1",
        "strategy_id": "h6_bad_operand", "strategy_version": "1.0.0",
        "family": "trend_following", "name": "bad", "description": "d",
        "blocks": [dict(block) for block in DEMO_BLOCKS],
        "parameters": [dict(p) for p in DEMO_PARAMETERS],
        "entry_logic": {"mandatory": [bad_condition]},
    }
    with pytest.raises(Exception) as excinfo:
        DefinitionDocument.from_mapping(bad_mapping)
    assert type(excinfo.value).__name__ == "DefinitionError"

    from strategy_definitions.model import BlockInstance, BlockRole
    blocks = tuple(
        BlockInstance(instance_id=block["instance_id"],
                      block_id=block["block_id"],
                      block_version=block["block_version"],
                      role=BlockRole(block["role"]))
        for block in DEMO_BLOCKS)
    document = DefinitionDocument(
        schema_version="strategy_definition_v1",
        strategy_id="h6_bad_operand", strategy_version="1.0.0",
        family="trend_following", name="bad", description="d",
        blocks=blocks,
        parameters=tuple(dict(p) for p in DEMO_PARAMETERS),
        entry_logic={"mandatory": [bad_condition]},
    )
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_bad_operand", params=DEMO_PARAMS))
    config = de.DecisionConfig(scoring_threshold_param=None)
    with pytest.raises(de.DecisionConfigError) as config_error:
        de.DecisionEngine(config, document, profile,
                          build_specification_registry())
    assert "is_true" in str(config_error.value)
    assert "operand" in str(config_error.value)


# --- EQ / NE ----------------------------------------------------------------------


def test_A07_eq_equal_floats():
    """A-07: EQ, v=3.5, o=3.5 → TRUE (точное равенство float, P-4)."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           3.5, operand=3.5)
    assert evaluation.outcome == TRUE


def test_A08_eq_different_floats():
    """A-08: EQ, v=3.5, o=3.6 → FALSE."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           3.5, operand=3.6)
    assert evaluation.outcome == FALSE


def test_A09_eq_equal_strings():
    """A-09: EQ, v="TREND", o="TREND" → TRUE (строковое равенство, P-4)."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           "TREND", operand="TREND")
    assert evaluation.outcome == TRUE


def test_A10_eq_different_strings():
    """A-10: EQ, v="TREND", o="RANGE" → FALSE."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           "TREND", operand="RANGE")
    assert evaluation.outcome == FALSE


def test_A11_eq_int_normalized_to_float():
    """A-11: EQ, v=3, o=3.0 → TRUE (int нормализуется к float, P-5)."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           3, operand=3.0)
    assert evaluation.outcome == TRUE


def test_A12_eq_bool_is_not_number():
    """A-12: EQ, v=True, o=1.0 → INDETERMINATE(TYPE_MISMATCH) — bool не
    приравнивается к числу (P-5, прецедент H.3 events.py:119)."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           True, operand=1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_TYPE_MISMATCH"


def test_A13_ne_basic():
    """A-13: NE, v=1.0, o=2.0 → TRUE (базовый NE, P-4)."""
    evaluation = _evaluate(_condition(operator="ne", operand_param="p"),
                           1.0, operand=2.0)
    assert evaluation.outcome == TRUE


# --- GT / GE / LT / LE ---------------------------------------------------------------


def test_A14_gt_strict_boundary():
    """A-14: GT, v=5.0, o=5.0 → FALSE (строгое неравенство)."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           5.0, operand=5.0)
    assert evaluation.outcome == FALSE


def test_A15_ge_boundary():
    """A-15: GE, v=5.0, o=5.0 → TRUE (нестрогое неравенство)."""
    evaluation = _evaluate(_condition(operator="ge", operand_param="p"),
                           5.0, operand=5.0)
    assert evaluation.outcome == TRUE


def test_A16_lt_negative_values():
    """A-16: LT, v=-1.0, o=0.0 → TRUE (отрицательные значения допустимы)."""
    evaluation = _evaluate(_condition(operator="lt", operand_param="p"),
                           -1.0, operand=0.0)
    assert evaluation.outcome == TRUE


def test_A17_le_boundary():
    """A-17: LE, v=0.0, o=0.0 → TRUE (граница)."""
    evaluation = _evaluate(_condition(operator="le", operand_param="p"),
                           0.0, operand=0.0)
    assert evaluation.outcome == TRUE


def test_A18_gt_v_none_value_missing():
    """A-18: GT, v=None → INDETERMINATE(VALUE_MISSING) — отсутствующий
    результат (прецедент delta=None fixture [ФАКТ technical.py:127-131])."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           None, operand=1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_VALUE_MISSING"


def test_A19_gt_string_vs_number():
    """A-19: GT, v="TREND", o=1.0 → INDETERMINATE(TYPE_MISMATCH) — строка
    не сравнивается с числом (P-4)."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           "TREND", operand=1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_TYPE_MISMATCH"


def test_A20_gt_nan_non_finite():
    """A-20: GT, v=NaN → INDETERMINATE(NON_FINITE) — NaN не становится TRUE
    ни в одном условии (защита глубины; через принятый конвейер
    невозможно [ФАКТ canonical.py:46-50])."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           float("nan"), operand=1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_NON_FINITE"


def test_A21_gt_inf_non_finite():
    """A-21: GT, v=+Infinity → INDETERMINATE(NON_FINITE) — Infinity
    отклоняется (P-4)."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           float("inf"), operand=1.0)
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_NON_FINITE"


def test_A22_gt_operand_missing():
    """A-22: GT без operand в normalized_params → INDETERMINATE
    (OPERAND_MISSING) — опциональный параметр без значения не подменяется
    (P-4, fail-closed)."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           5.0, operand=None, normalized_params={})
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_OPERAND_MISSING"
    assert evaluation.entry.operand is None


def test_A23_gt_strings_type_mismatch():
    """A-23: строковые v/o для оператора GT → INDETERMINATE(TYPE_MISMATCH) —
    GT только числа (P-4)."""
    evaluation = _evaluate(_condition(operator="gt", operand_param="p"),
                           "a", operand="b")
    assert evaluation.outcome == INDETERMINATE
    assert evaluation.entry.reason == "CONDITION_TYPE_MISMATCH"


def test_A24_eq_scientific_notation():
    """A-24: число в научной записи 1e-7 vs 1e-7 → TRUE (EQ) — float-
    нормализация детерминирована (P-5)."""
    evaluation = _evaluate(_condition(operator="eq", operand_param="p"),
                           1e-7, operand=1e-7)
    assert evaluation.outcome == TRUE
    assert math.isfinite(evaluation.entry.value)


def test_A25_dict_order_independence():
    """A-25: порядок словарей входа перемешан → результат идентичен A-07
    (независимость от порядка коллекций, §8)."""
    condition = _condition(operator="eq", operand_param="p")
    first = _evaluate(condition, 3.5, operand=3.5)
    shuffled_outputs = {"b1": {"out": 3.5, "zzz_other": 99.0}}
    evaluator = ConditionEvaluator()
    second = evaluator.evaluate_condition(
        condition, output_name="out", block_outputs=shuffled_outputs,
        normalized_params={"p": 3.5, "aaa_other": 1.0},
        prev_record=None)
    assert first.outcome == second.outcome == TRUE
    assert first.entry.as_dict() == second.entry.as_dict()
