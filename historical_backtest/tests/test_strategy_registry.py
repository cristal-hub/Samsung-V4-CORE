# historical_backtest/tests/test_strategy_registry.py
# ТЕСТОВАЯ МАТРИЦА Stage H (п.1-4, 9, 11, 12, 15, 16, 18):
# регистрация, список, информация, выбор по ID, неизвестная стратегия,
# неизвестный/обязательный/типизированный параметр, изоляция,
# отсутствие fallback, отпечатки.
#
# Только stdlib; тестовые данные — синтетические и используются ТОЛЬКО
# для проверки программной механики (не выдаются за рыночные данные).

import pytest
from dataclasses import replace

from historical_backtest.config import (
    parse_config,
    supported_strategy_ids,
)
from historical_backtest.errors import BacktestConfigError
from historical_backtest.strategy_catalog import (
    SmaCrossStrategyAdapter,
    build_production_catalog,
)
from historical_backtest.strategy_registry import (
    STATUS_AVAILABLE_TECHNICAL_DEMO,
    STATUS_TEST_ONLY,
    StrategyAdapter,
    StrategyCatalog,
    StrategySelectionError,
)

from conftest import base_config
from strategy_test_support import (
    TEST_STRATEGY_ID,
    TestPriceLevelStrategyAdapter,
    build_test_catalog,
)


# --- 1. Регистрация стратегии ------------------------------------------------

def test_registration_adds_strategy():
    catalog = StrategyCatalog()
    adapter = catalog.register(SmaCrossStrategyAdapter())
    assert catalog.has("sma_cross")
    assert catalog.get("sma_cross") is adapter
    assert adapter.strategy_id == "sma_cross"


def test_duplicate_registration_rejected():
    catalog = StrategyCatalog()
    catalog.register(SmaCrossStrategyAdapter())
    with pytest.raises(StrategySelectionError) as error:
        catalog.register(SmaCrossStrategyAdapter())
    assert error.value.reason_code == "strategy_id_duplicate"


def test_registration_rejects_non_adapter():
    catalog = StrategyCatalog()
    with pytest.raises(StrategySelectionError) as error:
        catalog.register(object())
    assert error.value.reason_code == "strategy_adapter_type"


# --- 2. Список стратегий -----------------------------------------------------

def test_list_returns_all_strategies_sorted():
    catalog = build_test_catalog()
    ids = catalog.strategy_ids()
    assert ids == ("sma_cross", TEST_STRATEGY_ID)
    descriptors = catalog.descriptors()
    assert [d.strategy_id for d in descriptors] == list(ids)


def test_production_catalog_contains_sma_cross_only():
    """Производственный каталог: ровно готовые к запуску стратегии."""
    catalog = build_production_catalog()
    assert catalog.strategy_ids() == ("sma_cross",)


def test_production_catalog_rejects_test_only_adapter():
    catalog = StrategyCatalog(production=True)
    with pytest.raises(StrategySelectionError) as error:
        catalog.register(TestPriceLevelStrategyAdapter())
    assert error.value.reason_code == "strategy_test_only_forbidden"


def test_production_catalog_rejects_non_executable_adapter():
    class DisabledSmaAdapter(SmaCrossStrategyAdapter):
        strategy_id = "disabled_sma"

        def descriptor(self):
            return replace(
                super().descriptor(),
                strategy_id=self.strategy_id,
                executable=False,
            )

    catalog = StrategyCatalog(production=True)
    with pytest.raises(StrategySelectionError) as error:
        catalog.register(DisabledSmaAdapter())
    assert error.value.reason_code == "strategy_not_executable"


def test_production_catalog_requires_explicit_parameter_validator():
    class MissingValidatorAdapter(SmaCrossStrategyAdapter):
        strategy_id = "missing_validator_sma"
        validate_config_parameters = StrategyAdapter.validate_config_parameters

        def descriptor(self):
            return replace(super().descriptor(), strategy_id=self.strategy_id)

    catalog = StrategyCatalog(production=True)
    with pytest.raises(StrategySelectionError) as error:
        catalog.register(MissingValidatorAdapter())
    assert error.value.reason_code == "strategy_parameter_validator_missing"


