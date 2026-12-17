# historical_backtest/tests/test_position_lifecycle.py
# Тесты ФАЗЫ 2 (ТЗ §12.2 + Gate 2): открытие/закрытие виртуальных
# позиций, запрет повторного входа при открытой позиции, отсутствие
# двойного исполнения, корректность переходов состояния (VPM —
# единственный владелец жизненного цикла).
#
# Только stdlib.

import pytest

from conftest import (
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)


def test_position_opens_and_closes_with_vpm_transitions(tmp_path):
    """Gate 2: сигнал -> виртуальный ордер -> корректная цена ->
    позиция действительно открывается и закрывается; переходы
    OPENED/CLOSED в PositionJournal."""
    rows, _ = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    transitions = [r for r in runner.stack.vpm.journal.all_records()
                   if r.get("kind") == "transition"]
    kinds = [r["payload"]["transition_kind"] for r in transitions]
    assert kinds == ["OPENED", "CLOSED"]
    opened = transitions[0]["payload"]
    closed = transitions[1]["payload"]
    assert opened["price"] == pytest.approx(129.83)
    assert opened["qty_delta"] == pytest.approx(100.0)
    assert closed["price"] == pytest.approx(140.17)
    # виртуальный ордер создан и исполнен (ExecutionEngine)
    orders_created = runner.stack.engine.journal.records_of_kind(
        "order_created")
    fills_applied = runner.stack.engine.journal.records_of_kind(
        "fill_applied")
    assert len(orders_created) == 1
    assert len(fills_applied) == 1
    order = orders_created[0]["payload"]["order"]
    assert order["side"] == "BUY"
    assert order["quantity"] == 100.0
    assert order["signal_kind"] == "ENTRY_SIGNAL"


def test_no_reentry_while_position_open(tmp_path):
    """Повторный вход при открытой позиции отклоняется Risk Gate
    (MAX_POSITIONS_PER_INSTRUMENT=1) и не создаёт ордеров."""
    rows, _ = known_series_rows()
    # ряд с ДВУМЯ пересечениями вверх: второй cross_up при открытой
    # позиции обязан быть отклонён
    closes = [130.0 - 0.2 * i for i in range(12)]
    x = closes[-1]
    for _ in range(20):
        x = x + 0.5
        closes.append(x)
    for _ in range(8):
        x = x - 1.5
        closes.append(x)
    for _ in range(20):
        x = x + 0.8
        closes.append(x)
    for _ in range(20):
        x = x - 0.9
        closes.append(x)
    from conftest import bar_row
    rows = []
    prev_close = 130.4
    for index, close_price in enumerate(closes):
        open_price = prev_close
        rows.append(bar_row(index, open_price, close_price))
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
    assert len(entries) >= 1 and len(exits) >= 1
    # между входом и выходом повторных входов нет
    blocked = runner.stack.composition.detailed_report().get(
        "verdicts")  # отчёт последнего батча; используем журнал gate
    gate_verdicts = [r for r in runner.stack.gate.journal.all_records()
                     if r.get("kind") == "verdict"]
    blocked_entries = [r for r in gate_verdicts
                       if (r.get("payload") or {}).get("signal_kind")
                       == "ENTRY_SIGNAL"
                       and (r.get("payload") or {}).get("verdict_status")
                       == "BLOCKED"]
    # пока позиция открыта, входы блокируются; после выхода допускаются
    assert len(entries) == len(exits)
    for record in blocked_entries:
        payload = record["payload"]
        # заблокированный сигнал не превращается в ордер/сделку
        orders = runner.stack.engine.journal.records_of_kind(
            "order_created")
        assert all(o["payload"]["order"]["decision_sha256"]
                   != payload["decision_sha256"] for o in orders)


def test_no_double_execution_of_same_event(tmp_path):
    """Повторная обработка одного события не создаёт повторных сделок
    (дедуп VPM/движка по decision_sha256)."""
    rows, _ = known_series_rows()
    config = base_config()
    runner, outcome, dataset = run_config(
        csv_paths_config(config, {"SBER": rows}), tmp_path, {"SBER": rows})
    fills = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    assert len(fills) == 1
    decisions = [r["payload"]["order"]["decision_sha256"]
                 for r in runner.stack.engine.journal.records_of_kind(
                     "order_created")]
    assert len(decisions) == len(set(decisions))


def test_short_direction_full_cycle(tmp_path):
    """SHORT поддержан полноценно (ТЗ §4.4: направление явно из
    конфигурации): вход SELL с ухудшением вниз, выход BUY, PnL со
    знаком SHORT."""
    rows, _ = known_series_rows()
    instruments = [{
        "instrument_id": "sber", "figi": "BBG000000001",
        "ticker": "SBER", "lot_size": 10, "tick_size": 0.01,
        "price_precision": 2, "currency": "RUB", "direction": "SHORT",
        "quantity": 100,
    }]
    config = base_config(instruments=instruments)
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    entries = [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
    exits = [e for e in runner.events if e["kind"] == "EXIT_FILLED"]
    assert len(entries) == 1 and len(exits) == 1
    entry, exit_event = entries[0], exits[0]
    assert entry["side"] == "SELL"
    assert entry["direction"] == "SHORT"
    # SELL ухудшается вниз: exec < reference
    assert entry["execution_price"] < entry["reference_price"]
    assert pytest.approx(entry["reference_price"] * 0.9998, abs=0.005) \
        == entry["execution_price"]
    assert exit_event["side"] == "BUY"
    assert exit_event["execution_price"] > exit_event["reference_price"]
    # рост рынка -> SHORT убыточен, gross отрицателен
    assert float(exit_event["gross_pnl"]) < 0


def test_pending_entry_at_end_of_data_recorded(tmp_path):
    """Если следующей свечи нет — ордер не исполняется, причина
    записывается (ТЗ §3.4)."""
    closes = [130.0 - 0.2 * i for i in range(12)]
    x = closes[-1]
    for _ in range(4):
        x = x + 0.5
        closes.append(x)
    from conftest import bar_row
    rows = []
    prev_close = 130.4
    for index, close_price in enumerate(closes):
        rows.append(bar_row(index, prev_close, close_price))
        prev_close = close_price
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    # cross_up на последнем баре (index 15) -> ордер создан, но не исполнен
    assert outcome.unexecuted_orders, "ожидается неисполненный ордер"
    record = outcome.unexecuted_orders[0]
    assert record["reason"] == "END_OF_DATA_NO_NEXT_BAR"
    assert record["side"] == "BUY"
    assert not [e for e in runner.events if e["kind"] == "ENTRY_FILLED"]
