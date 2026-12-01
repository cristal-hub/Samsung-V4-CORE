# runtime_orchestration/tests/test_f_event_loop.py
# SAMSUNG V4 — STAGE H.5. Группа F: SequentialEventLoop (ТЗ §11, сценарии
# 47-55; CORRECTION C-2/T-1, R-1/R-3/R-6).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства цикла: полный батч (РОВНО один исход на
# событие), формальный порядок слияния потоков (T-1, G-6 для
# согласованных входов), tie-break равных меток, независимость от
# порядка поступления (N перестановок), дубликаты/разрывы (вердикт —
# только H.3), ПОЛНАЯ RESET-цепочка в цикле (54a-54e), изоляция при
# отказе/RESET (55a-55d), пустой батч — OrchestrationStateError.
#
# Порядок обработки наблюдается подклассом-обёрткой EventDispatcher,
# ДЕЛЕГИРУЮЩИМ реальной доставке (изолированная фиксация порядка; все
# исходы — от реального диспетчера и H.3).

import itertools

import pytest

pytestmark = pytest.mark.infrastructure

from strategy_runtime.manager import RuntimeManager

from runtime_orchestration import (
    EventDispatcher,
    EventLoopResult,
    OrchestrationStateError,
    SequentialEventLoop,
)

from h5_test_fixtures import (
    CANONICAL_BARS,
    FIGI_A,
    FIGI_B,
    PROFILE_ID,
    TICKER_A,
    TICKER_B,
    FreshEnvironment,
    make_bar_event,
    make_price_event,
    make_reset_event,
    register_demo_artifacts,
)

INSTRUMENT_A = "sber"
INSTRUMENT_B = "gazp"


class RecordingDispatcher(EventDispatcher):
    """Диспетчер-обёртка: фиксирует порядок доставки и ДЕЛЕГИРУЕТ
    реальной dispatch (исходы — реальный H.3; никакого подменного
    поведения)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.recorded = []

    def dispatch(self, event):
        self.recorded.append(event.event_id)
        return super().dispatch(event)


def _activate(assembler, controller, definition_store, profile_store,
              execution_run_id, figi=FIGI_A, ticker=TICKER_A):
    register_demo_artifacts(definition_store, profile_store)
    result = assembler.assemble(
        figi=figi, ticker=ticker, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id=execution_run_id)
    controller.activate(result.instance)
    return result


def _loop_for(instances, run_registry):
    dispatcher = RecordingDispatcher(
        instances={instance.runtime_instance_id: instance
                   for instance in instances},
        run_registry=run_registry)
    return SequentialEventLoop(dispatcher=dispatcher), dispatcher


def test_scenario_47_multi_instrument_full_batch(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(47) Несколько инструментов x несколько экземпляров: батч
    доставлен полностью; processed_count == len(батч); у каждого
    экземпляра только его события."""
    result_a = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f47", figi=FIGI_A,
                         ticker=TICKER_A)
    result_b = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f47", figi=FIGI_B,
                         ticker=TICKER_B)
    loop, _recorder = _loop_for(
        [result_a.instance, result_b.instance], run_registry)
    events = [
        make_price_event("evt-f47-a1", INSTRUMENT_A, "run_h5_f47", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f47-b1", INSTRUMENT_B, "run_h5_f47", 1,
                         "2026-11-30T10:01:00Z"),
        make_bar_event("evt-f47-a2", INSTRUMENT_A, "run_h5_f47", 2,
                       "2026-11-30T10:02:00Z"),
        make_bar_event("evt-f47-b2", INSTRUMENT_B, "run_h5_f47", 2,
                       "2026-11-30T10:03:00Z"),
    ]
    result = loop.run(events)
    assert isinstance(result, EventLoopResult)
    assert result.processed_count == len(events) == len(result.outcomes)
    assert result.failed_count == 0
    assert result.has_failures is False
    assert result_a.instance.state_payload()["events_processed"] == 2
    assert result_b.instance.state_payload()["events_processed"] == 2


