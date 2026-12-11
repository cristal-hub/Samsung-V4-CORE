# historical_engine/tests/test_he2_a_figi_tiebreaker.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2-A. CORRECTION B:
# канонический FIGI tie-breaker (ТЗ HE-2-A §5).
#
# Глобальный порядок: (event_time UTC-мгновение, FIGI лексикографически).
# FIGI берётся из ПРОВЕРЕННОЙ штатной привязки HistoricalDataset ↔
# InstrumentDirectory (поток включается только после успешного
# require_instrument_id(figi, ticker)); НЕ используется ticker, UID,
# instrument_id, порядок файлов/словаря/поступления. instrument_id в
# тестах СПЕЦИАЛЬНО подобраны так, чтобы их лексикографический порядок
# ПРОТИВОРЕЧИЛ порядку FIGI — порядок доставки обязан следовать FIGI.

from historical_engine.clock import SimulationClock
from historical_engine.event_driver import HistoricalEventDriver
from runtime_orchestration.instrument_directory import InstrumentDirectory
from conftest import make_spec, synthetic_rows, write_csv

# FIGI ранжируются лексикографически: AA... < ZZ...
FIGI_EARLY = "AA0000000009"   # лексикографически ПЕРВЫЙ
FIGI_LATE = "ZZ0000000009"    # лексикографически ПОСЛЕДНИЙ
TICKER_EARLY = "SYNT1"
TICKER_LATE = "SYNT2"
INST_EARLY = "inst_zzz"       # ПРОТИВОРЕЧИТ FIGI-порядку: zzz последний
INST_LATE = "inst_aaa"        # ПРОТИВОРЕЧИТ FIGI-порядку: aaa первый


class RecordingSink:
    def __init__(self) -> None:
        self.batches = []
        self.events = []

    def __call__(self, batch) -> None:
        self.batches.append(tuple(batch))
        self.events.extend(batch)


def make_directory() -> InstrumentDirectory:
    """Проверенная штатная привязка: FIGI_EARLY -> inst_zzz,
    FIGI_LATE -> inst_aaa (порядок instrument_id ПРОТИВОРЕЧИТ FIGI)."""
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_EARLY, ticker=TICKER_EARLY,
                   instrument_id=INST_EARLY)
    directory.bind(figi=FIGI_LATE, ticker=TICKER_LATE,
                   instrument_id=INST_LATE)
    return directory


def build_dataset(source, data_dir, *, rows: int = 2,
                  reverse: bool = False):
    """Оба инструмента на ОДНОЙ сетке времён: равные event_time."""
    path_e = data_dir / "e.csv"
    write_csv(path_e, rows=synthetic_rows(rows))
    path_l = data_dir / "l.csv"
    write_csv(path_l, rows=synthetic_rows(rows))
    specs = [
        make_spec(data_dir, figi=FIGI_EARLY, ticker=TICKER_EARLY,
                  filename="e.csv"),
        make_spec(data_dir, figi=FIGI_LATE, ticker=TICKER_LATE,
                  filename="l.csv"),
    ]
    if reverse:
        specs.reverse()
    return source.load(specs)


def make_driver(dataset, sink) -> HistoricalEventDriver:
    return HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=sink,
        instrument_directory=make_directory(),
        execution_run_id="run_he2_a_figi")


def observed(sink):
    return [(event.event_time, event.instrument_id, event)
            for event in sink.events]


# --- равные event_time: порядок по FIGI, вопреки instrument_id ---------------------

