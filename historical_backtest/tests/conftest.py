# historical_backtest/tests/conftest.py
# Тестовая инфраструктура пакета historical_backtest.
#
# ПРАВИЛА (ТЗ §12): тесты проверяют ИМЕННО торговую функциональность
# (вычисление сигналов, исполнение, позиции, SL/TS/BE/TP, комиссии,
# журналы, отчёты) на синтетических наборах с заранее известным
# результатом. Только stdlib; никакого wall-clock/сети/брокера.
#
# САМОБОРОТ ЗАВИСИМОСТЕЙ: как и в других пакетах репозитория — поиск
# корней принятых баз по предкам каталога + вставка в sys.path.

import json
import os
import sys

import pytest

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))          # tests
_PKG_ROOT = os.path.dirname(_PKG_DIR)                          # historical_backtest
_REPO_ROOT = os.path.dirname(_PKG_ROOT)

for _path in (_REPO_ROOT,):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import historical_backtest  # noqa: E402  (bootstrap H2/H3 bases)

from historical_engine.data_source import (  # noqa: E402
    HistoricalDataSource,
    InstrumentFileSpec,
)

from historical_backtest.config import parse_config  # noqa: E402
from historical_backtest.runner import BacktestRunner  # noqa: E402

CSV_HEADER = "time,open,high,low,close,volume"
BASE_TIMESTAMP = "2026-03-02T10:00:00Z"


def minute(index: int) -> str:
    """Детерминированная 5-минутная UTC-сетка (прецедент
    historical_engine/tests/conftest.py)."""
    total = index * 5
    hour = 10 + total // 60
    return f"2026-03-02T{hour:02d}:{total % 60:02d}:00Z"


def bar_row(index: int, open_price: float, close_price: float,
            high: float | None = None, low: float | None = None,
            volume: float = 1000.0) -> str:
    """Строка CSV одного бара с корректной OHLC-геометрией."""
    high = max(open_price, close_price) + 1.0 if high is None else high
    low = min(open_price, close_price) - 0.8 if low is None else low
    return (f"{minute(index)},{open_price:.5f},{high:.5f},{low:.5f},"
            f"{close_price:.5f},{volume:.2f}")


def write_csv(path, rows, header: str = CSV_HEADER) -> None:
    path = str(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join([header] + list(rows)) + "\n")


def write_dataset_files(tmp_path, per_instrument_rows):
    """Запись CSV-файлов набора; возвращает {ticker: path}."""
    paths = {}
    for ticker in sorted(per_instrument_rows):
        csv_path = tmp_path / f"{ticker.lower()}_5m.csv"
        write_csv(csv_path, per_instrument_rows[ticker])
        paths[ticker] = csv_path
    return paths


def build_dataset(tmp_path, per_instrument_rows):
    """Загрузка набора принятым HistoricalDataSource (валидация
    качества + SHA-256)."""
    paths = write_dataset_files(tmp_path, per_instrument_rows)
    specs = [InstrumentFileSpec(
        figi=FIGI_BY_TICKER[ticker], ticker=ticker,
        csv_path=paths[ticker]) for ticker in sorted(paths)]
    return HistoricalDataSource().load(specs, declared_interval="5m")


FIGI_BY_TICKER = {
    "SBER": "BBG000000001",
    "GAZP": "BBG000000002",
}


