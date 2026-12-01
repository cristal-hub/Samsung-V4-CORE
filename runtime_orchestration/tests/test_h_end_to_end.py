# runtime_orchestration/tests/test_h_end_to_end.py
# SAMSUNG V4 — STAGE H.5. Группа H: сквозные прогоны (ТЗ §11, сценарии
# 63-64; CORRECTION R-1/R-3 — RESET-продолжение и RESET-политика
# snapshot/restore).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# 63 — ФАЗА 1: 2 инструмента x 2 прогона (сборка через явный путь и через
#      ActiveSelection), ЯВНАЯ активация, единый батч из bar-источников;
#      ФАЗА 2: RESET_REQUESTED экземпляра A + события новой эпохи в одном
#      батче; NO_ACTIVE_TARGET до reinitialize/activate; старая эпоха
#      после активации -> H3_REJECTED OutOfOrderEvent; append-only trace;
#      B не затронут сбросом A (P-5).
# 64 — Snapshot/restore: (a) штатное восстановление в подготовленные
#      копии (restore НЕ активирует; идентичные результаты после явной
#      активации); (b) RESET-негатив: snapshot статуса RESET не
#      восстанавливается; restore В RESET-экземпляр отклоняется;
#      после reinitialize() snapshot INITIALIZED восстанавливается.

import pytest

pytestmark = pytest.mark.infrastructure

from strategy_runtime.lifecycle import InvalidLifecycleTransition  # noqa: E402
from strategy_runtime.manager import RuntimeManager  # noqa: E402

from runtime_orchestration import (  # noqa: E402
    InMemoryBarSource,
    SequentialEventLoop,
    EventDispatcher,
)

from h5_test_fixtures import (  # noqa: E402
    CANONICAL_BARS,
    FIGI_A,
    FIGI_B,
    INSTRUMENT_ID_A,
    INSTRUMENT_ID_B,
    PROFILE_ID,
    TICKER_A,
    TICKER_B,
    build_passport_for,
    make_bar_event,
    make_price_event,
    make_reset_event,
    register_demo_artifacts,
)

BLOCK_INSTANCE_IDS = {"const_value", "counter", "price_delta"}


def _bar_source(instrument_id, execution_run_id):
    source = InMemoryBarSource(instrument_id=instrument_id,
                               execution_run_id=execution_run_id)
    source.load_bars(CANONICAL_BARS)
    return source


def _loop_for(instances, run_registry):
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance
                   for instance in instances},
        run_registry=run_registry)
    return SequentialEventLoop(dispatcher=dispatcher)


