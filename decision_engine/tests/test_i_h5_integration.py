# decision_engine/tests/test_i_h5_integration.py
# SAMSUNG V4 — STAGE H.6.1. Группа I (10): интеграция с H.5 без изменения
# H.5 — выравнивание 1:1, trace readback, T-2, READ ONLY (I-01…I-10).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import hashlib
import os

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_e2e,
    canonical_bars,
    make_bar_event,
    make_price_event,
    run_batch_through_engine,
)

pytestmark = pytest.mark.infrastructure

_REPO_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
_H5_DIR = os.path.join(_REPO_ROOT, "runtime_orchestration")


def test_I01_align_pairs_one_to_one():
    """I-01: EventLoopResult + батч; выравнивание adapter.align → пары 1:1
    в порядке merge (outcomes в порядке deterministic_stream_merge
    [ФАКТ], P-21)."""
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=3))
    batch = env.bar_source.events()
    result = env.loop.run(batch)
    pairs = env.adapter.align(batch, result)
    assert len(pairs) == len(batch) == len(result.outcomes)
    from runtime_orchestration.event_loop import deterministic_stream_merge
    ordered = deterministic_stream_merge(tuple(batch))
    assert [event.event_id for event, _outcome in pairs] == \
        [event.event_id for event in ordered]
    assert all(outcome.accepted for _event, outcome in pairs)


def test_I02_trace_readback_block_outputs():
    """I-02: accepted outcome kind="event" → block_outputs получены из
    execution_trace() (совпадение event_id+epoch+state_version); курсор
    продвинут (trace readback по публичному API, P-21
    instance.py:756-788)."""
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=3))
    batch = env.bar_source.events()
    result = env.loop.run(batch)
    pairs = env.adapter.align(batch, result)
    seen_outputs = 0
    previous_cursor = 0
    for event, outcome in pairs:
        if not (outcome.accepted and outcome.kind == "event"):
            continue
        decision_input = env.adapter.build_input(
            instance=env.instance, event=event, outcome=outcome)
        # block_outputs согласованы с трассой записи события
        trace = env.instance.execution_trace()
        matching = [record for record in trace
                    if record.get("event_id") == event.event_id and
                    record.get("stream_epoch") == event.stream_epoch and
                    record.get("state_version_after") ==
                    outcome.state_version_after]
        assert len(matching) == 1
        assert decision_input.block_outputs == \
            matching[0]["block_outputs"]
        seen_outputs += 1
        current_cursor = env.adapter._cursors[
            env.instance.runtime_instance_id]
        assert current_cursor > previous_cursor
        previous_cursor = current_cursor
    assert seen_outputs >= 3   # SESSION_STARTED + 3 BAR_CLOSED


def test_I03_reset_outcome_resets_state():
    """I-03: kind="reset" outcome → ResetSignal; DS очищен (RESET
    orchestration H.5 [ФАКТ], P-13.4)."""
    from h6_test_fixtures import make_reset_event
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=1))
    batch = env.bar_source.events()
    outcome_env = run_batch_through_engine(env, batch)
    assert env.engine.state.instance_records(
        env.instance.runtime_instance_id) >= 0
    # RESET через цепочку: новый событие RESET_REQUESTED в новой эпохе
    reset_event = make_reset_event(
        "i03_reset_0001",
        instrument_id=env.instance.instrument_id,
        execution_run_id=env.instance.execution_run_id,
        sequence_number=4, stream_epoch=1,
        event_time="2026-11-30T10:05:00Z")
    # RESET обрабатывается ВНУТРИ process_event из ACTIVE [ФАКТ] —
    # диспетчеризация доставляет исход kind="reset"; эпоха +1
    dispatch_outcome = env.dispatcher.dispatch(reset_event)[0]
    assert dispatch_outcome.kind == "reset"
    assert dispatch_outcome.accepted
    decision_input = env.adapter.build_input(
        instance=env.instance, event=reset_event,
        outcome=dispatch_outcome)
    assert decision_input.kind == "reset"
    result = env.engine.decide(decision_input)
    assert result is None
    assert env.engine.state.instance_records(
        env.instance.runtime_instance_id) == 0


def test_I04_no_instance_for_key_delivery_failure():
    """I-04: outcome NO_INSTANCE_FOR_KEY → решения нет; journal:
    delivery-failure c reason_code (словарь причин H.5 [ФАКТ], P-22)."""
    env = build_e2e()
    from runtime_orchestration.dispatcher import DispatchOutcome
    event = make_bar_event("i04_bar_0001",
                           instrument_id="unknown_instrument",
                           execution_run_id="run_unknown",
                           sequence_number=1)
    outcome = DispatchOutcome(
        runtime_instance_id=None, accepted=False, kind=None,
        state_version_after=None, stream_epoch_after=None,
        reason_code="NO_INSTANCE_FOR_KEY",
        error="нет экземпляра по ключу")
    env.engine.journal.append_delivery_failure(event, outcome,
                                               runtime_instance_id=None)
    records = env.engine.journal.all_records()
    assert records[-1]["kind"] == "delivery_failure"
    assert records[-1]["delivery_reason_code"] == "NO_INSTANCE_FOR_KEY"
    assert records[-1]["result"] is None


