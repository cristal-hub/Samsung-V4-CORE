# runtime_orchestration/tests/test_a_instrument_directory.py
# SAMSUNG V4 — STAGE H.5. Группа A: InstrumentDirectory (ТЗ §11, сценарии
# 1-8; CORRECTION C-1).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства двусторонней идентификации (ТЗ §5/§6.2):
# roundtrip, deep-frozen снимок, fail-closed отказы (незнакомая пара,
# незнакомый instrument_id, конфликты привязок, невалидные значения),
# идемпотентная повторная привязка, использование ПРИНЯТОЙ
# validate_instrument_id H.3 (строки FIGI/ticker не snake_case — отказ).

import pytest

pytestmark = pytest.mark.infrastructure

from runtime_orchestration import InstrumentDirectory, InstrumentIdentityError

from h5_test_fixtures import (
    FIGI_A,
    FIGI_B,
    INSTRUMENT_ID_A,
    INSTRUMENT_ID_B,
    TICKER_A,
    TICKER_B,
)


def _bind_a(directory):
    directory.bind(figi=FIGI_A, ticker=TICKER_A,
                   instrument_id=INSTRUMENT_ID_A)


def test_scenario_01_bind_roundtrip_and_frozen_snapshot():
    """(1) bind -> require_instrument_id -> require_instrument_ref:
    двусторонний roundtrip; bindings() — deep-frozen снимок."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    assert directory.require_instrument_id(FIGI_A, TICKER_A) == \
        INSTRUMENT_ID_A
    assert directory.require_instrument_ref(INSTRUMENT_ID_A) == \
        (FIGI_A, TICKER_A)
    snapshot = directory.bindings()
    assert dict(snapshot) == {INSTRUMENT_ID_A: (FIGI_A, TICKER_A)}
    with pytest.raises(TypeError):
        snapshot[INSTRUMENT_ID_A] = (FIGI_B, TICKER_B)
    with pytest.raises(TypeError):
        snapshot[INSTRUMENT_ID_A] = ("x", "y")


def test_scenario_02_unknown_pair_rejected():
    """(2) Незнакомая пара (figi, ticker) -> InstrumentIdentityError."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    with pytest.raises(InstrumentIdentityError):
        directory.require_instrument_id(FIGI_B, TICKER_B)


def test_scenario_03_unknown_instrument_id_reverse():
    """(3) Незнакомый instrument_id (обратный поиск) ->
    InstrumentIdentityError."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    with pytest.raises(InstrumentIdentityError):
        directory.require_instrument_ref(INSTRUMENT_ID_B)


def test_scenario_04_rebind_conflict_rejected():
    """(4) Повторная привязка пары к ДРУГОМУ instrument_id ->
    InstrumentIdentityError; состояние каталога не изменилось."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    before = dict(directory.bindings())
    with pytest.raises(InstrumentIdentityError):
        directory.bind(figi=FIGI_A, ticker=TICKER_A,
                       instrument_id="vtbr")
    assert dict(directory.bindings()) == before


def test_scenario_05_instrument_id_taken():
    """(5) Привязка instrument_id, уже занятого другой парой ->
    InstrumentIdentityError."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    with pytest.raises(InstrumentIdentityError):
        directory.bind(figi=FIGI_B, ticker=TICKER_B,
                       instrument_id=INSTRUMENT_ID_A)


def test_scenario_06_identical_rebind_noop():
    """(6) Идентичная повторная привязка — идемпотентный no-op
    (снимок не изменился)."""
    directory = InstrumentDirectory()
    _bind_a(directory)
    before = dict(directory.bindings())
    _bind_a(directory)
    _bind_a(directory)
    assert dict(directory.bindings()) == before
    assert directory.require_instrument_id(FIGI_A, TICKER_A) == \
        INSTRUMENT_ID_A


def test_scenario_07_invalid_instrument_id_pattern():
    """(7) instrument_id вне ID_PATTERN (строки FIGI/ticker вида
    'BBG000BL9H11' / 'SBER') -> InstrumentIdentityError; использована
    ПРИНЯТАЯ validate_instrument_id H.3 (никакой локальной копии
    паттерна)."""
    directory = InstrumentDirectory()
    for bad_id in ("BBG000BL9H11", "SBER", "Sber", "1sber", "a",
                   "a" * 65):
        with pytest.raises(InstrumentIdentityError):
            directory.bind(figi=FIGI_A, ticker=TICKER_A,
                           instrument_id=bad_id)
    # Валидный snake_case instrument_id принимается.
    directory.bind(figi=FIGI_A, ticker=TICKER_A,
                   instrument_id="sber")
    assert directory.require_instrument_id(FIGI_A, TICKER_A) == "sber"


def test_scenario_08_empty_or_long_figi_ticker():
    """(8) Пустой/слишком длинный figi или ticker ->
    InstrumentIdentityError (правила scope H.2: непустая строка <=64)."""
    directory = InstrumentDirectory()
    long_value = "X" * 65
    for bad_figi in ("", "   ", long_value):
        with pytest.raises(InstrumentIdentityError):
            directory.bind(figi=bad_figi, ticker=TICKER_A,
                           instrument_id=INSTRUMENT_ID_A)
    for bad_ticker in ("", "   ", long_value):
        with pytest.raises(InstrumentIdentityError):
            directory.bind(figi=FIGI_A, ticker=bad_ticker,
                           instrument_id=INSTRUMENT_ID_A)
    # Пограничное допустимое значение (ровно 64 символа) принимается.
    edge = "F" * 64
    directory.bind(figi=edge, ticker=TICKER_A, instrument_id="vtbr")
    assert directory.require_instrument_id(edge, TICKER_A) == "vtbr"
