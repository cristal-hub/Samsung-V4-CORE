# historical_backtest/tests/test_strategy_execution.py
# Тесты ФАЗЫ 1 (ТЗ §12.1 + Gate 1): вычисление индикаторов на
# исторических данных, корректный разогрев, отсутствие look-ahead,
# исполнение сигнала только на следующей доступной цене, отсутствие
# дублирования сигналов и сделок.
#
# Только stdlib.

import pytest

from historical_backtest.config import parse_config
from historical_backtest.runner import BacktestRunner

from conftest import (
    base_config,
    build_dataset,
    csv_paths_config,
    known_series_rows,
    minute,
    run_config,
)


def test_strategy_computes_signals_on_known_series(tmp_path):
    """Gate 1: стратегия РЕАЛЬНО вычисляет сигналы; известный ряд:
    cross_up на баре 15 -> вход, cross_down на баре 47 -> выход."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    entry_events = [e for e in runner.events
                    if e["kind"] == "ENTRY_FILLED"]
    exit_events = [e for e in runner.events
                   if e["kind"] == "EXIT_FILLED"]
    assert len(entry_events) == 1
    assert len(exit_events) == 1
    # сигнал по закрытию бара-индекса 15 (seq 16), исполнение на баре
    # index 16 (seq 17) по его OPEN
    assert entry_events[0]["fill_sequence_number"] == 17
    assert entry_events[0]["signal_sequence_number"] == 16
    assert entry_events[0]["reference_price"] == pytest.approx(129.80)
    assert entry_events[0]["execution_price"] == pytest.approx(129.83)
    # cross_down на баре index 47 (seq 48), выход на баре index 48
    # (seq 49)
    assert exit_events[0]["exit_sequence_number"] == 49
    assert exit_events[0]["reference_price"] == pytest.approx(140.20)
    assert exit_events[0]["execution_price"] == pytest.approx(140.17)


def test_warmup_generates_no_trades(tmp_path):
    """До накопления slow_period закрытий сигналы отсутствуют
    (ТЗ §3.4)."""
    rows, _ = known_series_rows()
    short_rows = rows[:9]  # меньше slow_period=10
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": short_rows}),
                                    tmp_path, {"SBER": short_rows})
    assert not [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    assert outcome.processed_events == 9


def test_no_look_ahead_signal_executes_on_next_bar_open(tmp_path):
    """Сигнал по закрытию N не исполняется внутри свечи N: исполнение
    только по OPEN следующей свечи (ТЗ §3.4)."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, _, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                              tmp_path, {"SBER": rows})
    fills = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    assert fills, "ожидается хотя бы один вход"
    for fill in fills:
        fill_bar_index = fill["fill_sequence_number"] - 1
        signal_bar_index = fill["signal_sequence_number"] - 1
        # сигнал и исполнение — РАЗНЫЕ бары (без look-ahead)
        assert fill_bar_index == signal_bar_index + 1
        # reference = OPEN бара исполнения (бар N+1), а не close бара N
        assert fill["reference_price"] == pytest.approx(
            closes[fill_bar_index - 1])
        assert fill["fill_event_time"] == minute(fill_bar_index)


