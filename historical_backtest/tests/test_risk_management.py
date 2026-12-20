# historical_backtest/tests/test_risk_management.py
# Тесты ФАЗЫ 3 (ТЗ §12.3 + Gate 3): SL/TS/BE/TP РЕАЛЬНО влияют на
# сделки; консервативная внутрисвечная модель — гэп через стоп,
# SL-приоритет над TP, отложенная активация новых стопов, монотонность
# трейлинга, BE без ретроспективы, окончание данных с открытой позицией.
#
# Уровни в unit-тестах задаются точно (entry 100.0); интеграционные
# тесты проверяют полный цикл на известном ряде (entry exec 129.83).
#
# Только stdlib.

import pytest
from decimal import Decimal

from historical_backtest.config import parse_config
from historical_backtest.stop_engine import BacktestStopEngine

from conftest import (
    bar_row,
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def make_engine(**risk_blocks):
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": False},
        "trailing_stop": {"enabled": False},
        "breakeven": {"enabled": False},
        "take_profit": {"enabled": False},
        **risk_blocks,
    })
    return BacktestStopEngine(parse_config(config))


def open_state(engine, direction="LONG", entry=100.0, quantity=100):
    from historical_backtest.config import InstrumentConfig
    instrument = InstrumentConfig(
        instrument_id="sber", figi="BBG000000001", ticker="SBER",
        lot_size=10, currency="RUB", direction=direction,
        quantity=quantity)
    engine.on_position_opened(
        runtime_instance_id="rid1", instrument=instrument,
        direction=direction, entry_price=entry, quantity=quantity)
    return instrument


# --- Stop Loss ---------------------------------------------------------------


def test_stop_loss_long_closes_at_stop_level():
    engine = make_engine(stop_loss={"enabled": True, "distance_pct": 1.0})
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 100.5, "high": 101.0,
                                         "low": 98.5, "close": 100.0})
    assert decision is not None
    assert decision.exit_reason == "STOP_LOSS"
    assert decision.reference_price == pytest.approx(99.0)
    assert decision.side == "SELL"
    assert decision.level == pytest.approx(99.0)
    assert decision.detail["gap_through_stop"] is False


def test_stop_loss_gap_through_fills_at_open():
    """Гэп: OPEN уже хуже стопа -> исполнение по OPEN (ТЗ §5.5 п.2)."""
    engine = make_engine(stop_loss={"enabled": True, "distance_pct": 1.0})
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 98.0, "high": 99.0,
                                         "low": 97.0, "close": 98.5})
    assert decision is not None
    assert decision.reference_price == pytest.approx(98.0)
    assert decision.detail["gap_through_stop"] is True


def test_stop_loss_short_direction():
    engine = make_engine(stop_loss={"enabled": True, "distance_pct": 1.0})
    open_state(engine, direction="SHORT", entry=100.0)
    decision = engine.check_bar("rid1", {"open": 100.5, "high": 101.5,
                                         "low": 100.2, "close": 101.0})
    assert decision is not None
    assert decision.exit_reason == "STOP_LOSS"
    assert decision.reference_price == pytest.approx(101.0)
    assert decision.side == "BUY"
    # нет касания стопа -> выхода нет
    no_hit = engine.check_bar("rid1", {"open": 100.5, "high": 100.9,
                                       "low": 99.0, "close": 100.0})
    assert no_hit is None


def test_stop_loss_disabled_never_triggers():
    engine = make_engine()
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 100.0, "high": 100.5,
                                         "low": 90.0, "close": 91.0})
    assert decision is None


# --- Trailing Stop -------------------------------------------------------------


def test_trailing_stop_follows_favorable_extreme_and_closes():
    engine = make_engine(trailing_stop={"enabled": True,
                                        "distance_pct": 0.7})
    open_state(engine, entry=100.0)
    # бар 1: экстремум high 102 -> кандидат 102*0.993=101.286 со
    # СЛЕДУЮЩЕЙ свечи (проверок выхода в этом баре нет)
    assert engine.check_bar("rid1", {"open": 100.0, "high": 102.0,
                                     "low": 99.5, "close": 101.5}) is None
    state = engine.advance_bar("rid1", {"open": 100.0, "high": 102.0,
                                        "low": 99.5, "close": 101.5})
    assert state.effective_stop == pytest.approx(101.286)
    # бар 2: low ниже стопа -> выход по стоп-уровню
    decision = engine.check_bar("rid1", {"open": 101.4, "high": 101.6,
                                         "low": 101.0, "close": 101.2})
    assert decision is not None
    assert decision.exit_reason == "TRAILING_STOP"
    assert decision.reference_price == pytest.approx(101.286)


