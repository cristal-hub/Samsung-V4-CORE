# historical_backtest/tests/test_config.py
# Тесты ФАЗЫ 6 (ТЗ §8 + Gate 7): конфигурация выбирает стратегию и
# параметры без редактирования Python-кода; отсутствующее обязательное
# значение вызывает понятную ошибку; хеш конфигурации детерминирован.
#
# Только stdlib.

import pytest

from historical_backtest.config import parse_config
from historical_backtest.errors import BacktestConfigError

from conftest import base_config


def test_valid_config_parses_and_hashes_deterministically():
    first = parse_config(base_config())
    second = parse_config(base_config())
    assert first.config_sha256 == second.config_sha256
    assert len(first.config_sha256) == 64
    assert first.sma_fast == 5 and first.sma_slow == 10
    assert first.instruments[0].quantity == 100
    assert first.costs.commission_buy_pct == 0.05
    assert first.costs.slippage_buy_pct == 0.02


def test_parameter_change_changes_config_hash():
    """Параметры меняются БЕЗ редактирования Python-кода (Gate 7);
    изменение параметра -> новая идентичность (хеш)."""
    first = parse_config(base_config())
    modified = base_config()
    modified["strategy"]["parameters"] = {"sma_fast": 8, "sma_slow": 21}
    second = parse_config(modified)
    assert second.sma_fast == 8 and second.sma_slow == 21
    assert first.config_sha256 != second.config_sha256


@pytest.mark.parametrize("mutation,fragment", [
    (lambda c: c.pop("account"), "account"),
    (lambda c: c["account"].pop("initial_capital"), "initial_capital"),
    (lambda c: c["strategy"].pop("parameters"), "strategy"),
    (lambda c: c["instruments"].pop(), "instruments"),
    (lambda c: c["instruments"][0].pop("quantity"), "quantity"),
    (lambda c: c["instruments"][0].__setitem__("quantity", 33),
     "кратно lot_size"),
    (lambda c: c["instruments"][0].__setitem__("figi", "bad_figi"),
     "FIGI"),
    (lambda c: c["instruments"][0].__setitem__("direction", "SIDEWAYS"),
     "direction"),
    (lambda c: c["strategy"]["parameters"].__setitem__("sma_fast", 30),
     "меньше sma_slow"),
    (lambda c: c["strategy"].__setitem__("strategy_id", "macd_deck"),
     "не поддерживается"),
    (lambda c: c["costs"].__setitem__("commission_buy_pct", -1.0),
     "commission_buy_pct"),
    (lambda c: c["risk"]["stop_loss"].__setitem__("enabled", True),
     "stop_loss"),
    (lambda c: c["execution"].__setitem__("signal_execution", "TAKER"),
     "signal_execution"),
    (lambda c: c["execution"].__setitem__("end_of_data_policy", "CLOSE_ALL"),
     "end_of_data_policy"),
    (lambda c: c["instruments"][0].__setitem__("lot_size", 0),
     "lot_size"),
    (lambda c: c["data"].__setitem__("interval", "1m"), "5m"),
    (lambda c: c["data"]["csv_paths"].__setitem__("LKOH", "x.csv"),
     "csv_paths"),
    (lambda c: c.__setitem__("schema_version", "9.9"), "schema_version"),
])
def test_invalid_configs_fail_with_clear_error(mutation, fragment):
    """Отсутствующее/некорректное обязательное значение -> понятная
    ошибка, а не молчаливый дефолт (ТЗ §8.2)."""
    config = base_config()
    mutation(config)
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert fragment.lower() in str(error.value).lower() or fragment \
        in str(error.value)


def test_unknown_top_level_fields_rejected():
    config = base_config()
    config["optimizer"] = {"enabled": True}
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "optimizer" in str(error.value)


def test_default_costs_are_owner_rates():
    """Ставки владельца по умолчанию (ТЗ §9): 0.05/0.05/0.02/0.02."""
    config = base_config()
    del config["costs"]["commission_sell_pct"]
    del config["costs"]["slippage_sell_pct"]
    parsed = parse_config(config)
    assert parsed.costs.commission_sell_pct == 0.05
    assert parsed.costs.slippage_sell_pct == 0.02
    assert parsed.costs.commission_buy_pct == 0.05
    assert parsed.costs.slippage_buy_pct == 0.02


def test_short_config_supported(tmp_path):
    """SHORT-направление задаётся конфигурацией явно."""
    config = base_config()
    config["instruments"][0]["direction"] = "SHORT"
    parsed = parse_config(config)
    assert parsed.instruments[0].direction == "SHORT"


def test_range_filter_dates_validated():
    config = base_config()
    config["data"]["start"] = "2026-03-10"
    config["data"]["end"] = "2026-03-01"
    with pytest.raises(BacktestConfigError):
        parse_config(config)
    ok = base_config()
    ok["data"]["start"] = "2026-03-01"
    ok["data"]["end"] = "2026-03-31"
    parse_config(ok)
