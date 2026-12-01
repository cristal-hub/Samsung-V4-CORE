# runtime_orchestration/tests/test_k_ordering_ambiguity.py
# SAMSUNG V4 — STAGE H.5. Группа K: детерминированное слияние потоков
# (CORRECTION T-1) и неоднозначная доставка (CORRECTION T-2/T-2.1)
# (ТЗ §11, сценарии 75-84).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Каждый сценарий фиксирует: H.5 НЕ изменяет семантику H.3 — ожидаемые
# отказы суть ИСХОДНЫЕ классы H.3 (DuplicateEvent/OutOfOrderEvent) или
# reason_code гейта доставки; слияние — устройство ПОРЯДКА, а не
# валидации или lifecycle.
#
# 75 — один поток, инверсия времени: порядок == sequence-порядку (G-1);
# 76 — два независимых потока, пересекающиеся метки (G-2, G-6,
#      interleaved == solo);
# 77 — равные метки в разных потоках: tie-break по M (G-2);
# 78 — нарушения входных инвариантов (таблица §8.2: G-3/G-4/G-7);
# 79 — воспроизводимость: N перестановок -> идентичные порядок/исходы/
#      state_sha256/trace;
# 80 — неоднозначная доставка: РОВНО один исход AMBIGUOUS_TARGET (T-2);
# 81 — продолжение батча после ambiguous (T-2, P-7);
# 82 — РОВНО один исход на каждое событие (P-7 + T-2);
# 83 — отсутствие произвольного выбора; кандидаты не изменены (T-2);
# 84 — словарная согласованность + ПОРЯДОК ПЕРЕХВАТА (T-2.1): (e)
#      иерархия подкласса; (f) специальная ветка РАНЬШЕ общей
#      (AST-проверка порядка except-веток); (g) cross-проверка с
#      динамикой 80-82.

import ast
import itertools
import os

import pytest

pytestmark = pytest.mark.infrastructure

from strategy_runtime.manager import RuntimeManager

from runtime_orchestration import (
    DISPATCH_REASON_AMBIGUOUS_TARGET,
    DISPATCH_REASON_NO_ACTIVE_TARGET,
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    REASON_CODES,
    AmbiguousDispatchError,
    DispatchError,
    EventDispatcher,
    RunIdentityError,
    SequentialEventLoop,
)

from h5_test_fixtures import (
    ALT_PROFILE_ID,
    FIGI_A,
    FIGI_B,
    INSTRUMENT_ID_A,
    INSTRUMENT_ID_B,
    PROFILE_ID,
    TICKER_A,
    TICKER_B,
    FreshEnvironment,
    make_price_event,
    register_alt_artifacts,
    register_demo_artifacts,
)

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_DIR = os.path.dirname(_TESTS_DIR)

# Закрытый словарь reason_code (ТЗ §8.6.4).
CLOSED_REASON_CODES = {"OK", "H3_REJECTED", "NO_ACTIVE_TARGET",
                       "NO_INSTANCE_FOR_KEY", "AMBIGUOUS_TARGET"}

# Имена документов принятой спецификации (сценарий 84b проверяет
# фактическое содержимое ТЗ и матрицы приёмки).
_TZ_RELATIVE = os.path.join(
    "01_DOCUMENTATION", "ARCHITECTURE_AND_RESEARCH",
    "Samsung_V4_H5_MICRO_CORRECTION_T2_1",
    "H5_RUNTIME_ASSEMBLY_TZ_CORRECTED_FINAL.md")
_MATRIX_RELATIVE = os.path.join(
    "01_DOCUMENTATION", "ARCHITECTURE_AND_RESEARCH",
    "Samsung_V4_H5_MICRO_CORRECTION_T2_1",
    "H5_TEST_ACCEPTANCE_MATRIX_FINAL.md")


def _find_spec_documents():
    """Детерминированный поиск принятых документов спецификации по
    предкам каталога пакета (fail-closed: без документа приёмка
    невозможна — сценарий 84b)."""
    current = _PACKAGE_DIR
    for _ in range(8):
        tz = os.path.join(current, _TZ_RELATIVE)
        matrix = os.path.join(current, _MATRIX_RELATIVE)
        if os.path.isfile(tz) and os.path.isfile(matrix):
            return tz, matrix
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    raise AssertionError(
        "принятые документы спецификации H.5 не найдены рядом с пакетом "
        f"(ожидаются {_TZ_RELATIVE} и {_MATRIX_RELATIVE}; тесты H.5 "
        "выполняются в раскладке репозитория)")


