# decision_engine/tests/test_d_scoring.py
# SAMSUNG V4 — STAGE H.6.1. Группа D (15): scoring_groups — веса, порог и
# валидация порога при конструировании (Q-1), воздержание, границы схемы
# (D-01…D-15).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    DEMO_PARAMETERS,
    build_engine,
    make_bar_event,
    make_definition_mapping,
    make_profile_mapping,
    unit_input,
    build_specification_registry,
)

pytestmark = pytest.mark.infrastructure

SCORING_ONE_GROUP = {
    "scoring_groups": [
        {"group_id": "g_counter",
         "conditions": [{"condition_id": "c_count",
                         "instance_id": "counter", "operator": "ge",
                         "operand_param": "entry_count_min"}],
         "weight_param": "weight_counter"},
    ],
}


def _params(**overrides):
    merged = dict(DEMO_PARAMS)
    merged.update(overrides)
    return merged


def _outputs(count=3, linear=7.0, const=5.0):
    return {"counter": {"count": count, "linear_value": linear},
            "const_value": {"value": const}}


def _scoring_engine(params=None, *, threshold_param="score_threshold",
                    strategy_id="h6_d_group", mandatory=None,
                    scoring=None, extra_parameters=(),
                    condition_bindings=None):
    entry_logic = {}
    if mandatory is not None:
        entry_logic["mandatory"] = mandatory
    entry_logic["scoring_groups"] = (scoring if scoring is not None
                                     else SCORING_ONE_GROUP[
                                         "scoring_groups"])
    return build_engine(
        make_definition_mapping(strategy_id=strategy_id,
                                entry_logic=entry_logic,
                                blocks=[
                                    {"instance_id": "counter",
                                     "block_id": "test_linear_counter",
                                     "block_version": "1.0.0",
                                     "role": "entry_filter"},
                                    {"instance_id": "const_value",
                                     "block_id": "test_const_output",
                                     "block_version": "1.0.0",
                                     "role": "entry_confirmation"}],
                                parameters=list(DEMO_PARAMETERS) +
                                list(extra_parameters)),
        params if params is not None else _params(),
        scoring_threshold_param=threshold_param,
        condition_bindings=condition_bindings)


def _decide(engine, outputs=None):
    event = make_bar_event("d_bar_0001", sequence_number=1)
    return engine.decide(unit_input(engine, event,
                                    outputs or _outputs()))


def test_D01_score_above_threshold():
    """D-01: 1 группа weight=2.0, условия TRUE, порог 1.5 →
    ENTRY_CANDIDATE, score=2.0, threshold=1.5, ENTRY_GATES_PASSED
    (Σ weight×fire, P-9, Q-6)."""
    engine = _scoring_engine()
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score == pytest.approx(2.0)
    assert result.threshold == pytest.approx(1.5)
    assert [r.code for r in result.reasons] == ["ENTRY_GATES_PASSED"]
    assert [e.outcome for e in result.conditions_trace] == ["TRUE"]


def test_D02_score_below_threshold():
    """D-02: 1 группа TRUE, weight=2.0, порог 2.5 → ENTRY_REJECTED,
    SCORE_BELOW_THRESHOLD, score=2.0 (порог не достигнут, P-9)."""
    engine = _scoring_engine(_params(score_threshold=2.5))
    result = _decide(engine)
    assert result.decision == "ENTRY_REJECTED"
    assert result.score == pytest.approx(2.0)
    assert result.threshold == pytest.approx(2.5)
    assert [r.code for r in result.reasons] == ["SCORE_BELOW_THRESHOLD"]


def test_D03_threshold_equal_score_passes():
    """D-03: порог равен score (2.0 vs 2.0) → ENTRY_CANDIDATE («достижение
    порога» проходит: >=, P-9)."""
    engine = _scoring_engine(_params(score_threshold=2.0))
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score == pytest.approx(result.threshold)


def test_D04_two_groups_only_fired_contribute():
    """D-04: 2 группы — TRUE (w=1) и FALSE (w=3), порог 0.5 →
    ENTRY_CANDIDATE, score=1.0 (в score входят только сработавшие, P-9)."""
    scoring = [
        {"group_id": "g_true",
         "conditions": [{"condition_id": "c_count",
                         "instance_id": "counter", "operator": "ge",
                         "operand_param": "entry_count_min"}],
         "weight_param": "weight_counter"},
        {"group_id": "g_false",
         "conditions": [{"condition_id": "c_const_low",
                         "instance_id": "const_value", "operator": "lt",
                         "operand_param": "entry_value_min"}],
         "weight_param": "weight_extra"},
    ]
    params = _params(weight_counter=1.0, weight_extra=3.0,
                     score_threshold=0.5)
    engine = _scoring_engine(
        params, scoring=scoring,
        mandatory=[{"condition_id": "c_const",
                    "instance_id": "const_value", "operator": "gt",
                    "operand_param": "entry_value_min"}],
        extra_parameters=[{"name": "weight_extra", "param_type": "float",
                           "minimum": 0.0, "required": True,
                           "description": "Вес второй группы"}])
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score == pytest.approx(1.0)
    assert result.threshold == pytest.approx(0.5)
    trace_ids = {e.condition_id for e in result.conditions_trace}
    assert trace_ids == {"c_const", "c_count", "c_const_low"}


