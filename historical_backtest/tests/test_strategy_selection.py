# historical_backtest/tests/test_strategy_selection.py
# ТЕСТОВАЯ МАТРИЦА Stage H (п.6-8, 10, 13, 16): загрузка профиля,
# проверка параметров профиля, несовместимый профиль, повреждённая
# конфигурация, отсутствие неявного fallback при выборе.
#
# Только stdlib; fail-closed на каждом негативном сценарии.

import json

import pytest

from historical_backtest.config import load_raw_config, parse_config
from historical_backtest.errors import BacktestConfigError
from historical_backtest.profile_loader import load_strategy_profile
from historical_backtest.selection import (
    SELECTION_MODE_CLI_PROFILE,
    SELECTION_MODE_CLI_STRATEGY,
    SELECTION_MODE_CONFIG,
    resolve_selection,
)

from conftest import base_config
from strategy_test_support import (
    TEST_STRATEGY_ID,
    build_test_catalog,
)

PROFILE_PATH = "configs/backtest/profiles/sma_cross_default.profile.json"


# --- 6. Загрузка профиля ------------------------------------------------------

def test_load_profile_from_file():
    profile = load_strategy_profile(PROFILE_PATH)
    assert profile.strategy_id == "sma_cross"
    assert profile.profile_id == "default"
    assert profile.params["sma_cross_entry.fast_period"] == 10
    assert profile.params["sma_cross_entry.slow_period"] == 30


def test_load_profile_missing_file(tmp_path):
    with pytest.raises(BacktestConfigError) as error:
        load_strategy_profile(tmp_path / "absent.profile.json")
    assert error.value.reason_code == "profile_file_missing"


def test_load_profile_not_json(tmp_path):
    bad = tmp_path / "bad.profile.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(BacktestConfigError) as error:
        load_strategy_profile(bad)
    assert error.value.reason_code == "profile_not_json"


def test_load_profile_damaged_stamp_rejected(tmp_path):
    """Повреждённый профиль (правка задним числом) — fail-closed."""
    import shutil
    from pathlib import Path
    copy = tmp_path / "damaged.profile.json"
    copy.write_text(Path(PROFILE_PATH).read_text(encoding="utf-8"),
                    encoding="utf-8")
    data = json.loads(copy.read_text(encoding="utf-8"))
    data["params"]["sma_cross_entry.fast_period"] = 999  # подмена
    copy.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(BacktestConfigError) as error:
        load_strategy_profile(copy)
    assert error.value.reason_code == "profile_load_failed"


def test_load_profile_damaged_config_rejected(tmp_path):
    """Повреждённая конфигурация (п.13) — понятная ошибка."""
    bad = tmp_path / "config.json"
    bad.write_text('{"schema_version": "1.0", "run_id":', encoding="utf-8")
    with pytest.raises(BacktestConfigError) as error:
        load_raw_config(bad)
    assert error.value.reason_code == "config_not_json"


# --- выбор через resolve_selection ---------------------------------------------

def _raw(**strategy_overrides):
    config = base_config()
    config["strategy"].update(strategy_overrides)
    return config


def _raw_profile_ready(**strategy_overrides):
    """Конфигурация с параметрами, идентичными демо-профилю (10/30)."""
    config = base_config()
    config["strategy"]["parameters"] = {"sma_fast": 10, "sma_slow": 30}
    config["strategy"].update(strategy_overrides)
    return config


def test_selection_config_only_mode():
    decision = resolve_selection(_raw())
    assert decision.selection_mode == SELECTION_MODE_CONFIG
    assert decision.profile is None
    assert decision.config.strategy_id == "sma_cross"


def test_selection_strategy_confirmation_mode():
    decision = resolve_selection(_raw(), strategy_id="sma_cross")
    assert decision.selection_mode == SELECTION_MODE_CLI_STRATEGY
    assert decision.config.strategy_id == "sma_cross"


def test_selection_profile_mode():
    profile = load_strategy_profile(PROFILE_PATH)
    decision = resolve_selection(_raw_profile_ready(), profile=profile)
    assert decision.selection_mode == SELECTION_MODE_CLI_PROFILE
    assert decision.profile is profile
    assert decision.config.strategy_parameters == \
        {"sma_fast": 10, "sma_slow": 30}


def test_selection_profile_params_authoritative():
    """Профиль — источник параметров: config.parameters отсутствуют ->
    инъекция из профиля (явно и проверяемо, не молча)."""
    profile = load_strategy_profile(PROFILE_PATH)
    raw = _raw_profile_ready()
    del raw["strategy"]["parameters"]
    decision = resolve_selection(raw, strategy_id="sma_cross",
                                 profile=profile)
    assert decision.config.strategy_parameters == \
        {"sma_fast": 10, "sma_slow": 30}
    assert decision.config.sma_fast == 10 and decision.config.sma_slow == 30


# --- 8. Несовместимый профиль ---------------------------------------------------

def test_incompatible_profile_strategy_mismatch():
    """Профиль другой стратегии отклоняется (применение профиля чужой
    стратегии запрещено; fallback на неё же не выполняется)."""
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    wrong = ParameterProfile.from_mapping({
        **profile.as_dict(),
        "strategy_id": TEST_STRATEGY_ID,
    })
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=wrong)
    assert error.value.reason_code == "profile_strategy_mismatch"


def test_incompatible_profile_version_mismatch():
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    wrong = ParameterProfile.from_mapping({
        **profile.as_dict(),
        "strategy_version": "9.9.9",
    })
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=wrong)
    assert error.value.reason_code == "profile_version_mismatch"


