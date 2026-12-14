# historical_engine/tests/test_stage_f1_driver_end_to_end.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Сквозная РЕАЛЬНАЯ
# цепочка ТЗ Stage F1 (§15, главная доказуемая цепочка):
#
#   фактический RuntimeEvent (план HE-2 драйвера)
#     -> РЕАЛЬНАЯ обработка SequentialEventLoop.run
#        (EventDispatcher -> RuntimeInstance.process_event)
#     -> успешный DispatchOutcome
#     -> доверенный producer CertifiedAcceptedEvent
#       (historical_engine/event_certification.py, единственный)
#     -> НЕИЗМЕНЁННЫЙ Stage E BarProgression carrier.advance
#     -> RuntimeState persistence (with_committed_event, blocks)
#     -> строгий restore из snapshot
#     -> пост-фактум сверка с завершённым DeliveryReport.
#
# Каждый узел цепочки проверяется ОТДЕЛЬНЫМ утверждением; никакого
# «тест сам кладёт событие в carrier» — событие проходит ТОЛЬКО через
# штатный драйвер/loop/диспетчер. Детерминизм и паритет рестарта
# (база F3) закрепляются здесь же.

from __future__ import annotations

from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CertifiedProgressionSink,
    correlate_delivery_report,
)
from historical_engine.clock import SimulationClock
from historical_engine.event_driver import (
    EventDriverDeliveryError,
    HistoricalEventDriver,
)
from runtime_orchestration import InstrumentDirectory
from runtime_orchestration.event_loop import EventLoopResult
from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    FIGI,
    INSTRUMENT_ID,
    TICKER,
    anchor_of_first_event,
    assemble_f1_instance,
    build_f1_dataset,
    make_bar_source,
    make_f1_loop,
)


def build_f1_stack(tmp_path, *, rows: int = 6):
    """ПОЛНАЯ РЕАЛЬНАЯ стопка F1: dataset -> driver -> sink F1 ->
    loop -> dispatcher -> instance; контур от якоря первого события."""
    dataset = build_f1_dataset(tmp_path, rows=rows)
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=rows)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    return SimpleNamespace(dataset=dataset, instance=instance, loop=loop,
                           events=events, carrier=carrier, sink=sink,
                           directory=directory, driver=driver)


# --- полная цепочка ----------------------------------------------------------------

def test_f1_full_chain_real_processing_to_correlation(tmp_path):
    """ГЛАВНАЯ ЦЕПОЧКА ТЗ §15: каждый узел доказан на реальном прогоне.
    Никакой ручной передачи событий в carrier: весь поток проходит
    штатный HistoricalEventDriver -> sink -> loop -> dispatcher ->
    process_event; сертификаты создаются ТОЛЬКО доверенным producer'ом
    ПОСЛЕ успешных DispatchOutcome."""
    stack = build_f1_stack(tmp_path)
    report = stack.driver.run()

    # 1) Реальная обработка: DELIVERED, 6/6 событий.
    assert report.status == "DELIVERED"
    assert report.prepared_event_count == report.delivered_count == 6
    # 2) Sink возвращал РЕАЛЬНЫЙ EventLoopResult (не composition):
    #    проверяется контрактом sink'а при сборке; исходы — dispatcher'а.
    tape = stack.carrier.certification_log
    assert len(tape) == 6
    # 3) Производитель подтвердил каждое событие журналом экземпляра:
    #    для каждого сертификата в append-only trace есть запись с тем же
    #    event_id и state_version_after (значения из DispatchOutcome).
    trace = {record.get("event_id"): record
             for record in stack.instance.execution_trace()
             if record.get("kind") == "event"}
    assert set(item.event_id for item in tape) == set(trace.keys())
    assert len(trace) == 6
    # 4) Carrier продвинут ТОЛЬКО сертифицированными событиями:
    #    progression == 6, last == последний сертификат.
    view = stack.carrier.progression_view()
    assert view.progression_count == 6
    assert view.last_bar_event_id == tape[-1].event_id
    assert view.last_bar_sequence_number == tape[-1].sequence_number
    # 5) RuntimeState persistence: документ живёт в blocks контейнера,
    #    состояние согласовано со строгим restore.
    payload = stack.carrier.state_payload()
    assert set(payload["blocks"].keys()) == \
        {stack.carrier.block_instance_id}
    assert payload["events_processed"] == 6
    # 6) Зеркало курсора: контур == реальный экземпляр.
    live = stack.instance.state_payload()
    assert payload["events_processed"] == live["events_processed"]
    assert payload["state_version"] == live["state_version"]
    assert payload["last_event"]["event_id"] == \
        live["last_event"]["event_id"] == stack.events[5].event_id
    # 7) Строгий restore: снапшот -> новый контур того же экземпляра.
    envelope = stack.carrier.snapshot()
    fresh = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=stack.instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(
            stack.events))
    fresh.restore_snapshot(envelope)
    assert fresh.state_sha256() == stack.carrier.state_sha256()
    # 8) Пост-фактум сверка с завершённым DeliveryReport (F0-OD-C, C1).
    summary = correlate_delivery_report(
        certificates=tape, carrier=stack.carrier, report=report)
    assert summary["status"] == "CORRELATED"
    assert summary["certificate_count"] == 6
    assert summary["progression_count"] == 6
    # 9) Лента сертификации побитово == записи отчёта (parity 1).
    records = [record for record in report.events
               if record.instrument_id == stack.carrier.instrument_id]
    for certificate, record in zip(tape, records):
        assert certificate.event_id == record.event_id
        assert certificate.sequence_number == record.sequence_number
        assert certificate.instrument_id == record.instrument_id
        assert certificate.stream_epoch == record.stream_epoch
        assert certificate.event_type == record.event_type


