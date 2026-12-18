# historical_backtest/cli.py
# ЕДИНСТВЕННЫЙ ПОНЯТНЫЙ СПОСОБ ЗАПУСКА (ТЗ §0.1/§8.3):
#   py -3.11 -m historical_backtest run --config configs/backtest/sma_cross.json
#
# Шаги: загрузка и валидация конфигурации -> загрузка и проверка
# качества исторического набора (HistoricalDataSource; SHA-256; любые
# дефекты -> понятная ошибка, запуск прекращается) -> детерминированный
# прогон (BacktestRunner) -> журнал сделок -> финансовый отчёт ->
# запись артефактов в каталог отчётов.
#
# Никакой оптимизации параметров, никакого перебора стратегий: ОДИН
# прогон одной зафиксированной конфигурации (ТЗ §8.3/§13).
#
# БЕЗОПАСНОСТЬ: только stdlib; только локальные файлы; исходные CSV не
# изменяются (только чтение); никаких сетевых/брокерских вызовов.

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Mapping, Optional, Sequence

from historical_engine.data_source import (
    HistoricalDataSource,
    InstrumentFileSpec,
)

from historical_backtest.config import load_config_file
from historical_backtest.errors import (
    BacktestConfigError,
    BacktestDataError,
    BacktestError,
    BacktestExecutionError,
)
from historical_backtest.report import (
    NOT_AVAILABLE,
    compute_summary,
    write_equity_curve,
    write_summary_json,
    write_summary_markdown,
)
from historical_backtest.runner import BacktestRunner
from historical_backtest.trade_journal import (
    assemble_trades,
    TradeJournalWriter,
)

EXIT_OK = 0
EXIT_CONFIG_ERROR = 2
EXIT_DATA_ERROR = 3
EXIT_EXECUTION_ERROR = 4
EXIT_ERROR = 5


def console_metric(metric) -> str:
    """Честная строка показателя для консоли (ТЗ §7.1: отсутствие
    данных НИКОГДА не подменяется нулём и не печатается как None):
    значение или явный NOT_AVAILABLE с причиной."""
    if isinstance(metric, Mapping) and \
            metric.get("status") == NOT_AVAILABLE:
        return f"{NOT_AVAILABLE} ({metric.get('reason', '')})"
    if isinstance(metric, Mapping):
        return str(metric.get("value"))
    return str(metric)


def load_dataset(config):
    """Загрузка исторического набора принятым HistoricalDataSource:
    проверки качества, хеширование, fail-closed на любом дефекте
    (ТЗ §3.3: не исправлять и не сортировать исходные данные)."""
    source = HistoricalDataSource()
    specs = []
    for item in config.instruments:
        csv_path = config.csv_paths.get(item.ticker)
        specs.append(InstrumentFileSpec(
            figi=item.figi, ticker=item.ticker,
            csv_path=Path(csv_path)))
    try:
        return source.load(specs, declared_interval=config.interval)
    except Exception as error:
        raise BacktestDataError(
            f"исторический набор не прошёл загрузку/проверку: "
            f"{type(error).__name__}: {error}",
            reason_code=getattr(error, "reason_code", "dataset_rejected")
        ) from error


def build_signal_times(runner) -> "dict[str, str]":
    """decision_sha256 -> время сигнального события (для
    entry_signal_time в журнале сделок; из журнала ордеров
    ExecutionEngine, без wall-clock)."""
    times: "dict[str, str]" = {}
    for record in runner.stack.engine.journal.records_of_kind(
            "order_created"):
        order = (record.get("payload") or {}).get("order") or {}
        decision_sha256 = order.get("decision_sha256")
        binding = order.get("created_event_binding") or {}
        signal_event_id = binding.get("event_id")
        if decision_sha256 is None or signal_event_id is None:
            continue
        event = runner._event_by_id.get(signal_event_id)
        if event is not None:
            times[decision_sha256] = event["event_time"]
    return times


