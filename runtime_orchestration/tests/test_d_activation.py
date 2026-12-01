# runtime_orchestration/tests/test_d_activation.py
# SAMSUNG V4 — STAGE H.5. Группа D: Активация / RuntimeLifecycleController
# (ТЗ §11, сценарии 32-39; CORRECTION C-3/R-5).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства явной активации: activate() —
# ЕДИНСТВЕННОЕ место orchestration, где выполняется start();
# автоматической активации из сборщика НЕТ; недопустимые статусы
# отклоняются ПРИНЯТОЙ таблицей переходов H.3 (InvalidLifecycleTransition
# пробросом); отказ активации не оставляет «частично активированного»
# экземпляра; диспетчер исключает не-ACTIVE адресатов с фактическими
# статусами в сообщении (R-4).

import pytest

pytestmark = pytest.mark.infrastructure

from strategy_runtime.errors import InvalidLifecycleTransition
from strategy_runtime.lifecycle import LifecycleStatus
from strategy_runtime.manager import RuntimeManager

from runtime_orchestration import (
    ActivationResult,
    DispatchError,
    EventDispatcher,
    RuntimeLifecycleController,
)

from h5_test_fixtures import (
    FIGI_A,
    PROFILE_ID,
    TICKER_A,
    build_passport_for,
    make_price_event,
    register_demo_artifacts,
)


def _assemble_explicit(assembler, execution_run_id="run_h5_d"):
    """Сборка по ЯВНОМУ пути (без зависимости от ActiveSelection)."""
    return assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id=execution_run_id)


def _build_active_pair(assembler, controller, definition_store,
                       profile_store, specification_registry,
                       executive_registry, manager, run_registry,
                       instruments, execution_run_id="run_h5_d"):
    """Один экземпляр, доведённый до ACTIVE (сборка + явная активация)."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler, execution_run_id)
    controller.activate(result.instance)
    return result


def test_scenario_32_activate_initialized_to_active(
        assembler, controller, definition_store, profile_store):
    """(32) activate() на INITIALIZED -> ACTIVE; ActivationResult
    (from='INITIALIZED', to='ACTIVE')."""
    register_demo_artifacts(definition_store, profile_store)
    result = assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                                strategy_id="h5_pipeline_demo",
                                profile_id=PROFILE_ID,
                                profile_version="1.0.0")
    instance = result.instance
    assert instance.lifecycle_status.value == "INITIALIZED"
    activation = controller.activate(instance)
    assert isinstance(activation, ActivationResult)
    assert activation.runtime_instance_id == instance.runtime_instance_id
    assert activation.from_status == "INITIALIZED"
    assert activation.to_status == "ACTIVE"
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_scenario_33_assemble_does_not_activate(
        assembler, definition_store, profile_store):
    """(33) Экземпляр после assemble() НЕ активирован (INITIALIZED) —
    автоматической активации нет (CORRECTION C-3)."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler)
    assert result.instance.lifecycle_status.value == "INITIALIZED"


def test_scenario_34_activate_created_rejected(
        definition_store, profile_store, specification_registry,
        executive_registry, manager, run_registry, instruments, controller):
    """(34) activate() на CREATED -> InvalidLifecycleTransition (проброс
    H.3); статус остался CREATED."""
    document, profile = register_demo_artifacts(definition_store,
                                                profile_store)
    passport = build_passport_for(document, specification_registry)
    created = manager.create_instance(
        definition=document, profile=profile, passport=passport,
        specification_registry=specification_registry,
        executive_registry=executive_registry,
        instrument_id="sber", execution_run_id="run_h5_created")
    assert created.lifecycle_status is LifecycleStatus.CREATED
    with pytest.raises(InvalidLifecycleTransition):
        controller.activate(created)
    assert created.lifecycle_status is LifecycleStatus.CREATED


