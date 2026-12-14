# historical_engine/tests/test_stage_f1_delivery_correlation.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Пост-фактум сверка
# завершённого DeliveryReport с лентой сертификации и состоянием
# носителя (F0-OD-C ВАРИАНТ C1 — ACCEPTED владельцем; матрица F0 T-02;
# ТЗ Stage F1 §6.5).
#
# ЧТО ДОКАЗЫВАЕТСЯ (аудит F1, п.5): корреляция ОБНАРУЖИВАЕТ
#   * пропуски (сертификат выпал из ленты — CORRELATION_CERTIFICATES_
#     VS_RECORDS_MISMATCH «пропущенные сертификаты»);
#   * лишние события (сертификат без записи отчёта — «лишние»);
#   * несовпадения identity: execution_run_id / stream_epoch отчёта
#     против носителя; per-позиционные event_id/sequence_number/
#     instrument_id/stream_epoch/event_type;
#   * отчёт не DELIVERED (паритет не объявляется на остановленном
#     прогоне), несогласованные счётчики (prepared/delivered/len(events));
#   * расхождение состояния носителя с лентой (progression mismatch);
#   * и ПОДТВЕРЖДАЕТ соответствие на РЕАЛЬНОМ прогоне: лента
#     сертификации побитово == записи DELIVERED-отчёта (T-02, parity
#     категория 1), включая двухинструментальный прогон (фильтр
#     записей по instrument_id носителя).
#
# ОГРАНИЧЕНИЕ (документировано в correlate_delivery_report честно):
# DeliveryRecord не несёт runtime_instance_id — поуровневая сверка поля
# выполняется по run-level execution_run_id отчёта.

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
    CorrelationMismatchError,
    correlate_delivery_report,
)
from historical_engine.clock import SimulationClock
from historical_engine.event_driver import DeliveryRecord, \
    DeliveryReport, EventDriverDeliveryError, HistoricalEventDriver
from runtime_orchestration import InstrumentDirectory
from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    FIGI,
    INSTRUMENT_ID,
    TICKER,
    anchor_of_first_event,
    assemble_f1_driver,
    assemble_f1_instance,
    build_f1_dataset,
    make_bar_source,
    make_f1_loop,
)

FIGI_B = "BBG000000202"
TICKER_B = "F1B"
INSTRUMENT_B = "inst_f1_fixture_b"


# --- РЕАЛЬНЫЙ полный прогон: лента == отчёт (T-02) ------------------------------------

def test_f1_t02_certified_stream_equals_delivery_report(tmp_path):
    """T-02: РЕАЛЬНЫЙ прогон штатного HistoricalEventDriver (HE-2) с
    sink F1: report DELIVERED; лента сертификации побитово == записи
    отчёта (event_id/sequence/instrument/epoch); корреляция -> CORRELATED;
    progression == len(ленты); last == последний сертификат."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path), bar_count=6)
    report = driver.run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 6
    tape = carrier.certification_log
    assert len(tape) == 6
    records = [record for record in report.events
               if record.instrument_id == carrier.instrument_id]
    assert len(records) == 6
    for certificate, record in zip(tape, records):
        assert certificate.event_id == record.event_id
        assert certificate.sequence_number == record.sequence_number
        assert certificate.instrument_id == record.instrument_id
        assert certificate.stream_epoch == record.stream_epoch
        assert certificate.event_type == record.event_type
    summary = correlate_delivery_report(
        certificates=tape, carrier=carrier, report=report)
    assert summary["status"] == "CORRELATED"
    assert summary["certificate_count"] == summary["record_count"] == 6
    assert summary["progression_count"] == 6
    assert summary["last_bar_event_id"] == records[-1].event_id
    assert summary["last_bar_sequence_number"] == 6
    assert summary["first_record_event_id"] == records[0].event_id


def test_f1_correlation_summary_deterministic(tmp_path):
    """Сводка корреляции детерминированна: два вызова на тех же
    свидетелях дают побитово одинаковый результат."""
    driver, carrier, _instance = assemble_f1_driver(
        build_f1_dataset(tmp_path), bar_count=4)
    report = driver.run()
    tape = carrier.certification_log
    one = correlate_delivery_report(certificates=tape, carrier=carrier,
                                    report=report)
    two = correlate_delivery_report(certificates=tape, carrier=carrier,
                                    report=report)
    assert one == two


def test_f1_two_instrument_run_each_carrier_correlates_own_stream(tmp_path):
    """Двухинструментальный прогон: каждый носитель коррелирует СОБСТВЕННЫЙ
    поток (фильтр записей отчёта по instrument_id), оба DELIVERED->CORRELATED."""
    dataset = build_f1_dataset(
        tmp_path, instruments=((FIGI, TICKER), (FIGI_B, TICKER_B)))
    instance_a = assemble_f1_instance(instrument_id=INSTRUMENT_ID,
                                      runtime_prefix="rti_a")
    instance_b = assemble_f1_instance(instrument_id=INSTRUMENT_B,
                                      runtime_prefix="rti_b")
    loop = make_f1_loop(instance_a, instance_b)
    _src_a, events_a = make_bar_source(bar_count=6)
    _src_b, events_b = make_bar_source(instrument_id=INSTRUMENT_B,
                                       bar_count=6)
    carrier_a = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_a", instance=instance_a,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events_a))
    carrier_b = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_b", instance=instance_b,
        stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events_b))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance_a.runtime_instance_id: carrier_a,
        instance_b.runtime_instance_id: carrier_b})
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    directory.bind(figi=FIGI_B, ticker=TICKER_B, instrument_id=INSTRUMENT_B)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    report = driver.run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 12
    summary_a = correlate_delivery_report(
        certificates=carrier_a.certification_log, carrier=carrier_a,
        report=report)
    summary_b = correlate_delivery_report(
        certificates=carrier_b.certification_log, carrier=carrier_b,
        report=report)
    assert summary_a["record_count"] == 6
    assert summary_b["record_count"] == 6
    assert summary_a["progression_count"] == 6
    assert summary_b["progression_count"] == 6
    # Потоки не перепутаны: last каждого — событие СВОЕГО инструмента.
    assert summary_a["last_bar_event_id"] == events_a[5].event_id
    assert summary_b["last_bar_event_id"] == events_b[5].event_id


# --- обнаружение пропусков и лишних сертификатов ---------------------------------------

@pytest.fixture()
def delivered(tmp_path):
    """РЕАЛЬНО доставленный прогон: driver + carrier + DELIVERED отчёт
    (строки датасета == bar_count: план и якорь согласованы)."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=5), bar_count=5)
    report = driver.run()
    assert report.status == "DELIVERED"
    return SimpleNamespace(driver=driver, carrier=carrier,
                           instance=instance, report=report)


