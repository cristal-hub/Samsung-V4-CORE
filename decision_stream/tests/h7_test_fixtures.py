# decision_stream/tests/h7_test_fixtures.py
# SAMSUNG V4 — STAGE H.7.0. Тестовые фабрики Decision Stream Reader.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Fixture-политика (наследуется от H.6, [ПРИНЯТО]): движки собираются
# ТОЛЬКО принятой фабрикой H.6 (h6_test_fixtures) на fixture-блоках
# каталога H.3; Reader потребляет результаты через публичный API;
# никакой торговой логики; decision_stream не изменяется.

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, Mapping, Optional

import decision_stream as ds

import h6_test_fixtures as h6f

RUNTIME_INSTANCE_A = "rti_h7_unit_a"
RUNTIME_INSTANCE_B = "rti_h7_unit_b"

DEMO_BLOCK_OUTPUTS: Dict[str, Dict[str, Any]] = {
    "const_value": {"value": 5.0},
    "counter": {"count": 3.0, "linear_value": 3.0},
    "price_delta": {"delta": 0.5},
}


def make_env(*, definition_mapping: Optional[Mapping[str, Any]] = None,
             params: Optional[Mapping[str, Any]] = None,
             cadence_mode: Optional[str] = None,
             runtime_instance_id: str = RUNTIME_INSTANCE_A,
             instrument_id: str = h6f.INSTRUMENT_ID_A,
             execution_run_id: str = h6f.EXECUTION_RUN_A,
             extra_bindings: Optional[Mapping[str, Any]] = None) -> \
        SimpleNamespace:
    """Движок H.6 (принятая фабрика) + привязка владельца + Reader."""
    engine = h6f.build_engine(
        definition_mapping or h6f.make_definition_mapping(), params,
        cadence_mode=cadence_mode)
    instance = h6f.instance_for(
        engine, runtime_instance_id=runtime_instance_id,
        instrument_id=instrument_id, execution_run_id=execution_run_id)
    bindings: Dict[str, Any] = {runtime_instance_id: instance}
    if extra_bindings:
        bindings.update(extra_bindings)
    reader = ds.DecisionStreamReader(bindings=bindings)
    return SimpleNamespace(
        engine=engine, instance=instance, reader=reader,
        runtime_instance_id=runtime_instance_id,
        instrument_id=instrument_id,
        execution_run_id=execution_run_id,
        definition_mapping=definition_mapping
        or h6f.make_definition_mapping())


def make_binding_for(engine, *, runtime_instance_id: str,
                     instrument_id: str = h6f.INSTRUMENT_ID_A,
                     execution_run_id: str = h6f.EXECUTION_RUN_A):
    """InstanceBinding, согласованный с identity движка (P-17)."""
    return ds.InstanceBinding(
        runtime_instance_id=runtime_instance_id,
        instrument_id=instrument_id,
        execution_run_id=execution_run_id)