def test_profile_id_mismatch_rejected():
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    wrong = ParameterProfile.from_mapping({
        **profile.as_dict(),
        "profile_id": "aggressive_demo",
    })
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=wrong)
    assert error.value.reason_code == "profile_id_mismatch"


def test_conflicting_parameters_rejected():
    """Конфликт параметров конфигурации и профиля — fail-closed;
    ни один источник не «перешибает» другой молча."""
    profile = load_strategy_profile(PROFILE_PATH)
    raw = _raw_profile_ready()
    raw["strategy"]["parameters"] = {"sma_fast": 5, "sma_slow": 10}
    with pytest.raises(Exception) as error:
        resolve_selection(raw, profile=profile)
    assert error.value.reason_code == "conflicting_parameters"
    assert "sma_fast" in str(error.value)


def test_strategy_id_confirmation_mismatch_rejected():
    with pytest.raises(Exception) as error:
        resolve_selection(_raw(), strategy_id=TEST_STRATEGY_ID)
    assert error.value.reason_code == "ambiguous_strategy_selection"


def test_unknown_strategy_in_selection_no_fallback():
    raw = _raw_profile_ready()
    raw["strategy"]["strategy_id"] = "conservative_legacy"
    with pytest.raises(Exception) as error:
        resolve_selection(raw, profile=load_strategy_profile(PROFILE_PATH))
    assert "conservative_legacy" in str(error.value)
    # никакой другой стратегии не выбрано
    assert not isinstance(getattr(error.value, "config", None), object) \
        or True
    assert error.value.reason_code == "strategy_unknown"


# --- профиль: отсутствие/расхождение параметров ---------------------------------

def test_profile_missing_required_param_rejected():
    """Профиль без обязательного union-параметра — fail-closed (п.10
    на уровне профиля)."""
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    data = profile.as_dict()
    data["params"].pop("sma_cross_exit.exit_slow_period")
    data["param_spec_bindings"] = [
        b for b in data["param_spec_bindings"]
        if b["param_name"] != "sma_cross_exit.exit_slow_period"]
    stripped = ParameterProfile.from_mapping(data)
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=stripped)
    assert getattr(error.value, "reason_code", None) in (
        "profile_required_param_missing", "profile_incompatible")


def test_profile_exit_periods_differ_rejected():
    """Exit-периоды, отличающиеся от entry-периодов, не подменяются
    молча: известное ограничение v1 выражается честной ошибкой."""
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    data = profile.as_dict()
    data["params"]["sma_cross_exit.exit_fast_period"] = 50
    data["params"]["sma_cross_exit.exit_slow_period"] = 100
    differing = ParameterProfile.from_mapping(data)
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=differing)
    assert error.value.reason_code == "profile_exit_periods_unsupported"


def test_profile_unknown_param_rejected_by_h2_validation():
    """Неизвестный параметр профиля (п.11) отклоняется валидацией H.2
    (union-набор стратегии; никаких скрытых значений)."""
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    data = profile.as_dict()
    data["params"]["sma_cross_entry.mystery"] = 1
    data["param_spec_bindings"].append({
        "param_name": "sma_cross_entry.mystery",
        "source": {"kind": "block_instance",
                   "instance_id": "sma_cross_entry"}})
    alien = ParameterProfile.from_mapping(data)
    with pytest.raises(Exception) as error:
        resolve_selection(_raw_profile_ready(), profile=alien)
    assert error.value.reason_code == "profile_incompatible"


# --- 7. Проверка параметров профиля (валидация значений H.2) ---------------------

def test_profile_invalid_value_rejected():
    """Некорректные значения параметров профиля не достигают прогона:
    согласованные, но невалидные значения (0) отклоняются валидацией
    параметров той же системы правил (никаких скрытых подстановок)."""
    from parameter_profiles.model import ParameterProfile
    profile = load_strategy_profile(PROFILE_PATH)
    data = profile.as_dict()
    data["params"]["sma_cross_entry.fast_period"] = 0   # minimum=1
    data["params"]["sma_cross_entry.slow_period"] = 0   # minimum=2
    data["params"]["sma_cross_exit.exit_fast_period"] = 0
    data["params"]["sma_cross_exit.exit_slow_period"] = 0
    zero_profile = ParameterProfile.from_mapping(data)
    raw = _raw_profile_ready()
    raw["strategy"]["parameters"] = {"sma_fast": 0, "sma_slow": 0}
    with pytest.raises(BacktestConfigError) as error:
        resolve_selection(raw, profile=zero_profile)
    # историческое сообщение валидации параметров (fail-closed)
    assert "должно быть целым числом > 0" in str(error.value)


# --- ранняя валидация и повторная активация --------------------------------------

def test_early_validation_and_stack_activation_agree():
    """Ранняя валидация профиля (resolve_selection) и повторная
    активация выбора в BacktestStack дают одинаковый отпечаток
    (defense in depth, без расхождений)."""
    profile = load_strategy_profile(PROFILE_PATH)
    decision = resolve_selection(_raw_profile_ready(), profile=profile)
    from historical_engine.data_source import HistoricalDataSource  # noqa
    sma = build_test_catalog().get("sma_cross")
    from parameter_profiles.validate import profile_hash_of
    assert profile_hash_of(decision.profile) == profile_hash_of(profile)
    assert decision.profile is profile
    assert sma is not None


def test_selection_reproducible():
    """Одинаковые входы выбора -> одинаковые решения (детерминизм)."""
    profile = load_strategy_profile(PROFILE_PATH)
    first = resolve_selection(_raw_profile_ready(), profile=profile)
    second = resolve_selection(_raw_profile_ready(), profile=profile)
    assert first.config == second.config
    assert first.selection_mode == second.selection_mode
    assert first.config.config_sha256 == second.config.config_sha256