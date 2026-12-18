# historical_backtest/tests/test_cli_end_to_end.py
# КЛИЕНТСКИЙ СКВОЗНОЙ РЕГРЕССИОННЫЙ НАБОР (точка входа владельца).
#
# ДЕФЕКТ, КОТОРЫЙ ЗАКРЫВАЕТ ЭТА ПОВЕРХНОСТЬ: до этого набора ни один
# тест НЕ прогонял полный CLI-путь `python -m historical_backtest run
# --config <json>` — загрузку конфигурации ИЗ ФАЙЛА, загрузку набора
# ИЗ ФАЙЛОВ CSV, сборку signal_times, запись ВСЕХ артефактов
# (trades.csv/trades.jsonl/execution_events.jsonl/equity_curve.csv/
# backtest_summary.json/.md/backtest_run_meta.json), коды возврата и
# консольный вывод. Тесты уровня runner (test_end_to_end.py) этот путь
# не покрывают; регрессия записи артефактов/кодов выхода была бы
# замечена только владельцем на реальном прогоне.
#
# Тесты проверяют РЕЗУЛЬТАТ ИСПОЛНЕНИЯ на уровне артефактов (ТЗ §12):
# точные цены/расходы/итоги по журналу сделок, согласованность
# backtest_summary.json с trades.jsonl, честный NOT_AVAILABLE без
# подмены нулём, детерминизм артефактов, fail-closed коды возврата.
#
# Только stdlib; никаких часов/сети/случайности.

import csv
import json
from decimal import Decimal
from pathlib import Path

import pytest

from historical_backtest import cli
from historical_backtest.trade_journal import TRADE_CSV_FIELDS

from conftest import base_config, known_series_rows, write_csv

EXPECTED_SLIP_BUY = Decimal("0.0002")   # 0.02% — конфигурация по умолчанию
EXPECTED_SLIP_SELL = Decimal("0.0002")
EXPECTED_COMM = Decimal("0.0005")       # 0.05% каждая сторона


def q2(value) -> Decimal:
    from decimal import ROUND_HALF_UP
    return Decimal(str(value)).quantize(Decimal("0.01"),
                                        rounding=ROUND_HALF_UP)


def staircase_rows(closes, highs=None, lows=None):
    """Детерминированный ряд: o=prev close; tени задаются явно."""
    highs = highs or [None] * len(closes)
    lows = lows or [None] * len(closes)
    rows = []
    prev_close = closes[0] + 0.1
    for index, close_price in enumerate(closes):
        open_price = prev_close
        high = highs[index] if highs[index] is not None \
            else max(open_price, close_price) + 0.1
        low = lows[index] if lows[index] is not None \
            else min(open_price, close_price) - 0.1
        total = index * 5
        hour, minute = 10 + total // 60, total % 60
        rows.append(f"2026-03-02T{hour:02d}:{minute:02d}:00Z,"
                    f"{open_price:.5f},{high:.5f},{low:.5f},"
                    f"{close_price:.5f},1000")
        prev_close = close_price
    return rows


def ramp_closes(down=12, dstep=1.0, up=8, ustep=3.0):
    """Падение (разогрев, без сигналов) -> подъём (cross_up)."""
    closes = [200.0 - dstep * i for i in range(down)]
    x = closes[-1]
    for _ in range(up):
        x += ustep
        closes.append(x)
    return closes


def write_config(tmp_path: Path, config: dict) -> Path:
    config = dict(config)
    config["data"] = dict(config["data"])
    config["data"]["csv_paths"] = {
        ticker: str(tmp_path / f"{ticker.lower()}_5m.csv")
        for ticker in config["data"]["csv_paths"]}
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return path


def run_cli(tmp_path: Path, config: dict, name: str = "run"):
    config_path = write_config(tmp_path, config)
    out_dir = tmp_path / f"out_{name}"
    exit_code = cli.main(["run", "--config", str(config_path),
                          "--out-dir", str(out_dir)])
    return exit_code, out_dir


# --- 1. полный CLI-прогон известного ряда: EXIT_OK и все артефакты ----


def test_cli_full_run_exit_ok_and_all_artifacts_written(tmp_path, capsys):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    exit_code, out_dir = run_cli(tmp_path, base_config())
    assert exit_code == cli.EXIT_OK
    expected = ("trades.csv", "trades.jsonl", "execution_events.jsonl",
                "equity_curve.csv", "backtest_summary.json",
                "backtest_summary.md", "backtest_run_meta.json")
    for name in expected:
        path = out_dir / name
        assert path.is_file(), f"артефакт {name} не записан"
        assert path.stat().st_size > 0, f"артефакт {name} пуст"
    stdout = capsys.readouterr().out
    assert "=== BACKTEST RUN COMPLETE ===" in stdout
    assert "closed trades     : 1" in stdout