def test_scenario_35_reactivation_of_active_rejected(
        assembler, controller, definition_store, profile_store):
    """(35) Повторная активация ACTIVE-экземпляра ->
    InvalidLifecycleTransition."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler)
    controller.activate(result.instance)
    with pytest.raises(InvalidLifecycleTransition):
        controller.activate(result.instance)
    assert result.instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_scenario_36_activate_paused_rejected(
        assembler, controller, definition_store, profile_store):
    """(36) activate() на PAUSED -> InvalidLifecycleTransition
    (resume() — отдельный принятый переход H.3, контроллер его не
    подменяет)."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler)
    instance = result.instance
    controller.activate(instance)
    instance.pause()
    assert instance.lifecycle_status is LifecycleStatus.PAUSED
    with pytest.raises(InvalidLifecycleTransition):
        controller.activate(instance)
    assert instance.lifecycle_status is LifecycleStatus.PAUSED


def test_scenario_37_failed_activation_no_partial_state(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(37) Неудачная активация не оставляет «частично активированного»
    экземпляра: статус и состояние до/после отказа идентичны
    (атомарность переходов H.3; повторная активация ACTIVE отклоняется,
    состояние не меняется)."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler, "run_h5_partial")
    instance = result.instance
    controller.activate(instance)
    from h5_test_fixtures import make_price_event
    instance.process_event(make_price_event(
        "evt-partial-1", "sber", "run_h5_partial", 1,
        "2026-11-30T10:00:00Z"))
    before_status = instance.lifecycle_status
    before_state = instance.state_sha256()
    before_version = instance.state_version
    with pytest.raises(InvalidLifecycleTransition):
        controller.activate(instance)
    assert instance.lifecycle_status is before_status
    assert instance.state_sha256() == before_state
    assert instance.state_version == before_version


def test_scenario_38_event_to_initialized_target_rejected(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(38) Событие, адресованное экземпляру в INITIALIZED
    (совпадение instrument/run): диспетчер исключает не-ACTIVE адресатов
    -> DispatchError; сообщение содержит фактический статус
    'INITIALIZED' (R-4); состояние экземпляра не изменилось."""
    register_demo_artifacts(definition_store, profile_store)
    result = _assemble_explicit(assembler, "run_h5_init")
    instance = result.instance
    assert instance.lifecycle_status.value == "INITIALIZED"
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    event = make_price_event("evt-init-1", "sber", "run_h5_init", 1,
                             "2026-11-30T10:00:00Z")
    before_state = instance.state_sha256()
    with pytest.raises(DispatchError) as failure:
        dispatcher.dispatch(event)
    assert failure.value.reason == "NO_ACTIVE_TARGET"
    assert "INITIALIZED" in str(failure.value)
    assert event.event_id in str(failure.value)
    assert instance.state_sha256() == before_state
    assert instance.lifecycle_status.value == "INITIALIZED"


def test_scenario_39_full_chain_status_checkpoints(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(39) Полная цепочка SELECTED -> BUILT -> INITIALIZED -> ACTIVE ->
    EVENT PROCESSING: один сквозной сценарий фиксирует статусы после
    каждого шага (ТЗ §7)."""
    register_demo_artifacts(definition_store, profile_store)
    # SELECTED/BUILT — логические шаги разрешения выбора и
    # create_instance (H.3, CREATED); наблюдаемая точка входа —
    # возврат сборщика.
    result = _assemble_explicit(assembler, "run_h5_chain")
    instance = result.instance
    # INITIALIZED — после сборки (шаг 9 §6.4).
    assert instance.lifecycle_status is LifecycleStatus.INITIALIZED
    # ACTIVE — после ЯВНОЙ активации (§7, RuntimeLifecycleController).
    controller.activate(instance)
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    # EVENT PROCESSING — событие принято ровно в ACTIVE.
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    event = make_price_event("evt-chain-1", "sber", "run_h5_chain", 1,
                             "2026-11-30T10:00:00Z")
    outcomes = dispatcher.dispatch(event)
    assert outcomes[0].accepted is True
    assert outcomes[0].reason_code == "OK"
    assert outcomes[0].state_version_after == 2
    assert instance.state_payload()["events_processed"] == 1
