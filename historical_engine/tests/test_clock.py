# historical_engine/tests/test_clock.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1. Тесты SimulationClock.
#
# Покрываются обязательные сценарии ТЗ HE-1 §8 (Clock): начальное
# состояние; первое advance; последовательные advance; равные метки;
# запрещённое продвижение назад; неверный timestamp; отсутствие
# wall-clock (поведенчески и структурно); детерминированность.
#
# Все метки — фиксированные синтетические исторические строки.
# Никаких ожиданий/задержек: часы не имеют системного времени, поэтому
# «самостоятельное движение» исключается по построению и проверяется
# AST-тестами test_safety.py.

from datetime import datetime, timezone

import pytest

from historical_engine.clock import (
    ClockBackwardAdvanceError,
    ClockInvalidTimeError,
    ClockNotInitializedError,
    SimulationClock,
)
from strategy_runtime.events import parse_event_time

T1 = "2026-01-05T10:00:00Z"
T2 = "2026-01-05T10:05:00Z"
T3 = "2026-01-05T10:10:00Z"


def test_initial_state():
    clock = SimulationClock()
    assert clock.is_initialized is False
    with pytest.raises(ClockNotInitializedError):
        _ = clock.current_time


def test_first_advance_initializes():
    clock = SimulationClock()
    clock.advance_to(T1)
    assert clock.is_initialized is True
    assert clock.current_time == parse_event_time(T1)
    assert clock.current_time.tzinfo == timezone.utc


def test_sequential_advances():
    clock = SimulationClock()
    clock.advance_to(T1)
    clock.advance_to(T2)
    clock.advance_to(T3)
    assert clock.current_time == parse_event_time(T3)


def test_equal_timestamp_allowed():
    """Равные метки допустимы (порядок равных событий разрешает
    вышестоящий контракт, ТЗ §5.4); движение не считается назад."""
    clock = SimulationClock()
    clock.advance_to(T1)
    clock.advance_to(T2)
    clock.advance_to(T2)  # равная метка — допустима
    assert clock.current_time == parse_event_time(T2)


def test_equal_instant_via_different_string_allowed():
    """Одно мгновение в разных строковых представлениях ('.000'
    дробная часть) — то же мгновение, продвижение легально."""
    clock = SimulationClock()
    clock.advance_to("2026-01-05T10:05:00Z")
    clock.advance_to("2026-01-05T10:05:00.000Z")
    assert clock.current_time == parse_event_time(T2)


def test_backward_advance_rejected_state_unchanged():
    clock = SimulationClock()
    clock.advance_to(T2)
    with pytest.raises(ClockBackwardAdvanceError):
        clock.advance_to(T1)
    assert clock.current_time == parse_event_time(T2)
    assert clock.is_initialized is True


@pytest.mark.parametrize("bad_time", [
    "not-a-time",
    "2026-01-05T10:00:00",            # naive — не формат H.3
    "2026-01-05T10:00:00+03:00",      # смещение — не формат H.3 уровня Clock
    "2026-01-05 10:00:00Z",
    "2026-13-01T10:00:00Z",           # некорректная дата
    "",                               # пустая строка
])
def test_invalid_timestamp_rejected(bad_time):
    clock = SimulationClock()
    with pytest.raises(ClockInvalidTimeError):
        clock.advance_to(bad_time)
    assert clock.is_initialized is False


@pytest.mark.parametrize("bad_input", [None, 12345, 12.5, True,
                                       ["2026-01-05T10:00:00Z"]])
def test_non_string_input_rejected(bad_input):
    clock = SimulationClock()
    with pytest.raises(ClockInvalidTimeError):
        clock.advance_to(bad_input)
    assert clock.is_initialized is False


def test_invalid_advance_after_init_state_unchanged():
    clock = SimulationClock()
    clock.advance_to(T2)
    with pytest.raises(ClockInvalidTimeError):
        clock.advance_to("broken")
    assert clock.current_time == parse_event_time(T2)


def test_clock_does_not_advance_by_itself():
    """Часы не имеют собственного хода: без advance_to время отсутствует
    независимо от внешних обстоятельств (никаких wall-clock, ТЗ §5.6)."""
    clock = SimulationClock()
    assert clock.is_initialized is False
    other = SimulationClock()
    other.advance_to(T1)
    # Часы clock не «подхватили» время других часов или системы:
    assert clock.is_initialized is False
    with pytest.raises(ClockNotInitializedError):
        _ = clock.current_time


def test_no_wall_clock_in_public_state():
    """current_time существует только после advance_to и равен ровно
    последней переданной исторической метке — никакой компоненты
    системного времени в состоянии нет."""
    clock = SimulationClock()
    clock.advance_to(T2)
    expected = datetime(2026, 1, 5, 10, 5, tzinfo=timezone.utc)
    assert clock.current_time == expected


def test_replay_determinism():
    """Одинаковая последовательность advance_to -> одинаковый результат
    (детерминированность повторного выполнения, ТЗ §8)."""
    sequence = [T1, T2, T3, T3]  # равные метки в конце — легальны
    clock_a = SimulationClock()
    clock_b = SimulationClock()
    for stamp in sequence:
        clock_a.advance_to(stamp)
    for stamp in sequence:
        clock_b.advance_to(stamp)
    assert clock_a.current_time == clock_b.current_time
    assert clock_a.is_initialized == clock_b.is_initialized is True


def test_replay_determinism_fresh_clock_same_final_state():
    replay_sequence = [T1, T2, T3]
    first = SimulationClock()
    for stamp in replay_sequence:
        first.advance_to(stamp)
    second = SimulationClock()
    for stamp in replay_sequence:
        second.advance_to(stamp)
    assert first.current_time == second.current_time == \
        parse_event_time(T3)


def test_clock_public_api_is_minimal():
    """Структурная проверка границы ТЗ §5 (правила 6-10): у часов нет
    ни генерации событий, ни цен, ни торгового состояния — только
    current_time / is_initialized / advance_to."""
    clock = SimulationClock()
    public_api = {name for name in dir(clock)
                  if not name.startswith("_")}
    assert public_api == {"current_time", "is_initialized", "advance_to"}
    assert clock.advance_to(T1) is None