class RecordingDispatcher(EventDispatcher):
    """Диспетчер-обёртка: фиксирует порядок доставки и ДЕЛЕГИРУЕТ
    реальной dispatch (исходы — реальный H.3 и гейт; никакого
    подменного поведения)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.recorded = []

    def dispatch(self, event):
        self.recorded.append(event.event_id)
        return super().dispatch(event)


def _loop_for(instances, run_registry, recorder_class=EventDispatcher):
    dispatcher = recorder_class(
        instances={instance.runtime_instance_id: instance
                   for instance in instances},
        run_registry=run_registry)
    return SequentialEventLoop(dispatcher=dispatcher), dispatcher


def _assemble_ambiguous_pair(assembler, controller, definition_store,
                             profile_store, specification_registry,
                             executive_registry, manager, run_id):
    """Пара ACTIVE-экземпляров на одном (instrument, run) с РАЗНЫМИ
    definition/profile (легально по H.3; конструирование как в
    сценарии 43: сборка alt под зарегистрированный прогон отклоняется
    RunIdentityError, созданный H.3 CREATED-экземпляр инициализируется
    и активируется ЯВНО владельцем)."""
    register_demo_artifacts(definition_store, profile_store)
    result_a = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id=run_id)
    register_alt_artifacts(definition_store, profile_store)
    with pytest.raises(RunIdentityError):
        assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_alt",
            profile_id=ALT_PROFILE_ID, profile_version="1.0.0",
            execution_run_id=run_id)
    alt_instance = next(
        instance for instance in
        manager.find(execution_run_id=run_id,
                     instrument_id=INSTRUMENT_ID_A)
        if instance.strategy_id == "h5_pipeline_alt")
    alt_instance.initialize()
    controller.activate(result_a.instance)
    controller.activate(alt_instance)
    return result_a.instance, alt_instance


# --- 75: инверсия времени внутри одного потока (G-1) -------------------------


def test_scenario_75_time_inversion_sequence_order_preserved(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(75) Один поток, инверсия времени (seq=1 @10:01; seq=2 @10:00):
    порядок обработки == sequence-порядку (НЕ порядку времени); исход
    seq=1 == OK; исход seq=2 == failed H3_REJECTED OutOfOrderEvent
    (проверка №9 H.3); порядок доказуем по state_version_after и
    execution_trace; состояние осталось на seq=1."""
    register_demo_artifacts(definition_store, profile_store)
    result = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_k75")
    instance = result.instance
    controller.activate(instance)
    loop, recorder = _loop_for([instance], run_registry, RecordingDispatcher)
    loop_result = loop.run([
        make_price_event("evt-k75-1", INSTRUMENT_ID_A, "run_h5_k75", 1,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-k75-2", INSTRUMENT_ID_A, "run_h5_k75", 2,
                         "2026-11-30T10:00:00Z"),
    ])
    # G-1: порядок доставки == sequence-порядку, НЕ порядку времени.
    assert recorder.recorded == ["evt-k75-1", "evt-k75-2"]
    assert loop_result.processed_count == 2
    first, second = loop_result.outcomes
    assert first.reason_code == "OK"
    assert first.accepted is True
    assert first.state_version_after == 2
    assert second.reason_code == "H3_REJECTED"
    assert second.accepted is False
    assert "OutOfOrderEvent" in second.error
    assert second.state_version_after is None
    # Порядок доказуем: trace содержит ровно запись seq=1 (отказ seq=2
    # состояние/trace не изменил — транзакционность H.3).
    trace = instance.execution_trace()
    assert len(trace) == 1
    assert trace[0]["sequence_number"] == 1
    assert trace[0]["event_id"] == "evt-k75-1"
    assert instance.state_payload()["events_processed"] == 1
    assert instance.state_payload()["last_event"]["sequence_number"] == 1


# --- 76: два независимых потока, пересекающиеся метки (G-2/G-6) ---------------