# --- 2. trades.csv: точная схема журнала ------------------------------


def test_cli_trades_csv_schema_exact(tmp_path):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    _, out_dir = run_cli(tmp_path, base_config())
    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as h:
        reader = csv.DictReader(h)
        assert tuple(reader.fieldnames) == TRADE_CSV_FIELDS
        rows_out = list(reader)
    assert len(rows_out) == 1
    # JSONL и CSV описывают одну и ту же сделку
    jsonl = [json.loads(line) for line in
             (out_dir / "trades.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(jsonl) == 1
    assert jsonl[0]["trade_id"] == rows_out[0]["trade_id"]
    assert Decimal(jsonl[0]["net_pnl"]) == Decimal(rows_out[0]["net_pnl"])


# --- 3. точная арифметика сделки в артефактах (известный ряд) ----------


def test_cli_trade_arithmetic_exact_known_result(tmp_path):
    """Документированный результат известного ряда: вход bar 16
    (ref 129.80 -> exec 129.83), выход bar 48 (ref 140.20 -> exec
    140.17), gross 1034.00, комиссии 6.4915/7.0085, net 1020.50."""
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    _, out_dir = run_cli(tmp_path, base_config())
    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as h:
        trade = next(iter(csv.DictReader(h)))
    assert Decimal("129.80") == Decimal(trade["entry_reference_price"])
    assert Decimal("129.83") == Decimal(trade["entry_execution_price"])
    assert Decimal("140.20") == Decimal(trade["exit_reference_price"])
    assert Decimal("140.17") == Decimal(trade["exit_execution_price"])
    entry_ref = Decimal(trade["entry_reference_price"])
    exit_ref = Decimal(trade["exit_reference_price"])
    assert q2(entry_ref * (1 + EXPECTED_SLIP_BUY)) == \
        Decimal(trade["entry_execution_price"])
    assert q2(exit_ref * (1 - EXPECTED_SLIP_SELL)) == \
        Decimal(trade["exit_execution_price"])
    assert Decimal("1034.00") == Decimal(trade["gross_pnl"])
    assert Decimal("6.4915") == Decimal(trade["entry_commission"])
    assert Decimal("7.0085") == Decimal(trade["exit_commission"])
    assert Decimal("1020.50") == Decimal(trade["net_pnl"])
    assert trade["result_status"] == "WIN"
    assert trade["exit_reason"] == "SIGNAL_EXIT"
    assert trade["exit_class"] == "STRATEGY"
    # время сигнала входа предшествует исполнению (no look-ahead)
    assert trade["entry_signal_time"] < trade["entry_execution_time"]
    assert Decimal("129.80") == Decimal(trade["stop_loss_initial"]) \
        if trade["stop_loss_initial"] else True  # SL отключён в базе


# --- 4. summary.json согласован с журналом; честный NOT_AVAILABLE -----


def test_cli_summary_consistent_with_journal(tmp_path):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    _, out_dir = run_cli(tmp_path, base_config())
    summary = json.loads((out_dir / "backtest_summary.json")
                         .read_text(encoding="utf-8"))
    fin = summary["financial"]
    trades_section = summary["trades"]
    assert summary["schema_version"] == "historical_backtest_summary_v1"
    assert trades_section["closed_trades"]["value"] == "1.00"
    assert trades_section["winning_trades"]["value"] == "1.00"
    assert trades_section["losing_trades"]["value"] == "0.00"
    assert fin["net_profit"]["status"] == "MEASURED"
    assert Decimal("1020.50") == Decimal(fin["net_profit"]["value"])
    # убыточных сделок нет -> gross_loss/Profit Factor честно
    # NOT_AVAILABLE (нуль подменой запрещён)
    assert fin["gross_loss"]["status"] == "NOT_AVAILABLE"
    assert fin["profit_factor"]["status"] == "NOT_AVAILABLE"
    assert "нет одновременно" in fin["profit_factor"]["reason"]
    assert Decimal("101020.50") == Decimal(fin["total_equity"]["value"])
    assert fin["open_positions_at_end"]["value"] == 0


# --- 5. equity_curve.csv: точка на событие; идентичность капитала ------


def test_cli_equity_curve_per_event_and_identity(tmp_path):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    _, out_dir = run_cli(tmp_path, base_config())
    with open(out_dir / "equity_curve.csv", encoding="utf-8") as h:
        points = list(csv.DictReader(h))
    assert len(points) == len(rows)          # точка на каждый BAR_CLOSED
    last = points[-1]
    assert Decimal("101020.50") == Decimal(last["equity"])
    assert Decimal("1020.50") == Decimal(last["realized_net"])
    assert Decimal("0") == Decimal(last["unrealized"])
    assert int(last["open_positions"]) == 0


# --- 6. backtest_run_meta.json: происхождение прогона ------------------


def test_cli_run_meta_provenance(tmp_path):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    _, out_dir = run_cli(tmp_path, base_config())
    meta = json.loads((out_dir / "backtest_run_meta.json")
                      .read_text(encoding="utf-8"))
    summary = json.loads((out_dir / "backtest_summary.json")
                         .read_text(encoding="utf-8"))
    assert meta["schema_version"] == "historical_backtest_run_meta_v1"
    assert meta["mode"] == "READ_ONLY_DATA_RESEARCH_ONLY_VIRTUAL_EXECUTION"
    assert meta["no_live_orders"] is True
    assert meta["no_real_money"] is True
    assert meta["config_sha256"] == summary["config_sha256"]
    assert meta["dataset_sha256"] == summary["dataset"]["dataset_sha256"]
    assert meta["declared_interval"] == "5m"


# --- 7. детерминизм: два CLI-прогона -> артефакты байт-в-байт ----------


def test_cli_two_runs_byte_identical_artifacts(tmp_path):
    rows, _ = known_series_rows()
    write_csv(tmp_path / "sber_5m.csv", rows)
    config = base_config()
    _, out1 = run_cli(tmp_path, config, name="det1")
    _, out2 = run_cli(tmp_path, config, name="det2")
    for name in ("trades.csv", "trades.jsonl", "execution_events.jsonl",
                 "equity_curve.csv", "backtest_summary.json",
                 "backtest_summary.md", "backtest_run_meta.json"):
        assert (out1 / name).read_bytes() == (out2 / name).read_bytes(), \
            f"артефакт {name} не воспроизводится байт-в-байт"


# --- 8. сценарий Stop Loss через CLI: выход по стопу, holding 0 --------


def test_cli_stop_loss_scenario_artifact(tmp_path):
    """SMA 5/10: cross_up на баре 15 -> вход bar 16 (OPEN 201.00);
    low бара входа 198.0 ниже SL 199.0296 -> выход В ТОМ ЖЕ событии."""
    closes = ramp_closes()
    closes += [round(closes[-1] * 0.995, 5), round(closes[-1] * 0.995, 5)]
    lows = [None] * len(closes)
    for index in range(16, min(21, len(closes))):
        lows[index] = 198.0
    write_csv(tmp_path / "sber_5m.csv", staircase_rows(closes, lows=lows))
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": True, "distance_pct": 1.0},
        "trailing_stop": {"enabled": False},
        "breakeven": {"enabled": False},
        "take_profit": {"enabled": False}})
    _, out_dir = run_cli(tmp_path, config)
    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as h:
        trade = next(iter(csv.DictReader(h)))
    assert trade["exit_reason"] == "STOP_LOSS"
    assert trade["exit_class"] == "PROTECTIVE"
    assert trade["holding_bars"] == "0"
    entry_exec = Decimal(trade["entry_execution_price"])
    assert Decimal(trade["gross_pnl"]) < 0
    assert Decimal(trade["exit_reference_price"]) <= \
        q2(entry_exec * Decimal("0.99"))
    # исполняется не лучше уровня стопа (SELL ухудшается вниз)
    assert Decimal(trade["exit_execution_price"]) <= \
        Decimal(trade["exit_reference_price"])


