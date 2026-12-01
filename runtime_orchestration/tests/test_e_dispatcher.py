# runtime_orchestration/tests/test_e_dispatcher.py
# SAMSUNG V4 — STAGE H.5. Группа E: EventDispatcher (ТЗ §11, сценарии
# 40-46; CORRECTION C-3/T-2, R-4/R-6).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства маршрутизации: гейт ACTIVE,.DispatchOutcome
# со значениями ТОЛЬКО из EventProcessingResult (R-6), отказы доставки
# с машиночитаемой причиной (T-2), отсутствие broadcasting по прогонам,
# AmbiguousDispatchError при >1 ACTIVE-адресатах (конструирование через
# ПРИНЯТЫЙ API H.3 — RuntimeManager.create_instance; конфликт RunSpec
# сборщиком не маскируется), fail-closed конструирование диспетчера,
# сортированные targets_for/instance_ids.

import pytest

pytestmark = pytest.mark.infrastructure

from strategy_runtime.errors import DuplicateEvent
from strategy_runtime.manager import RuntimeManager

from runtime_orchestration import (
    AmbiguousDispatchError,
    DispatchError,
    EventDispatcher,
    OrchestrationStateError,
)

from h5_test_fixtures import (
    ALT_PROFILE_ID,
    FIGI_A,
    PROFILE_ID,
    TICKER_A,
    make_bar_event,
    make_price_event,
    register_alt_artifacts,
    register_demo_artifacts,
)

INSTRUMENT = "sber"


def _activate(assembler, controller, execution_run_id,
              definition_store, profile_store):
    """Сборка + ЯВНАЯ активация основного fixture-состава."""
    register_demo_artifacts(definition_store, profile_store)
    result = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id=execution_run_id)
    controller.activate(result.instance)
    return result