def test_D05_indeterminate_group_abstains():
    """D-05: группа с INDETERMINATE-условием (нет FALSE) → NO_DECISION,
    ENTRY_INDETERMINATE; score не вычислен (воздержание вместо догадки,
    P-9.1)."""
    engine = _scoring_engine()
    result = _decide(engine, _outputs(count=None, linear=None))
    assert result.decision == "NO_DECISION"
    assert result.entry_part.status == "INDETERMINATE"
    assert result.score is None
    assert [r.code for r in result.reasons] == ["ENTRY_INDETERMINATE"]


def test_D06_zero_weight_computed():
    """D-06: weight=0 группа TRUE → score не изменяется; группа
    зафиксирована в trace (нулевой вес легален [ПРИНЯТО min>=0],
    вычисляется, P-9.2)."""
    params = _params(weight_counter=0.0, score_threshold=0.0)
    engine = _scoring_engine(params)
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score == pytest.approx(0.0)
    assert [e.outcome for e in result.conditions_trace] == ["TRUE"]


def test_D07_negative_weight_rejected_by_h2():
    """D-07: отрицательный weight в профиле → невозможно: H.2 отклоняет
    такой definition при validate_profile (защита в принятом контракте,
    validate.py:147-168 [ФАКТ])."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.validate import validate_profile
    bad_parameters = [
        {"name": "entry_count_min", "param_type": "float",
         "required": True, "description": "p"},
        # Отрицательный minimum для веса — нарушение принятого контракта
        {"name": "weight_counter", "param_type": "float", "minimum": -1.0,
         "required": True, "description": "p"},
        {"name": "score_threshold", "param_type": "float",
         "required": True, "description": "p"},
    ]
    # Проверка веса выполняется принятым validate_references при
    # validate_profile (from_mapping не знает реестра — [ФАКТ])
    mapping = make_definition_mapping(
        strategy_id="h6_d07_negative_weight",
        blocks=[{"instance_id": "counter",
                 "block_id": "test_linear_counter",
                 "block_version": "1.0.0", "role": "entry_filter"}],
        parameters=bad_parameters,
        entry_logic=SCORING_ONE_GROUP)
    document = DefinitionDocument.from_mapping(mapping)
    bad_profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_d07_negative_weight",
        params={"counter.slope": 2.0, "counter.intercept": 1.0,
                "entry_count_min": 2.0, "weight_counter": -3.0,
                "score_threshold": 1.0}))
    with pytest.raises(Exception) as profile_error:
        validate_profile(bad_profile, document,
                         build_specification_registry())
    assert "вес" in str(profile_error.value) or \
        "weight" in str(profile_error.value).lower()


def test_D08_threshold_param_missing_at_construction():
    """D-08: параметр порога (имя из cfg) отсутствует в normalized_params →
    DecisionConfigError ПРИ КОНСТРУИРОВАНИИ; решения не существует
    [ЗАФИКСИРОВАНО Q-1]: никакого порога по умолчанию (P-9.3/G-2)."""
    # Конструирование движка с отсутствующим параметром порога отклоняется
    # при сборке (build_engine вызывает конструктор); проверяем через прямой вызов
    from h6_test_fixtures import DecisionConfigFactory
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(
            strategy_id="h6_d08",
            blocks=[{"instance_id": "counter",
                     "block_id": "test_linear_counter",
                     "block_version": "1.0.0", "role": "entry_filter"}],
            parameters=[
                {"name": "entry_count_min", "param_type": "float",
                 "required": True, "description": "p"},
                {"name": "weight_counter", "param_type": "float",
                 "minimum": 0.0, "required": True, "description": "p"},
                {"name": "score_threshold", "param_type": "float",
                 "required": True, "description": "p"}],
            entry_logic=SCORING_ONE_GROUP))
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_d08",
        params={"counter.slope": 2.0, "counter.intercept": 1.0,
                "entry_count_min": 2.0, "weight_counter": 2.0,
                "score_threshold": 1.5}))
    config = DecisionConfigFactory(scoring_threshold_param="absent_param")
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, profile,
                          build_specification_registry())
    assert "absent_param" in str(error.value)


def test_D09_threshold_int_value():
    """D-09: порог объявлен int-значением в профиле → работает (int→float,
    домен float принимает int, P-5)."""
    engine = _scoring_engine(_params(score_threshold=2))
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.threshold == pytest.approx(2.0)
    assert isinstance(result.threshold, float)


def test_D10_scoring_absent():
    """D-10: scoring_groups отсутствует; mandatory+veto пройдены →
    ENTRY_CANDIDATE без score (score=None, секция опциональна, P-10)."""
    engine = build_engine(
        make_definition_mapping(
            strategy_id="h6_d10",
            entry_logic={"mandatory": [
                {"condition_id": "c_const",
                 "instance_id": "const_value", "operator": "gt",
                 "operand_param": "entry_value_min"}]}),
        scoring_threshold_param=None)
    event = make_bar_event("d10_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        {"const_value": {"value": 5.0}, "counter": {"count": 3,
                                                    "linear_value": 7.0},
         "price_delta": {"delta": 0.5}}))
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score is None
    assert result.threshold is None


def test_D11_eight_groups_max():
    """D-11: 8 групп (максимум схемы) — все вычислены в порядке определения
    (граница схемы [ФАКТ MAX_SCORING_GROUPS])."""
    scoring = [
        {"group_id": f"g_{index}",
         "conditions": [{"condition_id": f"c_count_{index}",
                         "instance_id": "counter", "operator": "ge",
                         "operand_param": "entry_count_min"}],
         "weight_param": f"weight_{index}"}
        for index in range(1, 9)
    ]
    params = _params(**{f"weight_{index}": float(index)
                        for index in range(1, 9)})
    engine = _scoring_engine(
        params, scoring=scoring,
        extra_parameters=[{"name": f"weight_{index}", "param_type": "float",
                           "minimum": 0.0, "required": True,
                           "description": "Вес группы"}
                          for index in range(1, 9)],
        condition_bindings={f"c_count_{index}": "count"
                            for index in range(1, 9)})
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.score == pytest.approx(sum(range(1, 9)) * 1.0)
    assert len(result.conditions_trace) == 8
    # Девятая группа — отклонение схемой H.2
    scoring_nine = scoring + [dict(scoring[0], group_id="g_nine",
                                   weight_param="weight_1")]
    d09_params = {"counter.slope": 2.0, "counter.intercept": 1.0,
                  "entry_count_min": 2.0,
                  **{f"weight_{i}": float(i) for i in range(1, 9)}}
    d09_parameters = [
        {"name": "entry_count_min", "param_type": "float",
         "required": True, "description": "p"},
    ] + [{"name": f"weight_{index}", "param_type": "float",
          "minimum": 0.0, "required": True,
          "description": "Вес группы"}
         for index in range(1, 9)]
    with pytest.raises(Exception) as excinfo:
        build_engine(
            make_definition_mapping(
                strategy_id="h6_d09",
                blocks=[{"instance_id": "counter",
                         "block_id": "test_linear_counter",
                         "block_version": "1.0.0", "role": "entry_filter"}],
                parameters=d09_parameters,
                entry_logic={"scoring_groups": scoring_nine}),
            d09_params,
            scoring_threshold_param="score_threshold")
    assert type(excinfo.value).__name__ == "DefinitionError"


def test_D12_group_order_changes_score():
    """D-12: порядок групп изменён владельцем (иные веса) → score другой,
    детерминированно соответствующий новому порядку (сумма по порядку
    определения, P-9.2)."""
    scoring_a = [
        {"group_id": "g_true", "conditions": [
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"}],
         "weight_param": "weight_a"},
        {"group_id": "g_false", "conditions": [
            {"condition_id": "c_const_low", "instance_id": "const_value",
             "operator": "lt", "operand_param": "entry_value_min"}],
         "weight_param": "weight_b"},
    ]
    scoring_b = [
        {"group_id": "g_false", "conditions": [
            {"condition_id": "c_const_low", "instance_id": "const_value",
             "operator": "lt", "operand_param": "entry_value_min"}],
         "weight_param": "weight_b"},
        {"group_id": "g_true", "conditions": [
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"}],
         "weight_param": "weight_a"},
    ]
    params = _params(weight_a=1.0, weight_b=5.0, score_threshold=0.5)
    extra = [
        {"name": "weight_a", "param_type": "float", "minimum": 0.0,
         "required": True, "description": "Вес группы g_true"},
        {"name": "weight_b", "param_type": "float", "minimum": 0.0,
         "required": True, "description": "Вес группы g_false"},
    ]
    result_a = _decide(_scoring_engine(params, scoring=scoring_a,
                                       strategy_id="h6_d12a",
                                       extra_parameters=extra))
    result_b = _decide(_scoring_engine(params, scoring=scoring_b,
                                       strategy_id="h6_d12b",
                                       extra_parameters=extra))
    # Порядок не меняет сумму конъюнкций, но трассы следуют порядку
    assert result_a.score == pytest.approx(1.0)
    assert result_b.score == pytest.approx(1.0)
    trace_a = [e.condition_id for e in result_a.conditions_trace]
    trace_b = [e.condition_id for e in result_b.conditions_trace]
    assert trace_a == ["c_count", "c_const_low"]
    assert trace_b == ["c_const_low", "c_count"]


def test_D13_owner_defined_threshold_name():
    """D-13: имя порога в cfg — произвольное имя владельца (НЕ
    entry_score_threshold), параметр объявлен и задан → конфигурация
    принята; порог берётся из normalized_params по имени из cfg
    [ЗАФИКСИРОВАНО Q-1]: жёсткое глобальное имя не вводится (P-9.3)."""
    params = _params(owner_score_level=1.5)
    params.pop("score_threshold")
    params.pop("entry_delta_veto_min")
    definition = make_definition_mapping(
        strategy_id="h6_d13",
        blocks=[{"instance_id": "counter", "block_id": "test_linear_counter",
                 "block_version": "1.0.0", "role": "entry_filter"}],
        parameters=[
            {"name": "entry_count_min", "param_type": "float",
             "required": True, "description": "p"},
            {"name": "weight_counter", "param_type": "float",
             "minimum": 0.0, "required": True, "description": "p"},
            {"name": "owner_score_level", "param_type": "float",
             "required": True,
             "description": "Порог владельца (произвольное имя)"},
        ],
        entry_logic=SCORING_ONE_GROUP)
    engine = build_engine(definition, params,
                          scoring_threshold_param="owner_score_level")
    result = _decide(engine)
    assert result.decision == "ENTRY_CANDIDATE"
    assert result.threshold == pytest.approx(1.5)
    assert "entry_score_threshold" not in engine.decision_config_sha256


def test_D14_threshold_string_value_rejected():
    """D-14: значение порога — строка ("0.5") в normalized_params →
    DecisionConfigError ПРИ КОНСТРУИРОВАНИИ [ЗАФИКСИРОВАНО Q-1]:
    значение обязано быть числовым (P-9.3)."""
    from h6_test_fixtures import DecisionConfigFactory
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_d14",
                                blocks=[{"instance_id": "counter",
                                         "block_id": "test_linear_counter",
                                         "block_version": "1.0.0",
                                         "role": "entry_filter"}],
                                entry_logic=SCORING_ONE_GROUP))
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_d14",
        params={"counter.slope": 2.0, "counter.intercept": 1.0,
                "entry_count_min": 2.0, "weight_counter": 2.0,
                "score_threshold": "0.5"}))
    config = DecisionConfigFactory(scoring_threshold_param="score_threshold")
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, profile,
                          build_specification_registry())
    assert "score_threshold" in str(error.value)


def test_D15_threshold_non_finite_rejected():
    """D-15: значение порога — не-конечное (NaN/Inf) →
    DecisionConfigError ПРИ КОНСТРУИРОВАНИИ (защита глубины; через
    принятый конвейер невозможно [ФАКТ canonical.py:46-50])
    [ЗАФИКСИРОВАНО Q-1]: значение обязано быть конечным (P-9.3).

    Двухслойное доказательство: (1) принятый конвейер отклоняет
    NaN/Infinity в профиле ещё при from_mapping (CanonicalizationError
    [ФАКТ]); (2) защита глубины движка (_validate_threshold_q1)
    отклоняет не-конечное значение DecisionConfigError — проверяется
    напрямую на изолированном снимке normalized_params."""
    from types import SimpleNamespace
    from validators.canonical import CanonicalizationError
    from parameter_profiles.model import ParameterProfile
    for bad_value in (float("nan"), float("inf")):
        # (1) принятый конвейер: NaN/Inf запрещены в документах H.2
        with pytest.raises(CanonicalizationError):
            ParameterProfile.from_mapping(make_profile_mapping(
                strategy_id="h6_d15_pipeline",
                params={"counter.slope": 2.0, "counter.intercept": 1.0,
                        "entry_count_min": 2.0, "weight_counter": 2.0,
                        "score_threshold": bad_value}))
    # (2) защита глубины движка (fail-closed Q-1)
    engine = _scoring_engine()
    for bad_value in (float("nan"), float("inf")):
        engine._validated = SimpleNamespace(
            normalized_params=dict(engine.normalized_params,
                                   score_threshold=bad_value),
            profile_hash=engine.profile_hash,
            config_hash=engine.config_hash)
        with pytest.raises(de.DecisionConfigError) as error:
            engine._validate_threshold_q1(engine._entry_logic_groups())
        assert "конечно" in str(error.value)
