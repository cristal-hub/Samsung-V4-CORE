# historical_backtest/tests/test_strategy_blocks.py
# Тесты ФАЗЫ 1 (ТЗ §12.1): реальные вычислительные блоки SMA-cross —
# корректность индикаторов, разогрев, флаги пересечений, инкрементальное
# состояние (без пересчёта всей истории), детерминизм.
#
# Только stdlib; никаких wall-clock/сети.

import pytest

from strategy_runtime.blocks import BlockExecutionContext

from historical_backtest.strategy_blocks import (
    SMA_CROSS_ENTRY_EXECUTOR,
    SMA_CROSS_EXIT_EXECUTOR,
    backtest_block_catalog_mapping,
    build_backtest_specification_registry,
    register_backtest_executors,
)
from historical_backtest.errors import BacktestExecutionError

from conftest import minute


def make_context(closes_so_far, price, params, state):
    """Минимальный контекст исполнения блока (BAR_CLOSED + bar payload;
    прецедент historical_engine/tests/test_hep3_bar_range.py)."""
    from strategy_definitions.model import BlockInstance, BlockRole
    from strategy_runtime.events import make_event

    instance = BlockInstance(
        instance_id="sma_cross_entry", block_id="sma_cross_entry",
        block_version="1.0.0", role=BlockRole.ENTRY_FILTER)
    event = make_event(
        f"bar_closed-{len(closes_so_far) + 1:06d}-test", "BAR_CLOSED",
        "sber", minute(len(closes_so_far)), len(closes_so_far) + 1,
        {"bar": {"open": price, "high": price + 1.0, "low": price - 0.8,
                 "close": price, "volume": 1000.0}},
        "test_source", "run_test", 1)
    return BlockExecutionContext(
        block_instance=instance, role=BlockRole.ENTRY_FILTER,
        params=dict(params), event=event, state=dict(state))


def feed(entry_state, prices, params):
    outputs = []
    state = entry_state
    for price in prices:
        context = make_context([], price, params, state)
        result = SMA_CROSS_ENTRY_EXECUTOR.execute(context)
        state = dict(result.next_state)
        outputs.append(result.outputs)
    return outputs, state


def test_sma_values_match_manual_calculation():
    params = {"fast_period": 3, "slow_period": 5}
    prices = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0]
    outputs, _ = feed({"closes": [], "prev_fast": None,
                       "prev_slow": None}, prices, params)
    # ручной расчёт SMA3/SMA5 на шестом баре
    assert outputs[-1]["sma_fast"] == pytest.approx(
        sum(prices[-3:]) / 3)
    assert outputs[-1]["sma_slow"] == pytest.approx(
        sum(prices[-5:]) / 5)


def test_warmup_no_values_and_no_cross():
    params = {"fast_period": 3, "slow_period": 5}
    prices = [10.0 + i for i in range(4)]  # меньше slow_period
    outputs, _ = feed({"closes": [], "prev_fast": None,
                       "prev_slow": None}, prices, params)
    assert all(item["sma_fast"] is None for item in outputs)
    assert all(item["cross_up"] is None for item in outputs)


def test_cross_up_flag_on_fast_crossing_above_slow():
    params = {"fast_period": 3, "slow_period": 5}
    # падение, затем рост: пересечение вверх
    prices = ([10.0 - 0.5 * i for i in range(6)]
              + [7.5 + 1.0 * i for i in range(6)])
    outputs, _ = feed({"closes": [], "prev_fast": None,
                       "prev_slow": None}, prices, params)
    flags = [item["cross_up"] for item in outputs]
    assert True in flags
    # до пересечения — False/None, пересечение ровно один раз
    assert flags.count(True) == 1
    first_true = flags.index(True)
    assert all(flag is not True for flag in flags[:first_true])


def test_cross_up_requires_previous_below():
    params = {"fast_period": 3, "slow_period": 5}
    # только рост с самого начала: fast всегда выше slow — пересечения
    # НЕТ (prev_fast > prev_slow)
    prices = [10.0 + 1.0 * i for i in range(10)]
    outputs, _ = feed({"closes": [], "prev_fast": None,
                       "prev_slow": None}, prices, params)
    assert all(item["cross_up"] is not True for item in outputs)


