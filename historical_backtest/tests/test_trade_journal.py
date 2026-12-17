# historical_backtest/tests/test_trade_journal.py
# Тесты ФАЗЫ 4 (ТЗ §6 + Gate 5): журнал сделок — каждая сделка записана,
# причины входа/выхода доступны, цены и расходы проверяемы вручную,
# provenance прогона сохранён, нет фиктивных закрытий.
#
# Только stdlib.

import csv
import json
from decimal import Decimal

from historical_backtest.trade_journal import (
    assemble_trades,
    TradeJournalWriter,
    TRADE_CSV_FIELDS,
)

from conftest import (
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def _collect(runner):
    from historical_backtest.cli import build_signal_times
    signal_times = build_signal_times(runner)
    return signal_times


def test_trade_record_contains_all_required_fields(tmp_path):
    """Все обязательные поля ТЗ §6 присутствуют и заполнены."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    signal_times = _collect(runner)
    dataset_meta = {
        "dataset_id": "ds", "dataset_sha256": "sha",
        "ticker_by_instrument": {"sber": "SBER"},
        "figi_by_instrument": {"sber": "BBG000000001"},
    }
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta=dataset_meta,
                             signal_times_by_decision=signal_times)
    assert len(trades) == 1
    trade = trades[0]
    record = trade.as_dict()
    required = (
        "trade_id", "strategy_id", "strategy_version", "profile_id",
        "instrument_id", "ticker", "figi", "direction", "quantity",
        "entry_signal_time", "entry_execution_time",
        "entry_reference_price", "entry_execution_price",
        "exit_signal_time", "exit_execution_time",
        "exit_reference_price", "exit_execution_price",
        "stop_loss_initial", "stop_loss_final", "trailing_stop_state",
        "breakeven_activated", "exit_reason",
        "gross_pnl", "entry_commission", "exit_commission",
        "entry_slippage", "exit_slippage", "total_costs",
        "net_pnl", "net_pnl_pct",
        "holding_bars", "holding_duration", "result_status",
    )
    missing = [name for name in required if name not in record
               or record[name] in (None, "")]
    assert not [name for name in required if name not in record]
    assert record["strategy_id"] == "sma_cross"
    assert record["strategy_version"] == "1.0.0"
    assert record["profile_id"] == "default"
    assert record["instrument_id"] == "sber"
    assert record["ticker"] == "SBER"
    assert record["figi"] == "BBG000000001"
    assert record["direction"] == "LONG"
    assert record["quantity"] == 100.0
    # время сигнала (бар index 15) != время исполнения (бар index 16):
    # без look-ahead
    assert record["entry_signal_time"] == "2026-03-02T11:15:00Z"
    assert record["entry_execution_time"] == "2026-03-02T11:20:00Z"
    assert record["exit_signal_time"] == "2026-03-02T13:55:00Z"
    assert record["exit_execution_time"] == "2026-03-02T14:00:00Z"
    assert Decimal(str(record["entry_reference_price"])) == Decimal("129.80")
    assert Decimal(str(record["entry_execution_price"])) == Decimal("129.83")
    assert Decimal(str(record["exit_reference_price"])) == Decimal("140.20")
    assert Decimal(str(record["exit_execution_price"])) == Decimal("140.17")
    assert record["exit_reason"] == "SIGNAL_EXIT"
    assert record["holding_bars"] == 32
    assert record["holding_duration"] == "PT160M"
    assert record["result_status"] == "WIN"
    assert Decimal(str(record["net_pnl"])) == Decimal("1020.50")
    # net_pnl_pct = net / (entry_exec * qty) * 100
    expected_pct = Decimal("1020.50") / Decimal("12983") * 100
    assert Decimal(str(record["net_pnl_pct"])) == expected_pct
    for field in ("entry_reference_price", "entry_execution_price",
                  "exit_reference_price", "exit_execution_price"):
        assert Decimal(str(record[field])) == {
            "entry_reference_price": Decimal("129.80"),
            "entry_execution_price": Decimal("129.83"),
            "exit_reference_price": Decimal("140.20"),
            "exit_execution_price": Decimal("140.17")}[field]


def test_trades_csv_and_jsonl_written(tmp_path):
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    signal_times = _collect(runner)
    dataset_meta = {
        "dataset_id": "ds", "dataset_sha256": "sha",
        "ticker_by_instrument": {"sber": "SBER"},
        "figi_by_instrument": {"sber": "BBG000000001"},
    }
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta=dataset_meta,
                             signal_times_by_decision=signal_times)
    writer = TradeJournalWriter(tmp_path / "out")
    writer.write_trades(trades)
    writer.write_execution_events(runner.journal_events)
    writer.write_run_meta(config=outcome.config,
                          dataset_meta=dataset_meta,
                          run_identity={"execution_run_id":
                                        runner.stack.execution_run_id})
    csv_path = tmp_path / "out" / "trades.csv"
    with open(csv_path, "r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows_read = list(reader)
    assert len(rows_read) == 1
    assert set(TRADE_CSV_FIELDS).issubset(set(rows_read[0].keys()))
    assert rows_read[0]["net_pnl"]
    with open(tmp_path / "out" / "trades.jsonl", "r",
              encoding="utf-8") as handle:
        jsonl = [json.loads(line) for line in handle if line.strip()]
    assert len(jsonl) == 1
    assert jsonl[0]["trade_id"] == rows_read[0]["trade_id"]
    with open(tmp_path / "out" / "backtest_run_meta.json", "r",
              encoding="utf-8") as handle:
        meta = json.load(handle)
    assert meta["dataset_sha256"] == "sha"
    assert meta["config_sha256"] == outcome.config.config_sha256
    assert meta["no_live_orders"] is True
    assert meta["no_real_money"] is True
    assert meta["backtester_version"] == "historical_backtest_v1.0.0"
    with open(tmp_path / "out" / "execution_events.jsonl", "r",
              encoding="utf-8") as handle:
        events = [json.loads(line) for line in handle if line.strip()]
    kinds = {e["kind"] for e in events}
    assert {"BAR_PROCESSED", "ENTRY_FILLED", "EXIT_FILLED"} \
        .issubset(kinds)


def test_no_fictitious_closes_open_position_not_in_trades(tmp_path):
    """Открытая позиция на последней свече НЕ создаёт фиктивного
    закрытия: сделок нет, позиция видна отдельно."""
    rows, closes = known_series_rows()
    rows = rows[:40]
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    signal_times = _collect(runner)
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta={
                                 "dataset_id": "", "dataset_sha256": "",
                                 "ticker_by_instrument": {},
                                 "figi_by_instrument": {}},
                             signal_times_by_decision=signal_times)
    assert trades == []
    assert runner.stack.portfolio.open_positions_count == 1


def test_exit_reason_recorded_for_protective_exit(tmp_path):
    """Причина защитного выхода доступна в журнале сделок."""
    from conftest import bar_row
    rows, closes = known_series_rows()
    rows = list(rows)
    rows[17] = bar_row(17, 130.3, 129.0, high=130.5, low=127.0)
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": True, "distance_pct": 1.0}})
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    signal_times = _collect(runner)
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta={
                                 "dataset_id": "", "dataset_sha256": "",
                                 "ticker_by_instrument": {"sber": "SBER"},
                                 "figi_by_instrument": {}},
                             signal_times_by_decision=signal_times)
    assert len(trades) == 1
    assert trades[0].exit_reason == "STOP_LOSS"
    assert trades[0].exit_class == "PROTECTIVE"
    assert trades[0].stop_loss_initial is not None
    assert trades[0].result_status == "LOSS"