# --- детерминизм -------------------------------------------------------------------

def test_f1_two_full_runs_bitwise_identical(tmp_path):
    """Детерминизм (база T-30): два независимых прогона на одинаковых
    данных дают побитово одинаковые DeliveryReport, ленты сертификации
    и контейнерные состояния носителя."""
    reports = []
    digests = []
    tapes = []
    for _attempt in range(2):
        stack = build_f1_stack(tmp_path)
        report = stack.driver.run()
        reports.append(report)
        digests.append(stack.carrier.state_sha256())
        tapes.append(tuple(item.as_jsonable()
                           for item in stack.carrier.certification_log))
    assert reports[0] == reports[1]  # frozen dataclass: полное равенство
    assert digests[0] == digests[1]
    assert tapes[0] == tapes[1]


# --- прерванный прогон + restore ---------------------------------------------------

def test_f1_interrupted_run_restore_parity_wrapped_sink(tmp_path):
    """Прерванный прогон через sink-обёртку (wrapper передаётся при
    сборке драйвера): restore контура на курсоре 2 == чистый прогон
    2 событий побитово; продолжение чистого прогона == полный прогон
    побитово (паритет рестарта на уровне контура, база F3)."""
    # Эталон: полный прогон.
    reference = build_f1_stack(tmp_path)
    reference.driver.run()
    reference_digest = reference.carrier.state_sha256()
    reference_view = reference.carrier.progression_view().as_jsonable()

    # Прерванный прогон: sink-обёртка падает на 3-м вызове.
    dataset = build_f1_dataset(tmp_path, rows=6)
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(
        bar_count=6, source="historical_event_driver")
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    inner_sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    calls = {"n": 0}

    def exploding_sink(batch):
        calls["n"] += 1
        if calls["n"] == 3:
            raise EventDriverDeliveryError("sink boom")
        return inner_sink(batch)

    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=exploding_sink, instrument_directory=directory,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    assert driver.report.status == "STOPPED_DELIVERY_ERROR"
    assert len(carrier.certification_log) == 2

    # Restore в свежий контур того же экземпляра (курсор 2 == конверт 2).
    envelope = carrier.snapshot()
    resumed = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    resumed.restore_snapshot(envelope)
    # Чистый прогон ровно 2 событий (тот же штатный источник с меткой
    # драйвера) — эталон состояния на курсоре 2.
    clean_instance = assemble_f1_instance()
    clean_loop = make_f1_loop(clean_instance)
    _src, clean_events = make_bar_source(
        bar_count=6, source="historical_event_driver")
    clean_carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=clean_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(
            clean_events))
    clean_sink = CertifiedProgressionSink(event_loop=clean_loop, carriers={
        clean_instance.runtime_instance_id: clean_carrier})
    for event in clean_events[:2]:
        result = clean_sink((event,))
        assert not result.has_failures
    assert resumed.state_sha256() == clean_carrier.state_sha256()

    # Продолжение прерванного прогона чистым прогоном (те же события):
    # события 3..6 доставляются восстановленному контуру через штатный
    # sink его экземпляра; финал == полный непрерывный прогон побитово.
    resumed_sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: resumed})
    # Экземпляр прерванного прогона остановлен на курсоре 2 (события 3+
    # не передавались драйвером); доставляем остаток плана штатным sink.
    for event in events[2:]:
        result = resumed_sink((event,))
        assert not result.has_failures
    assert resumed.state_sha256() == reference_digest
    assert resumed.progression_view().as_jsonable() == reference_view
    assert resumed.progression_view().progression_count == 6
    # Лента сегмента продолжения — события 3..6 (документировано).
    assert [item.sequence_number
            for item in resumed.certification_log] == [3, 4, 5, 6]
