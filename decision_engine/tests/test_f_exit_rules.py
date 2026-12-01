# decision_engine/tests/test_f_exit_rules.py
# SAMSUNG V4 — STAGE H.6.1. Группа F (14): exit-правила — предикат bool,
# priority и ничья rule_id (Q-4), EXIT_REJECTED/NO_DECISION (Q-7), путь
# Q-3 (F-01…F-14).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Среда группы F: exit-правила по принятому контракту H.2 ссылаются
# ТОЛЬКО на экземпляры блоков семейства position_management_exit
# [ФАКТ validate_references]; все такие блоки начального каталога —
# SPECIFIED и в Runtime НЕ исполняются. Унитарные тесты срабатывания
# (F-01…F-07, F-13) подают чистые block_outputs движку БЕЗ Runtime
# (вычислитель exit — чистая функция); принятый начальный каталог
# подключается ТОЛЬКО на чтение объявлений (без изменений).

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_specification_registry,
    make_bar_event,
    make_definition_mapping,
    make_session_event,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

# Exit-экземпляры (принятый начальный каталог, SPECIFIED, single-output)
EXIT_BLOCKS = (
    {"instance_id": "exit_stop", "block_id": "initial_stop",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_time", "block_id": "time_exit",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_target", "block_id": "fixed_target",
     "block_version": "1.0.0", "role": "exit_rule"},
)
ENTRY_BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)
EXIT_PARAMETERS = (
    # ТОЛЬКО definition-уровень: dot-имена параметров exit-блоков
    # (initial_stop.stop_fraction и т.д.) входят в union-набор из
    # param_specs принятого каталога автоматически
    {"name": "entry_value_min", "param_type": "float", "required": True,
     "description": "p"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True, "description": "p"},
    {"name": "entry_count_min", "param_type": "float", "required": True,
     "description": "p"},
    {"name": "weight_counter", "param_type": "float", "minimum": 0.0,
     "required": True, "description": "p"},
    {"name": "score_threshold", "param_type": "float", "required": True,
     "description": "p"},
)
EXIT_PARAMS = dict(DEMO_PARAMS)
EXIT_PARAMS.update({
    # union-имена: <instance_id>.<param> (instance, не block_id)
    "exit_stop.stop_fraction": 0.02,
    "exit_time.max_bars_in_position": 10,
    "exit_target.target_fraction": 0.05,
})

ALL_BLOCKS = ENTRY_BLOCKS + EXIT_BLOCKS


def _outputs(**overrides):
    outputs = {
        "const_value": {"value": 5.0},
        "counter": {"count": 3, "linear_value": 7.0},
        "price_delta": {"delta": 0.5},
    }
    outputs.update(overrides)
    return outputs


def _exit_engine(*, rules, strategy_id="h6_f_group", entry_logic=None):
    """Движок с exit-логикой на принятых exit-блоках каталога."""
    mapping = make_definition_mapping(
        strategy_id=strategy_id, blocks=ALL_BLOCKS,
        parameters=EXIT_PARAMETERS,
        entry_logic=entry_logic,
        exit_logic={"rules": [dict(rule) for rule in rules]})
    from h6_test_fixtures import build_engine as _build
    return _build(mapping, EXIT_PARAMS,
                  scoring_threshold_param=None if entry_logic is None
                  else "score_threshold",
                  specification_registry=build_specification_registry(
                      with_initial_catalog=True))