def test_f1_correlation_detects_dropped_certificate_gap(delivered):
    """ПРОПУСК: сертификат выпал из ленты (лента короче принятого
    потока отчёта) -> typed mismatch «пропущенные сертификаты»."""
    tape = delivered.carrier.certification_log
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape[:-1], carrier=delivered.carrier,
            report=delivered.report)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH"
    assert "пропущенные" in str(exc_info.value)


def test_f1_correlation_detects_extra_certificate(delivered):
    """ЛИШНЕЕ: сертификат события, отсутствующего в принятом потоке
    отчёта -> typed mismatch «лишние сертификаты» (сертификат
    сконструирован ТЕСТОВЫМ слоем — вне production producer'а)."""
    from exit_contracts.carriers import (
        CALLER_ACCEPTANCE_STATUS_ACCEPTED, EVENT_TYPE_BAR_CLOSED,
        CertifiedAcceptedEvent)
    tape = delivered.carrier.certification_log
    extra = CertifiedAcceptedEvent(
        event_id="bar_closed-000099-extra-cert",
        event_type=EVENT_TYPE_BAR_CLOSED, sequence_number=99,
        runtime_instance_id=delivered.carrier.runtime_instance_id,
        execution_run_id=delivered.carrier.execution_run_id,
        instrument_id=delivered.carrier.instrument_id,
        stream_epoch=delivered.carrier.stream_epoch,
        acceptance_status=CALLER_ACCEPTANCE_STATUS_ACCEPTED)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape + (extra,), carrier=delivered.carrier,
            report=delivered.report)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH"
    assert "лишние" in str(exc_info.value)


# --- обнаружение несовпадений identity -------------------------------------------------

def test_f1_correlation_detects_run_mismatch(delivered):
    """Отчёт другого execution run против носителя ->
    CORRELATION_RUN_MISMATCH."""
    other_report = dataclasses.replace(
        delivered.report, execution_run_id="run_f1_foreign_run")
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=other_report)
    assert exc_info.value.reason_code == "CORRELATION_RUN_MISMATCH"


def test_f1_correlation_detects_stream_epoch_mismatch(delivered):
    """Отчёт другой эпохи против носителя ->
    CORRELATION_STREAM_EPOCH_MISMATCH."""
    other_report = dataclasses.replace(delivered.report, stream_epoch=2)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=other_report)
    assert exc_info.value.reason_code == "CORRELATION_STREAM_EPOCH_MISMATCH"


@pytest.mark.parametrize("field,value", [
    ("event_id", "bar_closed-000003-forged-id"),
    ("sequence_number", 42),
    ("stream_epoch", 2),
    ("event_type", "MARKET_DATA_UPDATE"),
])
def test_f1_correlation_detects_per_position_mismatches(
        delivered, field, value):
    """Позиционные несовпадения (event_id/sequence/epoch/event_type
    одной записи) -> CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH."""
    records = list(delivered.report.events)
    position = 2
    record = dataclasses.replace(records[position], **{field: value})
    records[position] = record
    other_report = dataclasses.replace(delivered.report,
                                       events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=other_report)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH"


