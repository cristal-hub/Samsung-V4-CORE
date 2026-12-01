# decision_engine/tests/test_g_params_profiles.py
# SAMSUNG V4 — STAGE H.6.1. Группа G (9): параметризация и профили —
# разрешение операндов, кросс-проверка хешей, порог в
# decision_config_sha256 (G-01…G-09).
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
    make_profile_mapping,
    unit_input,
    build_specification_registry,
    FakeInstance,
    instance_for,
)

pytestmark = pytest.mark.infrastructure


def test_G01_definition_level_operand():
    """G-01: operand = определение-уровень (entry_value_min) → значение
    берётся из normalized_params (основной путь, P-4 [ФАКТ
    validate.py:117-136])."""
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_g01",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_const",
                                     "instance_id": "const_value",
                                     "operator": "gt",
                                     "operand_param": "entry_value_min"}]}),
        DEMO_PARAMS, scoring_threshold_param=None)
    event = make_bar_event("g01_bar_0001", sequence_number=1)
    outputs = {"const_value": {"value": 5.0},
               "counter": {"count": 3, "linear_value": 7.0},
               "price_delta": {"delta": 0.5}}
    result = engine.decide(unit_input(engine, event, outputs))
    entry = next(e for e in result.conditions_trace
                 if e.condition_id == "c_const")
    assert entry.operand == pytest.approx(4.0)
    assert entry.value == pytest.approx(5.0)
    assert entry.outcome == "TRUE"


def test_G02_instance_level_operand():
    """G-02: operand = `<instance_id>.<param>` того же экземпляра →
    значение берётся из union-имени (допустимый путь [ПРИНЯТО], P-4)."""
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_g02",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_linear",
                                     "instance_id": "counter",
                                     "operator": "ge",
                                     "operand_param": "counter.slope"}]}),
        DEMO_PARAMS, scoring_threshold_param=None)
    event = make_bar_event("g02_bar_0001", sequence_number=1)
    outputs = {"const_value": {"value": 5.0},
               "counter": {"count": 3, "linear_value": 7.0},
               "price_delta": {"delta": 0.5}}
    result = engine.decide(unit_input(engine, event, outputs))
    entry = next(e for e in result.conditions_trace
                 if e.condition_id == "c_linear")
    # linear_value = slope*count + intercept = 2*3+1 = 7 >= slope=2 → TRUE
    assert entry.operand == pytest.approx(2.0)
    assert entry.outcome == "TRUE"


