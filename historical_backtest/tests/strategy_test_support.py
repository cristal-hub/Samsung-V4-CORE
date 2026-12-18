# historical_backtest/tests/strategy_test_support.py
# ТЕСТОВЫЙ КОНТУР Stage H: вторая стратегия ТОЛЬКО для проверки
# механики выбора/переключения/изоляции. НЕ производственная стратегия:
# не регистрируется в производственном каталоге, не объявляется
# прибыльной/рекомендованной, торговая семантика примитивна
# (пороговые уровни цены) и существует исключительно для того, чтобы
# переключение стратегий и изоляция параметров были РЕАЛЬНО проверены
# на полном пути бэктестера.
#
# БЕЗОПАСНОСТЬ: только stdlib; блоки — чистые детерминированные функции
# без исполнения/ордеров/позиций; статус TEST_ONLY.

from __future__ import annotations

from typing import Any, Mapping, Tuple

from strategy_runtime.blocks import (
    BlockExecutionContext,
    BlockExecutionResult,
    BlockExecutor,
)

from historical_backtest.strategy_registry import (
    STATUS_TEST_ONLY,
    SignalExitSpec,
    StrategyAdapter,
    StrategyDescriptor,
    StrategySelectionError,
    build_catalog_entry,
)

TEST_STRATEGY_ID = "test_price_level"
TEST_STRATEGY_VERSION = "1.0.0"

TEST_ENTRY_BLOCK_ID = "price_level_entry"
TEST_EXIT_BLOCK_ID = "price_level_exit"
TEST_ENTRY_INSTANCE = "price_level_entry"
TEST_EXIT_INSTANCE = "price_level_exit"
TEST_CONDITION_ID = "c_price_above"

TEST_PARAM_THRESHOLD = f"{TEST_ENTRY_INSTANCE}.threshold"
TEST_PARAM_EXIT_THRESHOLD = f"{TEST_EXIT_INSTANCE}.exit_threshold"


def _extract_close(context: BlockExecutionContext) -> float:
    payload = context.event.payload
    bar = payload.get("bar") if isinstance(payload, Mapping) else None
    close = bar.get("close") if isinstance(bar, Mapping) else None
    if not isinstance(close, (int, float)) or isinstance(close, bool):
        raise StrategySelectionError(
            f"{context.block_instance.block_id}: некорректный close "
            f"{close!r}",
            reason_code="test_block_invalid_close")
    return float(close)


def _price_level_entry_execute(
        context: BlockExecutionContext) -> BlockExecutionResult:
    threshold = float(context.params["threshold"])
    close = _extract_close(context)
    above = close > threshold
    return BlockExecutionResult(
        outputs={"level_price": threshold, "above_level": above},
        next_state={"last_close": close})


def _price_level_exit_execute(
        context: BlockExecutionContext) -> BlockExecutionResult:
    exit_threshold = float(context.params["exit_threshold"])
    close = _extract_close(context)
    below = close < exit_threshold
    return BlockExecutionResult(
        outputs={"below_level": below},
        next_state={"last_close": close})


def _initial_state() -> Mapping[str, Any]:
    return {"last_close": None}


TEST_ENTRY_EXECUTOR = BlockExecutor(
    block_id=TEST_ENTRY_BLOCK_ID,
    block_version="1.0.0",
    outputs=("level_price", "above_level"),
    param_names=("threshold",),
    stateful=True,
    execute=_price_level_entry_execute,
    initial_state=_initial_state,
    description=("TEST_ONLY блок тестовой стратегии порогового уровня: "
                 "флаг close > threshold; только вычисление переменных"),
)

TEST_EXIT_EXECUTOR = BlockExecutor(
    block_id=TEST_EXIT_BLOCK_ID,
    block_version="1.0.0",
    outputs=("below_level",),
    param_names=("exit_threshold",),
    stateful=True,
    execute=_price_level_exit_execute,
    initial_state=_initial_state,
    description=("TEST_ONLY блок тестовой стратегии порогового уровня "
                 "(exit-роль): флаг close < exit_threshold"),
)

_TEST_PARAM_SPECS_ENTRY: Tuple[Mapping, ...] = (
    {"name": "threshold", "param_type": "float", "minimum": 0.0,
     "required": True,
     "description": "Порог входа (параметр прогона)"},
)
_TEST_PARAM_SPECS_EXIT: Tuple[Mapping, ...] = (
    {"name": "exit_threshold", "param_type": "float", "minimum": 0.0,
     "required": True,
     "description": "Порог сигнального выхода (параметр прогона)"},
)


