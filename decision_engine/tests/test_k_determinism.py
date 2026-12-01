# decision_engine/tests/test_k_determinism.py
# SAMSUNG V4 — STAGE H.6.1. Группа K (8): детерминизм, изоляция,
# воспроизводимость (K-01…K-08).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_e2e,
    build_engine,
    canonical_bars,
    make_bar_event,
    make_definition_mapping,
    make_price_event,
    run_batch_through_engine,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

DEMO_OUTPUTS = {"const_value": {"value": 5.0},
                "counter": {"count": 3, "linear_value": 7.0},
                "price_delta": {"delta": 0.5}}


def _engine(strategy_id="h6_k_group", cadence=None):
    return build_engine(
        make_definition_mapping(strategy_id=strategy_id),
        DEMO_PARAMS, cadence_mode=cadence,
        scoring_threshold_param="score_threshold")


def test_K01_same_input_and_state_same_sha():
    """K-01: одинаковый вход+state, 2 запуска decide (разные движки на
    одинаковых замороженных входах) → decision_sha256 совпадает (чистота
    вычисления, §8)."""
    engine_a = _engine()
    engine_b = _engine()
    event = make_bar_event("k01_bar_0001", sequence_number=1)
    result_a = engine_a.decide(unit_input(engine_a, event, DEMO_OUTPUTS))
    result_b = engine_b.decide(unit_input(engine_b, event, DEMO_OUTPUTS))
    assert result_a.decision_sha256 == result_b.decision_sha256
    assert result_a.decision_config_sha256 == \
        result_b.decision_config_sha256


def test_K02_shuffled_block_outputs_identical():
    """K-02: перемешанный порядок ключей block_outputs (jsonable-равный) →
    решение идентично (независимость от порядка словарей, §8)."""
    engine_a = _engine()
    engine_b = _engine()
    event = make_bar_event("k02_bar_0001", sequence_number=1)
    ordered = {"const_value": {"value": 5.0},
               "counter": {"count": 3, "linear_value": 7.0},
               "price_delta": {"delta": 0.5}}
    shuffled = {"price_delta": {"delta": 0.5, "aaa": None},
                "counter": {"linear_value": 7.0, "count": 3},
                "const_value": {"value": 5.0}}
    result_a = engine_a.decide(unit_input(engine_a, event, ordered))
    result_b = engine_b.decide(unit_input(engine_b, event, shuffled))
    assert result_a.decision_sha256 == result_b.decision_sha256
    assert result_a.as_dict() == result_b.as_dict()


def test_K03_shuffled_batch_merge_order():
    """K-03: перемешанный порядок подачи батча (до merge) → решения по
    экземплярам идентичны; порядок outcomes совпадает с merge (T-1 merge
    детерминирован [ФАКТ], P-21)."""
    env_a = build_e2e()
    env_b = build_e2e()
    bars = canonical_bars(count=3)
    env_a.bar_source.load_bars(bars)
    env_b.bar_source.load_bars(bars)
    batch = env_a.bar_source.events()
    shuffled = list(reversed(list(batch)))
    run_a = run_batch_through_engine(env_a, batch)
    run_b = run_batch_through_engine(env_b, shuffled)
    # порядок outcomes совпадает с merge-порядком (не с порядком подачи)
    from runtime_orchestration.event_loop import deterministic_stream_merge
    expected_order = [event.event_id for event
                      in deterministic_stream_merge(tuple(shuffled))]
    got_order = [event.event_id for event, _o in run_b.pairs]
    assert got_order == expected_order
    decisions_a = [d.decision_sha256 for (_e, _o, d) in run_a.decisions
                   if d is not None]
    decisions_b = [d.decision_sha256 for (_e, _o, d) in run_b.decisions
                   if d is not None]
    assert decisions_a == decisions_b


