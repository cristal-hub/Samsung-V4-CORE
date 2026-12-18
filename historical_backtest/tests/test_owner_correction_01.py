from decimal import Decimal
from types import SimpleNamespace
import pytest
from historical_backtest.cost_model import BacktestCostModel, round_price
from historical_backtest.errors import BacktestConfigError
from historical_backtest.portfolio import BacktestPortfolio, OpenPositionRecord
from historical_backtest.report import _max_drawdown
from historical_backtest.trade_journal import _build_trade
from historical_backtest.config import parse_config
from conftest import base_config

def test_tick_increment_and_adverse_execution_rounding():
    assert round_price(Decimal("100.02303"),5,Decimal("0.00005")) == Decimal("100.02305")
    assert round_price(Decimal("100.02302"),5,Decimal("0.00005")) == Decimal("100.02300")
    model=BacktestCostModel(SimpleNamespace(commission_buy_pct=.05,commission_sell_pct=.05,slippage_buy_pct=.02,slippage_sell_pct=.02))
    inst=SimpleNamespace(price_precision=2,tick_size=.05)
    buy=model.execution_price(reference_price=Decimal("100.001"),side="BUY",instrument=inst)
    sell=model.execution_price(reference_price=Decimal("100.001"),side="SELL",instrument=inst)
    assert buy>=Decimal("100.001") and buy%Decimal(".05")==0
    assert sell<=Decimal("100.001") and sell%Decimal(".05")==0

def test_round_price_rejects_bad_tick():
    with pytest.raises(ValueError): round_price(Decimal("100"),2,Decimal("0"))

def test_drawdown_includes_initial_capital():
    dd,pct=_max_drawdown([SimpleNamespace(equity=Decimal("99000"))],Decimal("100000"))
    assert dd==Decimal("1000") and pct==Decimal("1")

def test_trade_costs_are_commissions_only():
    cfg=SimpleNamespace(strategy_id="sma_cross",strategy_version="1.0.0",profile_id="default")
    entry={"commission":"1.0","slippage_impact":"2.0","execution_price":"100","reference_price":"99.98","quantity":10,"fill_sequence_number":5,"fill_event_time":"2026-01-01T10:00:00Z"}
    exit_event={"gross_pnl":"10","commission":"1.5","slippage_impact":"3","net_pnl":"7.5","execution_price":"101","quantity":10,"exit_sequence_number":8,"instrument_id":"sber","direction":"LONG","reference_price":"101.02","exit_event_time":"2026-01-01T10:15:00Z","exit_reason":"SIGNAL_EXIT","exit_class":"STRATEGY","stop_loss_initial":None,"stop_loss_final":None,"trailing_stop_state":{},"breakeven_activated":False,"position_id":"position-1"}
    trade=_build_trade(trade_id="TRD-000001",entry=entry,exit_event=exit_event,config=cfg,dataset_meta={"ticker_by_instrument":{"sber":"SBER"},"figi_by_instrument":{"sber":"BBG000000001"}},signal_times_by_decision={})
    assert trade.total_costs==Decimal("2.5")
    assert trade.entry_slippage+trade.exit_slippage==Decimal("5")
    assert trade.net_pnl==trade.gross_pnl-trade.total_costs

def test_config_requires_finite_positive_tick():
    raw=base_config();raw["instruments"][0].pop("tick_size")
    with pytest.raises(BacktestConfigError,match="tick_size"):parse_config(raw)
    raw=base_config();raw["instruments"][0]["tick_size"]=float("inf")
    with pytest.raises(BacktestConfigError,match="tick_size"):parse_config(raw)

def test_open_position_missing_mark_fails_closed():
    p=BacktestPortfolio(SimpleNamespace(initial_capital=Decimal("100000")),cost_model=None)
    p._open["sber"]=OpenPositionRecord("sber","LONG",Decimal("10"),Decimal("100"),Decimal(".5"),Decimal(".2"),"2026-01-01T10:00:00Z")
    with pytest.raises(RuntimeError,match="missing close marks"):p.unrealized_total()
