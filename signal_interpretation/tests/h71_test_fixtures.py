# signal_interpretation/tests/h71_test_fixtures.py
# SAMSUNG V4 — STAGE H.7.1. Тестовые фабрики Signal Interpreter.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Fixture-политика (наследуется от H.6/H.7.0, [ПРИНЯТО]): движки
# собираются ТОЛЬКО принятой фабрикой H.6 (h6_test_fixtures) на
# fixture-блоках каталога H.3; DC-1/DC-2 поступают ТОЛЬКО через
# публичный API Reader'а H.7.0 (decision_stream); Interpreter
# потребляет готовые DC-1 (ТЗ H.7.1 §3: интерфейс работает с DC-1, а
# не добывает исходные решения); никакой торговой логики;
# signal_interpretation не изменяется.

from __future__ import annotations

import hashlib

from types import SimpleNamespace
from typing import Any, Dict, Mapping, Optional

import decision_stream as ds
import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f

# --- exit-среда (прецедент группы F H.6: exit-правила по принятому
# --- контракту H.2 ссылаются ТОЛЬКО на блоки семейства
# --- position_management_exit [ФАКТ validate_references]; начальный
# --- каталог подключается ТОЛЬКО на чтение объявлений) -----------------

EXIT_BLOCKS = (
    {"instance_id": "exit_stop", "block_id": "initial_stop",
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
EXIT_PARAMS = dict(h6f.DEMO_PARAMS)
EXIT_PARAMS.update({"exit_stop.stop_fraction": 0.02})

EXIT_BASE_OUTPUTS: Dict[str, Dict[str, Any]] = {
    "const_value": {"value": 5.0},
    "counter": {"count": 3, "linear_value": 7.0},
    "price_delta": {"delta": 0.5},
    "exit_stop": {"stop_level_decl": True},
}


def attach_interpreter(env) -> SimpleNamespace:
    """Signal Interpreter поверх существующей среды H.7.0 (DC-1 —
    только из Reader'а)."""
    interpreter = si.SignalInterpreter()
    return SimpleNamespace(
        **{key: value for key, value in vars(env).items()},
        interpreter=interpreter,
    )


def make_exit_env(*, runtime_instance_id: str = h7f.RUNTIME_INSTANCE_A) \
        -> SimpleNamespace:
    """Среда H.6 с exit-логикой на принятых exit-блоках каталога +
    Reader + Interpreter (EXIT_CANDIDATE/EXIT_REJECTED — прецедент
    группы F H.6)."""
    from h6_test_fixtures import build_specification_registry
    mapping = h6f.make_definition_mapping(
        strategy_id="h71_exit_group",
        blocks=ENTRY_BLOCKS + EXIT_BLOCKS,
        parameters=EXIT_PARAMETERS,
        entry_logic=None,
        exit_logic={"rules": [
            {"rule_id": "r_stop", "instance_id": "exit_stop",
             "priority": 10}]},
    )
    engine = h6f.build_engine(
        mapping, EXIT_PARAMS, scoring_threshold_param=None,
        specification_registry=build_specification_registry(
            with_initial_catalog=True))
    instance = h6f.instance_for(
        engine, runtime_instance_id=runtime_instance_id,
        instrument_id=h6f.INSTRUMENT_ID_A,
        execution_run_id=h6f.EXECUTION_RUN_A)
    reader = ds.DecisionStreamReader(
        bindings={runtime_instance_id: instance})
    env = SimpleNamespace(
        engine=engine, instance=instance, reader=reader,
        interpreter=si.SignalInterpreter(),
        runtime_instance_id=runtime_instance_id,
        instrument_id=h6f.INSTRUMENT_ID_A,
        execution_run_id=h6f.EXECUTION_RUN_A,
        definition_mapping=mapping,
    )
    return env


def feed_exit(env, event, *, fired: bool) -> SimpleNamespace:
    """Канонический INLINE-такт exit-среды: decide() (владелец) →
    consume() Reader'а → DC-1."""
    outputs = dict(EXIT_BASE_OUTPUTS)
    outputs["exit_stop"] = {"stop_level_decl": bool(fired)}
    decision_input = h6f.unit_input(
        env.engine, event, outputs,
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id)
    result = env.engine.decide(decision_input)
    items = env.reader.consume(event=event, outcome=decision_input.outcome,
                               result=result, engine=env.engine)
    return SimpleNamespace(decision_input=decision_input, result=result,
                           items=items)


def feed_error(env, event) -> SimpleNamespace:
    """INLINE-такт с валидным DECISION_ERROR DecisionResult (V-12=A:
    обычный результат Decision Engine через ПУБЛИЧНУЮ фабрику H.6)."""
    error_result = h7f.build_error_result(env, event)
    decision_input = h6f.unit_input(
        env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id)
    items = h7f.feed_raw(env, event, decision_input.outcome, error_result)
    return SimpleNamespace(decision_input=decision_input,
                           result=error_result, items=items)


def interpret(env, event, *, block_outputs: Optional[Mapping[str, Any]] =
              None, kind: str = "event", state_version_after: int = 1,
              processing_timestamp: Optional[str] = None):
    """Полный INLINE-такт: decide() → consume() → interpret().
    Возвращает namespace с result/items/dc1/signal."""
    fed = h7f.feed(env, event, block_outputs=block_outputs, kind=kind,
                   state_version_after=state_version_after)
    dc1 = fed.items[0] if fed.items else None
    signal = env.interpreter.interpret(
        dc1, processing_timestamp=processing_timestamp) if dc1 else None
    return SimpleNamespace(fed=fed, result=fed.result, items=fed.items,
                           dc1=dc1, signal=signal)


def make_reset_notice(env, *, stream_epoch_after: int,
                      trigger: str = ds.RESET_TRIGGER_EVENT,
                      event_id: Optional[str] = "evt_reset_src",
                      sequence_number: Optional[int] = 99,
                      state_version_after: Optional[int] = 1) -> ds.\
        ResetNotice:
    """DC-2 ResetNotice с identity прогона среды (прецедент значений
    DC-2 в тестах H.7.0; trigger='api' — event_id=None и
    sequence_number=None [ФАКТ decision_input.py:40])."""
    return ds.ResetNotice(
        runtime_instance_id=env.runtime_instance_id,
        trigger=trigger,
        stream_epoch_after=stream_epoch_after,
        state_version_after=state_version_after,
        event_id=event_id,
        sequence_number=sequence_number,
        execution_run_id=env.execution_run_id,
        instrument_id=env.instrument_id,
    )


def rebuild_dc1(base: ds.DecisionEvent, *, result_overrides:
                Optional[Mapping[str, Any]] = None,
                envelope_overrides: Optional[Mapping[str, Any]] = None) \
        -> ds.DecisionEvent:
    """Прямое конструирование DC-1 с модифицированным result
    (СТРУКТУРНО валидный объект: конверт согласован с result; семанти-
    чески противоречивые/повреждённые варианты — для fail-closed
    тестов Interpreter'а; DC-1 не проверяет вложенные части result —
    [ФАКТ events.py: перекрёстная сверка только верхнеуровневых
    полей])."""
    result = dict(base.result)
    result.update(dict(result_overrides or {}))
    fields = dict(base.as_dict())
    fields["result"] = result
    fields.update(dict(envelope_overrides or {}))
    fields["source"] = ds.SOURCE_INLINE
    return ds.DecisionEvent(**fields)


def with_unique_sha(base: ds.DecisionEvent, tag: str) -> ds.DecisionEvent:
    """DC-1 с синтетическим УНИКАЛЬНЫМ decision_sha256 (конверт и
    result согласованы; содержимое не меняется). Нужен, чтобы
    несколько структурно-валидных вариантов одного решения
    интерпретировались независимо без конфликта с реестром
    идемпотентности (DC-1 не пересчитывает sha H.6 — [ФАКТ]; формат
    hex64 сохраняется)."""
    digest = hashlib.sha256(f"h71_negative:{tag}".encode("utf-8")).\
        hexdigest()
    return rebuild_dc1(
        base,
        result_overrides={"decision_sha256": digest},
        envelope_overrides={"decision_sha256": digest},
    )


def journal_kinds(interpreter) -> list:
    return [record["kind"]
            for record in interpreter.journal.all_records()]


def signal_kinds(interpreter) -> list:
    return [record["payload"]["signal_kind"]
            for record in interpreter.journal.all_records()
            if record["kind"] == "signal"]