def test_trailing_stop_never_worsens_long():
    """Стоп не ухудшается: LONG — только вверх (ТЗ §5.2)."""
    engine = make_engine(trailing_stop={"enabled": True,
                                        "distance_pct": 0.7})
    open_state(engine, entry=100.0)
    engine.advance_bar("rid1", {"open": 100.0, "high": 102.0, "low": 99.5,
                                "close": 101.5})
    stop_after_up = engine.state_for("rid1").effective_stop
    # бар с НИЗКИМ экстремумом не опускает стоп
    engine.advance_bar("rid1", {"open": 101.0, "high": 101.2, "low": 100.0,
                                "close": 100.5})
    stop_after_down = engine.state_for("rid1").effective_stop
    assert stop_after_down == pytest.approx(stop_after_up)


def test_trailing_stop_short_follows_low_extreme():
    engine = make_engine(trailing_stop={"enabled": True,
                                        "distance_pct": 1.0})
    open_state(engine, direction="SHORT", entry=100.0)
    engine.advance_bar("rid1", {"open": 100.0, "high": 100.5, "low": 98.0,
                                "close": 98.5})
    state = engine.state_for("rid1")
    assert state.effective_stop == pytest.approx(98.0 * 1.01)
    decision = engine.check_bar("rid1", {"open": 99.2, "high": 99.5,
                                         "low": 99.0, "close": 99.2})
    assert decision is not None
    assert decision.exit_reason == "TRAILING_STOP"
    assert decision.side == "BUY"


# --- Breakeven -------------------------------------------------------------------


def test_breakeven_activation_is_not_retroactive():
    """Новая активация BE на текущей свече не закрывает позицию задним
    числом в той же свече (ТЗ §5.5 п.5)."""
    engine = make_engine(breakeven={"enabled": True, "trigger_pct": 0.8,
                                    "offset_pct": 0.0})
    open_state(engine, entry=100.0)
    # бар активации: high 100.9 >= 100*1.008 -> BE активируется, НО
    # проверка выхода выполняется ДО обновления уровней; low 99.0 не
    # закрывает позицию в ЭТОЙ свече
    assert engine.check_bar("rid1", {"open": 100.0, "high": 100.9,
                                     "low": 99.0, "close": 100.2}) is None
    state = engine.advance_bar("rid1", {"open": 100.0, "high": 100.9,
                                        "low": 99.0, "close": 100.2})
    assert state.breakeven_active is True
    assert state.effective_stop == pytest.approx(100.0)
    # следующая свеча закрывается по BE-уровню
    decision = engine.check_bar("rid1", {"open": 100.1, "high": 100.2,
                                         "low": 99.8, "close": 99.9})
    assert decision is not None
    assert decision.exit_reason == "BREAKEVEN_STOP"
    assert decision.reference_price == pytest.approx(100.0)


def test_breakeven_offset_moves_stop_above_entry():
    engine = make_engine(breakeven={"enabled": True, "trigger_pct": 0.5,
                                    "offset_pct": 0.2})
    open_state(engine, entry=100.0)
    engine.advance_bar("rid1", {"open": 100.0, "high": 100.6, "low": 99.9,
                                "close": 100.3})
    state = engine.state_for("rid1")
    assert state.breakeven_active is True
    assert state.effective_stop == pytest.approx(100.2)


# --- Take Profit -----------------------------------------------------------------


def test_take_profit_closes_at_target():
    engine = make_engine(take_profit={"enabled": True,
                                      "distance_pct": 1.0})
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 100.2, "high": 101.5,
                                         "low": 100.0, "close": 101.0})
    assert decision is not None
    assert decision.exit_reason == "TAKE_PROFIT"
    assert decision.reference_price == pytest.approx(101.0)
    assert decision.side == "SELL"


def test_take_profit_gap_fills_at_open():
    engine = make_engine(take_profit={"enabled": True,
                                      "distance_pct": 1.0})
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 101.8, "high": 102.0,
                                         "low": 101.2, "close": 101.5})
    assert decision is not None
    assert decision.reference_price == pytest.approx(101.8)


