# historical_backtest/tests/test_trading_costs.py
# Тесты ФАЗЫ 4 (ТЗ §12.4): комиссия и проскальзывание с РУЧНО
# ПРОВЕРЯЕМОЙ арифметикой (Decimal, без накопления ошибок float).
#
# Пример ТЗ §12.4: покупка 100 акций по reference 100 RUB ->
#   exec 100.02 (slip 0.02%), комиссия 0.05% от фактического оборота;
# продажа по reference 101 RUB -> exec 100.97 (Correction 01: SELL
# округляется ВНИЗ к кратности tick 0.01, в неблагоприятную сторону).
#
# Только stdlib.

import pytest
from decimal import Decimal

from historical_backtest.config import CostsConfig, InstrumentConfig
from historical_backtest.cost_model import (
    BacktestCostModel,
    round_price,
    money,
)

from conftest import (
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def make_instrument(price_precision=2):
    return InstrumentConfig(
        instrument_id="sber", figi="BBG000000001", ticker="SBER",
        lot_size=10, tick_size=0.01, price_precision=price_precision,
        currency="RUB", direction="LONG", quantity=100)


def make_cost_model(buy=0.05, sell=0.05, slip_buy=0.02, slip_sell=0.02):
    return BacktestCostModel(CostsConfig(
        commission_buy_pct=buy, commission_sell_pct=sell,
        slippage_buy_pct=slip_buy, slippage_sell_pct=slip_sell))


def test_buy_slippage_and_commission_manual_arithmetic():
    """ТЗ §12.4: покупка 100 по reference 100.00:
    exec = 100 * (1 + 0.02%) = 100.02; notional = 100.02 * 100 = 10002;
    комиссия = 10002 * 0.05% = 5.001."""
    model = make_cost_model()
    instrument = make_instrument(price_precision=2)
    exec_price = model.execution_price(
        reference_price=Decimal("100.00"), side="BUY",
        instrument=instrument)
    assert exec_price == Decimal("100.02")
    costs = model.side_costs(reference_price=Decimal("100.00"),
                             execution_price=exec_price,
                             quantity=100, side="BUY")
    assert costs.execution_notional == Decimal("10002.00")
    assert costs.commission == Decimal("5.001")
    assert costs.slippage_impact == Decimal("0.02") * 100


def test_sell_slippage_and_commission_manual_arithmetic():
    """ТЗ §12.4 + Correction 01: продажа 100 по reference 101.00,
    tick 0.01 (price_precision 4): exec = 101 * (1 - 0.02%) = 100.9798
    -> округление SELL ВНИЗ к кратности tick 0.01 = 100.97
    (в неблагоприятную сторону); notional = 10097.00;
    комиссия = 10097.00 * 0.05% = 5.0485."""
    model = make_cost_model()
    instrument = make_instrument(price_precision=4)
    exec_price = model.execution_price(
        reference_price=Decimal("101.00"), side="SELL",
        instrument=instrument)
    assert exec_price == Decimal("100.97")
    costs = model.side_costs(reference_price=Decimal("101.00"),
                             execution_price=exec_price,
                             quantity=100, side="SELL")
    assert costs.execution_notional == Decimal("10097.00")
    assert costs.commission == Decimal("5.0485")
    assert costs.slippage_impact == Decimal("0.03") * 100


def test_gross_net_no_double_counting():
    """net = gross − комиссии (единый вычет); slippage внутри цен;
    FeesPolicy VPM нулевой — комиссия не учитывается дважды."""
    model = make_cost_model()
    instrument = make_instrument(price_precision=4)
    entry_exec = model.execution_price(reference_price=Decimal("100.00"),
                                       side="BUY",
                                       instrument=instrument)
    exit_exec = model.execution_price(reference_price=Decimal("101.00"),
                                      side="SELL",
                                      instrument=instrument)
    entry_costs = model.side_costs(reference_price=Decimal("100.00"),
                                   execution_price=entry_exec,
                                   quantity=100, side="BUY")
    exit_costs = model.side_costs(reference_price=Decimal("101.00"),
                                  execution_price=exit_exec,
                                  quantity=100, side="SELL")
    gross = model.gross_pnl(entry_price=entry_exec,
                            exit_price=exit_exec, quantity=100,
                            direction="LONG")
    net = model.net_pnl(gross=gross,
                        entry_commission=entry_costs.commission,
                        exit_commission=exit_costs.commission)
    # ручная проверка: exec BUY 100.02, exec SELL 100.97 (tick 0.01,
    # вниз в неблагоприятную сторону); gross = (100.97 - 100.02) * 100
    assert gross == Decimal("95.00")
    assert net == Decimal("95.00") - Decimal("5.001") \
        - Decimal("5.0485")
    # slippage НЕ вычитается из gross повторно
    assert net == gross - entry_costs.commission - exit_costs.commission


def test_short_direction_slippage_adverse():
    """SHORT симметрично в неблагоприятную сторону (ТЗ §9.2):
    открытие SELL ухудшается вниз, закрытие BUY ухудшается вверх."""
    model = make_cost_model()
    instrument = make_instrument(price_precision=2)
    open_exec = model.execution_price(reference_price=Decimal("100.00"),
                                      side="SELL",
                                      instrument=instrument)
    close_exec = model.execution_price(reference_price=Decimal("99.00"),
                                       side="BUY",
                                       instrument=instrument)
    assert open_exec == Decimal("99.98")    # ниже reference
    assert close_exec == Decimal("99.02")   # выше reference
    gross = model.gross_pnl(entry_price=open_exec,
                            exit_price=close_exec, quantity=100,
                            direction="SHORT")
    assert gross == Decimal("96.00")        # (99.98 - 99.02) * 100


def test_round_price_half_up_and_precision_none():
    assert round_price(Decimal("100.025"), 2) == Decimal("100.03")
    assert round_price(Decimal("100.024"), 2) == Decimal("100.02")
    assert round_price(Decimal("125.975"), 2) == Decimal("125.98")
    assert round_price(Decimal("100.025555"), None) == \
        Decimal("100.025555")


def test_integration_costs_match_manual_trade(tmp_path):
    """Сквозная проверка расходов известной сделки (ТЗ §12.4/§12.5):
    вход ref 129.80 -> exec 129.83, комиссия 6.4915; выход ref 140.20
    -> exec 140.17, комиссия 7.0085; gross 1034.00; net 1020.50."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    entry = [e for e in runner.events
             if e["kind"] == "ENTRY_FILLED"][0]
    exit_event = [e for e in runner.events
                  if e["kind"] == "EXIT_FILLED"][0]
    assert Decimal(entry["commission"]) == Decimal("129.83") * 100 \
        * Decimal("0.0005")
    assert Decimal(entry["commission"]) == Decimal("6.4915")
    assert Decimal(exit_event["commission"]) == Decimal("140.17") * 100 \
        * Decimal("0.0005")
    assert Decimal(exit_event["commission"]) == Decimal("7.0085")
    assert Decimal(exit_event["gross_pnl"]) == Decimal("1034.00")
    assert Decimal(exit_event["net_pnl"]) == Decimal("1020.50")
    # VPM не начислял собственных комиссий (FeesPolicy нули —
    # единственный вычет делает BacktestCostModel)
    transitions = [r for r in runner.stack.vpm.journal.all_records()
                   if r.get("kind") == "transition"]
    assert all(Decimal(str(t["payload"]["fees_amount"])) == 0
               for t in transitions)
    # сводка портфеля согласована
    portfolio = runner.stack.portfolio
    assert portfolio.commissions_total == Decimal("6.4915") \
        + Decimal("7.0085")
    assert portfolio.realized_net == Decimal("1020.50")
    assert portfolio.equity() == Decimal("100000") \
        + Decimal("1020.50")
    # slippage показан отдельно (суммарное влияние: 0.03 на сторону)
    expected_slippage = (Decimal("0.03") * 100) + (Decimal("0.03") * 100)
    assert portfolio.slippage_total == expected_slippage
