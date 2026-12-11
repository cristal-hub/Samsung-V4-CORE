# historical_engine/tests/test_event_driver.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2. Базовая доставка (ТЗ §12.A)
# и типизированные fail-closed отказы входа (ТЗ §12.E частично).
#
# Только синтетические данные (conftest HE-1); никаких пользовательских
# CSV; никаких изменений защищённых пакетов. Sink — тестовый двойник
# с контрактом штатной точки входа runtime (один позиционный аргумент —
# последовательность RuntimeEvent).

import dataclasses

import pytest

from historical_engine.clock import SimulationClock
from historical_engine.event_driver import (
    DeliveryReport,
    EventDriverInputError,
    EventDriverStateError,
    HistoricalEventDriver,
)
from runtime_orchestration.instrument_directory import InstrumentDirectory
from strategy_runtime.events import RuntimeEventType
from conftest import (
    FIGI_A,
    FIGI_B,
    TICKER_A,
    TICKER_B,
    make_spec,
    synthetic_rows,
    write_csv,
)

INST_A = "inst_a"
INST_B = "inst_b"


def make_directory(*, with_b: bool = True, ticker_b: str = None) -> \
        InstrumentDirectory:
    """Штатный InstrumentDirectory H.5 с явными привязками владельца."""
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    if with_b:
        directory.bind(figi=FIGI_B, ticker=ticker_b or TICKER_B,
                       instrument_id=INST_B)
    return directory


class RecordingSink:
    """Двойник штатной точки входа runtime: фиксирует синглтон-батчи."""

    def __init__(self) -> None:
        self.batches = []
        self.events = []

    def __call__(self, batch) -> None:
        self.batches.append(tuple(batch))
        self.events.extend(batch)


def build_dataset(source, data_dir, *, rows_a=3, rows_b=None):
    """Синтетический HistoricalDataset из conftest-хелперов HE-1."""
    from historical_engine.data_source import InstrumentFileSpec
    specs = []
    if rows_a is not None:
        path_a = data_dir / "a.csv"
        write_csv(path_a, rows=synthetic_rows(rows_a))
        specs.append(make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                               filename="a.csv"))
    if rows_b is not None:
        path_b = data_dir / "b.csv"
        write_csv(path_b, rows=synthetic_rows(rows_b))
        specs.append(make_spec(data_dir, figi=FIGI_B, ticker=TICKER_B,
                               filename="b.csv"))
    return source.load(specs)


def make_driver(dataset, sink=None, *, clock=None, directory=None,
                execution_run_id: str = "run_he2_test",
                **kwargs) -> HistoricalEventDriver:
    return HistoricalEventDriver(
        dataset=dataset,
        clock=clock or SimulationClock(),
        runtime_sink=sink or RecordingSink(),
        instrument_directory=directory or make_directory(),
        execution_run_id=execution_run_id,
        **kwargs)


# --- A. базовая доставка ----------------------------------------------------------

def test_single_instrument_single_bar(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    sink = RecordingSink()
    driver = make_driver(dataset, sink)
    assert driver.prepared_event_count == 1
    report = driver.run()
    assert isinstance(report, DeliveryReport)
    assert report.status == "DELIVERED"
    assert report.delivered_count == 1
    assert report.prepared_event_count == 1
    assert len(sink.events) == 1
    event = sink.events[0]
    assert event.event_type is RuntimeEventType.BAR_CLOSED
    bar = dataset.bars(FIGI_A)[0]
    assert event.event_time == bar.event_time
    payload = event.payload["bar"]
    assert payload["open"] == bar.open
    assert payload["high"] == bar.high
    assert payload["low"] == bar.low
    assert payload["close"] == bar.close
    assert payload["volume"] == bar.volume
    assert event.instrument_id == INST_A
    assert event.execution_run_id == "run_he2_test"


def test_single_instrument_several_bars(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=4)
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 4
    times = [event.event_time for event in sink.events]
    assert times == [bar.event_time for bar in dataset.bars(FIGI_A)]
    sequence_numbers = [event.sequence_number for event in sink.events]
    assert sequence_numbers == [1, 2, 3, 4]


def test_multiple_instruments(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=3, rows_b=3)
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 6
    assert report.prepared_event_count == 6
    assert sorted(report.bindings) == [
        f"{FIGI_A}|{TICKER_A}|{INST_A}",
        f"{FIGI_B}|{TICKER_B}|{INST_B}",
    ]
    instruments = {event.instrument_id for event in sink.events}
    assert instruments == {INST_A, INST_B}


def test_created_and_delivered_counts_match(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=5, rows_b=2)
    driver = make_driver(dataset)
    created = driver.prepared_event_count
    assert created == 7
    report = driver.run()
    assert report.delivered_count == created


def test_clock_tracks_each_event_at_handover(source, data_dir):
    """Для каждого события время clock при передаче = времени события."""
    dataset = build_dataset(source, data_dir, rows_a=3)
    clock = SimulationClock()
    observed = []

    class ClockObservingSink(RecordingSink):
        def __call__(self, batch) -> None:
            observed.append((batch[0].event_time,
                             clock.current_time.isoformat()))
            super().__call__(batch)

    make_driver(dataset, ClockObservingSink(), clock=clock).run()
    assert observed == [(event_time, event_time.replace("Z", "+00:00"))
                        for event_time, _ in observed]
    assert clock.is_initialized
    assert clock.current_time.isoformat() == \
        sink_last_time(observed)


def sink_last_time(observed):
    return observed[-1][0].replace("Z", "+00:00")


# --- E. fail-closed: контракт входа ------------------------------------------------

def test_wrong_dataset_type_refused():
    with pytest.raises(EventDriverInputError):
        make_driver(dataset={"not": "a dataset"})


def test_dataset_without_bars_impossible_by_he1_contract(
        source, data_dir):
    """Набор без баров не существует по контракту HE-1: пустой CSV
    отклоняется на загрузке (fail-closed раньше драйвера)."""
    from historical_engine.data_source import HistoricalDataSourceError
    path = data_dir / "empty.csv"
    write_csv(path, rows=[])
    with pytest.raises(HistoricalDataSourceError):
        source.load([make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                               filename="empty.csv")])


def test_missing_binding_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, directory=make_directory(with_b=False))


def test_wrong_ticker_binding_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, directory=make_directory(ticker_b="WRONG"))


def test_bad_execution_run_id_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, execution_run_id="Not-Snake-Case")


def test_sink_not_callable_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, sink="not-callable")


def test_wrong_clock_type_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, clock="clock")


def test_bad_stream_epoch_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    with pytest.raises(EventDriverInputError):
        make_driver(dataset, stream_epoch=0)


def test_report_before_run_refused(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=1)
    driver = make_driver(dataset)
    with pytest.raises(EventDriverStateError):
        driver.report  # noqa: B018


def test_second_run_refused_no_double_delivery(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=2)
    sink = RecordingSink()
    driver = make_driver(dataset, sink)
    driver.run()
    with pytest.raises(EventDriverStateError):
        driver.run()
    assert len(sink.events) == 2  # повторной доставки нет


# --- отчёт ---------------------------------------------------------------------------

def test_report_is_deterministic_dataclass(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    report = make_driver(dataset).run()
    assert dataclasses.is_dataclass(report)
    assert report.dataset_sha256 == dataset.manifest.dataset_sha256
    assert report.execution_run_id == "run_he2_test"
    assert report.stop_error is None
    assert report.first_event_time == dataset.manifest.first_event_time
    assert report.last_event_time == dataset.manifest.last_event_time
    assert report.ordering_rule  # правило явно задокументировано