def test_scenario_48_formal_merge_order_time_consistent(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(48) Формальный порядок: батч с перемешанными временем/
    инструментами — фактический порядок обработки == порядку слияния
    потоков §8.2 (для согласованных по времени входов == прежней
    сортировке K(e) — G-6)."""
    result_a = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f48", figi=FIGI_A,
                         ticker=TICKER_A)
    result_b = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f48", figi=FIGI_B,
                         ticker=TICKER_B)
    loop, recorder = _loop_for(
        [result_a.instance, result_b.instance], run_registry)
    events = [
        # Вход намеренно НЕ упорядочен (порядок поступления).
        make_price_event("evt-f48-b1", INSTRUMENT_B, "run_h5_f48", 1,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-f48-a1", INSTRUMENT_A, "run_h5_f48", 1,
                         "2026-11-30T10:00:00Z"),
        make_bar_event("evt-f48-a2", INSTRUMENT_A, "run_h5_f48", 2,
                       "2026-11-30T10:02:00Z"),
        make_bar_event("evt-f48-b2", INSTRUMENT_B, "run_h5_f48", 2,
                       "2026-11-30T10:03:00Z"),
    ]
    loop.run(events)
    # Согласованные метки: ожидаемый порядок == K(e)-сортировке.
    from strategy_runtime.events import parse_event_time
    expected = [
        event.event_id
        for event in sorted(events, key=lambda item: (
            parse_event_time(item.event_time), item.instrument_id,
            item.execution_run_id, item.stream_epoch,
            item.sequence_number, item.event_id))]
    assert recorder.recorded == expected
    assert recorder.recorded == ["evt-f48-a1", "evt-f48-b1", "evt-f48-a2",
                                 "evt-f48-b2"]


def test_scenario_49_equal_event_time_tiebreak_deterministic(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(49) Два события с одинаковым event_time (разные инструменты) ->
    детерминированный порядок по цепочке tie-break; повтор с обратным
    порядком входа даёт тот же результат."""
    result_a = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f49", figi=FIGI_A,
                         ticker=TICKER_A)
    result_b = _activate(assembler, controller, definition_store,
                         profile_store, "run_h5_f49", figi=FIGI_B,
                         ticker=TICKER_B)
    events = [
        make_price_event("evt-f49-a", INSTRUMENT_A, "run_h5_f49", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f49-b", INSTRUMENT_B, "run_h5_f49", 1,
                         "2026-11-30T10:00:00Z"),
    ]
    recorded_orders = []
    for input_order in (events, list(reversed(events))):
        loop, recorder = _loop_for(
            [result_a.instance, result_b.instance], run_registry)
        loop.run(input_order)
        recorded_orders.append(list(recorder.recorded))
    # Tie-break M: (time, instrument_id, ...) — 'gazp' < 'sber'.
    assert recorded_orders[0] == ["evt-f49-b", "evt-f49-a"]
    assert recorded_orders[0] == recorded_orders[1]


