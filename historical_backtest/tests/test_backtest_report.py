# historical_backtest/tests/test_backtest_report.py
# Тесты ФАЗЫ 5 (ТЗ §12 + Gate 6): финансовые показатели согласованы с
# журналом сделок, equity curve корректна, открытые позиции отражаются
# отдельно, отсутствие данных -> NOT_AVAILABLE (не ноль).
#
# Только stdlib.

import json
from decimal import Decimal

from historical_backtest.report import (
    compute_summary,
    write_equity_curve,
    write_summary_json,
    write_summary_markdown,
)
from historical_backtest.trade_journal import assemble_trades

from conftest import (
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def _summary_for(runner, outcome, trades):
    return compute_summary(
        trades=trades, portfolio=runner.stack.portfolio,
        config=outcome.config,
        run_identity={"execution_run_id": runner.stack.execution_run_id},
        dataset_meta={"dataset_id": "ds",
                      "dataset_sha256": outcome.dataset_sha256,
                      "declared_interval": "5m",
                      "first_event_time": "2026-03-02T10:00:00Z",
                      "last_event_time": "2026-03-02T16:35:00Z",
                      "ticker_by_instrument": {"sber": "SBER"},
                      "figi_by_instrument": {"sber": "BBG000000001"}},
        processed_events=outcome.processed_events,
        skipped_events=outcome.skipped_events,
        delivery_report={"status": outcome.delivery_report.status,
                         "ordering_rule": ""},
        unexecuted_orders=outcome.unexecuted_orders,
        unapplied_exits=outcome.unapplied_exits)


def test_report_metrics_consistent_with_trades(tmp_path):
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta={"dataset_id": "",
                                           "dataset_sha256": "",
                                           "ticker_by_instrument": {},
                                           "figi_by_instrument": {}},
                             signal_times_by_decision={})
    summary = _summary_for(runner, outcome, trades)
    financial = summary["financial"]
    trades_section = summary["trades"]
    assert trades_section["closed_trades"]["value"] == "1.00"
    assert trades_section["winning_trades"]["value"] == "1.00"
    assert trades_section["losing_trades"]["value"] == "0.00"
    assert Decimal(trades_section["win_rate_pct"]["value"]) \
        == Decimal("100")
    assert Decimal(financial["net_profit"]["value"]) == Decimal("1020.50")
    assert Decimal(financial["gross_profit"]["value"]) == Decimal("1034.00")
    # убыточных сделок нет -> Gross Loss NOT_AVAILABLE (не ноль)
    assert financial["gross_loss"]["status"] == "NOT_AVAILABLE"
    assert Decimal(financial["total_commissions"]["value"]) \
        == Decimal("13.50")
    assert Decimal(financial["total_slippage_impact"]["value"]) \
        == Decimal("6.00")
    assert Decimal(financial["total_turnover"]["value"]) \
        == Decimal("12983.00") + Decimal("14017.00")
    # Realized Net / Unrealized / Equity раздельно
    assert Decimal(financial["realized_net_pnl"]["value"]) \
        == Decimal("1020.50")
    assert Decimal(financial["unrealized_pnl"]["value"]) == Decimal("0.00")
    assert Decimal(financial["total_equity"]["value"]) == Decimal("101020.50")
    assert financial["open_positions_at_end"]["value"] == 0
    assert Decimal(financial["expectancy"]["value"]) == Decimal("1020.50")
    # Max Drawdown по кривой капитала: пик 101390.51 (бар 43, mark
    # 143.8) -> подъём до 101020.50 (закрытие на 140.17) => 370.01
    assert Decimal(financial["max_drawdown"]["value"]) \
        == Decimal("370.01")


def test_report_not_available_without_trades(tmp_path):
    """Нет завершённых сделок -> показатели NOT_AVAILABLE с причиной;
    отсутствие данных НЕ подменяется нулём (ТЗ §7.1)."""
    rows, closes = known_series_rows()
    rows = rows[:9]   # только разогрев
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    summary = _summary_for(runner, outcome, [])
    trades_section = summary["trades"]
    assert trades_section["win_rate_pct"]["status"] == "NOT_AVAILABLE"
    assert trades_section["max_holding_duration"]["status"] == \
        "NOT_AVAILABLE"
    assert summary["financial"]["net_profit"]["status"] == "NOT_AVAILABLE"
    assert summary["financial"]["profit_factor"]["status"] == \
        "NOT_AVAILABLE"
    # equity без сделок монотонна: просадка ИЗМЕРЕНА и равна нулю
    # (измеренный ноль, а не отсутствие данных)
    assert summary["financial"]["max_drawdown"]["status"] == "MEASURED"
    assert Decimal(summary["financial"]["max_drawdown"]["value"]) \
        == Decimal("0.00")
    assert summary["financial"]["open_positions_at_end"]["value"] == 0