def feed(env, event, *, block_outputs: Optional[Mapping[str, Any]] = None,
         state_version_after: int = 1, kind: str = "event",
         decide: bool = True) -> SimpleNamespace:
    """Канонический INLINE-такт: decide() (владелец) → consume().

    Возвращает namespace с decision_input/result/items/error."""
    decision_input = h6f.unit_input(
        env.engine, event, dict(block_outputs or DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id,
        state_version_after=state_version_after, kind=kind)
    result = None
    decide_error = None
    if decide:
        try:
            result = env.engine.decide(decision_input)
        except Exception as exc:   # владелец фиксирует ошибку decide()
            decide_error = exc
    items = env.reader.consume(
        event=event, outcome=decision_input.outcome, result=result,
        engine=env.engine, decide_error=decide_error)
    return SimpleNamespace(decision_input=decision_input, result=result,
                           items=items, decide_error=decide_error)


def feed_raw(env, event, outcome, result, *, engine=None, decide_error=None):
    """consume() с явно переданными объектами (для искусственных
    сценариев: старая эпоха, DECISION_ERROR и т.п.)."""
    return env.reader.consume(
        event=event, outcome=outcome,
        result=result, engine=engine or env.engine,
        decide_error=decide_error)


def journal_kinds(reader) -> list:
    return [record["kind"] for record in reader.journal.all_records()]


def stream_types(items) -> list:
    return [type(item).__name__ for item in items]


def identity_of_record(record) -> Dict[str, Any]:
    """Identity-содержимое записи журнала Reader'а (payload DC-элемента
    без поля source — источник не влияет на identity)."""
    payload = dict(record["payload"])
    payload.pop("source", None)
    return payload


def build_error_result(env, event, *, state_version_after: int = 1):
    """Валидный DECISION_ERROR DecisionResult через ПУБЛИЧНУЮ фабрику
    H.6 (V-12=A: обычный результат Decision Engine; автоматической
    приостановки нет)."""
    from decision_engine import (
        DecisionReason, EntryDecisionPart, EntryPartStatus,
        ExitDecisionPart, ExitPartStatus, build_decision_result,
    )
    not_evaluated = DecisionReason(code="NOT_EVALUATED")
    return build_decision_result(
        decision="DECISION_ERROR",
        reasons=(DecisionReason(code="DECISION_INTERNAL_ERROR"),),
        entry_part=EntryDecisionPart(
            status=EntryPartStatus.NOT_EVALUATED.value,
            reasons=(not_evaluated,)),
        exit_part=ExitDecisionPart(
            status=ExitPartStatus.NOT_EVALUATED.value,
            reasons=(not_evaluated,)),
        score=None, threshold=None, conditions_trace=(),
        runtime_instance_id=env.runtime_instance_id,
        execution_run_id=env.execution_run_id,
        instrument_id=env.instrument_id,
        event_id=event.event_id,
        event_type=event.event_type.value,
        sequence_number=event.sequence_number,
        stream_epoch=event.stream_epoch,
        state_version_after=state_version_after,
        decision_config_sha256=env.engine.decision_config_sha256,
    )


def rebuild_result(payload) -> Any:
    """Реконструкция DecisionResult из as_dict() ЧЕРЕЗ ПУБЛИЧНУЮ
    фабрику H.6 (build_decision_result пересчитывает decision_sha256 —
    канонический payload идентичен)."""
    from decision_engine import (
        ConditionTraceEntry, DecisionReason, EntryDecisionPart,
        ExitDecisionPart, FiredRule, build_decision_result,
    )

    def reasons_of(items):
        return tuple(DecisionReason.from_mapping(item) for item in items)

    fired_rules = tuple(FiredRule(**dict(item))
                        for item in payload["exit_part"]["fired_rules"])
    primary_rule = None
    if payload["exit_part"]["primary_rule"] is not None:
        primary_rule = FiredRule(
            **dict(payload["exit_part"]["primary_rule"]))
    entry_part = EntryDecisionPart(
        status=payload["entry_part"]["status"],
        reasons=reasons_of(payload["entry_part"]["reasons"]))
    exit_part = ExitDecisionPart(
        status=payload["exit_part"]["status"],
        reasons=reasons_of(payload["exit_part"]["reasons"]),
        fired_rules=fired_rules, primary_rule=primary_rule)
    trace = tuple(ConditionTraceEntry(**dict(item))
                  for item in payload["conditions_trace"])
    result = build_decision_result(
        decision=payload["decision"],
        reasons=reasons_of(payload["reasons"]),
        entry_part=entry_part, exit_part=exit_part,
        score=payload["score"], threshold=payload["threshold"],
        conditions_trace=trace,
        runtime_instance_id=payload["runtime_instance_id"],
        execution_run_id=payload["execution_run_id"],
        instrument_id=payload["instrument_id"],
        event_id=payload["event_id"],
        event_type=payload["event_type"],
        sequence_number=payload["sequence_number"],
        stream_epoch=payload["stream_epoch"],
        state_version_after=payload["state_version_after"],
        decision_config_sha256=payload["decision_config_sha256"],
    )
    assert result.decision_sha256 == payload["decision_sha256"]
    return result


def make_two_instance_env(demo_definition_mapping=None):
    """Среда с ДВУМЯ экземплярами одного движка H.6 и одним Reader'ом
    (группа D — изоляция RESET/приостановки по runtime_instance_id).

    Экземпляры A (sber/run_h6_a) и B (gazp/run_h6_b) — FakeInstance
    принятой фабрики H.6, согласованные с identity движка (P-17);
    привязки владельца переданы Reader'у ЯВНО (ТЗ §5)."""
    engine = h6f.build_engine(
        demo_definition_mapping or h6f.make_definition_mapping())
    inst_a = h6f.instance_for(
        engine, runtime_instance_id=RUNTIME_INSTANCE_A,
        instrument_id=h6f.INSTRUMENT_ID_A,
        execution_run_id=h6f.EXECUTION_RUN_A)
    inst_b = h6f.instance_for(
        engine, runtime_instance_id=RUNTIME_INSTANCE_B,
        instrument_id=h6f.INSTRUMENT_ID_B,
        execution_run_id=h6f.EXECUTION_RUN_B)
    reader = ds.DecisionStreamReader(
        bindings={RUNTIME_INSTANCE_A: inst_a, RUNTIME_INSTANCE_B: inst_b})
    return SimpleNamespace(
        engine=engine, inst_a=inst_a, inst_b=inst_b, reader=reader,
        runtime_instance_id=RUNTIME_INSTANCE_A,
        runtime_instance_id_a=RUNTIME_INSTANCE_A,
        runtime_instance_id_b=RUNTIME_INSTANCE_B,
        instrument_id_a=h6f.INSTRUMENT_ID_A,
        instrument_id_b=h6f.INSTRUMENT_ID_B,
        execution_run_id_a=h6f.EXECUTION_RUN_A,
        execution_run_id_b=h6f.EXECUTION_RUN_B,
        definition_mapping=demo_definition_mapping
        or h6f.make_definition_mapping())


def feed_instance(env, instance, event, *, kind: str = "event",
                  state_version_after: int = 1) -> SimpleNamespace:
    """Канонический INLINE-такт для заданного экземпляра двухэкземплярной
    среды: decide() (владелец) → consume()."""
    block_outputs = dict(DEMO_BLOCK_OUTPUTS)
    decision_input = h6f.unit_input(
        env.engine, event, block_outputs, instance=instance,
        state_version_after=state_version_after, kind=kind)
    result = None
    decide_error = None
    try:
        result = env.engine.decide(decision_input)
    except Exception as exc:   # владелец фиксирует ошибку decide()
        decide_error = exc
    items = env.reader.consume(
        event=event, outcome=decision_input.outcome, result=result,
        engine=env.engine, decide_error=decide_error)
    return SimpleNamespace(decision_input=decision_input, result=result,
                           items=items, decide_error=decide_error)


def append_corrupted_record(journal, record: Mapping[str, Any]) -> None:
    """Повреждённая запись в журнал ЧЕРЕЗ ПУБЛИЧНЫЙ append()
    DecisionJournal (никаких приватных полей)."""
    journal.append(record)


def corrupted_decision_record(env, event, *, field: str = "event_id",
                              value: Any = "evt_corrupted") -> Dict[str, Any]:
    """Валидная по структуре запись с РАСХОЖДЕНИЕМ одного поля
    (повреждённая запись; проверка согласованности Reader'а)."""
    result = build_error_result(env, event).as_dict()
    record = {
        "kind": result["decision"],
        "decision": result["decision"],
        "runtime_instance_id": env.runtime_instance_id,
        "event_id": result["event_id"],
        "event_type": result["event_type"],
        "sequence_number": result["sequence_number"],
        "stream_epoch": result["stream_epoch"],
        "state_version_after": result["state_version_after"],
        "result": result,
        "delivery_reason_code": None,
        "error": None,
    }
    if field == "result.decision_sha256":
        result["decision_sha256"] = value
    else:
        record[field] = value
    return record


def unhashable_decision_record(env, event) -> Dict[str, Any]:
    """Запись с не-хешируемым decision_sha256 (dict) — согласованные
    поля, но сборка элемента невозможна (общий дефект сборки —
    ReaderEvaluationError, изоляция одного элемента; TypeError при
    обращении к реестру выданного не является повреждением записи и
    не маскируется в StateError)."""
    record = corrupted_decision_record(env, event, field="__none__")
    result = dict(record["result"])
    result["decision_sha256"] = {"not": "a", "sha": True}
    record["result"] = result
    return record


def make_e2e_reader(e2e_env):
    """Reader с привязкой владельца к экземпляру E2E-среды H.6."""
    return ds.DecisionStreamReader(
        bindings={e2e_env.instance.runtime_instance_id: e2e_env.instance})


def run_glue_with_reader(e2e_env, batch, reader) -> SimpleNamespace:
    """Канонический glue-сценарий ТЗ §6 + Reader на точке передачи
    downstream (SAFETY_AND_STATE_MODEL.md §3, DOWNSTREAM_ARCHITECTURE.md
    §3). Все обращения — через публичные API H.5/H.6; lifecycle после
    RESET выполняет ВЛАДЕЛЕЦ (reinitialize + activate через принятый
    RuntimeLifecycleController H.5) — Reader lifecycle не выполняет."""
    result = e2e_env.loop.run(batch)
    pairs = e2e_env.adapter.align(batch, result)
    for event, outcome in pairs:
        if outcome.accepted:
            decision_input = e2e_env.adapter.build_input(
                instance=e2e_env.instance, event=event, outcome=outcome)
            decision = e2e_env.engine.decide(decision_input)
            reader.consume(event=event, outcome=outcome, result=decision,
                           engine=e2e_env.engine)
        elif outcome.kind == "reset":
            decision_input = e2e_env.adapter.build_input(
                instance=e2e_env.instance, event=event, outcome=outcome)
            decision = e2e_env.engine.decide(decision_input)
            reader.consume(event=event, outcome=outcome, result=decision,
                           engine=e2e_env.engine)
            # владелец: reinitialize() + activate() [ФАКТ H.5;
            # SAFETY_AND_STATE_MODEL.md §3 шаг 8]
            e2e_env.controller.reinitialize(e2e_env.instance)
            e2e_env.controller.activate(e2e_env.instance)
        else:
            e2e_env.engine.journal.append_delivery_failure(
                event, outcome,
                runtime_instance_id=outcome.runtime_instance_id)
            reader.consume(event=event, outcome=outcome, result=None,
                           engine=e2e_env.engine)
    return SimpleNamespace(result=result, pairs=pairs)