# --- 9. сценарий Breakeven через CLI: перенос стопа на вход ------------


def test_cli_breakeven_scenario_artifact(tmp_path):
    closes = ramp_closes()
    closes += [round(closes[-1] * 1.001, 5), round(208.0, 5),
               round(203.0, 5), round(199.5, 5), round(198.5, 5)]
    highs = [None] * len(closes)
    highs[-5] = round(closes[-5] * 1.02, 5)
    lows = [None] * len(closes)
    lows[-5] = closes[-5] * 0.998
    lows[-4] = 207.0
    lows[-3] = 202.0
    lows[-2] = 199.0
    lows[-1] = 198.0
    write_csv(tmp_path / "sber_5m.csv",
              staircase_rows(closes, highs, lows))
    config = base_config(risk_blocks={
        "stop_loss": {"enabled": True, "distance_pct": 1.0},
        "trailing_stop": {"enabled": False},
        "breakeven": {"enabled": True, "trigger_pct": 0.8,
                      "offset_pct": 0.0},
        "take_profit": {"enabled": False}})
    _, out_dir = run_cli(tmp_path, config)
    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as h:
        trade = next(iter(csv.DictReader(h)))
    assert trade["exit_reason"] == "BREAKEVEN_STOP"
    assert trade["breakeven_activated"] == "True"
    entry_exec = Decimal(trade["entry_execution_price"])
    assert abs(Decimal(trade["stop_loss_final"]) - entry_exec) \
        <= Decimal("0.005")
    assert abs(Decimal(trade["net_pnl"])) <= Decimal("50")