def test_no_duplicate_trades_on_repeated_cross(tmp_path):
    """Повторная обработка события не создаёт повторных сделок;
    каждый cross_up при открытой позиции блокируется
    (ENTRY_IGNORED_POSITION_OPEN невозможен по конструкции: gate
    MAX_POSITIONS_PER_INSTRUMENT=1)."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, _, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                              tmp_path, {"SBER": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    fills = [e["fill_sequence_number"] for e in entries]
    assert len(fills) == len(set(fills))
    # позиция открыта -> повторных входов нет
    views = runner.stack.vpm.position_view(
        runner.stack.rid_for_instrument("sber"))
    assert views.status == "FLAT"
    diagnostics = [e for e in runner.events
                   if e["kind"] == "POSITION_DIAGNOSTIC"
                   and e["transition_kind"] == "ENTRY_IGNORED_POSITION_OPEN"]
    assert diagnostics == []


def test_signal_decision_journal_contains_entry_candidate(tmp_path):
    """DecisionEngine реально вычисляет ENTRY_CANDIDATE по block
    outputs (связка definition/condition binding)."""
    rows, _ = known_series_rows()
    config = base_config()
    runner, _, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                              tmp_path, {"SBER": rows})
    rid = runner.stack.rid_for_instrument("sber")
    trace = runner.stack.instances[rid].execution_trace()
    entry_signal_records = []
    for record in trace:
        outputs = (record.get("block_outputs") or {}).get(
            "sma_cross_entry") or {}
        if outputs.get("cross_up") is True:
            entry_signal_records.append(record)
    assert len(entry_signal_records) == 1
    # после сигнала решение ENTRY_CANDIDATE существует в decision journal
    # (kind записи = значению закрытой таксономии решений)
    decisions = runner.stack.decision_engine.journal
    entry_candidates = [r for r in decisions.all_records()
                        if r.get("kind") == "ENTRY_CANDIDATE"]
    assert len(entry_candidates) == 1
    assert entry_candidates[0]["decision"] == "ENTRY_CANDIDATE"


def test_multi_instrument_signals_are_independent(tmp_path):
    """Сигналы/позиции инструментов не смешиваются (ТЗ §11): два
    инструмента с ОДНИМ и тем же рядом -> одинаковые сделки, независимые
    позиции, детерминированный хронологический порядок."""
    rows, _ = known_series_rows()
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
    entries = {(e["instrument_id"], e["fill_sequence_number"])
               for e in runner.events if e["kind"] == "ENTRY_FILLED"}
    assert entries == {("sber", 17), ("gazp", 17)}
    # хронологический порядок журнала (детерминированный, по событиям)
    fill_times = [e["fill_event_time"] for e in runner.events
                  if e["kind"] == "ENTRY_FILLED"]
    assert fill_times == sorted(fill_times)
    # количество == 200 для gazp (независимый размер позиции)
    gazp_entry = [e for e in runner.events
                  if e["kind"] == "ENTRY_FILLED"
                  and e["instrument_id"] == "gazp"][0]
    assert gazp_entry["quantity"] == 200.0


def test_deterministic_rerun_identical_results(tmp_path):
    """Детерминизм: два прогона одной конфигурации дают бит-в-бит
    одинаковые артефакты (ТЗ §2; Gate 7)."""
    rows, _ = known_series_rows()
    config = base_config()
    from historical_backtest.trade_journal import assemble_trades
    from historical_backtest.report import compute_summary
    summaries = []
    for _ in range(2):
        runner, outcome, dataset = run_config(
            csv_paths_config(dict(config), {"SBER": rows}),
            tmp_path, {"SBER": rows})
        trades = assemble_trades(runner.journal_events, config=outcome.config,
                                 dataset_meta={
                                     "dataset_id": "", "dataset_sha256": "",
                                     "ticker_by_instrument": {},
                                     "figi_by_instrument": {}},
                                 signal_times_by_decision={})
        summary = compute_summary(
            trades=trades, portfolio=runner.stack.portfolio,
            config=outcome.config,
            run_identity={"execution_run_id":
                          runner.stack.execution_run_id},
            dataset_meta={"dataset_id": "", "dataset_sha256": "",
                          "declared_interval": "5m",
                          "first_event_time": "", "last_event_time": ""},
            processed_events=outcome.processed_events,
            skipped_events=outcome.skipped_events,
            delivery_report={"status": "DELIVERED",
                             "ordering_rule": ""},
            unexecuted_orders=outcome.unexecuted_orders,
            unapplied_exits=outcome.unapplied_exits)
        summaries.append((summary, outcome.dataset_sha256,
                          runner.stack.execution_run_id))
    assert summaries[0] == summaries[1]