def test_f1_correlation_detects_foreign_instrument_record(delivered):
    """Запись с чужим instrument_id: фильтр по инструменту носителя
    выбрасывает её -> счётчик ленты != принятый поток -> typed mismatch
    (лишние сертификаты относительно урезанного потока отчёта)."""
    records = list(delivered.report.events)
    position = 2
    record = dataclasses.replace(records[position],
                                 instrument_id="inst_forged")
    records[position] = record
    other_report = dataclasses.replace(delivered.report,
                                       events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=other_report)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH"
    assert "лишние" in str(exc_info.value)


# --- обнаружение остановленного прогона и несогласованных счётчиков ---------------------

def test_f1_real_stopped_run_report_refused(tmp_path):
    """РЕАЛЬНО остановленный прогон (sink-отказ на третьем событии):
    отчёт STOPPED_DELIVERY_ERROR; корреляция отказывает (parity не
    объявляется на остановленном прогоне); контур остался на 2
    сертификатах (частичной доставки не существует)."""
    dataset = build_f1_dataset(tmp_path)
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=5)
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
    # Драйвер: отказ sink -> честный STOPPED_DELIVERY_ERROR в отчёте
    # (фиксируется ДО проброса исключения владельцу — контракт HE-2).
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    report = driver.report
    assert report.status == "STOPPED_DELIVERY_ERROR"
    assert calls["n"] == 3
    assert len(carrier.certification_log) == 2  # два события успели
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=report)
    assert exc_info.value.reason_code == "CORRELATION_REPORT_NOT_DELIVERED"


def test_f1_correlation_refuses_non_delivered_status_report(delivered):
    """STOPPED-статус (подмена статуса DELIVERED-отчёта): parity не
    объявляется на остановленном прогоне."""
    stopped_report = dataclasses.replace(
        delivered.report, status="STOPPED_RUNTIME_REJECTION")
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=stopped_report)
    assert exc_info.value.reason_code == "CORRELATION_REPORT_NOT_DELIVERED"


def test_f1_correlation_refuses_counts_inconsistent_report(delivered):
    """Несогласованные счётчики отчёта (prepared != delivered !=
    len(events)) -> CORRELATION_REPORT_COUNTS_INCONSISTENT."""
    inconsistent = dataclasses.replace(
        delivered.report, prepared_event_count=5, delivered_count=4)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=inconsistent)
    assert exc_info.value.reason_code == \
        "CORRELATION_REPORT_COUNTS_INCONSISTENT"


def test_f1_correlation_refuses_non_report_object(delivered):
    """Не-DeliveryReport объект (словарь/подмена) -> отказ."""
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier,
            report={"status": "DELIVERED"})
    assert exc_info.value.reason_code == "CORRELATION_REPORT_NOT_DELIVERED"


# --- обнаружение расхождения состояния носителя ------------------------------------------

def test_f1_correlation_detects_progression_mismatch(delivered):
    """Состояние носителя расходится с лентой (last_bar provenance
    подменён в пере-штампованном снапшоте — честная граница restore,
    documented в test_stage_f1_restore_tampering): корреляция с
    РЕАЛЬНОЙ лентой и РЕАЛЬНЫМ отчётом ловит расхождение
    (CORRELATION_PROGRESSION_MISMATCH) — пост-фактум паритет
    восстанавливает истину по независимым свидетелям."""
    from validators.persistence import stamp_document
    from stage_f1_fixtures import anchor_of_first_event as _anchor
    _source, events = make_bar_source(bar_count=5)
    # Жертва: новый контур того же экземпляра на ТОЙ ЖЕ точке потока,
    # restore подменённого снапшота (курсор не тронут — зеркало
    # проходит; подменён только last_bar provenance носителя).
    envelope = delivered.carrier.snapshot()
    mutable = jsonable_copy_of(envelope)
    block_id = delivered.carrier.block_instance_id
    block = dict(mutable["state"]["blocks"][block_id])
    payload = dict(block["payload"])
    payload["last_bar_event_id"] = "bar_closed-forged-last"
    payload["last_bar_sequence_number"] = 1
    block["payload"] = payload
    mutable["state"]["blocks"][block_id] = block
    restamped = stamp_document(mutable)
    victim = BarProgressionCarrierRuntime(
        block_instance_id=block_id, instance=delivered.instance,
        stream_epoch=1, opened_event_anchor=_anchor(events))
    victim.restore_snapshot(restamped)
    assert victim.progression_view().progression_count == 5
    # Correction 02: контракт корреляции строже (payload parity) —
    # восстановленная жертва несёт пустую сегментную parity-ленту;
    # тестовый слой передаёт РЕАЛЬНЫЕ parity-наблюдения прогона.
    # Intent теста — прогрессионный mismatch — сохранён.
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=victim, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "CORRELATION_PROGRESSION_MISMATCH"
    # Позитивный контроль: нетронутый контур коррелирует без отказов.
    summary = correlate_delivery_report(
        certificates=delivered.carrier.certification_log,
        carrier=delivered.carrier, report=delivered.report)
    assert summary["status"] == "CORRELATED"


def jsonable_copy_of(envelope) -> dict:
    """Мутируемая копия замороженного конверта (принятый примитив H.2)."""
    from validators.immutability import jsonable_copy
    return jsonable_copy(envelope)