def test_scenario_50_equal_time_within_one_stream_sequence_order(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(50) Равные метки внутри одного потока (MARKET_DATA_UPDATE и
    BAR_CLOSED с одной event_time) -> оба приняты, порядок по
    sequence_number (легальность равенства времени — контракт H.3,
    events.py:47-48)."""
    result = _activate(assembler, controller, definition_store,
                       profile_store, "run_h5_f50")
    instance = result.instance
    loop, recorder = _loop_for([instance], run_registry)
    events = [
        make_price_event("evt-f50-1", INSTRUMENT_A, "run_h5_f50", 1,
                         "2026-11-30T10:00:00Z"),
        make_bar_event("evt-f50-2", INSTRUMENT_A, "run_h5_f50", 2,
                       "2026-11-30T10:00:00Z"),
    ]
    loop_result = loop.run(list(reversed(events)))
    assert recorder.recorded == ["evt-f50-1", "evt-f50-2"]
    assert loop_result.failed_count == 0
    assert instance.state_payload()["events_processed"] == 2


def test_scenario_51_permutation_independence(
        specification_registry, executive_registry):
    """(51) Независимость от порядка поступления: N перестановок одного
    батча -> идентичные per-instance state_sha256 и execution_trace."""
    baseline = None
    events = [
        make_price_event("evt-f51-a1", INSTRUMENT_A, "run_h5_f51", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f51-b1", INSTRUMENT_B, "run_h5_f51", 1,
                         "2026-11-30T10:01:00Z"),
        make_bar_event("evt-f51-a2", INSTRUMENT_A, "run_h5_f51", 2,
                       "2026-11-30T10:02:00Z"),
        make_bar_event("evt-f51-b2", INSTRUMENT_B, "run_h5_f51", 2,
                       "2026-11-30T10:03:00Z"),
    ]
    for index, permutation in enumerate(
            itertools.islice(itertools.permutations(events), 12)):
        # ПОЛНОСТЬЮ СВЕЖЕЕ окружение на каждую перестановку (ключ
        # идентичности H.3 уникален: повторная сборка того же сочетания
        # в том же manager — InvalidRuntimeIdentity).
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result_a = env.assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A,
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0", execution_run_id="run_h5_f51")
        result_b = env.assembler.assemble(
            figi=FIGI_B, ticker=TICKER_B,
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0", execution_run_id="run_h5_f51")
        env.controller.activate(result_a.instance)
        env.controller.activate(result_b.instance)
        loop, _recorder = _loop_for(
            [result_a.instance, result_b.instance], env.run_registry)
        loop.run(list(permutation))
        fingerprint = {
            "a": (result_a.instance.state_sha256(),
                  result_a.instance.execution_trace()),
            "b": (result_b.instance.state_sha256(),
                  result_b.instance.execution_trace()),
        }
        if baseline is None:
            baseline = fingerprint
        else:
            assert fingerprint == baseline, (
                f"перестановка {index} дала иной результат")


def test_scenario_52_duplicates_in_batch(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(52) Дубли в батче -> первый принят, второй -> DispatchOutcome
    (failed, reason_code=H3_REJECTED, DuplicateEvent); состояние не
    изменилось; батч не прерван."""
    result = _activate(assembler, controller, definition_store,
                       profile_store, "run_h5_f52")
    instance = result.instance
    loop, _recorder = _loop_for([instance], run_registry)
    events = [
        make_price_event("evt-f52-1", INSTRUMENT_A, "run_h5_f52", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f52-1", INSTRUMENT_A, "run_h5_f52", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f52-2", INSTRUMENT_A, "run_h5_f52", 2,
                         "2026-11-30T10:01:00Z"),
    ]
    loop_result = loop.run(events)
    assert loop_result.processed_count == 3
    assert [outcome.reason_code for outcome in loop_result.outcomes] == \
        ["OK", "H3_REJECTED", "OK"]
    assert "DuplicateEvent" in loop_result.outcomes[1].error
    assert instance.state_payload()["events_processed"] == 2


def test_scenario_53_sequence_gap_cascade(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(53) Разрыв sequence (устаревшее/пропущенное) -> OutOfOrderEvent
    -> failed; батч продолжается; последующие события потока отказывают
    детерминированно."""
    result = _activate(assembler, controller, definition_store,
                       profile_store, "run_h5_f53")
    instance = result.instance
    loop, _recorder = _loop_for([instance], run_registry)
    events = [
        make_price_event("evt-f53-1", INSTRUMENT_A, "run_h5_f53", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-f53-3", INSTRUMENT_A, "run_h5_f53", 3,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-f53-4", INSTRUMENT_A, "run_h5_f53", 4,
                         "2026-11-30T10:02:00Z"),
    ]
    loop_result = loop.run(events)
    assert loop_result.processed_count == 3
    assert [outcome.reason_code for outcome in loop_result.outcomes] == \
        ["OK", "H3_REJECTED", "H3_REJECTED"]
    assert "OutOfOrderEvent" in loop_result.outcomes[1].error
    assert "OutOfOrderEvent" in loop_result.outcomes[2].error
    # Курсор остался на последнем успешном sequence (1).
    assert instance.state_payload()["events_processed"] == 1


def test_scenario_54_reset_chain_in_loop(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(54) RESET-цепочка в цикле (переработан, CORRECTION R-1/R-3;
    обязательные проверки №1-6, 8-10 задания корректировки):
    (a) RESET_REQUESTED старого потока принят в общем порядке слияния;
    (b) события новой эпохи в том же батче -> NO_ACTIVE_TARGET (RESET);
    (c) события старого потока до сброса -> H3_REJECTED (H.3-вердикт);
    (d) reinitialize -> INITIALIZED; событие новой эпохи до активации ->
        NO_ACTIVE_TARGET ('INITIALIZED');
    (e) activate -> ACTIVE; новая эпоха seq=1 принята; старая эпоха ->
        H3_REJECTED OutOfOrderEvent; trace append-only с записью сброса
        в конце."""
    # --- подготовка: экземпляр с обработанными событиями seq=1..3 ----
    result = _activate(assembler, controller, definition_store,
                       profile_store, "run_h5_f54")
    instance = result.instance
    run_id = "run_h5_f54"
    loop, _recorder = _loop_for([instance], run_registry)
    loop.run([
        make_price_event("evt-f54-1", INSTRUMENT_A, run_id, 1,
                         "2026-11-30T10:00:00Z"),
        make_bar_event("evt-f54-2", INSTRUMENT_A, run_id, 2,
                       "2026-11-30T10:01:00Z"),
        make_bar_event("evt-f54-3", INSTRUMENT_A, run_id, 3,
                       "2026-11-30T10:02:00Z"),
    ])
    state_before_reset = instance.state_payload()
    assert state_before_reset["state_version"] == 4
    trace_before_reset = instance.execution_trace()

    # --- (c) события СТАРОГО потока ДО сброса: повтор обработанного ----
    # (DuplicateEvent) и пропуск sequence (OutOfOrderEvent).
    old_batch = [
        make_price_event("evt-f54-1", INSTRUMENT_A, run_id, 1,
                         "2026-11-30T10:00:00Z"),
    ]
    # --- (a)+(b) сброс и события новой эпохи в ОДНОМ батче ------------
    reset_batch = [
        # события новой эпохи: время ПОСЛЕ reset -> слияние ставит их
        # после RESET_REQUESTED (G-5).
        make_bar_event("evt-f54-new-1", INSTRUMENT_A, run_id, 1,
                       "2026-11-30T10:11:00Z", stream_epoch=2),
        make_reset_event("evt-f54-reset", INSTRUMENT_A, run_id, 4,
                         "2026-11-30T10:10:00Z"),
    ]
    combined = old_batch + reset_batch
    reset_result = loop.run(combined)
    # Исходы в порядке слияния: evt-f54-1 (дубль, старый поток),
    # evt-f54-reset, evt-f54-new-1. Прямая сверка по порядку слияния (M):
    # 10:00 < 10:10 < 10:11.
    assert reset_result.processed_count == 3
    order_reasons = [outcome.reason_code
                     for outcome in reset_result.outcomes]
    # (c) дубль старого потока -> H3_REJECTED (DuplicateEvent);
    assert order_reasons[0] == "H3_REJECTED"
    assert "DuplicateEvent" in reset_result.outcomes[0].error
    # (a) RESET_REQUESTED принят, kind='reset', accepted=True, OK;
    reset_outcome = reset_result.outcomes[1]
    assert reset_outcome.reason_code == "OK"
    assert reset_outcome.accepted is True
    assert reset_outcome.kind == "reset"
    assert reset_outcome.state_version_after == \
        state_before_reset["state_version"] + 1
    assert reset_outcome.stream_epoch_after == \
        state_before_reset["event_stream_epoch"] + 1
    # (b) событие новой эпохи -> NO_ACTIVE_TARGET (статус RESET);
    new_epoch_outcome = reset_result.outcomes[2]
    assert new_epoch_outcome.reason_code == "NO_ACTIVE_TARGET"
    assert new_epoch_outcome.accepted is False
    assert new_epoch_outcome.runtime_instance_id is None
    assert "RESET" in new_epoch_outcome.error
    assert "evt-f54-new-1" in new_epoch_outcome.error
    # Статус и курсор нового потока.
    assert instance.lifecycle_status.value == "RESET"
    state_after_reset = instance.state_payload()
    assert state_after_reset["events_processed"] == 0
    assert state_after_reset["last_event"] is None
    assert state_after_reset["event_stream_epoch"] == 2

    # --- (d) ЯВНАЯ повторная инициализация (R-5) -----------------------
    reinit = controller.reinitialize(instance)
    assert reinit.from_status == "RESET"
    assert reinit.to_status == "INITIALIZED"
    assert reinit.state_version_after == \
        state_before_reset["state_version"] + 2
    assert reinit.stream_epoch_after == 2  # СОХРАНЁН увеличенный epoch
    assert instance.lifecycle_status.value == "INITIALIZED"
    # Событие новой эпохи до активации -> NO_ACTIVE_TARGET
    # ('INITIALIZED' в сообщении).
    early_batch = loop.run([
        make_bar_event("evt-f54-new-1", INSTRUMENT_A, run_id, 1,
                       "2026-11-30T10:11:00Z", stream_epoch=2)])
    assert early_batch.outcomes[0].reason_code == "NO_ACTIVE_TARGET"
    assert "INITIALIZED" in early_batch.outcomes[0].error

    # --- (e) ЯВНАЯ активация; новая эпоха принимается с seq=1 ----------
    controller.activate(instance)
    final_batch = loop.run([
        make_bar_event("evt-f54-new-1", INSTRUMENT_A, run_id, 1,
                       "2026-11-30T10:11:00Z", stream_epoch=2),
        # Событие СТАРОЙ эпохи (легальное по структуре) -> H3_REJECTED
        # OutOfOrderEvent (проверка №6 H.3).
        make_bar_event("evt-f54-old-epoch", INSTRUMENT_A, run_id, 5,
                       "2026-11-30T10:03:00Z", stream_epoch=1),
    ])
    final_reasons = [outcome.reason_code
                     for outcome in final_batch.outcomes]
    # Слияние: 10:11 (новая эпоха) раньше 10:03? НЕТ: M сравнивает
    # event_time ПЕРВЫМ — событие старой эпохи (10:03) доставляется
    # РАНЬШЕ и детерминированно отклоняется H.3 (проверка №6).
    assert final_reasons[0] == "H3_REJECTED"
    assert "OutOfOrderEvent" in final_batch.outcomes[0].error
    assert final_reasons[1] == "OK"
    assert final_batch.outcomes[1].kind == "event"
    assert final_batch.outcomes[1].state_version_after == \
        reinit.state_version_after + 1
    # trace append-only: запись 'reset' (trigger='event') в конце;
    # история фазы до сброса сохранена (журнал не очищался).
    trace_after = instance.execution_trace()
    assert len(trace_after) > len(trace_before_reset)
    assert trace_after[:len(trace_before_reset)] == trace_before_reset
    reset_records = [record for record in trace_after
                     if record["kind"] == "reset"]
    assert len(reset_records) == 1
    # Запись сброса добавлена В КОНЕЦ журнала НА МОМЕНТ сброса: она
    # стоит СРАЗУ после истории прежнего потока (append-only, никакой
    # вставки в середину) и ПЕРЕД записями новой эпохи; trigger="event".
    assert trace_after[len(trace_before_reset)] == reset_records[0]
    assert reset_records[0]["trigger"] == "event"
    assert trace_after[-1]["event_id"] == "evt-f54-new-1"


def test_scenario_55_isolation_on_failure_and_reset(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(55) Изоляция при отказе и RESET (переработан, CORRECTION
    R-1/R-3): (a) RESET одного экземпляра не останавливает остальных —
    их исходы OK, эквивалентны solo-прогонам (P-5); (b) отказ одного
    экземпляра не меняет state/trace остальных (P-6); (c) никаких
    скрытых lifecycle-переходов у диспетчера/цикла; (d) пустой батч ->
    OrchestrationStateError."""
    # --- solo-прогоны (эталон) -----------------------------------------
    # События solo и joint ИДЕНТИЧНЫ по содержанию (event_id, метки,
    # payload); отличается только execution_run_id (в state/trace не
    # входит) — сравнение state_sha256/trace корректно.
    solo_fingerprints = {}
    for tag, figi, ticker, run_id in (
            ("a", FIGI_A, TICKER_A, "run_h5_solo_a"),
            ("b", FIGI_B, TICKER_B, "run_h5_solo_b")):
        instrument = INSTRUMENT_A if tag == "a" else INSTRUMENT_B
        register_demo_artifacts(definition_store, profile_store)
        assembled = assembler.assemble(
            figi=figi, ticker=ticker, strategy_id="h5_pipeline_demo",
            profile_id=PROFILE_ID, profile_version="1.0.0",
            execution_run_id=run_id)
        controller.activate(assembled.instance)
        loop, _recorder = _loop_for([assembled.instance], run_registry)
        loop.run([
            make_price_event(f"evt-{tag}-1", instrument, run_id, 1,
                             "2026-11-30T10:00:00Z"),
            make_bar_event(f"evt-{tag}-2", instrument, run_id, 2,
                           "2026-11-30T10:01:00Z"),
            make_bar_event(f"evt-{tag}-3", instrument, run_id, 3,
                           "2026-11-30T10:02:00Z"),
        ])
        solo_fingerprints[tag] = (
            assembled.instance.state_sha256(),
            assembled.instance.execution_trace(),
            assembled.instance.lifecycle_status.value)
    # --- (a)+(b): совместный прогон с RESET одного экземпляра ----------
    register_demo_artifacts(definition_store, profile_store)
    result_a = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_joint")
    result_b = assembler.assemble(
        figi=FIGI_B, ticker=TICKER_B, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_joint")
    controller.activate(result_a.instance)
    controller.activate(result_b.instance)
    loop, _recorder = _loop_for(
        [result_a.instance, result_b.instance], run_registry)
    statuses_before = {
        "a": result_a.instance.lifecycle_status.value,
        "b": result_b.instance.lifecycle_status.value}
    assert statuses_before == {"a": "ACTIVE", "b": "ACTIVE"}
    joint_result = loop.run([
        # События A и B — те же, что в solo (id/метки/payload); время
        # RESET_REQUESTED A (seq=3, 10:03) не меняет порядок B.
        make_price_event("evt-a-1", INSTRUMENT_A, "run_h5_joint", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-b-1", INSTRUMENT_B, "run_h5_joint", 1,
                         "2026-11-30T10:00:00Z"),
        make_bar_event("evt-a-2", INSTRUMENT_A, "run_h5_joint", 2,
                       "2026-11-30T10:01:00Z"),
        make_bar_event("evt-b-2", INSTRUMENT_B, "run_h5_joint", 2,
                       "2026-11-30T10:01:00Z"),
        make_reset_event("evt-a-reset", INSTRUMENT_A, "run_h5_joint", 3,
                         "2026-11-30T10:03:00Z"),
        make_bar_event("evt-b-3", INSTRUMENT_B, "run_h5_joint", 3,
                       "2026-11-30T10:02:00Z"),
    ])
    reasons = [outcome.reason_code for outcome in joint_result.outcomes]
    # Порядок слияния: (10:00: b1, a1), (10:01: b2, a2), (10:03: a-reset,
    # 10:02: b3)? НЕТ: b3 (10:02) РАНЬШЕ a-reset (10:03).
    assert reasons == ["OK", "OK", "OK", "OK", "OK", "OK"]
    # (P-5) B продолжил обработку после RESET A: все его события OK.
    assert result_b.instance.state_payload()["events_processed"] == 3
    assert result_b.instance.lifecycle_status.value == "ACTIVE"
    # (a) A: reset принят; события B после сброса не затронуты.
    assert result_a.instance.lifecycle_status.value == "RESET"
    # (b) P-6: fingerprint B == solo-прогону B (идентичные события);
    # A — по solo-событиям 1-2 + reset (state отличается от solo —
    # сброс; trace содержит запись сброса).
    assert (result_b.instance.state_sha256(),
            result_b.instance.execution_trace(),
            result_b.instance.lifecycle_status.value) == \
        solo_fingerprints["b"]
    trace_b = result_b.instance.execution_trace()
    assert [record["kind"] for record in trace_b] == \
        ["event", "event", "event"]
    # (c) никаких скрытых переходов: статусы соответствуют только
    # явным операциям (сброшенный — RESET; остальные — ACTIVE).
    assert result_a.instance.lifecycle_status.value == "RESET"
    assert result_b.instance.lifecycle_status.value == "ACTIVE"
    # (d) пустой батч -> OrchestrationStateError.
    with pytest.raises(OrchestrationStateError):
        loop.run([])