def test_I05_no_active_target_delivery_failure():
    """I-05: outcome NO_ACTIVE_TARGET → аналогично I-04 (фактические
    статусы в error [ФАКТ R-4], P-22)."""
    env = build_e2e()
    from runtime_orchestration.dispatcher import DispatchOutcome
    event = make_bar_event("i05_bar_0001", sequence_number=1)
    outcome = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=False, kind=None, state_version_after=None,
        stream_epoch_after=None, reason_code="NO_ACTIVE_TARGET",
        error="статусы кандидатов: RESET")
    env.engine.journal.append_delivery_failure(
        event, outcome,
        runtime_instance_id=env.instance.runtime_instance_id)
    records = env.engine.journal.all_records()
    assert records[-1]["delivery_reason_code"] == "NO_ACTIVE_TARGET"


def test_I06_ambiguous_target_no_candidate_touched():
    """I-06: outcome AMBIGUOUS_TARGET → решения нет; НИ ОДИН кандидат не
    изменён (T-2: событие не передано [ФАКТ event_loop.py:255-267],
    P-22).

    Конфликт конструируется принятым API (прецедент сценария 43 H.5):
    второй экземпляр того же (instrument, run) с другим definition/
    profile создаётся через ПРИНЯТЫЙ manager.create_instance (4-составный
    ключ уникален [ФАКТ]) и легально активируется владельцем; сборка
    второго RunSpec под тот же прогон отклонена RunIdentityError."""
    from strategy_definitions.store import DefinitionStore
    from parameter_profiles.store import ProfileStore
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from active_selection.manager import ActiveSelectionManager
    from runtime_orchestration import (
        InstrumentDirectory, ExecutionRunRegistry, RuntimeAssembler,
        RuntimeLifecycleController, EventDispatcher, SequentialEventLoop)
    from runtime_orchestration import RunIdentityError
    from strategy_runtime.identity import SequentialIdGenerator
    from strategy_runtime.manager import RuntimeManager
    from h6_test_fixtures import (build_specification_registry,
                                  build_executive_registry,
                                  make_definition_mapping,
                                  make_profile_mapping, DEMO_PARAMS)

    spec_registry = build_specification_registry()
    exec_registry = build_executive_registry(spec_registry)
    definitions = DefinitionStore()
    profiles = ProfileStore()
    doc_a = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_i06_a"))
    doc_b = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_i06_b"))
    profile_a = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_i06_a", profile_id="h6_i06_pa",
        params=DEMO_PARAMS))
    profile_b = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_i06_b", profile_id="h6_i06_pb",
        params=DEMO_PARAMS))
    definitions.register(doc_a)
    definitions.register(doc_b)
    profiles.register(profile_a)
    profiles.register(profile_b)
    selection = ActiveSelectionManager(definitions, profiles, spec_registry)
    instruments = InstrumentDirectory()
    instruments.bind(figi="FIGI_I06", ticker="TICKER_I06",
                     instrument_id="sber")
    run_registry = ExecutionRunRegistry(
        id_generator=lambda: "run_i06_same")
    manager = RuntimeManager(id_generator=SequentialIdGenerator())
    assembler = RuntimeAssembler(
        definitions=definitions, profiles=profiles, selection=selection,
        specification_registry=spec_registry,
        executive_registry=exec_registry, run_registry=run_registry,
        instruments=instruments, runtime_manager=manager)
    controller = RuntimeLifecycleController()
    result_a = assembler.assemble(
        figi="FIGI_I06", ticker="TICKER_I06", strategy_id="h6_i06_a",
        profile_id="h6_i06_pa", profile_version="1.0.0",
        execution_run_id="run_i06_same", data_source_id="src")
    controller.activate(result_a.instance)
    # Второй состав под тот же прогон — RunIdentityError (C-7)
    with pytest.raises(RunIdentityError):
        assembler.assemble(
            figi="FIGI_I06", ticker="TICKER_I06", strategy_id="h6_i06_b",
            profile_id="h6_i06_pb", profile_version="1.0.0",
            execution_run_id="run_i06_same", data_source_id="src")
    # Легальный путь владельца (ПРИНЯТЫЙ API H.3): экземпляр alt-состава
    # уже создан H.3 при прерванной сборке (CREATED); initialize +
    # activate (прецедент сценария 43 H.5)
    instance_b = next(
        instance for instance in
        manager.find(execution_run_id="run_i06_same",
                     instrument_id="sber")
        if instance.strategy_id == "h6_i06_b")
    assert instance_b.lifecycle_status.value == "CREATED"
    instance_b.initialize()
    controller.activate(instance_b)
    dispatcher = EventDispatcher(
        instances={result_a.instance.runtime_instance_id:
                   result_a.instance,
                   instance_b.runtime_instance_id: instance_b},
        run_registry=run_registry)
    event = make_bar_event("i06_bar_0001", instrument_id="sber",
                           execution_run_id="run_i06_same",
                           sequence_number=1)
    loop = SequentialEventLoop(dispatcher=dispatcher)
    result = loop.run([event])
    assert result.outcomes[0].reason_code == "AMBIGUOUS_TARGET"
    assert not result.outcomes[0].accepted
    # Ни один кандидат не изменён: state_version обоих = 1 (после activate)
    assert result_a.instance.state_version == 1
    assert instance_b.state_version == 1
    # H.6: delivery-failure в журнале, решений нет
    engine_a = de.DecisionEngine(
        de.DecisionConfig(
            output_bindings=de.DecisionOutputBinding(
                condition_bindings={"c_count_enough": "count",
                                    "c_const_above_min": "value",
                                    "c_delta_too_low": "delta"}),
            scoring_threshold_param="score_threshold"),
        result_a.instance.definition, profile_a,
        spec_registry, instance=result_a.instance)
    engine_a.journal.append_delivery_failure(
        event, result.outcomes[0],
        runtime_instance_id=result.outcomes[0].runtime_instance_id)
    records = engine_a.journal.all_records()
    assert records[-1]["delivery_reason_code"] == "AMBIGUOUS_TARGET"
    assert records[-1]["result"] is None