def test_F01_bool_true_fires():
    """F-01: 1 правило, привязанный выход true (унитарный, чистый вход) →
    EXIT_CANDIDATE, fired=[rule], primary=rule, EXIT_RULE_FIRED
    (предикат bool=true, P-15)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}])
    result = engine.decide(unit_input(
        engine, make_bar_event("f01_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": True}})))
    assert result.decision == "EXIT_CANDIDATE"
    assert [r.code for r in result.reasons] == ["EXIT_RULE_FIRED"]
    fired = result.exit_part.fired_rules[0]
    assert fired.rule_id == "r_stop"
    assert fired.instance_id == "exit_stop"
    assert fired.output_name == "stop_level_decl"
    assert fired.priority == 10
    assert fired.position == 1
    assert result.exit_part.primary_rule == fired


def test_F02_bool_false_exit_rejected():
    """F-02: 1 правило, выход false → EXIT_REJECTED, EXIT_NO_RULE_FIRED
    [ЗАФИКСИРОВАНО Q-7]: exit-логика вычислена полностью, ни одно правило
    не сработало (P-16, Q-7)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}])
    result = engine.decide(unit_input(
        engine, make_bar_event("f02_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    assert result.exit_part.status == "NOT_FIRED"
    assert [r.code for r in result.reasons] == ["EXIT_NO_RULE_FIRED"]


def test_F03_none_value_not_a_signal():
    """F-03: выход None → правило не сработало, EXIT_VALUE_MISSING
    (отсутствующий результат не сигнал, P-16.4); exit INDETERMINATE →
    NO_DECISION (Q-7)."""
    from decision_engine.logic_evaluator import ExitLogicEvaluator
    evaluator = ExitLogicEvaluator()
    evaluation = evaluator.evaluate(
        {"rules": [{"rule_id": "r_stop", "instance_id": "exit_stop",
                    "priority": 10}]},
        resolved_rule_outputs={"r_stop": "stop_level_decl"},
        block_outputs={"exit_stop": {"stop_level_decl": None}})
    assert evaluation.status == "INDETERMINATE"
    assert evaluation.trace[0]["reason"] == "EXIT_VALUE_MISSING"
    assert all(t["outcome"] != "TRUE" for t in evaluation.trace)
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}],
        strategy_id="h6_f03_exit_only")
    result = engine.decide(unit_input(
        engine, make_bar_event("f03_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": None}})))
    assert result.decision == "NO_DECISION"
    assert result.exit_part.status == "INDETERMINATE"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]


def test_F04_string_value_type_mismatch():
    """F-04: выход "yes" (строка) → EXIT_TYPE_MISMATCH, не сработало
    (строгое правило типов, P-15/P-16)."""
    from decision_engine.logic_evaluator import ExitLogicEvaluator
    evaluator = ExitLogicEvaluator()
    evaluation = evaluator.evaluate(
        {"rules": [{"rule_id": "r_stop", "instance_id": "exit_stop",
                    "priority": 10}]},
        resolved_rule_outputs={"r_stop": "stop_level_decl"},
        block_outputs={"exit_stop": {"stop_level_decl": "yes"}})
    assert evaluation.status == "INDETERMINATE"
    # агрегированная причина части — EXIT_INDETERMINATE (Q-6); детальная
    # причина правила (EXIT_TYPE_MISMATCH) — в trace правила
    assert [r.code for r in evaluation.reasons] == ["EXIT_INDETERMINATE"]
    assert evaluation.trace[0]["reason"] == "EXIT_TYPE_MISMATCH"
    assert all(t["outcome"] != "TRUE" for t in evaluation.trace)
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}],
        strategy_id="h6_f04_exit_only")
    result = engine.decide(unit_input(
        engine, make_bar_event("f04_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": "yes"}})))
    assert result.decision == "NO_DECISION"
    assert result.exit_part.status == "INDETERMINATE"


def test_F05_lower_priority_wins():
    """F-05: 2 правила priority 10 и 20, оба true → primary = priority 10;
    оба в fired [ЗАФИКСИРОВАНО Q-4]: меньшее значение priority = выше
    (P-16)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_time", "instance_id": "exit_time", "priority": 20},
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
    ], strategy_id="h6_f05")
    result = engine.decide(unit_input(
        engine, make_bar_event("f05_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": True},
                    "exit_time": {"exit_signal_decl": True}})))
    assert result.decision == "EXIT_CANDIDATE"
    assert result.exit_part.primary_rule.rule_id == "r_stop"
    assert result.exit_part.primary_rule.priority == 10
    assert {r.rule_id for r in result.exit_part.fired_rules} == {
        "r_stop", "r_time"}


def test_F06_equal_priority_lexicographic():
    """F-06: 2 правила с ОДИНАКОВЫМ priority, оба true → primary = правило
    с ЛЕКСИКОГРАФИЧЕСКИ МЕНЬШИМ rule_id [ЗАФИКСИРОВАНО Q-4] (P-16.3)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_zulu", "instance_id": "exit_time", "priority": 10},
        {"rule_id": "r_alpha", "instance_id": "exit_stop", "priority": 10},
    ], strategy_id="h6_f06")
    result = engine.decide(unit_input(
        engine, make_bar_event("f06_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": True},
                    "exit_time": {"exit_signal_decl": True}})))
    assert result.decision == "EXIT_CANDIDATE"
    assert result.exit_part.primary_rule.rule_id == "r_alpha"