def test_K04_two_execution_runs_isolated():
    """K-04: два execution_run_id, одинаковые события → решения независимы
    (изоляция прогонов, P-13.3)."""
    engine_a = _engine(strategy_id="h6_k04")
    engine_b = _engine(strategy_id="h6_k04b")
    event_a = make_bar_event("k04_bar_0001", sequence_number=1,
                             execution_run_id="run_h6_k04_a")
    event_b = make_bar_event("k04_bar_0001", sequence_number=1,
                             execution_run_id="run_h6_k04_b")
    result_a = engine_a.decide(unit_input(
        engine_a, event_a, DEMO_OUTPUTS, execution_run_id="run_h6_k04_a",
        runtime_instance_id="rti_k04_a"))
    result_b = engine_b.decide(unit_input(
        engine_b, event_b, DEMO_OUTPUTS, execution_run_id="run_h6_k04_b",
        runtime_instance_id="rti_k04_b"))
    assert result_a.execution_run_id == "run_h6_k04_a"
    assert result_b.execution_run_id == "run_h6_k04_b"
    # решения идентичны по СОДЕРЖАНИЮ (execution_run_id — часть
    # привязки решения P-20 и легально входит в decision_sha256)
    def without_binding(result):
        payload = result.as_dict()
        for field in ("execution_run_id", "runtime_instance_id",
                      "instrument_id", "decision_sha256",
                      "decision_config_sha256"):
            payload.pop(field, None)
        return payload
    assert without_binding(result_a) == without_binding(result_b)
    # Состояния изолированы по экземплярам
    assert engine_a.state.instance_records("rti_k04_b") == 0
    assert engine_b.state.instance_records("rti_k04_a") == 0


def test_K05_two_instruments_no_state_leak():
    """K-05: два инструмента (sber/gazp), одинаковый run → нет утечек DS
    (изоляция инструментов, P-13.3)."""
    env_sber = build_e2e(instrument_id="sber", figi="FIGI_TEST_A",
                         ticker="TICKER_A")
    env_gazp = build_e2e(instrument_id="gazp", figi="FIGI_TEST_B",
                         ticker="TICKER_B")
    bars = canonical_bars(count=2)
    env_sber.bar_source.load_bars(bars)
    env_gazp.bar_source.load_bars(bars)
    run_sber = run_batch_through_engine(env_sber, env_sber.bar_source.events())
    run_gazp = run_batch_through_engine(env_gazp,
                                        env_gazp.bar_source.events())
    decisions_sber = [d for (_e, _o, d) in run_sber.decisions if d is not None]
    decisions_gazp = [d for (_e, _o, d) in run_gazp.decisions if d is not None]
    def content(decision):
        payload = decision.as_dict()
        for field in ("execution_run_id", "runtime_instance_id",
                      "instrument_id", "decision_sha256",
                      "decision_config_sha256", "event_id"):
            payload.pop(field, None)
        return payload
    # event_id легально различается (штамп инструмента в источнике H.5);
    # содержимое решений идентично
    assert [content(d) for d in decisions_sber] == \
        [content(d) for d in decisions_gazp]
    assert (env_sber.engine.state.instance_records(
        env_gazp.instance.runtime_instance_id) == 0)
    assert (env_gazp.engine.state.instance_records(
        env_sber.instance.runtime_instance_id) == 0)


def test_K06_reset_isolated_between_instances():
    """K-06: RESET одного экземпляра не влияет на другой → решения другого
    без изменений (RESET изолирован [ФАКТ P-5/P-6 H.5], E-07)."""
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_k06",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_cross",
                                     "instance_id": "counter",
                                     "operator": "crosses_above",
                                     "operand_param": "entry_count_min"}]}),
        dict(DEMO_PARAMS, entry_count_min=10.0),
        scoring_threshold_param=None)
    input_a_1 = unit_input(
        engine, make_bar_event("k06_a_0001", sequence_number=1),
        {"counter": {"count": 9, "linear_value": 9.0}},
        runtime_instance_id="rti_k06_a")
    input_b_1 = unit_input(
        engine, make_bar_event("k06_b_0001", sequence_number=1),
        {"counter": {"count": 9, "linear_value": 9.0}},
        runtime_instance_id="rti_k06_b")
    engine.decide(input_a_1)
    engine.decide(input_b_1)
    # RESET экземпляра A
    from h6_test_fixtures import make_reset_event
    reset_event = make_reset_event("k06_a_reset", sequence_number=2)
    reset_input = unit_input(engine, reset_event, {}, kind="reset",
                             runtime_instance_id="rti_k06_a",
                             state_version_after=5)
    assert engine.decide(reset_input) is None
    assert engine.state.instance_records("rti_k06_a") == 0
    # Экземпляр B: история сохранена (9) → v=11 даёт TRUE
    input_b_2 = unit_input(
        engine, make_bar_event("k06_b_0002", sequence_number=2),
        {"counter": {"count": 11, "linear_value": 11.0}},
        runtime_instance_id="rti_k06_b")
    result_b = engine.decide(input_b_2)
    trace = next(e for e in result_b.conditions_trace
                 if e.condition_id == "c_cross")
    assert trace.outcome == "TRUE"
    # Экземпляр A: после RESET история чиста → v=11 даёт FALSE+PRIOR
    input_a_2 = unit_input(
        engine, make_bar_event("k06_a_0002", sequence_number=1,
                               stream_epoch=2),
        {"counter": {"count": 11, "linear_value": 11.0}},
        runtime_instance_id="rti_k06_a")
    result_a = engine.decide(input_a_2)
    trace = next(e for e in result_a.conditions_trace
                 if e.condition_id == "c_cross")
    assert trace.outcome == "FALSE"
    assert trace.reason == "CONDITION_PRIOR_STATE_MISSING"