def test_supported_strategy_ids_single_source_of_truth():
    """SUPPORTED-список config.py производит от каталога (единственный
    источник истины; никакого параллельного списка)."""
    assert supported_strategy_ids() == \
        build_production_catalog().strategy_ids()


# --- 3. Информация о стратегии ------------------------------------------------

def test_show_descriptor_fields():
    descriptor = build_production_catalog().get("sma_cross").descriptor()
    assert descriptor.strategy_id == "sma_cross"
    assert descriptor.version == "1.0.0"
    assert descriptor.name
    assert descriptor.description
    assert descriptor.status == STATUS_AVAILABLE_TECHNICAL_DEMO
    # честный статус: явный отказ от «прибыльности»/рекомендации
    assert "НЕ прибыльная" in descriptor.status_note
    assert descriptor.executable is True
    param_names = [spec["name"] for spec in descriptor.run_parameters]
    assert param_names == ["sma_fast", "sma_slow"]


def test_show_descriptor_test_only_status():
    adapter = build_test_catalog().get(TEST_STRATEGY_ID)
    descriptor = adapter.descriptor()
    assert descriptor.status == STATUS_TEST_ONLY
    assert descriptor.executable is True
    assert "TEST_ONLY" in descriptor.status_note


# --- 4. Выбор стратегии по ID -------------------------------------------------

def test_select_by_known_id():
    adapter = build_production_catalog().get("sma_cross")
    assert isinstance(adapter, SmaCrossStrategyAdapter)
    artifacts = adapter.build_definition_mapping(
        {"sma_fast": 5, "sma_slow": 10})
    assert artifacts["strategy_id"] == "sma_cross"


# --- 9/16. Неизвестный strategy_id: fail-closed, БЕЗ fallback -----------------

def test_unknown_strategy_id_fail_closed_no_fallback():
    catalog = build_test_catalog()
    with pytest.raises(StrategySelectionError) as error:
        catalog.get("conservative_legacy")
    assert error.value.reason_code == "strategy_unknown"
    # сообщение содержит доступные стратегии (никакой скрытой замены)
    assert "sma_cross" in str(error.value)
    assert TEST_STRATEGY_ID in str(error.value)


def test_unknown_strategy_id_in_config_rejected():
    config = base_config()
    config["strategy"]["strategy_id"] = "conservative_legacy"
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "conservative_legacy" in str(error.value)
    # fallback-запуска с другой стратегией не произошло
    assert "sma_cross" in str(error.value)


def test_empty_strategy_id_rejected():
    catalog = StrategyCatalog()
    with pytest.raises(StrategySelectionError):
        catalog.get("")


# --- 10/11/12. Параметры: обязательный / неизвестный / неверный тип -----------

def test_missing_required_parameter_rejected():
    config = base_config()
    del config["strategy"]["parameters"]["sma_fast"]
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "sma_fast" in str(error.value)


def test_unknown_parameter_rejected():
    config = base_config()
    config["strategy"]["parameters"]["magic_boost"] = 1
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "magic_boost" in str(error.value)


def test_wrong_type_parameter_rejected():
    config = base_config()
    config["strategy"]["parameters"]["sma_fast"] = "10"
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "sma_fast" in str(error.value)


def test_wrong_type_parameter_bool_rejected():
    config = base_config()
    config["strategy"]["parameters"]["sma_slow"] = True
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "sma_slow" in str(error.value)


def test_invalid_parameter_value_rejected():
    config = base_config()
    config["strategy"] = {
        "strategy_id": "sma_cross",
        "strategy_version": "1.0.0",
        "profile_id": "default",
        "parameters": {"sma_fast": 10, "sma_slow": 10},
    }
    with pytest.raises(BacktestConfigError) as error:
        parse_config(config)
    assert "меньше sma_slow" in str(error.value)


# --- 15. Изоляция параметров разных стратегий --------------------------------