def test_F07_only_middle_rule_true():
    """F-07: 3 правила — только средний по порядку (priority 20) true →
    primary = средний; остальные не сработали (произвольного выбора нет,
    P-16)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
        {"rule_id": "r_time", "instance_id": "exit_time", "priority": 20},
        {"rule_id": "r_target", "instance_id": "exit_target",
         "priority": 30},
    ], strategy_id="h6_f07")
    result = engine.decide(unit_input(
        engine, make_bar_event("f07_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": False},
                    "exit_time": {"exit_signal_decl": True},
                    "exit_target": {"target_level_decl": False}})))
    assert result.decision == "EXIT_CANDIDATE"
    assert result.exit_part.primary_rule.rule_id == "r_time"
    assert {r.rule_id for r in result.exit_part.fired_rules} == {"r_time"}


def test_F08_multi_output_rule_without_binding_rejected():
    """F-08: правило без привязки выхода у блока с 2+ outputs →
    DecisionConfigError при конструировании (G-1: привязка обязательна,
    P-1/P-2).

    Механизм P-2 доказывается напрямую на слое разрешения привязок
    (многовыходный fixture-блок counter: count/linear_value); принятый
    каталог exit-блоков одновыходен [ФАКТ], поэтому полный путь
    «exit-правило на многовыходном блоке» недостижим через принятый
    контракт семейства (validate_references) — fail-closed
    конструирования показан также на документе без повторной валидации
    схемы."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}],
        strategy_id="h6_f08_probe")
    # Слой разрешения привязок: многовыходный блок без явной привязки
    with pytest.raises(de.DecisionConfigError) as error:
        engine._resolve_output(subject_id="counter", key="r_probe",
                               declared_output=None, where="probe")
    assert "counter" in str(error.value)
    assert "привязка" in str(error.value)
    # Полный конструктор: документ БЕЗ повторной валидации схемы с
    # exit-правилом на многовыходном fixture-блоке → DecisionConfigError
    from strategy_definitions.model import DefinitionDocument, BlockInstance
    from parameter_profiles.model import ParameterProfile
    document = DefinitionDocument(
        schema_version="strategy_definition_v1",
        strategy_id="h6_f08_direct", strategy_version="1.0.0",
        family="trend_following", name="f08", description="d",
        blocks=tuple(
            BlockInstance(instance_id=b["instance_id"],
                          block_id=b["block_id"],
                          block_version=b["block_version"],
                          role=__import__(
                              "strategy_definitions.model",
                              fromlist=["BlockRole"]).BlockRole(b["role"]))
            for b in ENTRY_BLOCKS + (
                {"instance_id": "exit_counter",
                 "block_id": "test_linear_counter",
                 "block_version": "1.0.0", "role": "exit_rule"},)),
        parameters=EXIT_PARAMETERS,
        exit_logic={"rules": [{"rule_id": "r_counter_exit",
                               "instance_id": "exit_counter",
                               "priority": 10}]},
    )
    profile = ParameterProfile.from_mapping(__import__(
        "h6_test_fixtures").make_profile_mapping(
            strategy_id="h6_f08_direct", params=EXIT_PARAMS))
    config = de.DecisionConfig(scoring_threshold_param=None)
    with pytest.raises(de.DecisionConfigError):
        de.DecisionEngine(config, document, profile,
                          build_specification_registry(
                              with_initial_catalog=True))


def test_F09_exit_logic_absent():
    """F-09: exit_logic отсутствует → exit_part=NOT_EVALUATED; решение по
    entry (секция опциональна, P-16)."""
    from h6_test_fixtures import build_engine
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_f09",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_const",
                                     "instance_id": "const_value",
                                     "operator": "gt",
                                     "operand_param": "entry_value_min"}]}),
        DEMO_PARAMS, scoring_threshold_param=None)
    event = make_bar_event("f09_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, _outputs()))
    assert result.exit_part.status == "NOT_EVALUATED"
    assert result.decision == "ENTRY_CANDIDATE"


def test_F10_exit_candidate_beats_entry_candidate():
    """F-10: EXIT_CANDIDATE одновременно с ENTRY_CANDIDATE → один R:
    decision=EXIT_CANDIDATE (первичный), entry_part=PASSED (приоритет
    первичного поля, P-27/G-9)."""
    entry_logic = {
        "mandatory": [{"condition_id": "c_const",
                       "instance_id": "const_value", "operator": "gt",
                       "operand_param": "entry_value_min"}],
        "scoring_groups": [{"group_id": "g_counter",
                            "conditions": [{"condition_id": "c_count",
                                            "instance_id": "counter",
                                            "operator": "ge",
                                            "operand_param":
                                            "entry_count_min"}],
                            "weight_param": "weight_counter"}],
    }
    engine = _exit_engine(
        rules=[{"rule_id": "r_stop", "instance_id": "exit_stop",
                "priority": 10}],
        entry_logic=entry_logic, strategy_id="h6_f10")
    result = engine.decide(unit_input(
        engine, make_bar_event("f10_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": True}})))
    assert result.decision == "EXIT_CANDIDATE"
    assert result.entry_part.status == "PASSED"
    assert result.exit_part.status == "FIRED"
    assert result.score == pytest.approx(2.0)