def test_equal_time_sorted_by_figi_against_instrument_id(
        source, data_dir):
    """Два инструмента с одинаковым event_time: порядок = FIGI
    (AA... перед ZZ...), хотя лексикографический порядок их
    instrument_id противоречит (aaa < zzz)."""
    dataset = build_dataset(source, data_dir, rows=2)
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    assert INST_LATE < INST_EARLY  # условие теста: противоречие заложено
    order = observed(sink)
    assert len(order) == 4
    for index in range(2):
        first = order[2 * index]
        second = order[2 * index + 1]
        assert first[0] == second[0]           # равный event_time
        # tie-breaker — FIGI (через привязку instrument_id), НЕ сам
        # instrument_id как ключ:
        assert first[1] == INST_EARLY and second[1] == INST_LATE
        assert first[2].instrument_id != second[2].instrument_id
    assert report.status == "DELIVERED"
    assert report.ordering_rule.startswith(
        "(parse_event_time(event_time), figi)")
    # FIGI-порядок в записях отчёта — прямое доказательство ключа:
    assert [record.figi for record in report.events] == \
        [FIGI_EARLY, FIGI_LATE] * 2


def test_order_independent_of_instrument_file_spec_order(source, data_dir):
    """Порядок НЕ зависит от порядка InstrumentFileSpec (и порядка
    поступления инструментов в dataset)."""
    forward = RecordingSink()
    backward = RecordingSink()
    make_driver(build_dataset(source, data_dir, rows=2, reverse=False),
                forward).run()
    make_driver(build_dataset(source, data_dir, rows=2, reverse=True),
                backward).run()
    assert [(time, inst) for time, inst, _ in observed(forward)] == \
        [(time, inst) for time, inst, _ in observed(backward)]


def test_repeated_runs_same_event_id_order(source, data_dir):
    """Несколько повторных прогонов — одинаковый порядок event_id."""
    orders = []
    for _ in range(3):
        sink = RecordingSink()
        make_driver(build_dataset(source, data_dir, rows=2),
                    sink).run()
        orders.append([event.event_id for event in sink.events])
    assert orders[0] == orders[1] == orders[2]
    assert len(orders[0]) == 4


def test_different_times_remain_chronological(source, data_dir):
    """Разные event_time по-прежнему сортируются хронологически
    (FIGI-порядок не перевешивает время)."""
    path_e = data_dir / "e.csv"
    write_csv(path_e, rows=synthetic_rows(2))
    path_l = data_dir / "l.csv"
    write_csv(path_l, rows=synthetic_rows(2, start_index=1))  # сдвиг меток
    dataset = source.load([
        make_spec(data_dir, figi=FIGI_LATE, ticker=TICKER_LATE,
                  filename="l.csv"),
        make_spec(data_dir, figi=FIGI_EARLY, ticker=TICKER_EARLY,
                  filename="e.csv"),
    ])
    sink = RecordingSink()
    make_driver(dataset, sink).run()
    times = [time for time, _inst, _e in observed(sink)]
    assert times == sorted(times)  # глобальная хронология сохранена
    # при равных временах внутри сетки FIGI_EARLY первым на метке 10:05
    second_slot = [inst for time, inst, _e in observed(sink)
                   if time == "2026-01-05T10:05:00Z"]
    assert second_slot == [INST_EARLY, INST_LATE]


def test_figi_tiebreaker_not_derived_from_filename(source, data_dir):
    """FIGI получен из привязки, а не из имени файла: имена CSV
    намеренно противоречат FIGI-порядку ('z.csv' содержит FIGI_EARLY,
    'a.csv' — FIGI_LATE); порядок доставки — по FIGI."""
    path_z = data_dir / "z.csv"
    write_csv(path_z, rows=synthetic_rows(2))
    path_a = data_dir / "a.csv"
    write_csv(path_a, rows=synthetic_rows(2))
    dataset = source.load([
        make_spec(data_dir, figi=FIGI_LATE, ticker=TICKER_LATE,
                  filename="a.csv"),   # имя 'a' -> FIGI_ZZ
        make_spec(data_dir, figi=FIGI_EARLY, ticker=TICKER_EARLY,
                  filename="z.csv"),   # имя 'z' -> FIGI_AA
    ])
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    # FIGI в записях отчёта — по привязке, НЕ по имени файла:
    assert [record.figi for record in report.events] == \
        [FIGI_EARLY, FIGI_LATE] * 2  # по FIGI, не по имени