def test_scenario_63_end_to_end_with_reset_continuation(
        assembler, controller, definition_store, profile_store,
        specification_registry, selection, run_registry):
    """(63) Сквозной прогон с RESET-продолжением (CORRECTION R-1/R-3)."""
    # --- ФАЗА 1: сборка (явный путь + путь выбора), активация, батч ---
    register_demo_artifacts(definition_store, profile_store)
    result_a = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_e2e_a")
    assert result_a.selection is None
    # Путь выбора: INSTRUMENT-запись для gazp.
    selection.activate(strategy_id="h5_pipeline_demo",
                       strategy_version="1.0.0", profile_id=PROFILE_ID,
                       profile_version="1.0.0",
                       scope={"scope_type": "INSTRUMENT",
                              "figi": FIGI_B, "ticker": TICKER_B})
    result_b = assembler.assemble(figi=FIGI_B, ticker=TICKER_B,
                                  execution_run_id="run_h5_e2e_b")
    assert result_b.selection is not None
    assert result_b.selection.strategy_id == "h5_pipeline_demo"
    assert result_b.instrument_id == INSTRUMENT_ID_B
    controller.activate(result_a.instance)
    controller.activate(result_b.instance)
    assert result_a.instance.lifecycle_status.value == "ACTIVE"
    assert result_b.instance.lifecycle_status.value == "ACTIVE"

    batch_1 = list(_bar_source(INSTRUMENT_ID_A, "run_h5_e2e_a").events()) \
        + list(_bar_source(INSTRUMENT_ID_B, "run_h5_e2e_b").events())
    assert len(batch_1) == 14  # по M=7 событий на экземпляр
    loop = _loop_for([result_a.instance, result_b.instance], run_registry)
    phase_1 = loop.run(batch_1)
    assert phase_1.processed_count == 14
    assert phase_1.failed_count == 0
    for instance in (result_a.instance, result_b.instance):
        assert instance.lifecycle_status.value == "ACTIVE"
        assert instance.state_payload()["state_version"] == 1 + 7
        assert instance.state_payload()["events_processed"] == 7
        trace = instance.execution_trace()
        assert len(trace) == 7  # только event-записи; initialize журнал
        # не очищал (init-записей в журнале нет).
        assert all(record["kind"] == "event" for record in trace)
        first_outputs = set(trace[0]["block_outputs"])
        assert first_outputs == BLOCK_INSTANCE_IDS
    # У каждого экземпляра только его события (последовательности 1..7).
    for instance, instrument, run_id in (
            (result_a.instance, INSTRUMENT_ID_A, "run_h5_e2e_a"),
            (result_b.instance, INSTRUMENT_ID_B, "run_h5_e2e_b")):
        sequence_numbers = [record["sequence_number"]
                            for record in instance.execution_trace()]
        assert sequence_numbers == [1, 2, 3, 4, 5, 6, 7]
        assert all(record["event_id"].startswith("bar_closed")
                   or record["event_id"].startswith("session_")
                   for record in instance.execution_trace())
        assert instance.state_payload()["last_event"]["source"] is not None
        del instrument, run_id

    # --- ФАЗА 2: RESET_REQUESTED A + события новой эпохи в одном батче -
    instance_a = result_a.instance
    instance_b = result_b.instance
    trace_before_reset = instance_a.execution_trace()
    state_before_reset = instance_a.state_payload()
    reset_batch = [
        make_reset_event("evt-e2e-a-reset", INSTRUMENT_ID_A,
                         "run_h5_e2e_a", 8, "2026-11-30T10:07:00Z"),
        # Событие B после RESET_REQUESTED A (P-5: B продолжает).
        make_price_event("evt-e2e-b-8", INSTRUMENT_ID_B, "run_h5_e2e_b",
                         8, "2026-11-30T10:08:00Z"),
        # Событие НОВОЙ эпохи A (seq=1, epoch=2) в том же батче.
        make_bar_event("evt-e2e-a-new-1", INSTRUMENT_ID_A,
                       "run_h5_e2e_a", 1, "2026-11-30T10:08:00Z",
                       stream_epoch=2),
        make_price_event("evt-e2e-b-9", INSTRUMENT_ID_B, "run_h5_e2e_b",
                         9, "2026-11-30T10:09:00Z"),
    ]
    phase_2 = loop.run(reset_batch)
    # Порядок слияния: a-reset(10:07); (10:08: gazp b-8 < sber a-new-1);
    # b-9(10:09).
    reasons = [outcome.reason_code for outcome in phase_2.outcomes]
    assert reasons == ["OK", "OK", "NO_ACTIVE_TARGET", "OK"]
    reset_outcome = phase_2.outcomes[0]
    assert reset_outcome.kind == "reset"
    assert reset_outcome.accepted is True
    assert reset_outcome.state_version_after == \
        state_before_reset["state_version"] + 1
    assert reset_outcome.stream_epoch_after == \
        state_before_reset["event_stream_epoch"] + 1
    new_epoch_outcome = phase_2.outcomes[2]
    assert new_epoch_outcome.reason_code == "NO_ACTIVE_TARGET"
    assert "RESET" in new_epoch_outcome.error
    assert "evt-e2e-a-new-1" in new_epoch_outcome.error
    assert instance_a.lifecycle_status.value == "RESET"
    # Курсор нового потока: события новой эпохи не обработаны.
    state_after_reset = instance_a.state_payload()
    assert state_after_reset["events_processed"] == 0
    assert state_after_reset["last_event"] is None
    assert state_after_reset["event_stream_epoch"] == 2
    # (P-5) B продолжил обработку в том же батче без изменений семантики.
    assert instance_b.state_payload()["events_processed"] == 9
    assert instance_b.lifecycle_status.value == "ACTIVE"

    # --- ЯВНАЯ повторная инициализация (R-5); события до активации ------
    reinit = controller.reinitialize(instance_a)
    assert reinit.from_status == "RESET"
    assert reinit.to_status == "INITIALIZED"          # НЕ ACTIVE
    assert reinit.stream_epoch_after == 2             # epoch СОХРАНЁН
    assert reinit.state_version_after == \
        state_before_reset["state_version"] + 2
    early = loop.run([make_bar_event(
        "evt-e2e-a-new-1", INSTRUMENT_ID_A, "run_h5_e2e_a", 1,
        "2026-11-30T10:08:00Z", stream_epoch=2)])
    assert early.outcomes[0].reason_code == "NO_ACTIVE_TARGET"
    assert "INITIALIZED" in early.outcomes[0].error

    # --- ЯВНАЯ активация; новая эпоха принимается с seq=1 ---------------
    controller.activate(instance_a)
    final_batch = loop.run([
        # Событие СТАРОЙ эпохи (легальное по структуре) — слияние ставит
        # его раньше (10:06) -> H3_REJECTED OutOfOrderEvent (проверка №6).
        make_bar_event("evt-e2e-a-old", INSTRUMENT_ID_A, "run_h5_e2e_a",
                       9, "2026-11-30T10:06:00Z", stream_epoch=1),
        make_bar_event("evt-e2e-a-new-1", INSTRUMENT_ID_A,
                       "run_h5_e2e_a", 1, "2026-11-30T10:08:00Z",
                       stream_epoch=2),
        make_bar_event("evt-e2e-a-new-2", INSTRUMENT_ID_A,
                       "run_h5_e2e_a", 2, "2026-11-30T10:09:00Z",
                       stream_epoch=2),
    ])
    final_reasons = [outcome.reason_code
                     for outcome in final_batch.outcomes]
    assert final_reasons == ["H3_REJECTED", "OK", "OK"]
    assert "OutOfOrderEvent" in final_batch.outcomes[0].error
    assert final_batch.outcomes[1].kind == "event"
    # Итог A: (1+M) + 1 (reset) + 1 (reinit) + K.
    assert instance_a.state_payload()["state_version"] == (1 + 7) + 1 + 1 + 2
    assert instance_a.lifecycle_status.value == "ACTIVE"
    # trace append-only: запись reset (trigger="event") СРАЗУ после
    # истории фазы 1; история сохранена; журнал не очищался.
    trace_after = instance_a.execution_trace()
    assert trace_after[:len(trace_before_reset)] == trace_before_reset
    assert trace_after[len(trace_before_reset)]["kind"] == "reset"
    assert trace_after[len(trace_before_reset)]["trigger"] == "event"
    assert len(trace_after) == 7 + 1 + 2
    # Итог B не изменён фазой 2 (только его собственные события 8-9).
    assert instance_b.state_payload()["events_processed"] == 9
    assert instance_b.lifecycle_status.value == "ACTIVE"
    assert [record["kind"] for record in instance_b.execution_trace()] == \
        ["event"] * 9