def test_K07_mass_replay_bitwise_identical():
    """K-07: 1000-событийный прогон + полный повтор → journal digest
    совпадает побитово (воспроизводимость массовая, P-26)."""
    env_a = build_e2e()
    env_b = build_e2e()
    bars = canonical_bars(count=500)
    env_a.bar_source.load_bars(bars)
    env_b.bar_source.load_bars(bars)
    batch_a = env_a.bar_source.events()
    batch_b = env_b.bar_source.events()
    assert len(batch_a) == 502   # SESSION_STARTED + 500 + SESSION_ENDED
    run_batch_through_engine(env_a, batch_a)
    run_batch_through_engine(env_b, batch_b)
    assert env_a.engine.journal.digest() == env_b.engine.journal.digest()
    assert (env_a.engine.journal.count()
            == env_b.engine.journal.count())
    assert env_a.engine.state.snapshot() == env_b.engine.state.snapshot()


def test_K08_group_order_deterministic_score():
    """K-08: словарь определений с другим порядком групп → score
    соответствует новому порядку детерминированно (порядок определения —
    источник детерминизма, P-9.2)."""
    scoring_a = [
        {"group_id": "g_order_a", "conditions": [
            {"condition_id": "c_count", "instance_id": "counter",
             "operator": "ge", "operand_param": "entry_count_min"}],
         "weight_param": "weight_a"},
        {"group_id": "g_order_b", "conditions": [
            {"condition_id": "c_const", "instance_id": "const_value",
             "operator": "gt", "operand_param": "entry_value_min"}],
         "weight_param": "weight_b"},
    ]
    scoring_b = [scoring_a[1], scoring_a[0]]
    params = dict(DEMO_PARAMS, weight_a=1.0, weight_b=3.0)
    k08_parameters = [
        {"name": "entry_count_min", "param_type": "float",
         "required": True, "description": "p"},
        {"name": "entry_value_min", "param_type": "float",
         "required": True, "description": "p"},
        {"name": "weight_a", "param_type": "float", "minimum": 0.0,
         "required": True, "description": "Вес группы A"},
        {"name": "weight_b", "param_type": "float", "minimum": 0.0,
         "required": True, "description": "Вес группы B"},
        {"name": "score_threshold", "param_type": "float",
         "required": True, "description": "p"},
    ]
    k08_blocks = [
        {"instance_id": "counter", "block_id": "test_linear_counter",
         "block_version": "1.0.0", "role": "entry_filter"},
        {"instance_id": "const_value", "block_id": "test_const_output",
         "block_version": "1.0.0", "role": "entry_confirmation"}]
    engine_a = build_engine(
        make_definition_mapping(strategy_id="h6_k08a",
                                entry_logic={"scoring_groups": scoring_a},
                                blocks=k08_blocks,
                                parameters=k08_parameters),
        params, scoring_threshold_param="score_threshold")
    engine_b = build_engine(
        make_definition_mapping(strategy_id="h6_k08b",
                                entry_logic={"scoring_groups": scoring_b},
                                blocks=k08_blocks,
                                parameters=k08_parameters),
        params, scoring_threshold_param="score_threshold")
    event = make_bar_event("k08_bar_0001", sequence_number=1)
    result_a = engine_a.decide(unit_input(engine_a, event, DEMO_OUTPUTS))
    result_b = engine_b.decide(unit_input(engine_b, event, DEMO_OUTPUTS))
    # score = 1*1 + 3*1 = 4.0 в обоих порядках (конъюнкции одинаковы)
    assert result_a.score == pytest.approx(4.0)
    assert result_b.score == pytest.approx(4.0)
    trace_a = [e.condition_id for e in result_a.conditions_trace]
    trace_b = [e.condition_id for e in result_b.conditions_trace]
    assert trace_a == ["c_count", "c_const"]
    assert trace_b == ["c_const", "c_count"]
    assert result_a.decision == result_b.decision == "ENTRY_CANDIDATE"