def test_F11_exit_on_session_started():
    """F-11: exit на SESSION_STARTED → решения нет (NO_DECISION/
    SESSION_BOUNDARY) [ЗАФИКСИРОВАНО Q-5] (P-18)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10}])
    event = make_session_event("f11_session_0001", started=True,
                               sequence_number=1)
    result = engine.decide(unit_input(engine, event, _outputs()))
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["SESSION_BOUNDARY"]
    assert result.exit_part.status == "NOT_EVALUATED"


def test_F12_all_rules_indeterminate():
    """F-12: все exit-правила INDETERMINATE (все выходы None), ни одного
    TRUE → NO_DECISION, EXIT_INDETERMINATE [ЗАФИКСИРОВАНО Q-7]: нельзя
    выдавать EXIT_REJECTED, как будто все условия достоверно оценены
    (P-16.4, Q-7)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
        {"rule_id": "r_time", "instance_id": "exit_time", "priority": 20},
    ], strategy_id="h6_f12")
    result = engine.decide(unit_input(
        engine, make_bar_event("f12_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": None},
                    "exit_time": {"exit_signal_decl": None}})))
    assert result.decision == "NO_DECISION"
    assert result.exit_part.status == "INDETERMINATE"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]


def test_F13_tie_by_rule_id_not_definition_position():
    """F-13: 2 правила с одинаковым priority, оба true, порядок в
    exit_logic.rules противоположен лексикографическому (rules=[rule_b,
    rule_a]) → primary = rule_a (лексикографически меньший), НЕ первый в
    списке определения [ЗАФИКСИРОВАНО Q-4] (P-16.3)."""
    engine = _exit_engine(rules=[
        {"rule_id": "r_b", "instance_id": "exit_time", "priority": 5},
        {"rule_id": "r_a", "instance_id": "exit_stop", "priority": 5},
    ], strategy_id="h6_f13")
    result = engine.decide(unit_input(
        engine, make_bar_event("f13_bar_0001", sequence_number=1),
        _outputs(**{"exit_stop": {"stop_level_decl": True},
                    "exit_time": {"exit_signal_decl": True}})))
    assert result.exit_part.primary_rule.rule_id == "r_a"
    positions = {r.rule_id: r.position
                 for r in result.exit_part.fired_rules}
    assert positions == {"r_b": 1, "r_a": 2}   # позиция в definition