def test_report_open_position_shown_separately(tmp_path):
    rows, closes = known_series_rows()
    rows = rows[:40]
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    summary = _summary_for(runner, outcome, [])
    financial = summary["financial"]
    assert financial["open_positions_at_end"]["value"] == 1
    assert "sber" in financial["open_positions_at_end"]["positions"]
    # закрытых сделок нет: realized_net = 0; комиссия входа учитывается
    # в нереализованном результате (нетто-база), капитал непрерывен
    # close последнего бара (index 39) = 141.8:
    # unrealized = (141.8 - 129.83)*100 - 6.4915 = 1190.5085
    assert Decimal(financial["realized_net_pnl"]["value"]) \
        == Decimal("0.00")
    assert Decimal(financial["unrealized_pnl"]["value"]) \
        == Decimal("1190.51")
    assert Decimal(financial["total_equity"]["value"]) == \
        Decimal("101190.51")


def test_equity_curve_written_and_consistent(tmp_path):
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    path = write_equity_curve(tmp_path / "equity_curve.csv",
                              runner.stack.portfolio.equity_curve)
    import csv
    with open(path, "r", encoding="utf-8") as handle:
        rows_read = list(csv.DictReader(handle))
    assert len(rows_read) == outcome.processed_events
    # финальная точка согласована с портфелем
    last = rows_read[-1]
    assert Decimal(last["equity"]) == Decimal("101020.50")
    assert Decimal(last["realized_net"]) == Decimal("1020.50")
    assert Decimal(last["unrealized"]) == Decimal("0.00")
    # первая точка: только капитал + commission входа в unrealized=0
    # (позиция открыта позже)
    assert Decimal(rows_read[0]["equity"]) == Decimal("100000")


def test_summary_files_written(tmp_path):
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    trades = assemble_trades(runner.journal_events, config=outcome.config,
                             dataset_meta={"dataset_id": "ds",
                                           "dataset_sha256": "sha",
                                           "ticker_by_instrument": {},
                                           "figi_by_instrument": {}},
                             signal_times_by_decision={})
    summary = _summary_for(runner, outcome, trades)
    json_path = write_summary_json(tmp_path / "backtest_summary.json",
                                   summary)
    md_path = write_summary_markdown(tmp_path / "backtest_summary.md",
                                     summary, trades)
    with open(json_path, "r", encoding="utf-8") as handle:
        loaded = json.load(handle)
    assert loaded["schema_version"] == "historical_backtest_summary_v1"
    assert loaded["config_sha256"] == outcome.config.config_sha256
    text = open(md_path, "r", encoding="utf-8").read()
    assert "Backtest Summary" in text
    assert "sma_cross" in text
    assert "TRD-000001" in text


def test_max_drawdown_computed_from_equity_curve():
    """Просадка считается по кривой капитала (peak-to-trough)."""
    from historical_backtest.portfolio import BacktestPortfolio, EquityPoint
    from historical_backtest.config import parse_config
    from historical_backtest.cost_model import BacktestCostModel
    from historical_backtest.cost_model import to_decimal
    config = base_config()
    portfolio = BacktestPortfolio(parse_config(config),
                                  BacktestCostModel(parse_config(
                                      config).costs))
    points = []
    equities = [100000, 101000, 100500, 99800, 100400]
    for index, equity in enumerate(equities):
        point = EquityPoint(
            event_time=f"2026-03-02T10:{index:02d}:00Z",
            instrument_id="sber", event_kind="BAR_PROCESSED",
            realized_net=to_decimal(0), unrealized=to_decimal(0),
            equity=to_decimal(equity), gross_exposure=to_decimal(0),
            open_positions=0)
        points.append(point)
    # имитируем кривую напрямую через приватное поле недопустимо —
    # вычисляем просадку тем же алгоритмом через публичный helper
    # (Owner Correction 01: сигнатура требует начальный капитал)
    from historical_backtest.report import _max_drawdown
    max_dd, max_dd_pct = _max_drawdown(points, Decimal("100000"))
    # peak 101000 -> trough 99800 -> dd 1200 (1.188...%)
    assert max_dd == Decimal("1200.00")
    assert max_dd_pct == Decimal("1200") / Decimal("101000") * 100