def test_scenario_40_single_active_target_outcome_fields(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(40) Доставка к единственному ACTIVE-адресату;
    outcome.accepted == True; reason_code == 'OK';
    state_version_after == 2 (после первого события); kind == 'event';
    stream_epoch_after == текущий поток; runtime_instance_id адресата."""
    result = _activate(assembler, controller, "run_h5_e40",
                       definition_store, profile_store)
    instance = result.instance
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    event = make_price_event("evt-e40-1", INSTRUMENT, "run_h5_e40", 1,
                             "2026-11-30T10:00:00Z")
    outcomes = dispatcher.dispatch(event)
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.accepted is True
    assert outcome.reason_code == "OK"
    assert outcome.kind == "event"
    assert outcome.state_version_after == 2
    assert outcome.stream_epoch_after == 1
    assert outcome.runtime_instance_id == instance.runtime_instance_id
    assert outcome.error is None


def test_scenario_41_unresolved_target_explicit_rejection(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(41) Неразрешённый адресат (чужой instrument/run) -> DispatchError
    с event_id в сообщении; событие не потеряно молча."""
    result = _activate(assembler, controller, "run_h5_e41",
                       definition_store, profile_store)
    instance = result.instance
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    foreign = make_price_event("evt-e41-f", "gazp", "run_h5_e41", 1,
                               "2026-11-30T10:00:00Z")
    with pytest.raises(DispatchError) as unknown_instrument:
        dispatcher.dispatch(foreign)
    assert foreign.event_id in str(unknown_instrument.value)
    assert unknown_instrument.value.reason == "NO_INSTANCE_FOR_KEY"
    foreign_run = make_price_event("evt-e41-r", INSTRUMENT,
                                   "run_h5_other", 1,
                                   "2026-11-30T10:00:00Z")
    with pytest.raises(DispatchError) as unknown_run:
        dispatcher.dispatch(foreign_run)
    assert foreign_run.event_id in str(unknown_run.value)
    assert unknown_run.value.reason == "NO_INSTANCE_FOR_KEY"


def test_scenario_42_no_broadcasting_across_runs(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(42) События run_a не доставляются экземпляру run_b и наоборот
    (по одному вызову dispatch на каждое событие — «диспетчер не
    broadcasting»)."""
    result_a = _activate(assembler, controller, "run_h5_e42a",
                         definition_store, profile_store)
    result_b = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_e42b")
    controller.activate(result_b.instance)
    dispatcher = EventDispatcher(
        instances={
            result_a.instance.runtime_instance_id: result_a.instance,
            result_b.instance.runtime_instance_id: result_b.instance,
        },
        run_registry=run_registry)
    event_a = make_price_event("evt-e42-a", INSTRUMENT, "run_h5_e42a", 1,
                               "2026-11-30T10:00:00Z")
    event_b = make_price_event("evt-e42-b", INSTRUMENT, "run_h5_e42b", 1,
                               "2026-11-30T10:00:00Z")
    outcome_a = dispatcher.dispatch(event_a)[0]
    outcome_b = dispatcher.dispatch(event_b)[0]
    assert outcome_a.runtime_instance_id == \
        result_a.instance.runtime_instance_id
    assert outcome_b.runtime_instance_id == \
        result_b.instance.runtime_instance_id
    assert outcome_a.accepted and outcome_b.accepted
    assert result_a.instance.state_payload()["events_processed"] == 1
    assert result_b.instance.state_payload()["events_processed"] == 1
    # Событие run_b не адресуется экземпляру run_a: у ключа
    # (sber, run_h5_e42b) РОВНО ОДИН адресат — run_b.
    assert dispatcher.targets_for(event_a) == \
        (result_a.instance.runtime_instance_id,)
    assert dispatcher.targets_for(event_b) == \
        (result_b.instance.runtime_instance_id,)


def test_scenario_43_ambiguous_dispatch_two_definitions(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(43) Два экземпляра с одинаковым (instrument, run) и РАЗНЫМИ
    definition/profile (легально по H.3) -> AmbiguousDispatchError при
    dispatch. Сборка второго definition под тот же прогон НЕ маскируется:
    RunIdentityError (CORRECTION C-7); конфликт конструируется через
    ПРИНЯТЫЙ API H.3 create_instance — тест доказывает отказ доставки."""
    result_a = _activate(assembler, controller, "run_h5_e43",
                         definition_store, profile_store)
    register_alt_artifacts(definition_store, profile_store)
    # Сборка под тот же прогон другого состава артефактов — отказ
    # (подмешивание запрещено, ТЗ §6.3.2). Порядок шагов 7-8 ТЗ §6.4:
    # экземпляр alt-состава уже создан H.3 (CREATED), регистрация
    # RunSpec отклонена — сборка прервана, экземпляр инертен.
    from runtime_orchestration import RunIdentityError
    with pytest.raises(RunIdentityError):
        assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_alt",
            profile_id=ALT_PROFILE_ID, profile_version="1.0.0",
            execution_run_id="run_h5_e43")
    alt_instance = next(
        instance for instance in
        manager.find(execution_run_id="run_h5_e43",
                     instrument_id=INSTRUMENT)
        if instance.strategy_id == "h5_pipeline_alt")
    assert alt_instance.lifecycle_status.value == "CREATED"
    # Легальный путь владельца (ПРИНЯТЫЙ API H.3): тот же (instrument,
    # run), другой definition/profile — четырёхсоставный ключ уникален;
    # явная инициализация + ЯВНАЯ активация.
    alt_instance.initialize()
    controller.activate(alt_instance)
    dispatcher = EventDispatcher(
        instances={
            result_a.instance.runtime_instance_id: result_a.instance,
            alt_instance.runtime_instance_id: alt_instance,
        },
        run_registry=run_registry)
    event = make_price_event("evt-e43-1", INSTRUMENT, "run_h5_e43", 1,
                             "2026-11-30T10:00:00Z")
    with pytest.raises(AmbiguousDispatchError) as ambiguous:
        dispatcher.dispatch(event)
    message = str(ambiguous.value)
    assert event.event_id in message
    assert result_a.instance.runtime_instance_id in message
    assert alt_instance.runtime_instance_id in message


def test_scenario_44_h3_rejection_outcome_and_unchanged_state(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(44) Отказ process_event (DuplicateEvent) -> DispatchOutcome
    (failed, reason_code=H3_REJECTED, error содержит класс H.3-ошибки);
    состояние экземпляра не изменилось."""
    result = _activate(assembler, controller, "run_h5_e44",
                       definition_store, profile_store)
    instance = result.instance
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    first = make_price_event("evt-e44-1", INSTRUMENT, "run_h5_e44", 1,
                             "2026-11-30T10:00:00Z")
    assert dispatcher.dispatch(first)[0].accepted is True
    before_state = instance.state_sha256()
    duplicate = make_price_event("evt-e44-1", INSTRUMENT, "run_h5_e44", 2,
                                 "2026-11-30T10:01:00Z")
    outcome = dispatcher.dispatch(duplicate)[0]
    assert outcome.accepted is False
    assert outcome.reason_code == "H3_REJECTED"
    assert outcome.runtime_instance_id == instance.runtime_instance_id
    assert "DuplicateEvent" in (outcome.error or "")
    assert outcome.state_version_after is None
    assert instance.state_sha256() == before_state


def test_scenario_45_dispatcher_construction_fail_closed(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(45) Конструирование диспетчера: ключ != runtime_instance_id или
    не-RuntimeInstance значение -> OrchestrationStateError."""
    result = _activate(assembler, controller, "run_h5_e45",
                       definition_store, profile_store)
    instance = result.instance
    with pytest.raises(OrchestrationStateError):
        EventDispatcher(
            instances={"wrong_key": instance}, run_registry=run_registry)
    with pytest.raises(OrchestrationStateError):
        EventDispatcher(instances={"not_an_instance": object()},
                        run_registry=run_registry)
    with pytest.raises(OrchestrationStateError):
        EventDispatcher(instances=[(instance.runtime_instance_id,
                                    instance)],
                        run_registry=run_registry)


def test_scenario_46_targets_for_sorted_and_active_gate(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(46) targets_for/instance_ids возвращают сортированные кортежи;
    гейт ACTIVE отражён в targets_for (не-ACTIVE не входят; RESET- и
    INITIALIZED-экземпляры адресуемыми не становятся — R-4)."""
    result_a = _activate(assembler, controller, "run_h5_e46",
                         definition_store, profile_store)
    # Второй экземпляр под тот же ключ (instrument, run) — ДРУГОЙ
    # definition/profile (легально по H.3, четырёхсоставный ключ);
    # остаётся INITIALIZED (не активируется).
    alt_document, alt_profile = register_alt_artifacts(
        definition_store, profile_store)
    from strategy_passports.builder import build_passport
    alt_created = manager.create_instance(
        definition=alt_document, profile=alt_profile,
        passport=build_passport(alt_document, specification_registry),
        specification_registry=specification_registry,
        executive_registry=executive_registry,
        instrument_id=INSTRUMENT, execution_run_id="run_h5_e46")
    alt_created.initialize()
    dispatcher = EventDispatcher(
        instances={
            result_a.instance.runtime_instance_id: result_a.instance,
            alt_created.runtime_instance_id: alt_created,
        },
        run_registry=run_registry)
    assert dispatcher.instance_ids() == tuple(sorted(
        dispatcher.instance_ids()))
    event = make_bar_event("evt-e46-1", INSTRUMENT, "run_h5_e46", 1,
                           "2026-11-30T10:00:00Z")
    # ACTIVE-гейт: РОВНО ОДИН адресат (INITIALIZED исключён) — иначе
    # неоднозначность.
    assert dispatcher.targets_for(event) == \
        (result_a.instance.runtime_instance_id,)
    dispatcher.dispatch(event)
    # RESET: RESET_REQUESTED (seq=2) переводит instance_a в RESET —
    # адресуемых не остаётся.
    from h5_test_fixtures import make_reset_event
    reset = make_reset_event("evt-e46-reset", INSTRUMENT, "run_h5_e46", 2,
                             "2026-11-30T10:01:00Z")
    outcome = dispatcher.dispatch(reset)[0]
    assert outcome.kind == "reset"
    assert result_a.instance.lifecycle_status.value == "RESET"
    assert dispatcher.targets_for(event) == ()
    with pytest.raises(DispatchError) as no_active:
        dispatcher.dispatch(make_bar_event(
            "evt-e46-2", INSTRUMENT, "run_h5_e46", 1,
            "2026-11-30T10:02:00Z", stream_epoch=2))
    assert no_active.value.reason == "NO_ACTIVE_TARGET"
    assert "RESET" in str(no_active.value)
    assert "INITIALIZED" in str(no_active.value)
