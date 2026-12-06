# verification/h7_5_gate2_pre/gate2_harness/fixtures_data.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — детерминированные
# fixture-данные harness (собственные, независимые от исторических
# stage suites; прецедент fixture-политики H.5/H.6 CORRECTION C-4).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# ПРАВИЛА:
#   * fixture-блоки — РОВНО принятый каталог H.3
#     runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json
#     (технические блоки test_const_output / test_linear_counter /
#     test_last_price_delta; БЕЗ торговой логики);
#   * harness НЕ импортирует тестовые модули исторических suites
#     (h3/h5/h6/h7/vpm_test_fixtures) — все фабрики определены здесь
#     на ПУБЛИЧНЫХ API принятых пакетов;
#   * все метки времени фиксированы; все генераторы id
#     детерминированы; никаких случайных значений и сетевых обращений.

from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence, Tuple

# --- канонические инструментальные привязки harness -------------------------

FIGI_X = "FIGI_GATE2_X"
FIGI_Y = "FIGI_GATE2_Y"
FIGI_Z = "FIGI_GATE2_Z"
TICKER_X = "TICKER_GATE2_X"
TICKER_Y = "TICKER_GATE2_Y"
TICKER_Z = "TICKER_GATE2_Z"

INSTRUMENT_X = "inst_x"          # instrument_id строго snake_case (H.3)
INSTRUMENT_Y = "inst_y"
INSTRUMENT_Z = "inst_z"

INSTRUMENT_BINDINGS: Tuple[Tuple[str, str, str], ...] = (
    (FIGI_X, TICKER_X, INSTRUMENT_X),
    (FIGI_Y, TICKER_Y, INSTRUMENT_Y),
    (FIGI_Z, TICKER_Z, INSTRUMENT_Z),
)

RUN_ID_G2 = "run_gate2_default"  # канонический прогон harness

# --- fixture-definition harness (технические блоки каталога H.3) ------------

GATE2_STRATEGY_ID = "gate2_tobl_demo"
GATE2_STRATEGY_VERSION = "1.0.0"
GATE2_PROFILE_ID = "gate2_tobl_profile"
GATE2_PROFILE_VERSION = "1.0.0"

# --- альтернативный fixture-definition (TOBL-H5-5 AMBIGUOUS_TARGET) ---------

GATE2_ALT_STRATEGY_ID = "gate2_tobl_alt"
GATE2_ALT_PROFILE_ID = "gate2_tobl_alt_profile"
GATE2_ALT_BLOCKS: Tuple[Mapping[str, str], ...] = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
)
GATE2_ALT_PARAMS: Mapping[str, Any] = {
    "const_value.value": 7.5,
    "counter.slope": 1.0,
    "counter.intercept": 0.0,
    "entry_value_min": 4.0,
    "entry_delta_veto_min": -1.0,
    "entry_count_min": 2.0,
    "weight_counter": 2.0,
    "score_threshold": 1.5,
}

GATE2_BLOCKS: Tuple[Mapping[str, str], ...] = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)

GATE2_PARAMETERS: Tuple[Mapping[str, Any], ...] = (
    {"name": "entry_value_min", "param_type": "float", "required": True,
     "description": "Порог mandatory-условия (operand)"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True, "description": "Порог veto-условия (operand)"},
    {"name": "entry_count_min", "param_type": "float", "required": True,
     "description": "Порог условия scoring-группы (operand)"},
    {"name": "weight_counter", "param_type": "float", "minimum": 0.0,
     "required": True, "description": "Вес scoring-группы"},
    {"name": "score_threshold", "param_type": "float", "required": True,
     "description": "Порог scoring (имя порога — Q-1)"},
)

GATE2_ENTRY_LOGIC: Mapping[str, Any] = {
    "mandatory": [
        {"condition_id": "c_const_above_min",
         "instance_id": "const_value", "operator": "gt",
         "operand_param": "entry_value_min"},
    ],
    "veto": [
        {"condition_id": "c_delta_too_low",
         "instance_id": "price_delta", "operator": "lt",
         "operand_param": "entry_delta_veto_min"},
    ],
    "scoring_groups": [
        {"group_id": "g_counter",
         "conditions": [
             {"condition_id": "c_count_enough",
              "instance_id": "counter", "operator": "ge",
              "operand_param": "entry_count_min"},
         ],
         "weight_param": "weight_counter"},
    ],
}