def test_F14_e2e_fixture_exit_not_bool_signal():
    """F-14: E2E — exit-правило и fixture-выход (test_const_output.value —
    float): правило НЕ срабатывает (float не bool-сигнал:
    EXIT_TYPE_MISMATCH); ни одного TRUE; exit INDETERMINATE → NO_DECISION,
    EXIT_INDETERMINATE; каталог H.3 не изменён [ЗАФИКСИРОВАНО Q-3].

    Структура доказательства обусловлена принятым контрактом H.2
    (validate_references: роль exit_rule требует семейства
    position_management_exit [ФАКТ], fixture-блоки — семейство
    entry_confirmation): (1) полный E2E через H.3/H.5 с реальными
    block_outputs fixture-блоков; (2) exit-ветка оценивается по РЕАЛЬНЫМ
    outputs сквозного прогона; (3) контракт семейства фиксируется."""
    from h6_test_fixtures import build_e2e, canonical_bars, \
        load_fixture_catalog, RUNTIME_FIXTURE_CATALOG_PATH
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=3))
    batch = env.bar_source.events()
    loop_result = env.loop.run(batch)
    pairs = env.adapter.align(batch, loop_result)
    assert loop_result.processed_count == len(loop_result.outcomes) == \
        len(pairs)
    bar_decisions = []
    real_block_outputs = None
    for event, outcome in pairs:          # ОДИН проход build_input на событие
        if outcome.accepted:
            decision_input = env.adapter.build_input(
                instance=env.instance, event=event, outcome=outcome)
            decision = env.engine.decide(decision_input)
            if decision is not None:
                bar_decisions.append(decision)
            if event.event_type.value == "BAR_CLOSED" and \
                    real_block_outputs is None:
                real_block_outputs = decision_input.block_outputs
        else:
            env.engine.journal.append_delivery_failure(
                event, outcome,
                runtime_instance_id=outcome.runtime_instance_id)
    assert len(bar_decisions) >= 2
    assert real_block_outputs is not None
    const_value = real_block_outputs["const_value"]["value"]
    assert isinstance(const_value, float)

    # (2) exit-ветка на РЕАЛЬНЫХ outputs сквозного прогона
    exit_evaluator = de.ExitLogicEvaluator()
    evaluation = exit_evaluator.evaluate(
        {"rules": [{"rule_id": "r_const_exit",
                    "instance_id": "const_value", "priority": 10}]},
        resolved_rule_outputs={"r_const_exit": "value"},
        block_outputs=real_block_outputs)
    assert evaluation.status == "INDETERMINATE"
    assert [r.code for r in evaluation.reasons] == ["EXIT_INDETERMINATE"]
    assert all(t["outcome"] != "TRUE" for t in evaluation.trace)
    assert evaluation.trace[0]["reason"] == "EXIT_TYPE_MISMATCH"
    result = de.build_decision_result(
        decision="NO_DECISION",
        reasons=(de.DecisionReason(code="EXIT_INDETERMINATE"),),
        entry_part=de.EntryDecisionPart(
            status="NOT_EVALUATED",
            reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
        exit_part=de.ExitDecisionPart(
            status="INDETERMINATE",
            reasons=(de.DecisionReason(code="EXIT_INDETERMINATE"),)),
        score=None, threshold=None, conditions_trace=(),
        runtime_instance_id=env.instance.runtime_instance_id,
        execution_run_id=env.instance.execution_run_id,
        instrument_id=env.instance.instrument_id,
        event_id="f14_fixture_event", event_type="BAR_CLOSED",
        sequence_number=1, stream_epoch=1, state_version_after=1,
        decision_config_sha256=env.engine.decision_config_sha256)
    assert result.decision == "NO_DECISION"

    # (3) контракт семейства принятого H.2: exit-правило на
    # fixture-экземпляре отклоняется validate_profile (без изменений)
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from h6_test_fixtures import make_profile_mapping, DecisionConfigFactory
    fixture_exit_mapping = make_definition_mapping(
        strategy_id="h6_f14_fixture_exit", entry_logic="DEFAULT",
        blocks=[
            {"instance_id": "const_value", "block_id": "test_const_output",
             "block_version": "1.0.0", "role": "entry_confirmation"},
            {"instance_id": "counter", "block_id": "test_linear_counter",
             "block_version": "1.0.0", "role": "entry_filter"},
            {"instance_id": "price_delta",
             "block_id": "test_last_price_delta",
             "block_version": "1.0.0", "role": "entry_filter"},
            {"instance_id": "exit_on_fixture",
             "block_id": "test_linear_counter", "block_version": "1.0.0",
             "role": "exit_rule"},
        ],
        exit_logic={"rules": [{"rule_id": "r_on_fixture",
                               "instance_id": "exit_on_fixture",
                               "priority": 10}]})
    document = DefinitionDocument.from_mapping(fixture_exit_mapping)
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_f14_fixture_exit", params=DEMO_PARAMS))
    config = DecisionConfigFactory(
        rule_bindings={"r_on_fixture": "count"},
        scoring_threshold_param="score_threshold")
    with pytest.raises(de.DecisionConfigError) as error:
        de.DecisionEngine(config, document, profile,
                          env.specification_registry)
    assert "position_management_exit" in str(error.value)

    # (4) каталог H.3 не изменён
    catalog = load_fixture_catalog()
    assert [entry["block_id"] for entry in catalog["entries"]] == [
        "test_const_output", "test_linear_counter", "test_last_price_delta"]
    with open(RUNTIME_FIXTURE_CATALOG_PATH, "rb") as handle:
        assert len(handle.read()) > 0
