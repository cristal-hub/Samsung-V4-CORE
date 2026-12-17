# historical_backtest/tests/test_end_to_end.py
# Сквозные тесты (ТЗ §12.5 + все Gates): полный цикл
#   Historical bars -> Strategy -> Signal -> Risk -> Order -> Fill ->
#   Position -> Stop/Exit -> Trade Journal -> Financial Report
# на искусственном наборе с заранее известным результатом, вручную
# проверяемым; тест с несколькими инструментами; тест лимита капитала.
#
# Только stdlib.

import json
from decimal import Decimal

import pytest

from historical_backtest.config import parse_config
from historical_backtest.errors import BacktestDataError
from historical_backtest.trade_journal import assemble_trades

from conftest import (
    bar_row,
    base_config,
    build_dataset,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def test_full_pipeline_known_result(tmp_path):
    """ПОЛНЫЙ сквозной сценарий с известными входами/выходами и
    финансовой арифметикой (рассчитано заранее, см. conftest).
    Проверяются вручную: момент входа, цена входа, момент выхода, цена
    выхода, комиссия, проскальзывание, валовая прибыль, чистая прибыль,
    состояние капитала."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})

    # --- момент входа: сигнал на закрытии бара 15 (seq 16),
    # исполнение на баре index 16 (seq 17) по его OPEN
    entry = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"][0]
    assert entry["fill_sequence_number"] == 17
    assert entry["fill_event_time"] == "2026-03-02T11:20:00Z"
    # --- цена входа: OPEN 129.80 -> exec 129.83 (slip 0.02%, prec 2)
    assert entry["reference_price"] == pytest.approx(129.80)
    assert entry["execution_price"] == pytest.approx(129.83)
    # --- момент выхода: cross_down на баре index 47 (seq 48),
    # исполнение на баре index 48 (seq 49)
    exit_event = [e for e in runner.events
                  if e["kind"] == "EXIT_FILLED"][0]
    assert exit_event["exit_sequence_number"] == 49
    assert exit_event["exit_event_time"] == "2026-03-02T14:00:00Z"
    # --- цена выхода: OPEN 140.20 -> exec 140.17
    assert exit_event["reference_price"] == pytest.approx(140.20)
    assert exit_event["execution_price"] == pytest.approx(140.17)
    # --- комиссия: 0.05% фактического оборота каждой стороны
    assert Decimal(entry["commission"]) == Decimal("6.4915")
    assert Decimal(exit_event["commission"]) == Decimal("7.0085")
    # --- проскальзывание: |exec - ref| * qty
    assert Decimal(entry["slippage_impact"]) == Decimal("3.00")
    assert Decimal(exit_event["slippage_impact"]) == Decimal("3.00")
    # --- валовая и чистая прибыль
    assert Decimal(exit_event["gross_pnl"]) == Decimal("1034.00")
    assert Decimal(exit_event["net_pnl"]) == Decimal("1020.50")
    # --- состояние капитала: 100000 + 1020.50
    assert runner.stack.portfolio.equity() == Decimal("101020.50")
    # --- состояние позиции: FLAT после закрытия
    view = runner.stack.vpm.position_view(
        runner.stack.rid_for_instrument("sber"))
    assert view.status == "FLAT"


def test_full_pipeline_multi_instrument(tmp_path):
    """Несколько инструментов в одном прогоне (ТЗ §11): независимые
    позиции, детерминированный хронологический порядок, корректная
    портфельная агрегация."""
    rows, closes = known_series_rows()
    instruments = [
        {"instrument_id": "sber", "figi": "BBG000000001",
         "ticker": "SBER", "lot_size": 10, "tick_size": 0.01,
         "price_precision": 2, "currency": "RUB", "direction": "LONG",
         "quantity": 100},
        {"instrument_id": "gazp", "figi": "BBG000000002",
         "ticker": "GAZP", "lot_size": 10, "tick_size": 0.01,
         "price_precision": 2, "currency": "RUB", "direction": "LONG",
         "quantity": 200},
    ]
    config = base_config(instruments=instruments,
                         initial_capital=1000000.0)
    runner, outcome, _ = run_config(
        csv_paths_config(config, {"SBER": rows, "GAZP": rows}),
        tmp_path, {"SBER": rows, "GAZP": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(entries) == 2 and len(exits) == 2
    # хронологический порядок событий журнала соблюдён
    times = [e["fill_event_time"] for e in entries]
    assert times == sorted(times)
    # позиции независимы: разные количества, одинаковые цены
    by_instrument = {e["instrument_id"]: e for e in entries}
    assert by_instrument["sber"]["quantity"] == 100.0
    assert by_instrument["gazp"]["quantity"] == 200.0
    assert by_instrument["sber"]["execution_price"] == pytest.approx(129.83)
    assert by_instrument["gazp"]["execution_price"] == pytest.approx(129.83)
    # портфельная агрегация: net обеих сделок
    expected_sber = Decimal("1020.50")
    expected_gazp = Decimal("2041.00")
    portfolio = runner.stack.portfolio
    assert portfolio.realized_net == expected_sber + expected_gazp
    # идентичность: разные runtime-экземпляры, разные позиции
    assert runner.stack.rid_for_instrument("sber") != \
        runner.stack.rid_for_instrument("gazp")


def test_capital_limit_blocks_entry_and_records_reason(tmp_path):
    """Одновременные позиции превышают доступный капитал -> новая
    операция отклонена ЯВНЫМ правилом (Risk Gate MAX_TOTAL_EXPOSURE),
    причина в журнале (ТЗ §11)."""
    rows, closes = known_series_rows()
    instruments = [
        {"instrument_id": "sber", "figi": "BBG000000001",
         "ticker": "SBER", "lot_size": 10, "tick_size": 0.01,
         "price_precision": 2, "currency": "RUB", "direction": "LONG",
         "quantity": 100},
        {"instrument_id": "gazp", "figi": "BBG000000002",
         "ticker": "GAZP", "lot_size": 10, "tick_size": 0.01,
         "price_precision": 2, "currency": "RUB", "direction": "LONG",
         "quantity": 100},
    ]
    config = base_config(instruments=instruments,
                         initial_capital=1000000.0)
    config["risk"]["max_total_exposure"] = 20000.0
    runner, outcome, _ = run_config(
        csv_paths_config(config, {"SBER": rows, "GAZP": rows}),
        tmp_path, {"SBER": rows, "GAZP": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    # только первый вход прошёл (проформа 12983 <= 20000); второй
    # (12983 + 12983 = 25966 > 20000) отклонён
    assert len(entries) == 1
    assert entries[0]["instrument_id"] == "sber"
    blocked = [r for r in runner.stack.gate.journal.all_records()
               if r.get("kind") == "verdict"
               and (r.get("payload") or {}).get("verdict_status")
               == "BLOCKED"
               and (r.get("payload") or {}).get("signal_kind")
               == "ENTRY_SIGNAL"]
    assert blocked, "ожидается заблокированный ENTRY-вердикт"
    assert any("MAX_TOTAL_EXPOSURE" in
               str((r.get("payload") or {}).get("triggered_constraints"))
               for r in blocked)


def test_instrument_mismatch_fails_closed(tmp_path):
    """Инструмент конфигурации отсутствует в наборе -> понятная ошибка
    до прогона (fail-closed, ТЗ §3.3)."""
    rows, closes = known_series_rows()
    instruments = [{
        "instrument_id": "lkoh", "figi": "BBG000000003",
        "ticker": "LKOH", "lot_size": 1, "tick_size": 0.01,
        "price_precision": 2, "currency": "RUB", "direction": "LONG",
        "quantity": 10,
    }]
    config = base_config(instruments=instruments)
    config["data"]["csv_paths"] = {"LKOH": str(tmp_path / "lkoh.csv")}
    dataset = build_dataset(tmp_path, {"SBER": rows})
    from historical_backtest.runner import BacktestRunner
    with pytest.raises(BacktestDataError):
        BacktestRunner(config=parse_config(config), dataset=dataset)


def test_two_trades_sequence_with_reentry(tmp_path):
    """Полный цикл дважды: выход по cross_down освобождает позицию,
    следующий cross_up открывает новую сделку (без усреднения)."""
    closes = [130.0 - 0.2 * i for i in range(12)]     # 0..11 падение
    x = closes[-1]
    for _ in range(20):                                # 12..31 рост
        x = x + 0.5
        closes.append(x)
    for _ in range(15):                                # 32..46 падение
        x = x - 1.2
        closes.append(x)
    for _ in range(18):                                # 47..64 рост
        x = x + 0.7
        closes.append(x)
    for _ in range(16):                                # 65..80 падение
        x = x - 0.8
        closes.append(x)
    rows = []
    prev_close = 130.4
    for index, close_price in enumerate(closes):
        rows.append(bar_row(index, prev_close, close_price))
        prev_close = close_price
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": False},
        "trailing_stop": {"enabled": False},
        "breakeven": {"enabled": False},
        "take_profit": {"enabled": False}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(entries) == 2
    assert len(exits) == 2
    # строгая хронология: entry1 < exit1 < entry2 < exit2
    assert entries[0]["fill_sequence_number"] < \
        exits[0]["exit_sequence_number"] < \
        entries[1]["fill_sequence_number"] < \
        exits[1]["exit_sequence_number"]
    # обе сделки закрыты сигналом, позиции FLAT
    assert all(e["exit_reason"] == "SIGNAL_EXIT" for e in exits)
    view = runner.stack.vpm.position_view(
        runner.stack.rid_for_instrument("sber"))
    assert view.status == "FLAT"