def test_exit_block_cross_down_flag():
    params = {"exit_fast_period": 3, "exit_slow_period": 5}
    prices = ([10.0 + 1.0 * i for i in range(6)]
              + [15.0 - 1.0 * i for i in range(6)])
    from strategy_definitions.model import BlockInstance, BlockRole
    from strategy_runtime.events import make_event
    instance = BlockInstance(
        instance_id="sma_cross_exit", block_id="sma_cross_exit",
        block_version="1.0.0", role=BlockRole.EXIT_RULE)
    state = {"closes": [], "prev_fast": None, "prev_slow": None}
    flags = []
    for price in prices:
        event = make_event(
            f"bar_closed-{len(flags) + 1:06d}-test", "BAR_CLOSED",
            "sber", minute(len(flags)), len(flags) + 1,
            {"bar": {"open": price, "high": price + 1.0,
                     "low": price - 0.8, "close": price,
                     "volume": 1000.0}},
            "test_source", "run_test", 1)
        context = BlockExecutionContext(
            block_instance=instance, role=BlockRole.EXIT_RULE,
            params=dict(params), event=event, state=dict(state))
        result = SMA_CROSS_EXIT_EXECUTOR.execute(context)
        state = dict(result.next_state)
        flags.append(result.outputs["cross_down"])
    assert True in flags
    assert flags.count(True) == 1


def test_state_is_bounded_json_safe_and_incremental():
    """Состояние ограничено окном slow_period (O(1) на бар — ТЗ §13),
    JSON-безопасно и не мутирует вход."""
    params = {"fast_period": 3, "slow_period": 5}
    state = {"closes": [], "prev_fast": None, "prev_slow": None}
    for i in range(50):
        price = 100.0 + i
        context = make_context([], price, params, state)
        result = SMA_CROSS_ENTRY_EXECUTOR.execute(context)
        state = dict(result.next_state)
        import json
        encoded = json.dumps(state, sort_keys=True)
        decoded = json.loads(encoded)
        assert decoded["closes"] == state["closes"]
        assert len(state["closes"]) <= 5
    # инкрементальность: состояние содержит РОВНО окно последних закрытий
    assert state["closes"] == [145.0, 146.0, 147.0, 148.0, 149.0]


def test_state_not_mutated_on_execution_error():
    params = {"fast_period": 3, "slow_period": 5}
    state = {"closes": [1.0, 2.0, 3.0], "prev_fast": 2.0,
             "prev_slow": 2.0}
    # событие БЕЗ bar-payload (MARKET_DATA_UPDATE) -> ошибка блока;
    # состояние не изменяется
    from strategy_definitions.model import BlockInstance, BlockRole
    from strategy_runtime.events import make_event
    instance = BlockInstance(
        instance_id="sma_cross_entry", block_id="sma_cross_entry",
        block_version="1.0.0", role=BlockRole.ENTRY_FILTER)
    event = make_event(
        "market_data_update-000007-test", "MARKET_DATA_UPDATE", "sber",
        minute(6), 7, {"price": 100.0}, "test_source", "run_test", 1)
    context = BlockExecutionContext(
        block_instance=instance, role=BlockRole.ENTRY_FILTER,
        params=dict(params), event=event, state=dict(state))
    with pytest.raises(BacktestExecutionError):
        SMA_CROSS_ENTRY_EXECUTOR.execute(context)
    assert state["closes"] == [1.0, 2.0, 3.0]


def test_catalog_entries_registered_and_executable():
    """Каталог блоков загружается в реестр спецификаций (status
    IMPLEMENTED, fixture=False), исполнители регистрируются против
    принятого реестра."""
    registry = build_backtest_specification_registry()
    from block_registry.registry import BlockRegistry
    assert isinstance(registry, BlockRegistry)
    registration = registry.require("sma_cross_entry", "1.0.0")
    assert registration.status.value == "IMPLEMENTED"
    assert registration.fixture is False
    assert registration.stateful is True
    executive = register_backtest_executors(
        __import__("strategy_runtime",
                   fromlist=["ExecutiveBlockRegistry"])
        .ExecutiveBlockRegistry(), registry)
    assert executive.require("sma_cross_entry", "1.0.0") is not None
    assert executive.require("sma_cross_exit", "1.0.0") is not None


def test_catalog_document_is_deterministic():
    first = backtest_block_catalog_mapping()
    second = backtest_block_catalog_mapping()
    from validators.canonical import canonical_sha256
    assert canonical_sha256(first) == canonical_sha256(second)