GATE2_PARAMS: Mapping[str, Any] = {
    "const_value.value": 5.0,
    "counter.slope": 1.0,
    "counter.intercept": 0.0,
    "price_delta.scale": 1.0,
    "entry_value_min": 4.0,
    "entry_delta_veto_min": -1.0,
    "entry_count_min": 2.0,
    "weight_counter": 2.0,
    "score_threshold": 1.5,
}


def make_definition_mapping(
        *, strategy_id: str = GATE2_STRATEGY_ID,
        strategy_version: str = GATE2_STRATEGY_VERSION,
        blocks: "Sequence[Mapping[str, str]] | None" = None,
        entry_logic: "Mapping[str, Any] | None" = GATE2_ENTRY_LOGIC,
) -> Dict[str, Any]:
    """Mapping definition на fixture-блоках каталога H.3."""
    document: Dict[str, Any] = {
        "schema_version": "strategy_definition_v1",
        "strategy_id": strategy_id,
        "strategy_version": strategy_version,
        "family": "trend_following",
        "name": "GATE-2 TOBL Demo",
        "description": ("Технический fixture harness GATE-2 PRE на "
                        "блоках каталога H.3; не является торговой "
                        "стратегией"),
        "blocks": [dict(block) for block in
                   (blocks if blocks is not None else GATE2_BLOCKS)],
        "parameters": [dict(parameter) for parameter in GATE2_PARAMETERS],
    }
    if entry_logic is not None:
        document["entry_logic"] = entry_logic
    return document


def make_profile_mapping(
        *, profile_id: str = GATE2_PROFILE_ID,
        profile_version: str = GATE2_PROFILE_VERSION,
        params: "Mapping[str, Any] | None" = None,
        strategy_id: str = GATE2_STRATEGY_ID,
        strategy_version: str = GATE2_STRATEGY_VERSION,
        created_at_utc: str = "2026-12-05T00:00:00Z",
) -> Dict[str, Any]:
    """Профиль с привязками 1:1 (dot-имена -> block_instance,
    остальные -> definition) — прецедент принятых фабрик H.5/H.6."""
    merged = dict(params) if params is not None else dict(GATE2_PARAMS)
    bindings = []
    for name in sorted(merged):
        if "." in name:
            bindings.append({
                "param_name": name,
                "source": {"kind": "block_instance",
                           "instance_id": name.split(".", 1)[0]},
            })
        else:
            bindings.append({"param_name": name,
                             "source": {"kind": "definition"}})
    return {
        "schema_version": "parameter_profile_v1",
        "profile_id": profile_id,
        "profile_version": profile_version,
        "strategy_id": strategy_id,
        "strategy_version": strategy_version,
        "param_spec_bindings": bindings,
        "params": {name: merged[name] for name in sorted(merged)},
        "created_at_utc": created_at_utc,
    }


# --- канонические бары/тики harness (детерминированные) ---------------------

# BAR{i} close = 100 + i (строго растущий ряд; OHLC-геометрия валидна).
def bar_entry(index: int, *, base: float = 100.0) -> Mapping[str, Any]:
    close = base + index
    return {
        "event_time": f"2026-12-01T10:{index:02d}:00Z",
        "bar": {"open": close, "high": close + 1.0, "low": close - 1.0,
                "close": close, "volume": 10.0 + index},
    }


# MARKET_DATA_UPDATE-«тик»: цена между close соседних баров.
def tick_entry(index: int, *, base: float = 100.0) -> Mapping[str, Any]:
    price = base + index + 0.5
    return {
        "event_time": f"2026-12-01T10:{index:02d}:30Z",
        "price": price,
    }


TEST_BAR = {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
            "volume": 10.0}

FIXED_DATA_SOURCE_ID = "gate2_fixture_dataset_v1"
FIXED_CREATED_AT_UTC = "2026-12-05T00:00:00Z"

# --- детерминированные генераторы идентификаторов harness -------------------


class SequentialRunIds:
    """Детерминированный генератор execution_run_id (программная
    инъекция; прецедент SequentialRunIdGenerator H.5): 'run_gate2_0001',
    'run_gate2_0002', ..."""

    def __init__(self, prefix: str = "run_gate2") -> None:
        self._prefix = prefix
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter:04d}"


class SequentialInstanceIds:
    """Детерминированный генератор runtime_instance_id (инъекция в
    RuntimeManager H.3; прецедент SequentialIdGenerator H.3):
    'rti_gate2_0001', ..."""

    def __init__(self, prefix: str = "rti_gate2") -> None:
        self._prefix = prefix
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter:04d}"