def test_stop_loss_has_priority_over_take_profit_same_bar():
    """В одной свече достигнуты SL и TP -> консервативное правило:
    приоритет У Stop Loss (ТЗ §5.5 п.3)."""
    engine = make_engine(
        stop_loss={"enabled": True, "distance_pct": 1.0},
        take_profit={"enabled": True, "distance_pct": 1.0})
    open_state(engine, entry=100.0)
    decision = engine.check_bar("rid1", {"open": 100.2, "high": 101.5,
                                         "low": 98.5, "close": 100.0})
    assert decision is not None
    assert decision.exit_reason == "STOP_LOSS"
    assert decision.reference_price == pytest.approx(99.0)


def test_initial_stop_applies_from_entry_bar():
    """Начальный SL активен сразу после входа: та же свеча (вход по
    OPEN) проверяется по её OHLC консервативно."""
    engine = make_engine(stop_loss={"enabled": True, "distance_pct": 1.0})
    open_state(engine, entry=100.0)   # вход по OPEN бара
    decision = engine.check_bar("rid1", {"open": 100.0, "high": 100.4,
                                         "low": 98.0, "close": 99.0})
    assert decision is not None
    assert decision.reference_price == pytest.approx(99.0)


# --- Интеграция с полным конвейером ----------------------------------------------


def _modified_known_rows(replacements):
    rows, closes = known_series_rows()
    rows = list(rows)
    for index, (open_price, close_price, high, low) in \
            replacements.items():
        rows[index] = bar_row(index, open_price, close_price, high=high,
                              low=low)
    return rows, closes


def test_stop_loss_integration_closes_position(tmp_path):
    """SL действительно закрывает позицию в конвейере: вход по OPEN
    бара 16 (exec 129.83), бар 17 пробивает SL 128.5317 -> выход по
    стоп-уровню с проскальзыванием (exec 128.50 — округление SELL
    вниз к tick 0.01, в неблагоприятную сторону; Correction 01)."""
    rows, closes = _modified_known_rows({
        17: (130.3, 129.0, 130.5, 127.0),   # low ниже SL, без гэпа
    })
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": True, "distance_pct": 1.0}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(entries) == 1 and len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_reason"] == "STOP_LOSS"
    assert exit_event["exit_class"] == "PROTECTIVE"
    assert exit_event["reference_price"] == pytest.approx(128.5317)
    assert exit_event["execution_price"] == pytest.approx(128.50)
    assert exit_event["stop_loss_initial"] == pytest.approx(128.5317)
    # ручная арифметика сделки (Decimal-сравнение без учёта нулей):
    # exec 128.50 -> gross (128.50 - 129.83) * 100 = -133.00;
    # комиссия 128.50 * 100 * 0.0005 = 6.4250;
    # net = -133.00 - 6.4915 - 6.4250 = -145.9165
    assert Decimal(exit_event["gross_pnl"]) == Decimal("-133.00")
    assert Decimal(exit_event["commission"]) == Decimal("6.4250")
    assert Decimal(exit_event["net_pnl"]) == Decimal("-145.9165")


def test_gap_through_stop_integration(tmp_path):
    rows, closes = _modified_known_rows({
        17: (126.0, 125.5, 126.5, 125.0),   # open ниже SL — гэп
    })
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": True, "distance_pct": 1.0}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_reason"] == "STOP_LOSS"
    assert exit_event["reference_price"] == pytest.approx(126.0)
    assert exit_event["execution_price"] == pytest.approx(125.97)
    assert Decimal(exit_event["net_pnl"]) == Decimal("-398.79")