class TestPriceLevelStrategyAdapter(StrategyAdapter):
    """Адаптер ТЕСТОВОЙ стратегии (статус TEST_ONLY)."""

    strategy_id = TEST_STRATEGY_ID

    def descriptor(self) -> StrategyDescriptor:
        return StrategyDescriptor(
            strategy_id=self.strategy_id,
            name="Price Level (test-only mechanical demo)",
            version=TEST_STRATEGY_VERSION,
            family="breakout_price_structure",
            description=(
                "Тестовая стратегия механики выбора: вход при "
                "close > threshold, сигнальный выход при "
                "close < exit_threshold. Существует только в тестовом "
                "контуре и НЕ является рабочей торговой стратегией."),
            status=STATUS_TEST_ONLY,
            status_note=(
                "TEST_ONLY: проверка программной механики; не доступна "
                "как рабочая торговая стратегия; не объявляется "
                "прибыльной."),
            run_parameters=(
                {"name": "threshold", "param_type": "float",
                 "minimum": 0.0, "required": True,
                 "description": "Порог входа"},
                {"name": "exit_threshold", "param_type": "float",
                 "minimum": 0.0, "required": True,
                 "description": "Порог сигнального выхода"},
            ),
            profile_param_names=(TEST_PARAM_THRESHOLD,
                                 TEST_PARAM_EXIT_THRESHOLD),
            executable=True,
        )

    def build_definition_mapping(self, run_parameters: Mapping) -> Mapping:
        threshold = float(run_parameters["threshold"])
        return {
            "schema_version": "strategy_definition_v1",
            "strategy_id": self.strategy_id,
            "strategy_version": TEST_STRATEGY_VERSION,
            "family": "breakout_price_structure",
            "name": "Price Level (test-only mechanical demo)",
            "description": (
                "TEST_ONLY стратегия проверки механики выбора "
                f"(threshold={threshold}). НЕ является прибыльной "
                "стратегией и НЕ доступна как рабочая."),
            "blocks": [
                {"instance_id": TEST_ENTRY_INSTANCE,
                 "block_id": TEST_ENTRY_BLOCK_ID,
                 "block_version": "1.0.0",
                 "role": "entry_filter"},
                {"instance_id": TEST_EXIT_INSTANCE,
                 "block_id": TEST_EXIT_BLOCK_ID,
                 "block_version": "1.0.0",
                 "role": "exit_rule"},
            ],
            "parameters": [],
            "entry_logic": {
                "mandatory": [
                    {"condition_id": TEST_CONDITION_ID,
                     "instance_id": TEST_ENTRY_INSTANCE,
                     "operator": "is_true"},
                ],
            },
            "constraints": {"long_only": False,
                            "requires_calendar": False},
            "data_requirements": {"min_history_candles": 1},
        }

    def build_profile_mapping(self, run_parameters: Mapping, *,
                              profile_id: str,
                              profile_version: str = "1.0.0") -> Mapping:
        threshold = float(run_parameters["threshold"])
        exit_threshold = float(run_parameters["exit_threshold"])
        params = {
            TEST_PARAM_THRESHOLD: threshold,
            TEST_PARAM_EXIT_THRESHOLD: exit_threshold,
        }
        bindings = [{"param_name": name,
                     "source": {"kind": "block_instance",
                                "instance_id": name.split(".", 1)[0]}}
                    for name in sorted(params)]
        return {
            "schema_version": "parameter_profile_v1",
            "profile_id": profile_id,
            "profile_version": profile_version,
            "strategy_id": self.strategy_id,
            "strategy_version": TEST_STRATEGY_VERSION,
            "param_spec_bindings": bindings,
            "params": {name: params[name] for name in sorted(params)},
            "created_at_utc": "2026-01-01T00:00:00Z",
            "notes": "Синтезировано тестовым контуром (TEST_ONLY)",
        }

    def block_executors(self) -> Tuple:
        return (TEST_ENTRY_EXECUTOR, TEST_EXIT_EXECUTOR)

    def block_catalog_entries(self) -> "list[Mapping]":
        return [
            build_catalog_entry(
                block_id=TEST_ENTRY_BLOCK_ID,
                block_version="1.0.0",
                family="breakout_price_structure",
                purpose=("TEST_ONLY: проверка механики выбора "
                         "стратегий (entry-роль). Не рабочая стратегия."),
                outputs=("level_price", "above_level"),
                param_specs=_TEST_PARAM_SPECS_ENTRY,
                implementation_ref=(
                    "historical_backtest/tests/strategy_test_support.py"),
                state_requirements=(
                    "last_close: последнее закрытие (JSON-число)",),
            ),
            build_catalog_entry(
                block_id=TEST_EXIT_BLOCK_ID,
                block_version="1.0.0",
                family="position_management_exit",
                purpose=("TEST_ONLY: проверка механики выбора "
                         "стратегий (exit-роль). Не рабочая стратегия."),
                outputs=("below_level",),
                param_specs=_TEST_PARAM_SPECS_EXIT,
                implementation_ref=(
                    "historical_backtest/tests/strategy_test_support.py"),
                state_requirements=(
                    "last_close: последнее закрытие (JSON-число)",),
            ),
        ]

    def decision_output_bindings(self) -> Mapping:
        from decision_engine import DecisionOutputBinding
        return DecisionOutputBinding(
            condition_bindings={TEST_CONDITION_ID: "above_level"})

    def signal_exit_spec(self) -> SignalExitSpec:
        return SignalExitSpec(instance_id=TEST_EXIT_INSTANCE,
                              output_name="below_level")

    def validate_config_parameters(self, parameters: Mapping) -> None:
        for name in ("threshold", "exit_threshold"):
            value = parameters.get(name)
            if value is None:
                raise StrategySelectionError(
                    f"strategy.parameters: обязательное поле {name!r} "
                    "отсутствует (никакого молчаливого дефолта)",
                    reason_code="strategy_parameter_missing")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise StrategySelectionError(
                    f"strategy.parameters: поле {name!r} должно быть "
                    f"числом; получено {value!r}",
                    reason_code="strategy_parameter_type")
            if float(value) <= 0.0:
                raise StrategySelectionError(
                    f"strategy.parameters: поле {name!r} должно быть "
                    f"> 0; получено {value!r}",
                    reason_code="strategy_parameter_invalid")
        unknown = sorted(set(parameters.keys())
                         - {"threshold", "exit_threshold"})
        if unknown:
            raise StrategySelectionError(
                f"strategy.parameters: неизвестные параметры {unknown}; "
                "для test_price_level ожидается "
                "{threshold, exit_threshold}",
                reason_code="strategy_parameter_unknown")

    def run_parameters_from_profile_params(
            self, profile_params: Mapping) -> "dict[str, float]":
        try:
            return {
                "threshold": float(profile_params[TEST_PARAM_THRESHOLD]),
                "exit_threshold":
                    float(profile_params[TEST_PARAM_EXIT_THRESHOLD]),
            }
        except KeyError as error:
            raise StrategySelectionError(
                f"профиль не содержит обязательный параметр "
                f"{error.args[0]!r} стратегии {self.strategy_id!r}",
                reason_code="profile_required_param_missing") from error

    def profile_params_for_run_parameters(
            self, run_parameters: Mapping) -> "dict[str, float]":
        return {
            TEST_PARAM_THRESHOLD: float(run_parameters["threshold"]),
            TEST_PARAM_EXIT_THRESHOLD: float(run_parameters["exit_threshold"]),
        }