def run_backtest(*, config_path: str, out_dir: Optional[str]) -> int:
    config = load_config_file(config_path)
    dataset = load_dataset(config)
    runner = BacktestRunner(config=config, dataset=dataset)
    outcome = runner.run()

    if out_dir:
        output_dir = Path(out_dir)
    else:
        output_dir = Path("reports") / "backtest" / config.run_id
    writer = TradeJournalWriter(output_dir)

    ticker_by_instrument = {item.instrument_id: item.ticker
                            for item in config.instruments}
    figi_by_instrument = {item.instrument_id: item.figi
                          for item in config.instruments}
    dataset_meta = {
        "dataset_id": dataset.manifest.dataset_sha256,
        "dataset_sha256": dataset.manifest.dataset_sha256,
        "declared_interval": dataset.manifest.declared_interval,
        "first_event_time": dataset.manifest.first_event_time,
        "last_event_time": dataset.manifest.last_event_time,
        "ticker_by_instrument": ticker_by_instrument,
        "figi_by_instrument": figi_by_instrument,
    }
    trades = assemble_trades(
        runner.journal_events, config=config, dataset_meta=dataset_meta,
        signal_times_by_decision=build_signal_times(runner))
    writer.write_trades(trades)
    writer.write_execution_events(runner.journal_events)
    writer.write_run_meta(
        config=config, dataset_meta=dataset_meta,
        run_identity={"execution_run_id":
                      runner.stack.execution_run_id})

    equity_path = write_equity_curve(
        output_dir / "equity_curve.csv",
        runner.stack.portfolio.equity_curve)
    summary = compute_summary(
        trades=trades, portfolio=runner.stack.portfolio,
        config=config,
        run_identity={"execution_run_id": runner.stack.execution_run_id},
        dataset_meta=dataset_meta,
        processed_events=outcome.processed_events,
        skipped_events=outcome.skipped_events,
        delivery_report={
            "status": outcome.delivery_report.status,
            "ordering_rule": outcome.delivery_report.ordering_rule,
        },
        unexecuted_orders=outcome.unexecuted_orders,
        unapplied_exits=outcome.unapplied_exits)
    json_path = write_summary_json(output_dir / "backtest_summary.json",
                                   summary)
    md_path = write_summary_markdown(output_dir / "backtest_summary.md",
                                     summary, trades)

    financial = summary["financial"]
    print("=== BACKTEST RUN COMPLETE ===")
    print(f"run_id            : {config.run_id}")
    print(f"execution_run_id  : {runner.stack.execution_run_id}")
    print(f"config_sha256     : {config.config_sha256}")
    print(f"dataset_sha256    : {dataset.manifest.dataset_sha256}")
    print(f"processed events  : {outcome.processed_events} "
          f"(skipped by range filter: {outcome.skipped_events})")
    print(f"closed trades     : {len(trades)}")
    print(f"net profit        : {console_metric(financial['net_profit'])}")
    print(f"total equity      : {console_metric(financial['total_equity'])}")
    print(f"open positions    : "
          f"{financial['open_positions_at_end']['value']}")
    print("artifacts:")
    for path in (output_dir / "trades.csv",
                 output_dir / "trades.jsonl",
                 output_dir / "execution_events.jsonl",
                 output_dir / "equity_curve.csv",
                 json_path, md_path,
                 output_dir / "backtest_run_meta.json"):
        print(f"  {path}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m historical_backtest",
        description=(
            "SAMSUNG-V4-CORE historical backtester (READ ONLY DATA / "
            "RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / "
            "NO REAL MONEY). Один прогон одной зафиксированной "
            "конфигурации на исторических 5m-данных."))
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser(
        "run", help="выполнить прогон по JSON-конфигурации")
    run_parser.add_argument(
        "--config", required=True,
        help="путь к JSON-конфигурации прогона "
             "(например configs/backtest/sma_cross.json)")
    run_parser.add_argument(
        "--out-dir", default=None,
        help="каталог артефактов (по умолчанию "
             "reports/backtest/<run_id>; создаётся при необходимости)")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "run":
        try:
            return run_backtest(config_path=args.config,
                                out_dir=args.out_dir)
        except BacktestConfigError as error:
            print(f"CONFIG ERROR: {error}", file=sys.stderr)
            return EXIT_CONFIG_ERROR
        except BacktestDataError as error:
            print(f"DATA ERROR: {error}", file=sys.stderr)
            return EXIT_DATA_ERROR
        except BacktestExecutionError as error:
            print(f"EXECUTION ERROR: {error}", file=sys.stderr)
            return EXIT_EXECUTION_ERROR
        except BacktestError as error:
            print(f"BACKTEST ERROR: {error}", file=sys.stderr)
            return EXIT_ERROR
    parser.error(f"неизвестная команда {args.command!r}")
    return EXIT_ERROR


__all__ = ["main", "build_parser", "run_backtest", "load_dataset",
           "console_metric"]