def test_take_profit_integration(tmp_path):
    rows, closes = _modified_known_rows({
        16: (129.8, 130.3, 130.6, 129.0),   # high ниже TP на баре входа
        17: (130.3, 131.0, 132.0, 130.0),   # high выше TP
    })
    config = base_config(risk_blocks={
        "take_profit": {"enabled": True, "distance_pct": 1.0}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_reason"] == "TAKE_PROFIT"
    assert exit_event["reference_price"] == pytest.approx(131.1283)
    assert exit_event["execution_price"] == pytest.approx(131.10)
    assert Decimal(exit_event["net_pnl"]) == Decimal("113.9535")


def test_breakeven_integration_not_retroactive(tmp_path):
    rows, closes = _modified_known_rows({
        17: (130.3, 129.5, 130.5, 128.0),   # low ниже BE-уровня
    })
    config = base_config(risk_blocks={
        "breakeven": {"enabled": True, "trigger_pct": 0.8,
                      "offset_pct": 0.0}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    # BE активируется на баре index 16 (high 131.3 >= 130.86864), но
    # выход — только на баре index 17 (seq 18; не ретроспективно)
    assert len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_reason"] == "BREAKEVEN_STOP"
    assert exit_event["exit_sequence_number"] == 18
    assert exit_event["reference_price"] == pytest.approx(129.83)
    assert exit_event["execution_price"] == pytest.approx(129.80)
    assert exit_event["breakeven_activated"] is True


def test_trailing_stop_integration(tmp_path):
    """Новый Trailing Stop по экстремуму бара 16 действует только со
    свечи 17 (ТЗ §5.5 п.4); выход по стоп-уровню с проскальзыванием
    (бар 17 сконструирован без гэпа: open выше стопа, low ниже)."""
    config = base_config(risk_blocks={
        "trailing_stop": {"enabled": True, "distance_pct": 0.7}})
    rows, closes = _modified_known_rows({
        17: (130.9, 130.2, 131.0, 129.8),   # без гэпа: open > стоп
    })
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_reason"] == "TRAILING_STOP"
    assert exit_event["exit_sequence_number"] == 18
    # стоп = extreme бара index 16 (high 131.3) * (1 - 0.007)
    expected_stop = 131.3 * 0.993
    assert exit_event["reference_price"] == pytest.approx(expected_stop)
    expected_exec = float((Decimal("131.3") * Decimal("0.993")
                           * Decimal("0.9998")).quantize(Decimal("0.01")))
    assert exit_event["execution_price"] == pytest.approx(expected_exec)


def test_end_of_data_mark_to_market_keeps_position_open(tmp_path):
    """Окончание данных с открытой позицией (MARK_TO_MARKET): позиция
    остаётся открытой, отражается как нереализованная; фиктивного
    закрытия НЕТ (ТЗ §7.2)."""
    rows, closes = known_series_rows()
    rows = rows[:40]   # вход на баре 16, cross_down позже — позиция открыта
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    assert not [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert runner.stack.portfolio.open_positions_count == 1
    assert outcome.delivery_report.status == "DELIVERED"
    unrealized = runner.stack.portfolio.unrealized("sber")
    assert unrealized is not None
    # close последнего бара (index 39) = 127.8 + 0.5*28 = 141.8
    expected = (Decimal("141.8") - Decimal("129.83")) * Decimal(100) \
        - Decimal("6.4915")
    assert unrealized == expected


def test_end_of_data_close_at_last_close_policy(tmp_path):
    rows, closes = known_series_rows()
    rows = rows[:40]
    config = base_config(execution={
        "signal_execution": "NEXT_BAR_OPEN",
        "intrabar_collision_policy": "CONSERVATIVE_STOP_FIRST",
        "end_of_data_policy": "CLOSE_AT_LAST_CLOSE"})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(exits) == 1
    exit_event = exits[0]
    assert exit_event["exit_class"] == "END_OF_DATA"
    assert exit_event["exit_reason"] == "END_OF_DATA"
    assert exit_event["reference_price"] == pytest.approx(141.8)
    assert exit_event["execution_price"] == pytest.approx(141.77)


def test_entry_rejected_when_capital_insufficient(tmp_path):
    rows, _ = known_series_rows()
    config = base_config(initial_capital=100.0)
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    assert not [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    assert runner.stack.portfolio.equity() == Decimal("100.0")
    assert any(o["kind"] == "ENTRY_REJECTED_CAPITAL"
               for o in outcome.unexecuted_orders)


def test_entry_allowed_when_capital_sufficient(tmp_path):
    rows, _ = known_series_rows()
    config = base_config(initial_capital=100000.0)
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    assert any(e["kind"] == "ENTRY_FILLED" for e in runner.events)
    assert not [o for o in outcome.unexecuted_orders
                if o["kind"] == "ENTRY_REJECTED_CAPITAL"]