def test_parameter_isolation_between_strategies():
    """Параметры одной стратегии не применяются к другой: определение,
    профиль и union-наборы стратегий не пересекаются."""
    catalog = build_test_catalog()
    sma = catalog.get("sma_cross")
    test = catalog.get(TEST_STRATEGY_ID)

    sma_params = {"sma_fast": 5, "sma_slow": 10}
    test_params = {"threshold": 120.0, "exit_threshold": 110.0}

    sma_definition = sma.build_definition_mapping(sma_params)
    test_definition = test.build_definition_mapping(test_params)
    sma_instances = {b["instance_id"] for b in sma_definition["blocks"]}
    test_instances = {b["instance_id"] for b in test_definition["blocks"]}
    assert not sma_instances & test_instances

    sma_profile = sma.build_profile_mapping(sma_params, profile_id="p1")
    test_profile = test.build_profile_mapping(test_params, profile_id="p1")
    assert not set(sma_profile["params"]) & set(test_profile["params"])
    assert sma_profile["strategy_id"] == "sma_cross"
    assert test_profile["strategy_id"] == TEST_STRATEGY_ID

    # union-параметры другого профиля не проходят валидацию чужой стратегии
    with pytest.raises(StrategySelectionError):
        sma.run_parameters_from_profile_params(test_profile["params"])
    with pytest.raises(StrategySelectionError):
        test.run_parameters_from_profile_params(sma_profile["params"])


def test_catalog_instances_are_independent():
    """Регистрация тестовой стратегии в ОДНОМ каталоге не влияет на
    производственный (никакого глобального состояния)."""
    catalog = StrategyCatalog()
    catalog.register(SmaCrossStrategyAdapter())
    catalog.register(TestPriceLevelStrategyAdapter())
    assert catalog.strategy_ids() == ("sma_cross", TEST_STRATEGY_ID)
    assert build_production_catalog().strategy_ids() == ("sma_cross",)


# --- 18. Отпечатки: изменение параметра меняет fingerprint -------------------

def _validated(config, catalog):
    return parse_config(config, catalog=catalog)


def test_fingerprint_changes_with_parameter_change():
    """Изменение ЛЮБОГО параметра профиля меняет отпечатки (H.2:
    profile_hash/config_hash; config_sha256 прогона)."""
    catalog = build_test_catalog()
    config_a = base_config()
    config_b = base_config()
    config_b["strategy"]["parameters"] = {"sma_fast": 8, "sma_slow": 21}

    config_a = _validated(config_a, catalog)
    config_b = _validated(config_b, catalog)

    sma = catalog.get("sma_cross")
    profile_a = sma.build_profile_mapping(
        dict(config_a.strategy_parameters), profile_id="default")
    profile_b = sma.build_profile_mapping(
        dict(config_b.strategy_parameters), profile_id="default")
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.validate import profile_hash_of
    hash_a = profile_hash_of(ParameterProfile.from_mapping(profile_a))
    hash_b = profile_hash_of(ParameterProfile.from_mapping(profile_b))
    assert hash_a != hash_b
    assert config_a.config_sha256 != config_b.config_sha256


def test_fingerprint_stable_for_identical_parameters():
    catalog = build_test_catalog()
    sma = catalog.get("sma_cross")
    params = {"sma_fast": 5, "sma_slow": 10}
    profile_a = sma.build_profile_mapping(params, profile_id="default")
    profile_b = sma.build_profile_mapping(params, profile_id="default")
    assert profile_a == profile_b
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.validate import profile_hash_of
    assert profile_hash_of(ParameterProfile.from_mapping(profile_a)) == \
        profile_hash_of(ParameterProfile.from_mapping(profile_b))


# --- адаптер: единый контракт -------------------------------------------------

def test_adapter_contract_complete_for_production_strategy():
    adapter = build_production_catalog().get("sma_cross")
    params = {"sma_fast": 5, "sma_slow": 10}
    definition = adapter.build_definition_mapping(params)
    assert definition["schema_version"] == "strategy_definition_v1"
    profile = adapter.build_profile_mapping(params, profile_id="default")
    assert profile["schema_version"] == "parameter_profile_v1"
    assert len(adapter.block_executors()) == 2
    entries = adapter.block_catalog_entries()
    assert len(entries) == 2
    for entry in entries:
        assert entry["status"] == "IMPLEMENTED"
        assert entry["implementation_ref"]
    bindings = adapter.decision_output_bindings()
    assert list(bindings.condition_bindings) == ["c_sma_cross_up"]
    spec = adapter.signal_exit_spec()
    assert spec.instance_id == "sma_cross_exit"
    assert spec.output_name == "cross_down"