# historical_engine/tests/test_event_ordering.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2 (+ коррекция HE-2-A).
# Порядок событий (ТЗ §12.B + §5.2 HE-2-A).
#
# Документированное правило (event_driver.py, шапка): глобальный порядок
# = (event_time как мгновение UTC, FIGI лексикографически). FIGI — из
# ПРОВЕРЕННОЙ штатной привязки HistoricalDataset ↔ InstrumentDirectory.
# Доставка — строго последовательная, синглтон-батчами; никакой
# атомарности нескольких инструментов в один момент не заявляется (ТЗ §5).
# КОРРЕКЦИЯ HE-2-A: tie-breaker — канонический FIGI (было instrument_id).

from historical_engine.clock import SimulationClock
from historical_engine.data_source import InstrumentFileSpec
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


def build_dataset(source, data_dir, *, rows_a, rows_b,
                  shift_b: bool = True, reverse: bool = False):
    """rows_b со сдвигом shift_b=True — сетка B на метку позже A
    (разные времена); shift_b=False — сетки A и B совпадают
    (равные event_time, тест tiebreak)."""
    specs = []
    if rows_a is not None:
        path_a = data_dir / "a.csv"
        write_csv(path_a, rows=synthetic_rows(rows_a))
        specs.append(make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                               filename="a.csv"))
    if rows_b is not None:
        path_b = data_dir / "b.csv"
        write_csv(path_b, rows=synthetic_rows(
            rows_b, start_index=1 if shift_b else 0))
        specs.append(make_spec(data_dir, figi=FIGI_B, ticker=TICKER_B,
                               filename="b.csv"))
    if reverse:
        specs.reverse()
    return source.load(specs)


def make_driver(dataset, sink) -> HistoricalEventDriver:
    return HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=sink,
        instrument_directory=make_directory(),
        execution_run_id="run_he2_order")


def observed_order(sink):
    return [(event.event_time, event.instrument_id)
            for event in sink.events]


# --- разные времена: глобальная монотонность --------------------------------------

def test_multi_instrument_interleaved_by_time(source, data_dir):
    """B сдвинут на одну 5-минутную метку: глобальный порядок строго
    чередует инструменты по времени, без перестановок."""
    dataset = build_dataset(source, data_dir, rows_a=3, rows_b=3)
    sink = RecordingSink()
    make_driver(dataset, sink).run()
    order = observed_order(sink)
    # Метки сетки: 10:00, 10:05, ... ; B начинается с 10:05.
    grid = ["2026-01-05T10:00:00Z", "2026-01-05T10:05:00Z",
            "2026-01-05T10:10:00Z", "2026-01-05T10:15:00Z",
            "2026-01-05T10:20:00Z", "2026-01-05T10:25:00Z"]
    expected = [
        (grid[0], INST_A),
        (grid[1], INST_A), (grid[1], INST_B),
        (grid[2], INST_A), (grid[2], INST_B),
        (grid[3], INST_B),
    ]
    assert order == expected
    # Мгновения глобально неубывают; назад — ни разу.
    parsed = [event.event_time for event in sink.events]
    assert parsed == sorted(parsed)


# --- одинаковое время: стабильный tiebreak ----------------------------------------

def test_equal_time_tiebreak_by_canonical_figi(source, data_dir):
    """Коррекция HE-2-A: одинаковая сетка у двух инструментов — при
    равном event_time порядок = лексикографический FIGI из проверенной
    привязки. Для conftest-набора FIGI_A < FIGI_B, поэтому A первая
    (здесь порядок FIGI и instrument_id совпадает; ПОКАЗАТЕЛЬНЫЙ
    ПРОТИВОРЕЧАЩИЙ случай — test_he2_a_figi_tiebreaker.py)."""
    dataset = build_dataset(source, data_dir, rows_a=3, rows_b=3,
                            shift_b=False)  # сетки совпадают: равные времена
    sink = RecordingSink()
    driver = make_driver(dataset, sink)
    report = driver.run()
    assert FIGI_A < FIGI_B  # условие теста: FIGI A лексикографически раньше
    order = observed_order(sink)
    for index in range(3):
        first = order[2 * index]
        second = order[2 * index + 1]
        assert first[0] == second[0]  # один и тот же event_time
        assert first[1] == INST_A and second[1] == INST_B  # по FIGI
    assert report.ordering_rule.startswith("(parse_event_time(event_time), figi)")
    # figi в записях отчёта: на каждом равном времени FIGI_A перед FIGI_B
    figis = [record.figi for record in report.events]
    assert figis == [FIGI_A, FIGI_B] * 3


def test_equal_time_order_independent_of_spec_order(source, data_dir):
    """Порядок подачи spec'ов не влияет на поток событий (канонизация
    HE-1 по FIGI + детерминированный ключ драйвера)."""
    forward = RecordingSink()
    backward = RecordingSink()
    dataset_f = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    dataset_b = build_dataset(source, data_dir, rows_a=2, rows_b=2,
                              reverse=True)
    make_driver(dataset_f, forward).run()
    make_driver(dataset_b, backward).run()
    assert observed_order(forward) == observed_order(backward)


# --- повторяемость и последовательность -------------------------------------------

def test_same_order_on_repeated_runs(source, data_dir):
    dataset = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    first = RecordingSink()
    second = RecordingSink()
    make_driver(dataset, first).run()
    make_driver(dataset, second).run()
    assert observed_order(first) == observed_order(second)
    assert [event.event_id for event in first.events] == \
        [event.event_id for event in second.events]


def test_sequential_singleton_delivery_no_atomicity_claim(source, data_dir):
    """Runtime получает события ПОСЛЕДОВАТЕЛЬНО: один синглтон-батч на
    вызов sink; никакой атомарной обработки равных времён не создаётся
    и не заявляется (ТЗ §5)."""
    dataset = build_dataset(source, data_dir, rows_a=2, rows_b=2)
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    assert len(sink.batches) == len(sink.events)
    assert all(len(batch) == 1 for batch in sink.batches)
    assert report.delivered_count == len(sink.batches)
