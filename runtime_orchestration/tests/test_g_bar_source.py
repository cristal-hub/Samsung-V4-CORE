# runtime_orchestration/tests/test_g_bar_source.py
# SAMSUNG V4 — STAGE H.5. Группа G: InMemoryBarSource (ТЗ §11, сценарии
# 56-62).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются: канонический набор баров -> ровно 7 событий (SESSION_STARTED
# + 5 BAR_CLOSED + SESSION_ENDED), sequence 1..7, instrumentation;
# побитовая повторяемость events(); отказы на нарушенной OHLC-геометрии,
# немонотонном времени, пустом наборе, отрицательном volume (бар не
# «чинится»); open_session/close_session; совместимость со строгой схемой
# RuntimeEvent.from_mapping (9 полей); stream_epoch — явный аргумент
# конструктора (R-3: источник не «подгоняет» эпоху).

import pytest

pytestmark = pytest.mark.infrastructure

from runtime_orchestration import BarSourceError, InMemoryBarSource

from h5_test_fixtures import (
    CANONICAL_BARS,
    INSTRUMENT_ID_A,
    RUN_ID_DEFAULT,
)


def _source(**kwargs):
    params = {"instrument_id": INSTRUMENT_ID_A,
              "execution_run_id": RUN_ID_DEFAULT}
    params.update(kwargs)
    return InMemoryBarSource(**params)


def test_scenario_56_canonical_five_bars_seven_events():
    """(56) Канонический набор 5 баров -> ровно 7 событий
    (SESSION_STARTED + 5 BAR_CLOSED + SESSION_ENDED), sequence 1..7,
    instrumentation корректен."""
    source = _source()
    source.load_bars(CANONICAL_BARS)
    events = source.events()
    assert len(events) == 7
    assert [event.event_type.value for event in events] == [
        "SESSION_STARTED", "BAR_CLOSED", "BAR_CLOSED", "BAR_CLOSED",
        "BAR_CLOSED", "BAR_CLOSED", "SESSION_ENDED"]
    assert [event.sequence_number for event in events] == \
        [1, 2, 3, 4, 5, 6, 7]
    for event in events:
        assert event.instrument_id == INSTRUMENT_ID_A
        assert event.execution_run_id == RUN_ID_DEFAULT
        assert event.stream_epoch == 1
        assert event.source == "in_memory_bars"
    # Метки — из данных: SESSION_STARTED — время первого бара,
    # SESSION_ENDED — время последнего.
    assert events[0].event_time == CANONICAL_BARS[0]["event_time"]
    assert events[-1].event_time == CANONICAL_BARS[-1]["event_time"]
    assert events[1].payload["bar"] == dict(CANONICAL_BARS[0]["bar"])
    assert events[5].payload["bar"] == dict(CANONICAL_BARS[4]["bar"])


def test_scenario_57_bitwise_reproducible_events():
    """(57) Побитовая повторяемость events(): идентичный вызов ->
    побитово идентичный кортеж событий."""
    source = _source()
    source.load_bars(CANONICAL_BARS)
    first = source.events()
    second = source.events()
    assert len(first) == len(second)
    for a, b in zip(first, second):
        assert a.as_dict() == b.as_dict()


def test_scenario_58_broken_ohlc_geometry_rejected():
    """(58) Бар с нарушенной OHLC-геометрией -> BarSourceError
    (валидация ПРИНЯТОЙ validate_bar_payload H.3; бар не «чинится»)."""
    broken = dict(CANONICAL_BARS[0])
    broken["bar"] = {"open": 100.0, "high": 90.0, "low": 99.0,
                     "close": 100.5, "volume": 10.0}  # high < open
    source = _source()
    with pytest.raises(BarSourceError):
        source.load_bars([broken])


def test_scenario_59_non_monotonic_bar_times_rejected():
    """(59) Немонотонное время баров -> BarSourceError (строго
    возрастающие event_time внутри набора)."""
    entry_a = dict(CANONICAL_BARS[0])
    entry_b = dict(CANONICAL_BARS[1])
    entry_b["event_time"] = "2026-11-30T09:59:00Z"  # раньше первого
    source = _source()
    with pytest.raises(BarSourceError):
        source.load_bars([entry_a, entry_b])


def test_scenario_60_empty_bar_set_rejected():
    """(60) Пустой набор -> BarSourceError (fail-closed)."""
    source = _source()
    with pytest.raises(BarSourceError):
        source.load_bars([])


def test_scenario_61_session_flags_remove_session_events():
    """(61) open_session=False/close_session=False убирают SESSION-
    события: остаются только BAR_CLOSED (по одному на бар)."""
    source = _source(open_session=False, close_session=False)
    source.load_bars(CANONICAL_BARS)
    events = source.events()
    assert [event.event_type.value for event in events] == \
        ["BAR_CLOSED"] * 5
    assert [event.sequence_number for event in events] == \
        [1, 2, 3, 4, 5]


def test_scenario_62_events_match_h3_schema_and_epoch_is_explicit():
    """(62) События совместимы со строгой схемой H.3
    (RuntimeEvent.from_mapping по as_dict — все 9 полей);
    отрицательный volume -> BarSourceError (бар не «чинится»);
    stream_epoch — явный аргумент конструктора (R-3)."""
    from strategy_runtime.events import RuntimeEvent
    source = _source()
    source.load_bars(CANONICAL_BARS)
    for event in source.events():
        rebuilt = RuntimeEvent.from_mapping(event.as_dict())
        assert rebuilt.as_dict() == event.as_dict()
    negative = dict(CANONICAL_BARS[0])
    negative["bar"] = {"open": 100.0, "high": 101.0, "low": 99.0,
                       "close": 100.5, "volume": -1.0}
    bad_source = _source()
    with pytest.raises(BarSourceError):
        bad_source.load_bars([negative])
    # stream_epoch — явный аргумент (никакой подгонки под экземпляр).
    epoch_source = _source(stream_epoch=3)
    epoch_source.load_bars(CANONICAL_BARS[:1])
    assert all(event.stream_epoch == 3 for event in epoch_source.events())