def build_test_catalog():
    """Тестовый каталог: sma_cross + test-only стратегия. НИКОГДА не
    используется производственным кодом (изоляция контуров)."""
    from historical_backtest.strategy_catalog import (
        SmaCrossStrategyAdapter,
    )
    from historical_backtest.strategy_registry import StrategyCatalog

    catalog = StrategyCatalog()
    catalog.register(SmaCrossStrategyAdapter())
    catalog.register(TestPriceLevelStrategyAdapter())
    return catalog


def price_level_config(**overrides):
    """Валидированная конфигурация прогона тестовой стратегии."""
    config = {
        "schema_version": "1.0",
        "run_id": "test_price_level_run",
        "strategy": {
            "strategy_id": TEST_STRATEGY_ID,
            "strategy_version": TEST_STRATEGY_VERSION,
            "profile_id": "default",
            "parameters": {"threshold": 120.0, "exit_threshold": 110.0},
        },
        "instruments": [{
            "instrument_id": "sber",
            "figi": "BBG000000001",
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
        config[key] = value
    return config


__all__ = [
    "TEST_STRATEGY_ID",
    "TEST_CONDITION_ID",
    "TEST_ENTRY_INSTANCE",
    "TEST_EXIT_INSTANCE",
    "TestPriceLevelStrategyAdapter",
    "build_test_catalog",
    "price_level_config",
]