def test_G03_foreign_instance_operand_rejected_earlier():
    """G-03: operand = чужой экземпляр → отклоняется РАНЕЕ:
    validate_profile (validate_references) не проходит
    (межэкземплярные ссылки запрещены H.2 [ФАКТ validate.py:124-133])."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.validate import validate_profile
    foreign_logic = {"mandatory": [
        {"condition_id": "c_foreign", "instance_id": "counter",
         "operator": "ge", "operand_param": "const_value.value"}]}
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_g03",
                                entry_logic=foreign_logic))
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_g03", params=DEMO_PARAMS))
    with pytest.raises(Exception) as excinfo:
        validate_profile(profile, document, build_specification_registry())
    assert type(excinfo.value).__name__ == "DefinitionError"
    assert "чужой экземпляр" in str(excinfo.value)


def test_G04_two_profiles_different_config_hash():
    """G-04: два профиля одного definition (разные пороги/веса) → разные
    решения, config_hash различен, decision_config_sha256 различен
    (параметризация через профили, G-10)."""
    mapping = make_definition_mapping(strategy_id="h6_g04",
                                      entry_logic="DEFAULT")
    engine_a = build_engine(mapping, DEMO_PARAMS,
                            scoring_threshold_param="score_threshold")
    params_b = dict(DEMO_PARAMS)
    params_b["entry_value_min"] = 10.0      # обязательное условие теперь ложно
    params_b["score_threshold"] = 99.0
    engine_b = build_engine(mapping, params_b,
                            scoring_threshold_param="score_threshold")
    assert engine_a.config_hash != engine_b.config_hash
    assert (engine_a.decision_config_sha256
            != engine_b.decision_config_sha256)
    event = make_bar_event("g04_bar_0001", sequence_number=1)
    outputs = {"const_value": {"value": 5.0},
               "counter": {"count": 3, "linear_value": 7.0},
               "price_delta": {"delta": 0.5}}
    result_a = engine_a.decide(unit_input(engine_a, event, outputs))
    result_b = engine_b.decide(unit_input(engine_b, event, outputs))
    assert result_a.decision == "ENTRY_CANDIDATE"
    assert result_b.decision == "ENTRY_REJECTED"
    assert result_a.decision_sha256 != result_b.decision_sha256


def test_G05_instance_hash_mismatch_rejected():
    """G-05: profile_hash/config_hash H.6 ≠ instance.config_hash →
    DecisionConfigError при конструировании (защита «чужого профиля»,
    P-17)."""
    engine_ref = build_engine(
        make_definition_mapping(strategy_id="h6_g05",
                                entry_logic="DEFAULT"),
        DEMO_PARAMS, scoring_threshold_param="score_threshold")
    stranger = FakeInstance(
        runtime_instance_id="rti_stranger",
        profile_hash="0" * 64, config_hash="1" * 64,
        definition_hash=engine_ref.definition_sha256)
    config = de.DecisionConfig(scoring_threshold_param="score_threshold")
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_g05",
                                entry_logic="DEFAULT"))
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_g05", params=DEMO_PARAMS))
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, profile,
                          build_specification_registry(),
                          instance=stranger)
    assert "identity" in str(error.value).lower() or \
        "P-17" in str(error.value) or "profile_hash" in str(error.value)


def test_G06_validate_profile_rejection_wrapped():
    """G-06: validate_profile отклоняет профиль → DecisionConfigError с
    причиной (второй механизм валидации не создаётся, P-17)."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from h6_test_fixtures import DecisionConfigFactory
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_g06",
                                entry_logic="DEFAULT"))
    # Профиль другой версии стратегии → validate_profile обязан отказать
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_g06", params=DEMO_PARAMS))
    broken_mapping = profile.as_dict()
    broken_mapping["strategy_version"] = "9.9.9"
    broken_profile = ParameterProfile.from_mapping(broken_mapping)
    config = DecisionConfigFactory(scoring_threshold_param=None)
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, broken_profile,
                          build_specification_registry())
    assert "validate_profile" in str(error.value)


def test_G07_weight_param_instance_level_rejected():
    """G-07: weight_param ссылается на параметр экземпляра → отклоняется
    при валидации definition через validate_profile/validate_references
    (до H.6) — вес только definition-уровень [ПРИНЯТО,
    validate.py:149-152 «без точки»]."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.validate import validate_profile
    scoring = {"scoring_groups": [
        {"group_id": "g_bad", "conditions": [
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"}],
         "weight_param": "counter.slope"}]}
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_g07",
                                entry_logic=scoring))
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_g07", params=DEMO_PARAMS))
    with pytest.raises(Exception) as excinfo:
        validate_profile(profile, document, build_specification_registry())
    assert type(excinfo.value).__name__ == "DefinitionError"
    assert "УРОВНЯ definition" in str(excinfo.value)


def test_G08_required_param_missing_rejected():
    """G-08: required-параметр отсутствует в профиле → отклоняется
    validate_profile (fail-closed принятого контракта, validate.py:96-104
    [ФАКТ])."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from h6_test_fixtures import DecisionConfigFactory
    document = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_g08",
                                entry_logic="DEFAULT"))
    incomplete = {k: v for k, v in DEMO_PARAMS.items()
                  if k != "const_value.value"}
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_g08", params=incomplete))
    config = DecisionConfigFactory(scoring_threshold_param=None)
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, profile,
                          build_specification_registry())
    assert "validate_profile" in str(error.value)


def test_G09_threshold_name_in_config_hash():
    """G-09: одинаковые definition+profile, в cfg разные имена порога
    (scoring_threshold_param) → decision_config_sha256 различен
    [ЗАФИКСИРОВАНО Q-1]: имя порога входит в decision_config_sha256
    (P-1.3)."""
    mapping = make_definition_mapping(strategy_id="h6_g09",
                                      entry_logic="DEFAULT")
    engine_a = build_engine(mapping, DEMO_PARAMS,
                            scoring_threshold_param="score_threshold")
    engine_b = build_engine(mapping, DEMO_PARAMS,
                            scoring_threshold_param="entry_value_min")
    assert (engine_a.decision_config_sha256
            != engine_b.decision_config_sha256)
    assert engine_a.profile_hash == engine_b.profile_hash
    assert engine_a.config_hash == engine_b.config_hash