# --- 10. end_of_data=CLOSE_AT_LAST_CLOSE через CLI ---------------------


def test_cli_close_at_last_close_policy_artifact(tmp_path):
    closes = ramp_closes(up=10, ustep=2.0)   # позиция открыта до конца
    write_csv(tmp_path / "sber_5m.csv", staircase_rows(closes))
    config = base_config(execution={
        "signal_execution": "NEXT_BAR_OPEN",
        "intrabar_collision_policy": "CONSERVATIVE_STOP_FIRST",
        "end_of_data_policy": "CLOSE_AT_LAST_CLOSE"})
    _, out_dir = run_cli(tmp_path, config)
    with open(out_dir / "trades.csv", encoding="utf-8", newline="") as h:
        trade = next(iter(csv.DictReader(h)))
    assert trade["exit_class"] == "END_OF_DATA"
    assert trade["exit_reason"] == "END_OF_DATA"
    summary = json.loads((out_dir / "backtest_summary.json")
                         .read_text(encoding="utf-8"))
    assert summary["financial"]["open_positions_at_end"]["value"] == 0


# --- 11. fail-closed коды возврата CLI ---------------------------------


def test_cli_missing_csv_file_exit_data_error(tmp_path, capsys):
    config = base_config()   # csv_paths указывают на несуществующие файлы
    config_path = write_config(tmp_path, config)
    exit_code = cli.main(["run", "--config", str(config_path),
                          "--out-dir", str(tmp_path / "out_err")])
    assert exit_code == cli.EXIT_DATA_ERROR
    assert "DATA ERROR" in capsys.readouterr().err


def test_cli_malformed_json_config_exit_config_error(tmp_path, capsys):
    path = tmp_path / "broken.json"
    path.write_text('{"schema_version": "1.0",', encoding="utf-8")
    exit_code = cli.main(["run", "--config", str(path),
                          "--out-dir", str(tmp_path / "out_err")])
    assert exit_code == cli.EXIT_CONFIG_ERROR
    assert "CONFIG ERROR" in capsys.readouterr().err


def test_cli_schema_version_rejected_exit_config_error(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"schema_version": "9.9"}), encoding="utf-8")
    exit_code = cli.main(["run", "--config", str(path),
                          "--out-dir", str(tmp_path / "out_err")])
    assert exit_code == cli.EXIT_CONFIG_ERROR


# --- 12. честный консольный статус при отсутствии сделок ---------------


def test_cli_console_shows_not_available_not_none(tmp_path, capsys):
    """Прогон без сделок: консоль печатает явный NOT_AVAILABLE с
    причиной (ТЗ §7.1: отсутствие данных не подменяется нулём и не
    печатается как None)."""
    closes = [200.0 - 1.0 * i for i in range(12)]   # только разогрев
    write_csv(tmp_path / "sber_5m.csv", staircase_rows(closes))
    exit_code, out_dir = run_cli(tmp_path, base_config())
    assert exit_code == cli.EXIT_OK
    stdout = capsys.readouterr().out
    assert "closed trades     : 0" in stdout
    assert "net profit        : NOT_AVAILABLE (" in stdout
    assert "None" not in stdout
    summary = json.loads((out_dir / "backtest_summary.json")
                         .read_text(encoding="utf-8"))
    assert summary["financial"]["net_profit"]["status"] == "NOT_AVAILABLE"
    assert summary["financial"]["profit_factor"]["status"] == "NOT_AVAILABLE"
    assert summary["financial"]["realized_net_pnl"]["value"] == "0.00"