def base_config(**overrides):
    """Валидированная конфигурация прогона с переопределениями."""
    config = {
        "schema_version": "1.0",
        "run_id": "test_sma_cross",
        "strategy": {
            "strategy_id": "sma_cross",
            "strategy_version": "1.0.0",
            "profile_id": "default",
            "parameters": {"sma_fast": 5, "sma_slow": 10},
        },
        "instruments": [{
            "instrument_id": "sber",
            "figi": FIGI_BY_TICKER["SBER"],
            "ticker": "SBER",
            "lot_size": 10,
            "tick_size": 0.01,
            "price_precision": 2,
            "currency": "RUB",
            "direction": "LONG",
            "quantity": 100,
        }],
        "data": {"csv_paths": {"SBER": "__SET_BY_TEST__"},
                 "interval": "5m", "start": None, "end": None},
        "account": {"currency": "RUB", "initial_capital": 100000.0,
                    "position_size_mode": "FIXED_QUANTITY",
                    "quantity": None},
        "risk": {
            "stop_loss": {"enabled": False},
            "trailing_stop": {"enabled": False},
            "breakeven": {"enabled": False},
            "take_profit": {"enabled": False},
        },
        "costs": {"commission_buy_pct": 0.05,
                  "commission_sell_pct": 0.05,
                  "slippage_buy_pct": 0.02,
                  "slippage_sell_pct": 0.02},
        "execution": {
            "signal_execution": "NEXT_BAR_OPEN",
            "intrabar_collision_policy": "CONSERVATIVE_STOP_FIRST",
            "end_of_data_policy": "MARK_TO_MARKET",
        },
    }
    for key, value in overrides.items():
        if key == "risk_blocks":
            for block, block_value in value.items():
                config["risk"][block] = block_value
        elif key == "instruments":
            config["instruments"] = value
            config["data"]["csv_paths"] = {
                item["ticker"]: "__SET_BY_TEST__" for item in value}
        elif key == "initial_capital":
            config["account"]["initial_capital"] = value
        elif key == "execution":
            config["execution"] = value
        else:
            config[key] = value
    return config


def csv_paths_config(config, csv_paths):
    config["data"]["csv_paths"] = dict(csv_paths)
    return config


def run_config(config, tmp_path, per_instrument_rows):
    """Запись CSV -> реальные пути в конфигурацию -> загрузка набора ->
    полный прогон конфигурации."""
    paths = write_dataset_files(tmp_path, per_instrument_rows)
    config = dict(config)
    config["data"] = dict(config["data"])
    config["data"]["csv_paths"] = {ticker: str(path)
                                   for ticker, path in paths.items()}
    dataset = HistoricalDataSource().load(
        [InstrumentFileSpec(
            figi=FIGI_BY_TICKER[ticker], ticker=ticker,
            csv_path=paths[ticker]) for ticker in sorted(paths)],
        declared_interval="5m")
    runner = BacktestRunner(config=parse_config(config), dataset=dataset)
    outcome = runner.run()
    return runner, outcome, dataset


def known_series_rows():
    """Детерминированный ряд с РОВНО известным результатом
    (рассчитан заранее; SMA 5/10, o=prev close, шаги зафиксированы):
      * cross_up на баре 15 (закрытие 129.8);
      * вход: OPEN бара 16 = 129.80 -> exec 129.83 (slip 0.02%, prec 2);
      * cross_down на баре 47 (закрытие 140.2);
      * выход: OPEN бара 48 = 140.20 -> exec 140.17;
      * gross = 1034.00; комиссии 6.4915 + 7.0085; net = 1020.50.
    """
    closes = [130.0 - 0.2 * i for i in range(12)]      # бары 0..11
    x = closes[-1]
    for _ in range(32):                                # бары 12..43
        x = x + 0.5
        closes.append(x)
    for _ in range(36):                                # бары 44..79
        x = x - 0.9
        closes.append(x)
    rows = []
    prev_close = 130.4
    for index, close_price in enumerate(closes):
        open_price = prev_close
        rows.append(bar_row(index, open_price, close_price))
        prev_close = close_price
    return rows, closes


@pytest.fixture
def sma_env(tmp_path):
    """Готовая среда прогона на известном ряде."""
    rows, closes = known_series_rows()
    return {"tmp_path": tmp_path, "rows": rows, "closes": closes}


@pytest.fixture
def sample_dataset(tmp_path):
    rows, _ = known_series_rows()
    return build_dataset(tmp_path, {"SBER": rows})


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)