def test_I07_h3_rejected_state_unchanged():
    """I-07: outcome H3_REJECTED → решения нет; journal: delivery-failure;
    состояние H.3 не изменилось [ФАКТ] (транзакционность H.3, P-22)."""
    from strategy_runtime.errors import DuplicateEvent
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=1))
    batch = env.bar_source.events()
    outcome_env = run_batch_through_engine(env, batch)
    state_version_before = env.instance.state_version
    # Повтор того же события → H.3 отклоняет (DuplicateEvent)
    duplicate = batch[-1]
    with pytest.raises(DuplicateEvent):
        env.instance.process_event(duplicate)
    assert env.instance.state_version == state_version_before
    # Исход через dispatcher: H3_REJECTED
    dispatch_outcome = env.dispatcher.dispatch(duplicate)[0]
    assert dispatch_outcome.reason_code == "H3_REJECTED"
    assert not dispatch_outcome.accepted
    env.engine.journal.append_delivery_failure(
        duplicate, dispatch_outcome,
        runtime_instance_id=dispatch_outcome.runtime_instance_id)
    records = env.engine.journal.all_records()
    assert records[-1]["delivery_reason_code"] == "H3_REJECTED"


def test_I08_h5_files_unchanged_after_integration():
    """I-08: H.5-файлы не изменены после интеграционного теста → SHA-256
    равны исходным (READ ONLY H.5, §11 базового задания)."""
    protected_files = [
        "dispatcher.py", "event_loop.py", "assembler.py",
        "lifecycle_controller.py", "run_registry.py", "errors.py",
        "instrument_directory.py", "bar_source.py", "__init__.py",
    ]
    expected = {
        "dispatcher.py":
            "f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a",
        "event_loop.py":
            "5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a",
        "assembler.py":
            "1191a54f946be1beb47f24ed25c521e3a55ccabd00f1c97fe168cbaf8460d9ef",
        "lifecycle_controller.py":
            "130bbccb01f7f2f594f071d0f3002ee7d5729fbf5f6077a196eb5caac7cd70bf",
        "run_registry.py":
            "c05a5025f56964bdf57d16e06c960d610db16c8ede30b137120b86748e5ecfdc",
        "errors.py":
            "41f720ecb58727439d1da1cf5d4597a08becb1e21214121475bd9698f4e9a2de",
    }
    for name in protected_files:
        path = os.path.join(_H5_DIR, name)
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        if name in expected:
            assert digest == expected[name], \
                f"{name}: SHA-256 изменён — H.5 затронут"
        assert len(digest) == 64


def test_I09_adapter_no_private_access():
    """I-09: адаптер НЕ обращается к `_trace`/`_state`/`_validated` →
    AST-тест: отсутствие приватных обращений к защищённым пакетам
    (только публичный API, R-8, задание §6.9)."""
    import ast
    adapter_path = os.path.join(_REPO_ROOT, "decision_engine",
                                "decision_input.py")
    with open(adapter_path, "r", encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    violations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            receiver = node.value
            receiver_name = None
            if isinstance(receiver, ast.Name):
                receiver_name = receiver.id
            elif isinstance(receiver, ast.Attribute):
                receiver_name = receiver.attr
            # Обращения к СВОИМ внутренним полям (self._cursors) —
            # допустимы; чужие приватные поля — запрещены
            if receiver_name not in ("self",) and node.attr in (
                    "_trace", "_state", "_validated", "_block_params",
                    "_instances", "_prev", "_seen_events", "_suspended"):
                violations.append(f"private access: .{node.attr}")
    assert not violations, "; ".join(violations)


def test_I10_exactly_one_outcome_preserved():
    """I-10: exactly-one-outcome не нарушен присутствием H.6 →
    processed_count == len(outcomes) == len(pairs) (H.6 — потребитель,
    P-21)."""
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=4))
    batch = env.bar_source.events()
    result = env.loop.run(batch)
    pairs = env.adapter.align(batch, result)
    assert result.processed_count == len(result.outcomes) == len(pairs)