def test_scenario_76_two_streams_interleaved_timestamps(
        specification_registry, executive_registry):
    """(76) Два независимых потока с пересекающимися timestamp:
    детерминированный межпоточный порядок == слиянию §8.2 (для
    согласованных входов == прежней сортировке K(e) — G-6); per-instance
    результаты == solo-прогонам; обратный порядок входа даёт тот же
    порядок и те же исходы."""
    sber_events = [
        make_price_event("evt-k76-a1", INSTRUMENT_ID_A, "run_h5_k76", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k76-a2", INSTRUMENT_ID_A, "run_h5_k76", 2,
                         "2026-11-30T10:02:00Z"),
    ]
    gazp_events = [
        make_price_event("evt-k76-b1", INSTRUMENT_ID_B, "run_h5_k76", 1,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-k76-b2", INSTRUMENT_ID_B, "run_h5_k76", 2,
                         "2026-11-30T10:03:00Z"),
    ]
    expected_order = ["evt-k76-a1", "evt-k76-b1", "evt-k76-a2",
                      "evt-k76-b2"]

    def _solo(tag, instrument, events):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result = env.assemble_active(
            figi=FIGI_A if instrument == INSTRUMENT_ID_A else FIGI_B,
            ticker=TICKER_A if instrument == INSTRUMENT_ID_A else TICKER_B,
            execution_run_id="run_h5_k76",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        rebuilt = [
            type(event)(**{
                key: ("run_h5_k76" if key == "execution_run_id"
                      else getattr(event, key))
                for key in event.as_dict()})
            for event in events]
        loop, _rec = _loop_for([result.instance], env.run_registry)
        loop.run(rebuilt)
        return (result.instance.state_sha256(),
                result.instance.execution_trace())
    solo_a = _solo("a", INSTRUMENT_ID_A, sber_events)
    solo_b = _solo("b", INSTRUMENT_ID_B, gazp_events)

    def _joint(order):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result_a = env.assemble_active(
            figi=FIGI_A, ticker=TICKER_A, execution_run_id="run_h5_k76",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        result_b = env.assemble_active(
            figi=FIGI_B, ticker=TICKER_B, execution_run_id="run_h5_k76",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        loop, recorder = _loop_for(
            [result_a.instance, result_b.instance], env.run_registry,
            RecordingDispatcher)
        loop_result = loop.run(list(order))
        return recorder.recorded, loop_result, result_a, result_b

    for input_order in (sber_events + gazp_events,
                        list(reversed(sber_events + gazp_events))):
        recorded, loop_result, result_a, result_b = _joint(input_order)
        assert recorded == expected_order                      # G-6 == K(e)
        assert [outcome.reason_code
                for outcome in loop_result.outcomes] == ["OK"] * 4
        # interleaved == solo (P-6): per-instance fingerprint.
        assert (result_a.instance.state_sha256(),
                result_a.instance.execution_trace()) == solo_a
        assert (result_b.instance.state_sha256(),
                result_b.instance.execution_trace()) == solo_b


# --- 77: равные метки в разных потоках (tie-break M, G-2) ---------------------


def test_scenario_77_equal_timestamps_tie_break(
        specification_registry, executive_registry):
    """(77) Одинаковые timestamps в разных потоках: (a) разные
    инструменты с равным event_time; (b) один инструмент, два прогона
    с равным event_time. Stable tie-break по M = (time, instrument_id,
    execution_run_id, stream_epoch, sequence_number, event_id);
    обратный порядок входа и N перестановок -> идентичный порядок
    обработки и идентичные исходы (G-2)."""
    # (a) разные инструменты, равное время: tie-break instrument_id
    # ('gazp' < 'sber').
    events_a = [
        make_price_event("evt-k77a-s", INSTRUMENT_ID_A, "run_h5_k77", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k77a-g", INSTRUMENT_ID_B, "run_h5_k77", 1,
                         "2026-11-30T10:00:00Z"),
    ]
    # (b) один инструмент, два прогона, равное время: tie-break
    # execution_run_id ('run_h5_k77a' < 'run_h5_k77b').
    events_b = [
        make_price_event("evt-k77b-run_a", INSTRUMENT_ID_A,
                         "run_h5_k77a", 1, "2026-11-30T10:00:00Z"),
        make_price_event("evt-k77b-run_b", INSTRUMENT_ID_A,
                         "run_h5_k77b", 1, "2026-11-30T10:00:00Z"),
    ]

    def _run_variant(specs, input_order):
        """specs — список (figi, ticker, execution_run_id) адресатов;
        run id экземпляров ОБЯЗАТЕЛЬНО совпадают с run id событий."""
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        instances = []
        for figi, ticker, run_id in specs:
            result = env.assemble_active(
                figi=figi, ticker=ticker, execution_run_id=run_id,
                strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
                profile_version="1.0.0")
            instances.append(result.instance)
        loop, recorder = _loop_for(instances, env.run_registry,
                                   RecordingDispatcher)
        loop_result = loop.run(list(input_order))
        return list(recorder.recorded), loop_result

    for events, specs, expected in (
            (events_a, ((FIGI_A, TICKER_A, "run_h5_k77"),
                        (FIGI_B, TICKER_B, "run_h5_k77")),
             ["evt-k77a-g", "evt-k77a-s"]),
            (events_b, ((FIGI_A, TICKER_A, "run_h5_k77a"),
                        (FIGI_A, TICKER_A, "run_h5_k77b")),
             ["evt-k77b-run_a", "evt-k77b-run_b"])):
        orders = []
        reasons = []
        for permutation in itertools.islice(
                itertools.permutations(events), 12):
            recorded, loop_result = _run_variant(specs, permutation)
            orders.append(recorded)
            reasons.append([outcome.reason_code
                            for outcome in loop_result.outcomes])
        assert all(order == expected for order in orders), orders
        assert all(reasons[0] == item for item in reasons)
        assert reasons[0] == ["OK", "OK"]


# --- 78: нарушения входных инвариантов (таблица §8.2) -------------------------


def test_scenario_78_input_invariant_violations(
        assembler, controller, definition_store, profile_store,
        run_registry):
    """(78) Нарушения входных инвариантов — согласованное fail-closed
    поведение с арбитром H.3 или гейтом (G-3/G-4/G-7): (a) повтор
    sequence; (b) пропуск sequence + кросс-батчевое продолжение;
    (c) нарушение stream_epoch до и после активации; ни один случай
    не обработан молча."""
    register_demo_artifacts(definition_store, profile_store)

    def _activate(run_id):
        result = assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
            profile_id=PROFILE_ID, profile_version="1.0.0",
            execution_run_id=run_id)
        controller.activate(result.instance)
        loop, _rec = _loop_for([result.instance], run_registry)
        return result.instance, loop

    # (a) повтор sequence (seq=2 дважды, разные event_id): после seq=1
    # оба доставляются в порядке (sequence_number, event_id); второй ->
    # H3_REJECTED (OutOfOrderEvent: ожидается last+1).
    instance_a, loop = _activate("run_h5_k78a")
    loop.run([make_price_event("evt-k78a-1", INSTRUMENT_ID_A,
                               "run_h5_k78a", 1, "2026-11-30T10:00:00Z")])
    batch_a = loop.run([
        make_price_event("evt-k78a-2b", INSTRUMENT_ID_A, "run_h5_k78a", 2,
                         "2026-11-30T10:02:00Z"),
        make_price_event("evt-k78a-2a", INSTRUMENT_ID_A, "run_h5_k78a", 2,
                         "2026-11-30T10:01:00Z"),
    ])
    reasons = [outcome.reason_code for outcome in batch_a.outcomes]
    assert reasons == ["OK", "H3_REJECTED"]
    assert "OutOfOrderEvent" in batch_a.outcomes[1].error
    assert instance_a.state_payload()["events_processed"] == 2

    # (b) пропуск sequence: seq=1 OK; seq=3 -> H3_REJECTED (ожидается 2).
    instance_b, loop_b = _activate("run_h5_k78b")
    gap_batch = loop_b.run([
        make_price_event("evt-k78b-1", INSTRUMENT_ID_A, "run_h5_k78b", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k78b-3", INSTRUMENT_ID_A, "run_h5_k78b", 3,
                         "2026-11-30T10:01:00Z"),
    ])
    assert [outcome.reason_code for outcome in gap_batch.outcomes] == \
        ["OK", "H3_REJECTED"]
    assert "OutOfOrderEvent" in gap_batch.outcomes[1].error
    # Кросс-батчевое продолжение легально: батч 1 (seq=1,2) -> батч 2
    # (seq=3,4) принимается полностью (G-3: курсор H.3 — арбитр).
    instance_c, loop_c = _activate("run_h5_k78c")
    first = loop_c.run([
        make_price_event("evt-k78c-1", INSTRUMENT_ID_A, "run_h5_k78c", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k78c-2", INSTRUMENT_ID_A, "run_h5_k78c", 2,
                         "2026-11-30T10:01:00Z"),
    ])
    second = loop_c.run([
        make_price_event("evt-k78c-3", INSTRUMENT_ID_A, "run_h5_k78c", 3,
                         "2026-11-30T10:02:00Z"),
        make_price_event("evt-k78c-4", INSTRUMENT_ID_A, "run_h5_k78c", 4,
                         "2026-11-30T10:03:00Z"),
    ])
    assert [outcome.reason_code for outcome in first.outcomes] == \
        ["OK", "OK"]
    assert [outcome.reason_code for outcome in second.outcomes] == \
        ["OK", "OK"]
    assert instance_c.state_payload()["events_processed"] == 4

    # (c) нарушение stream_epoch: старая эпоха до активации ->
    # NO_ACTIVE_TARGET (гейт); после повторной активации ->
    # H3_REJECTED OutOfOrderEvent (проверка №6); ни один случай молча.
    instance_d, loop_d = _activate("run_h5_k78d")
    loop_d.run([
        make_price_event("evt-k78d-1", INSTRUMENT_ID_A, "run_h5_k78d", 1,
                         "2026-11-30T10:00:00Z"),
    ])
    loop_d.run([make_price_event(
        "evt-k78d-reset", INSTRUMENT_ID_A, "run_h5_k78d", 2,
        "2026-11-30T10:01:00Z")])  # placeholder — заменяется ниже
    del loop_d
    instance_d2, loop_d2 = _activate("run_h5_k78d2")
    # RESET_REQUESTED (seq=2) — экземпляр в RESET, epoch -> 2.
    reset_batch = loop_d2.run([
        make_price_event("evt-k78d2-1", INSTRUMENT_ID_A, "run_h5_k78d2", 1,
                         "2026-11-30T10:00:00Z"),
    ])
    assert [outcome.reason_code for outcome in reset_batch.outcomes] == \
        ["OK"]
    from h5_test_fixtures import make_reset_event
    reset_result = loop_d2.run([
        make_reset_event("evt-k78d2-reset", INSTRUMENT_ID_A,
                         "run_h5_k78d2", 2, "2026-11-30T10:01:00Z")])
    assert reset_result.outcomes[0].kind == "reset"
    assert instance_d2.lifecycle_status.value == "RESET"
    old_epoch = make_price_event("evt-k78d2-old", INSTRUMENT_ID_A,
                                 "run_h5_k78d2", 2, "2026-11-30T10:02:00Z",
                                 stream_epoch=1)
    before_activation = loop_d2.run([old_epoch])
    assert before_activation.outcomes[0].reason_code == "NO_ACTIVE_TARGET"
    assert "RESET" in before_activation.outcomes[0].error
    # reinitialize + activate (явные шаги владельца) -> ACTIVE, epoch 2.
    from runtime_orchestration import RuntimeLifecycleController
    controller_obj = RuntimeLifecycleController()
    controller_obj.reinitialize(instance_d2)
    controller_obj.activate(instance_d2)
    after_activation = loop_d2.run([old_epoch])
    assert after_activation.outcomes[0].reason_code == "H3_REJECTED"
    assert "OutOfOrderEvent" in after_activation.outcomes[0].error


# --- 79: воспроизводимость слияния (G-2, усиление 51/65) ----------------------


def test_scenario_79_merge_reproducibility_with_inversion(
        specification_registry, executive_registry):
    """(79) Повторный запуск ОДНОГО И ТОГО ЖЕ входного набора (свежие
    идентичные экземпляры, детерминированные id) -> идентичный порядок
    обработки и ПОЛНЫЙ состав исходов (включая reason_code всех
    отказов); N перестановок входа -> идентичные порядок, исходы,
    state_sha256, execution_trace (включая вариант с инверсией времени
    из 75 — G-2)."""
    events = [
        make_price_event("evt-k79-a1", INSTRUMENT_ID_A, "run_h5_k79", 1,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-k79-a2", INSTRUMENT_ID_A, "run_h5_k79", 2,
                         "2026-11-30T10:00:00Z"),  # инверсия времени
        make_price_event("evt-k79-b1", INSTRUMENT_ID_B, "run_h5_k79", 1,
                         "2026-11-30T10:02:00Z"),
        make_price_event("evt-k79-b2", INSTRUMENT_ID_B, "run_h5_k79", 2,
                         "2026-11-30T10:03:00Z"),
    ]
    baseline = None
    for index, permutation in enumerate(
            itertools.islice(itertools.permutations(events), 6)):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result_a = env.assemble_active(
            figi=FIGI_A, ticker=TICKER_A, execution_run_id="run_h5_k79",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        result_b = env.assemble_active(
            figi=FIGI_B, ticker=TICKER_B, execution_run_id="run_h5_k79",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        loop, recorder = _loop_for(
            [result_a.instance, result_b.instance], env.run_registry,
            RecordingDispatcher)
        loop_result = loop.run(list(permutation))
        fingerprint = (
            tuple(recorder.recorded),
            tuple((outcome.reason_code, outcome.error,
                   outcome.state_version_after, outcome.stream_epoch_after)
                  for outcome in loop_result.outcomes),
            result_a.instance.state_sha256(),
            result_b.instance.state_sha256(),
            result_a.instance.execution_trace(),
            result_b.instance.execution_trace(),
        )
        if baseline is None:
            baseline = fingerprint
        else:
            assert fingerprint == baseline, \
                f"перестановка {index} дала иной результат"
    # Ожидаемый состав: sber seq=1 OK; sber seq=2 (время убывает) ->
    # H3_REJECTED; gazp seq=1,2 OK.
    assert baseline[1][0][0] == "OK"
    assert baseline[1][1][0] == "H3_REJECTED"
    assert "OutOfOrderEvent" in baseline[1][1][1]
    assert baseline[1][2][0] == "OK" and baseline[1][3][0] == "OK"


# --- 80-83: неоднозначная доставка (CORRECTION T-2) ---------------------------


def test_scenario_80_ambiguous_delivery_single_outcome(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(80) Два ACTIVE-экземпляра на одном (instrument, run) с разными
    definition/profile: одно событие через цикл -> РОВНО один исход:
    reason_code='AMBIGUOUS_TARGET', accepted=False,
    runtime_instance_id=None, kind=None, state_version_after=None,
    stream_epoch_after=None; error содержит event_id и ОТСОРТИРОВАННЫЙ
    кортеж ОБОИХ кандидатов (T-2; точка raise — диспетчер, точка
    перехвата — цикл §8.3 шаг 3)."""
    instance_a, alt_instance = _assemble_ambiguous_pair(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, "run_h5_k80")
    candidates = tuple(sorted((instance_a.runtime_instance_id,
                               alt_instance.runtime_instance_id)))
    loop, _rec = _loop_for([instance_a, alt_instance], run_registry)
    loop_result = loop.run([make_price_event(
        "evt-k80-1", INSTRUMENT_ID_A, "run_h5_k80", 1,
        "2026-11-30T10:00:00Z")])
    assert loop_result.processed_count == 1
    assert len(loop_result.outcomes) == 1
    outcome = loop_result.outcomes[0]
    assert outcome.reason_code == "AMBIGUOUS_TARGET"
    assert outcome.accepted is False
    assert outcome.runtime_instance_id is None
    assert outcome.kind is None
    assert outcome.state_version_after is None
    assert outcome.stream_epoch_after is None
    assert "evt-k80-1" in outcome.error
    for candidate in candidates:
        assert candidate in outcome.error
    assert outcome.error.index(candidates[0]) < \
        outcome.error.index(candidates[1])  # отсортированный кортеж


def test_scenario_81_batch_continues_after_ambiguous(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(81) Продолжение после ambiguous: батч [ambiguous-событие
    инструмента X; независимое событие инструмента Y с единственным
    корректным адресатом] -> исход X == AMBIGUOUS_TARGET; Y обработан
    успешно (OK, state_version вырос, trace дополнен); батч не прерван;
    processed_count == 2."""
    instance_a, alt_instance = _assemble_ambiguous_pair(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, "run_h5_k81")
    register_demo_artifacts(definition_store, profile_store)
    result_y = assembler.assemble(
        figi=FIGI_B, ticker=TICKER_B, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_k81")
    controller.activate(result_y.instance)
    loop, _rec = _loop_for(
        [instance_a, alt_instance, result_y.instance], run_registry)
    loop_result = loop.run([
        make_price_event("evt-k81-amb", INSTRUMENT_ID_A, "run_h5_k81", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k81-y", INSTRUMENT_ID_B, "run_h5_k81", 1,
                         "2026-11-30T10:01:00Z"),
    ])
    assert loop_result.processed_count == 2
    first, second = loop_result.outcomes
    assert first.reason_code == "AMBIGUOUS_TARGET"
    assert second.reason_code == "OK"
    assert second.accepted is True
    assert second.runtime_instance_id == \
        result_y.instance.runtime_instance_id
    assert second.state_version_after == 2
    assert len(result_y.instance.execution_trace()) == 1
    # Состояние кандидатов X не изменено (проверяется в 83).
    assert result_y.instance.lifecycle_status.value == "ACTIVE"


def test_scenario_82_exactly_one_outcome_per_event(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(82) Батч из K событий разных инструментов/потоков, одно из
    которых ambiguous -> каждое входное событие даёт РОВНО один исход:
    processed_count == K; len(outcomes) == K; РОВНО один исход с
    AMBIGUOUS_TARGET; остальные — согласно своим доставкам; ни одного
    дубликата исхода и ни одной потери (P-7 + T-2); порядок исходов ==
    порядку слияния §8.2."""
    instance_a, alt_instance = _assemble_ambiguous_pair(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, "run_h5_k82")
    register_demo_artifacts(definition_store, profile_store)
    result_y = assembler.assemble(
        figi=FIGI_B, ticker=TICKER_B, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_k82")
    controller.activate(result_y.instance)
    loop, _rec = _loop_for(
        [instance_a, alt_instance, result_y.instance], run_registry)
    batch = [
        make_price_event("evt-k82-y1", INSTRUMENT_ID_B, "run_h5_k82", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k82-y2", INSTRUMENT_ID_B, "run_h5_k82", 2,
                         "2026-11-30T10:01:00Z"),
        make_price_event("evt-k82-amb", INSTRUMENT_ID_A, "run_h5_k82", 1,
                         "2026-11-30T10:02:00Z"),
        make_price_event("evt-k82-y3", INSTRUMENT_ID_B, "run_h5_k82", 3,
                         "2026-11-30T10:03:00Z"),
        make_price_event("evt-k82-y4", INSTRUMENT_ID_B, "run_h5_k82", 4,
                         "2026-11-30T10:04:00Z"),
    ]
    loop_result = loop.run(batch)
    k = len(batch)
    assert loop_result.processed_count == k
    assert len(loop_result.outcomes) == k
    ambiguous = [outcome for outcome in loop_result.outcomes
                 if outcome.reason_code == "AMBIGUOUS_TARGET"]
    assert len(ambiguous) == 1
    reasons = [outcome.reason_code for outcome in loop_result.outcomes]
    assert reasons == ["OK", "OK", "AMBIGUOUS_TARGET", "OK", "OK"]
    # Ни одного дубликата исхода и ни одной потери: каждое событие
    # батча отражено ровно в одном исходе в порядке слияния.
    assert result_y.instance.state_payload()["events_processed"] == 4
    assert len(result_y.instance.execution_trace()) == 4


def test_scenario_83_no_arbitrary_choice_candidates_unchanged(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(83) Отсутствие случайного выбора: после ambiguous-события
    state_version/trace/state_sha256 ОБОИХ кандидатов НЕ изменились;
    targets_for(event) возвращает ОБОИХ кандидатов (сортированный
    кортеж); повторный прогон того же батча -> идентичный исход
    AMBIGUOUS_TARGET с идентичным кортежем кандидатов (детерминизм,
    не «первый побеждает»)."""
    instance_a, alt_instance = _assemble_ambiguous_pair(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, "run_h5_k83")
    candidates = tuple(sorted((instance_a.runtime_instance_id,
                               alt_instance.runtime_instance_id)))
    loop, dispatcher = _loop_for(
        [instance_a, alt_instance], run_registry, RecordingDispatcher)
    event = make_price_event("evt-k83-1", INSTRUMENT_ID_A, "run_h5_k83", 1,
                             "2026-11-30T10:00:00Z")
    assert dispatcher.targets_for(event) == candidates

    def _fingerprint(instance):
        return (instance.state_payload()["state_version"],
                instance.state_sha256(),
                instance.execution_trace())
    before = {instance.runtime_instance_id: _fingerprint(instance)
              for instance in (instance_a, alt_instance)}
    first_result = loop.run([event])
    first_outcome = first_result.outcomes[0]
    after = {instance.runtime_instance_id: _fingerprint(instance)
             for instance in (instance_a, alt_instance)}
    assert before == after  # событие никому не передано
    # Повторный прогон того же батча (та же неоднозначность): исход
    # идентичен (детерминизм, не «первый побеждает»).
    second_result = loop.run([event])
    second_outcome = second_result.outcomes[0]
    assert first_outcome == second_outcome
    assert {instance.runtime_instance_id: _fingerprint(instance)
            for instance in (instance_a, alt_instance)} == before
    assert "evt-k83-1" in second_outcome.error
    for candidate in candidates:
        assert candidate in second_outcome.error


# --- 84: словарная согласованность и ПОРЯДОК ПЕРЕХВАТА (T-2.1) ----------------


def test_scenario_84_reason_dictionary_and_catch_order(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, run_registry):
    """(84) Словарная согласованность reason_code и ПОРЯДОК ПЕРЕХВАТА
    (статическая проверка, стиль группы J; порядок перехвата —
    CORRECTION T-2.1):
    (a) ADE.reason == 'AMBIGUOUS_TARGET'; DE.reason из закрытого набора;
    (b) ТЗ §8.6.4 содержит все пять кодов; матрица содержит строки 80-84;
    (c) ни один компонент пакета не формирует reason_code вне словаря;
    (d) AMBIGUOUS_TARGET принадлежит словарю REASON_CODES;
    (e) AmbiguousDispatchError — ПОДКЛАСС DispatchError (issubclass);
    (f) в event_loop.py специальная ветка ADE стоит РАНЬШЕ общей ветки
        DE (AST-проверка порядка except-веток);
    (g) cross-проверка с динамикой группы K."""
    # (e) иерархия исключений (§6.1).
    assert issubclass(AmbiguousDispatchError, DispatchError)
    # (a) машиночитаемые причины.
    ambiguous = AmbiguousDispatchError("ambiguous")
    assert ambiguous.reason == "AMBIGUOUS_TARGET" == \
        DISPATCH_REASON_AMBIGUOUS_TARGET
    for reason in (DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
                   DISPATCH_REASON_NO_ACTIVE_TARGET):
        failure = DispatchError("delivery refused", reason)
        assert failure.reason == reason
        assert reason in {"NO_INSTANCE_FOR_KEY", "NO_ACTIVE_TARGET"}
    # (d) закрытый словарь исходов диспетчера.
    assert set(REASON_CODES) == CLOSED_REASON_CODES
    assert "AMBIGUOUS_TARGET" in REASON_CODES
    # (b) фактические документы принятой спецификации.
    tz_path, matrix_path = _find_spec_documents()
    with open(tz_path, "r", encoding="utf-8") as handle:
        tz_source = handle.read()
    with open(matrix_path, "r", encoding="utf-8") as handle:
        matrix_source = handle.read()
    for code in sorted(CLOSED_REASON_CODES):
        assert code in tz_source, \
            f"ТЗ §8.6.4: код {code} отсутствует"
    for row in ("80", "81", "82", "83", "84"):
        assert f"| {row} |" in matrix_source, \
            f"матрица приёмки: строка {row} отсутствует"
    # (c) ни один компонент пакета не формирует reason_code вне
    # закрытого словаря (структурная проверка исходников).
    package_dir = _PACKAGE_DIR
    for name in sorted(os.listdir(package_dir)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(package_dir, name)
        with open(path, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        for node in ast.walk(tree):
            keywords = getattr(node, "keywords", [])
            for keyword in keywords:
                if keyword.arg == "reason_code" and \
                        isinstance(keyword.value, ast.Constant) and \
                        isinstance(keyword.value.value, str):
                    assert keyword.value.value in CLOSED_REASON_CODES, \
                        f"{name}: reason_code вне закрытого словаря: " \
                        f"{keyword.value.value!r}"
    # (f) ПОРЯДОК ПЕРЕХВАТА (T-2.1): в event_loop.py специальная ветка
    # AmbiguousDispatchError стоит РАНЬШЕ общей ветки DispatchError
    # (AST-проверка: список handlers анализируемого Try).
    with open(os.path.join(package_dir, "event_loop.py"), "r",
              encoding="utf-8") as handle:
        loop_tree = ast.parse(handle.read(), filename="event_loop.py")
    found = False
    for node in ast.walk(loop_tree):
        if not isinstance(node, ast.Try):
            continue
        special_index = None
        general_index = None
        for index, handler in enumerate(node.handlers):
            handler_type = handler.type
            name = None
            if isinstance(handler_type, ast.Name):
                name = handler_type.id
            elif isinstance(handler_type, ast.Attribute):
                name = handler_type.attr
            if name == "AmbiguousDispatchError":
                special_index = index
            elif name == "DispatchError":
                general_index = index
        if special_index is not None and general_index is not None:
            found = True
            assert special_index < general_index, \
                "T-2.1 НАРУШЕН: общая ветка DispatchError стоит раньше " \
                "специальной ветки AmbiguousDispatchError"
    assert found, \
        "пара веток (AmbiguousDispatchError, DispatchError) не найдена " \
        "в event_loop.py — структурная проверка T-2.1 не выполнена"
    # (g) cross-проверка с динамикой группы K: ambiguous-событие — РОВНО
    # ОДИН исход AMBIGUOUS_TARGET с event_id и кортежем кандидатов;
    # следующее независимое событие батча продолжает обрабатываться —
    # поведение достижимо ТОЛЬКО при соблюдении (f).
    instance_a, alt_instance = _assemble_ambiguous_pair(
        assembler, controller, definition_store, profile_store,
        specification_registry, executive_registry, manager, "run_h5_k84")
    register_demo_artifacts(definition_store, profile_store)
    result_y = assembler.assemble(
        figi=FIGI_B, ticker=TICKER_B, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_k84")
    controller.activate(result_y.instance)
    loop, _rec = _loop_for(
        [instance_a, alt_instance, result_y.instance], run_registry)
    loop_result = loop.run([
        make_price_event("evt-k84-amb", INSTRUMENT_ID_A, "run_h5_k84", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-k84-y", INSTRUMENT_ID_B, "run_h5_k84", 1,
                         "2026-11-30T10:01:00Z"),
    ])
    assert [outcome.reason_code
            for outcome in loop_result.outcomes] == \
        ["AMBIGUOUS_TARGET", "OK"]
    ambiguous_outcome = loop_result.outcomes[0]
    assert ambiguous_outcome.accepted is False
    assert ambiguous_outcome.runtime_instance_id is None
    assert "evt-k84-amb" in ambiguous_outcome.error
    for candidate in sorted((instance_a.runtime_instance_id,
                             alt_instance.runtime_instance_id)):
        assert candidate in ambiguous_outcome.error
    assert loop_result.outcomes[1].state_version_after == 2