def test_scenario_64_snapshot_restore_with_reset_policy(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, run_registry):
    """(64) Snapshot/restore с RESET-политикой (CORRECTION R-3)."""
    register_demo_artifacts(definition_store, profile_store)
    definition = definition_store.require("h5_pipeline_demo", "1.0.0")
    profile = profile_store.require("h5_pipeline_demo", PROFILE_ID, "1.0.0")

    def _prepare_copy(source_instance):
        """Заранее подготовленная копия: свежий manager (своя таблица
        identity-ключей), тот же runtime_instance_id/identity, статус
        INITIALIZED (CREATED -> initialize())."""
        manager = RuntimeManager()
        copy = manager.create_instance(
            definition=definition, profile=profile,
            passport=build_passport_for(definition, specification_registry),
            specification_registry=specification_registry,
            executive_registry=executive_registry,
            instrument_id=source_instance.instrument_id,
            execution_run_id=source_instance.execution_run_id,
            runtime_instance_id=source_instance.runtime_instance_id)
        copy.initialize()
        return copy, manager

    # --- (a) штатный snapshot/restore с явной активацией ----------------
    result_a = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_e2e_s_a")
    result_b = assembler.assemble(
        figi=FIGI_B, ticker=TICKER_B, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_e2e_s_b")
    controller.activate(result_a.instance)
    controller.activate(result_b.instance)
    snapshot_a = result_a.instance.snapshot()
    snapshot_b = result_b.instance.snapshot()
    copy_a, _manager_a = _prepare_copy(result_a.instance)
    copy_b, _manager_b = _prepare_copy(result_b.instance)
    assert copy_a.restore_snapshot(snapshot_a) == 1
    assert copy_b.restore_snapshot(snapshot_b) == 1
    # restore НЕ активирует (контракт H.3): статус остаётся INITIALIZED.
    assert copy_a.lifecycle_status.value == "INITIALIZED"
    assert copy_b.lifecycle_status.value == "INITIALIZED"
    # ЯВНАЯ активация копий и продолжение dispatch — идентичные
    # результаты (инвариант «восстановление для правильной пары»).
    controller.activate(copy_a)
    controller.activate(copy_b)
    assert copy_a.lifecycle_status.value == "ACTIVE"
    assert copy_b.lifecycle_status.value == "ACTIVE"
    batch = [
        make_price_event("evt-e2e-s-a1", INSTRUMENT_ID_A,
                         "run_h5_e2e_s_a", 1, "2026-11-30T10:00:00Z"),
        make_price_event("evt-e2e-s-b1", INSTRUMENT_ID_B,
                         "run_h5_e2e_s_b", 1, "2026-11-30T10:00:00Z"),
        make_bar_event("evt-e2e-s-a2", INSTRUMENT_ID_A,
                       "run_h5_e2e_s_a", 2, "2026-11-30T10:01:00Z"),
        make_bar_event("evt-e2e-s-b2", INSTRUMENT_ID_B,
                       "run_h5_e2e_s_b", 2, "2026-11-30T10:01:00Z"),
    ]
    originals_loop = _loop_for(
        [result_a.instance, result_b.instance], run_registry)
    originals_loop.run(batch)
    copies_loop = _loop_for([copy_a, copy_b], run_registry)
    copies_result = copies_loop.run(batch)
    assert copies_result.failed_count == 0
    for original, copy in ((result_a.instance, copy_a),
                           (result_b.instance, copy_b)):
        assert original.state_sha256() == copy.state_sha256()
        assert original.execution_trace() == copy.execution_trace()

    # --- (b) RESET-негатив ----------------------------------------------
    result_c = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_e2e_rst")
    instance_c = result_c.instance
    controller.activate(instance_c)
    reset_loop = _loop_for([instance_c], run_registry)
    reset_loop.run([
        make_price_event("evt-e2e-r-1", INSTRUMENT_ID_A,
                         "run_h5_e2e_rst", 1, "2026-11-30T10:00:00Z"),
        make_bar_event("evt-e2e-r-2", INSTRUMENT_ID_A,
                       "run_h5_e2e_rst", 2, "2026-11-30T10:01:00Z"),
        make_reset_event("evt-e2e-r-reset", INSTRUMENT_ID_A,
                         "run_h5_e2e_rst", 3, "2026-11-30T10:02:00Z"),
    ])
    assert instance_c.lifecycle_status.value == "RESET"
    snapshot_reset = instance_c.snapshot()
    assert snapshot_reset["lifecycle_status"] == "RESET"
    # Копия-цель в INITIALIZED: восстановление RESET-snapshot отклоняется
    # (RESET вне SNAPSHOT_STATUSES_RESTORE_ALLOWED).
    copy_d, _manager_d = _prepare_copy(instance_c)
    d_status_before = copy_d.lifecycle_status.value
    d_version_before = copy_d.state_payload()["state_version"]
    with pytest.raises(InvalidLifecycleTransition):
        copy_d.restore_snapshot(snapshot_reset)
    assert copy_d.lifecycle_status.value == d_status_before
    assert copy_d.state_payload()["state_version"] == d_version_before
    # restore В RESET-экземпляр (цель не INITIALIZED) отклоняется
    # (RESTORE_TARGET_STATUS); статус/состояние цели не изменены.
    copy_e, manager_e = _prepare_copy(instance_c)
    manager_e.reset_instance(copy_e.runtime_instance_id)
    assert copy_e.lifecycle_status.value == "RESET"
    e_version_before = copy_e.state_payload()["state_version"]
    with pytest.raises(InvalidLifecycleTransition):
        copy_e.restore_snapshot(snapshot_reset)
    assert copy_e.lifecycle_status.value == "RESET"
    assert copy_e.state_payload()["state_version"] == e_version_before
    # После reinitialize() snapshot имеет статус INITIALIZED и
    # восстанавливается штатно (без активации).
    reinit = controller.reinitialize(instance_c)
    assert reinit.to_status == "INITIALIZED"
    snapshot_initialized = instance_c.snapshot()
    assert snapshot_initialized["lifecycle_status"] == "INITIALIZED"
    copy_f, _manager_f = _prepare_copy(instance_c)
    restored_version = copy_f.restore_snapshot(snapshot_initialized)
    assert restored_version == reinit.state_version_after
    assert copy_f.lifecycle_status.value == "INITIALIZED"  # НЕ активирован
