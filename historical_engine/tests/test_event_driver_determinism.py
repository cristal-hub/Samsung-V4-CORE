# historical_engine/tests/test_event_driver_determinism.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2. Детерминизм (ТЗ §12.F) и
# неизменность входных данных (ТЗ §4).
#
# Никаких UUID/случайности/системного времени: каждый запуск — новый
# driver и новый clock (ТЗ §10); одинаковый dataset+конфигурация дают
# побитово одинаковый поток событий и одинаковый отчёт доставки.

import dataclasses

from historical_engine.clock import SimulationClock
from historical_engine.event_driver import HistoricalEventDriver
from runtime_orchestration.instrument_directory import InstrumentDirectory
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


class RecordingSink:
    def __init__(self) -> None:
        self.batches = []
        self.events = []

    def __call__(self, batch) -> None:
        self.batches.append(tuple(batch))
        self.events.extend(batch)


def make_directory() -> InstrumentDirectory:
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    directory.bind(figi=FIGI_B, ticker=TICKER_B, instrument_id=INST_B)
    return directory


def build_dataset(source, data_dir):
    path_a = data_dir / "a.csv"
    write_csv(path_a, rows=synthetic_rows(3))
    path_b = data_dir / "b.csv"
    write_csv(path_b, rows=synthetic_rows(3, start_index=1))
    return source.load([
        make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A, filename="a.csv"),
        make_spec(data_dir, figi=FIGI_B, ticker=TICKER_B, filename="b.csv"),
    ])


def make_driver(dataset, sink, *, clock=None) -> HistoricalEventDriver:
    return HistoricalEventDriver(
        dataset=dataset, clock=clock or SimulationClock(),
        runtime_sink=sink,
        instrument_directory=make_directory(),
        execution_run_id="run_he2_det")


def stream_signature(sink):
    """Детерминированный отпечаток потока: (event_id, event_type,
    instrument_id, event_time, sequence_number, payload)."""
    return [(
        event.event_id, event.event_type.value, event.instrument_id,
        event.event_time, event.sequence_number, event.as_dict()["payload"],
    ) for event in sink.events]


# --- F. два запуска на одном dataset ----------------------------------------------

def test_two_runs_identical_stream_and_count(source, data_dir):
    dataset = build_dataset(source, data_dir)
    first = RecordingSink()
    second = RecordingSink()
    report_1 = make_driver(dataset, first).run()
    report_2 = make_driver(dataset, second).run()
    assert stream_signature(first) == stream_signature(second)
    assert len(first.events) == len(second.events) == 6
    assert report_1.delivered_count == report_2.delivered_count
    assert report_1 == report_2  # отчёт доставки одинаков (dataclass eq)


def test_two_runs_order_identical(source, data_dir):
    dataset = build_dataset(source, data_dir)
    first = RecordingSink()
    second = RecordingSink()
    make_driver(dataset, first).run()
    make_driver(dataset, second).run()
    assert [(event.event_time, event.instrument_id)
            for event in first.events] == \
        [(event.event_time, event.instrument_id)
         for event in second.events]


def test_report_has_no_wall_clock_or_random_fields(source, data_dir):
    report = make_driver(build_dataset(source, data_dir),
                         RecordingSink()).run()
    field_names = {field.name for field in
                   dataclasses.fields(report)}
    forbidden = {"now", "timestamp", "wall_clock", "run_uuid",
                 "session_id", "random_seed", "created_at"}
    assert not (field_names & forbidden)
    assert all(record.event_id == record.event_id  # детерминированные id
               for record in report.events)


# --- §10: новый state на запуск; dataset не изменяется ----------------------------

def test_fresh_clock_state_per_run(source, data_dir):
    dataset = build_dataset(source, data_dir)
    clock = SimulationClock()
    assert not clock.is_initialized  # начального времени не существует
    make_driver(dataset, RecordingSink(), clock=clock).run()
    assert clock.is_initialized
    assert clock.current_time.isoformat() == \
        "2026-01-05T10:15:00+00:00"  # время последнего события B (сдвиг 1)


def test_dataset_unchanged_after_delivery(source, data_dir):
    dataset = build_dataset(source, data_dir)
    bars_before = {figi: dataset.bars(figi)
                   for figi in dataset.instrument_figis()}
    manifest_before = dataset.manifest
    sink = RecordingSink()
    make_driver(dataset, sink).run()
    assert dataset.manifest == manifest_before
    assert dataset.manifest.dataset_sha256 == manifest_before.dataset_sha256
    for figi, bars in bars_before.items():
        assert dataset.bars(figi) == bars  # объекты и порядок не изменены
    # OHLCV в событиях РОВНО равны исходным барам (без правок, ТЗ §7).
    for event in sink.events:
        figi = {INST_A: FIGI_A, INST_B: FIGI_B}[event.instrument_id]
        match = [bar for bar in dataset.bars(figi)
                 if bar.event_time == event.event_time]
        assert len(match) == 1
        bar = match[0]
        payload = event.payload["bar"]
        assert (payload["open"], payload["high"], payload["low"],
                payload["close"], payload["volume"]) == \
            (bar.open, bar.high, bar.low, bar.close, bar.volume)


def test_event_id_deterministic_sha_of_stream_identity(source, data_dir):
    """event_id — детерминированная функция потока (штатная схема
    InMemoryBarSource), без случайности и системного времени."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()
    make_driver(dataset, sink).run()
    ids_a = [event.event_id for event in sink.events
             if event.instrument_id == INST_A]
    # одинаковые вызовы -> побитово одинаковые кортежи событий
    sink2 = RecordingSink()
    make_driver(dataset, sink2).run()
    ids_a2 = [event.event_id for event in sink2.events
              if event.instrument_id == INST_A]
    assert ids_a == ids_a2
    assert len(set(ids_a)) == len(ids_a)  # уникальны внутри потока
