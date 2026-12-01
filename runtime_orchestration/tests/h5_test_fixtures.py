# runtime_orchestration/tests/h5_test_fixtures.py
# SAMSUNG V4 — STAGE H.5. Детерминированные fixture-данные тестов
# оркестрации (ТЗ H.5 §10.1; CORRECTION C-4, ТЗ §9.7).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# ПРАВИЛА (ТЗ §9):
#   * fixture-каталог — ТОЛЬКО принятый каталог H.3
#     runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json;
#   * исполнительные реализации — ровно RUNTIME_TEST_EXECUTORS H.3;
#   * H.5 НЕ импортирует тестовые данные H.3-тестов напрямую (кроме
#     констант каталога/исполнителей, экспортируемых пакетом
#     runtime_test_blocks) — определения/профили/бары определены ЗДЕСЬ;
#   * никакой торговой логики: definition из ТЕХНИЧЕСКИХ fixture-блоков;
#   * все метки времени фиксированы (без системного времени), все
#     генераторы id — детерминированные (программная инъекция).

import json
import os

# --- Каталог fixture-блоков H.3 (единственный разрешённый) -------------------

_runtime_test_blocks_dir = os.path.dirname(
    os.path.abspath(__import__("runtime_test_blocks").__file__))
RUNTIME_FIXTURE_CATALOG_PATH = os.path.join(
    _runtime_test_blocks_dir, "data", "runtime_test_fixture_catalog_v1.json")

with open(RUNTIME_FIXTURE_CATALOG_PATH, "r", encoding="utf-8") as _handle:
    RUNTIME_FIXTURE_CATALOG = json.load(_handle)

# --- Канонические instrument-привязки (ТЗ §5/§6.2; сценарий 63) --------------

FIGI_A = "FIGI_TEST_A"          # строка FIGI: заглавные, НЕ snake_case
FIGI_B = "FIGI_TEST_B"
TICKER_A = "TICKER_A"
TICKER_B = "TICKER_B"
INSTRUMENT_ID_A = "sber"        # instrument_id строго snake_case (H.3)
INSTRUMENT_ID_B = "gazp"

INSTRUMENT_BINDINGS = (
    (FIGI_A, TICKER_A, INSTRUMENT_ID_A),
    (FIGI_B, TICKER_B, INSTRUMENT_ID_B),
)

# --- Основной fixture-definition (технические блоки; прецедент
# --- RUNTIME_TEST_DEFINITION H.3, но собственный strategy_id H.5) ------------

H5_TEST_DEFINITION = {
    "schema_version": "strategy_definition_v1",
    "strategy_id": "h5_pipeline_demo",
    "strategy_version": "1.0.0",
    "family": "trend_following",
    "name": "H5 Pipeline Demo",
    "description": ("Архитектурный fixture Stage H.5: технические "
                    "тестовые блоки Runtime, без торговой логики"),
    "blocks": [
        {"instance_id": "const_value", "block_id": "test_const_output",
         "block_version": "1.0.0", "role": "entry_confirmation"},
        {"instance_id": "counter", "block_id": "test_linear_counter",
         "block_version": "1.0.0", "role": "entry_filter"},
        {"instance_id": "price_delta", "block_id": "test_last_price_delta",
         "block_version": "1.0.0", "role": "entry_filter"},
    ],
}

PROFILE_PARAMS = {
    "const_value.value": 3.5,
    "counter.slope": 2.0,
    "counter.intercept": 1.0,
    "price_delta.scale": 1.0,
}

PROFILE_ID = "h5_demo_profile"

# --- Альтернативный fixture-definition (другая стратегия на тех же
# --- fixture-блоках; сценарии 28/43/80-83 — РАЗНЫЙ definition_hash) ----------

H5_ALT_DEFINITION = {
    "schema_version": "strategy_definition_v1",
    "strategy_id": "h5_pipeline_alt",
    "strategy_version": "1.0.0",
    "family": "trend_following",
    "name": "H5 Pipeline Alt",
    "description": ("Альтернативный fixture Stage H.5 для конфликтов "
                    "идентичности; технические блоки, без торговой "
                    "логики"),
    "blocks": [
        {"instance_id": "const_value", "block_id": "test_const_output",
         "block_version": "1.0.0", "role": "entry_confirmation"},
        {"instance_id": "counter", "block_id": "test_linear_counter",
         "block_version": "1.0.0", "role": "entry_filter"},
    ],
}

ALT_PROFILE_PARAMS = {
    "const_value.value": 7.5,
    "counter.slope": 1.0,
    "counter.intercept": 0.5,
}

ALT_PROFILE_ID = "h5_alt_profile"

# --- Канонический набор баров (5 баров; сценарии 56-58, 63) -----------------

CANONICAL_BARS = tuple(
    {
        "event_time": f"2026-11-30T10:0{index}:00Z",
        "bar": {
            "open": 100.0 + index,
            "high": 101.0 + index,
            "low": 99.0 + index,
            "close": 100.5 + index,
            "volume": 10.0 + index,
        },
    }
    for index in range(5)
)

CANONICAL_BAR_ENTRY = CANONICAL_BARS[0]

BAR_LATER = {
    "event_time": "2026-11-30T10:05:00Z",
    "bar": {"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.5,
            "volume": 15.0},
}

# --- Фиксированные метаданные (детерминизм дампов, сценарий 67) --------------

FIXED_CREATED_AT_UTC = "2026-11-30T00:00:00Z"
FIXED_DATA_SOURCE_ID = "h5_fixture_dataset_v1"

# Канонический execution_run_id для источников/экземпляров, где конкретное
# значение прогона не влияет на проверяемое свойство (сценарии 56-62).
RUN_ID_DEFAULT = "run_h5_default"


def make_profile_mapping(profile_id: str = PROFILE_ID,
                         profile_version: str = "1.0.0",
                         params: "dict | None" = None,
                         strategy_id: str = "h5_pipeline_demo",
                         strategy_version: str = "1.0.0",
                         created_at_utc: str = FIXED_CREATED_AT_UTC):
    """Mapping профиля с явными привязками ParamSpec 1:1 к params
    (прецедент h3_test_fixtures.make_profile_mapping; собственный
    модуль H.5 — тестовые данные H.3-тестов не импортируются)."""
    params = dict(params) if params is not None else dict(PROFILE_PARAMS)
    bindings = []
    for name in sorted(params):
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
        "params": params,
        "created_at_utc": created_at_utc,
    }


class SequentialRunIdGenerator:
    """Детерминированный генератор execution_run_id (программная
    инъекция, ТЗ §6.3; прецедент SequentialIdGenerator H.3):
    'run_h5_0001', 'run_h5_0002', ... — без чтения времени/окружения."""

    def __init__(self, prefix: str = "run_h5") -> None:
        self._prefix = prefix
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter:04d}"


# --- Общие помощники тестов (детерминированные; без времени/сети) ------------

from strategy_runtime.events import make_event  # noqa: E402
from strategy_passports.builder import build_passport  # noqa: E402

H5_TEST_SOURCE = "h5_test_source"

# Каноническая свеча для прямых make_event-конструкций (BAR_CLOSED).
TEST_BAR = {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
            "volume": 10.0}


def make_bar_event(event_id: str, instrument_id: str,
                   execution_run_id: str, sequence_number: int,
                   event_time: str, stream_epoch: int = 1,
                   bar: "dict | None" = None):
    """BAR_CLOSED событие по строгой схеме H.3 (make_event)."""
    return make_event(
        event_id, "BAR_CLOSED", instrument_id, event_time, sequence_number,
        {"bar": dict(bar) if bar is not None else dict(TEST_BAR)},
        H5_TEST_SOURCE, execution_run_id, stream_epoch)


def make_price_event(event_id: str, instrument_id: str,
                     execution_run_id: str, sequence_number: int,
                     event_time: str, price: float = 100.0,
                     stream_epoch: int = 1):
    """MARKET_DATA_UPDATE событие по строгой схеме H.3 (make_event)."""
    return make_event(
        event_id, "MARKET_DATA_UPDATE", instrument_id, event_time,
        sequence_number, {"price": float(price)},
        H5_TEST_SOURCE, execution_run_id, stream_epoch)


def make_reset_event(event_id: str, instrument_id: str,
                     execution_run_id: str, sequence_number: int,
                     event_time: str, stream_epoch: int = 1):
    """RESET_REQUESTED событие (пустой payload по схеме H.3)."""
    return make_event(
        event_id, "RESET_REQUESTED", instrument_id, event_time,
        sequence_number, {}, H5_TEST_SOURCE, execution_run_id,
        stream_epoch)


def register_demo_artifacts(definition_store, profile_store):
    """Регистрация основного fixture-definition и профиля (явные
    хранилища H.2).

    ИДЕМПОТЕНТНО: повторный вызов в том же хранилище (несколько
    сборок одного теста) не создаёт дубликат — определение/профиль
    возвращаются из уже зарегистрированных (тихая замена в принятых
    хранилищах H.2 запрещена, поэтому повторная регистрация недопустима).
    """
    if definition_store.has("h5_pipeline_demo", "1.0.0"):
        document = definition_store.require("h5_pipeline_demo", "1.0.0")
    else:
        document = definition_store.register_from_mapping(H5_TEST_DEFINITION)
    if profile_store.has("h5_pipeline_demo", PROFILE_ID, "1.0.0"):
        profile = profile_store.require("h5_pipeline_demo", PROFILE_ID,
                                        "1.0.0")
    else:
        profile = profile_store.register_from_mapping(make_profile_mapping())
    return document, profile


def register_alt_artifacts(definition_store, profile_store):
    """Регистрация альтернативного fixture-definition и профиля
    (другая стратегия на тех же fixture-блоках); идемпотентно
    (см. register_demo_artifacts)."""
    if definition_store.has("h5_pipeline_alt", "1.0.0"):
        document = definition_store.require("h5_pipeline_alt", "1.0.0")
    else:
        document = definition_store.register_from_mapping(H5_ALT_DEFINITION)
    if profile_store.has("h5_pipeline_alt", ALT_PROFILE_ID, "1.0.0"):
        profile = profile_store.require("h5_pipeline_alt", ALT_PROFILE_ID,
                                        "1.0.0")
    else:
        profile = profile_store.register_from_mapping(make_profile_mapping(
            profile_id=ALT_PROFILE_ID, params=ALT_PROFILE_PARAMS,
            strategy_id="h5_pipeline_alt"))
    return document, profile


def build_passport_for(definition, specification_registry):
    """Паспорт ЗАНОВО из definition+реестра (принятый build_passport
    H.2; готовые паспорта сборщиком не принимаются)."""
    return build_passport(definition, specification_registry)


def assemble_active(assembler, controller, *, figi=FIGI_A, ticker=TICKER_A,
                    execution_run_id=None, **assemble_kwargs):
    """Сборка + ЯВНАЯ активация (RuntimeLifecycleController.activate —
    единственное место orchestration, где выполняется start())."""
    result = assembler.assemble(figi=figi, ticker=ticker,
                                execution_run_id=execution_run_id,
                                **assemble_kwargs)
    activation = controller.activate(result.instance)
    assert activation.from_status == "INITIALIZED"
    assert activation.to_status == "ACTIVE"
    return result


class FreshEnvironment:
    """Полностью свежее (функция-локальное) fixture-окружение для
    повторных прогонов одного конвейера (сценарии 51/65/67/79:
    детерминированные генераторы id -> идентичные идентификаторы).

    Содержит ТОЛЬКО принятые компоненты H.2/H.3 и публичный API H.5;
    fixture-реестр создаётся вызывающей стороной (conftest) и
    переиспользуется.
    """

    def __init__(self, specification_registry, executive_registry):
        from active_selection.manager import ActiveSelectionManager
        from strategy_definitions.store import DefinitionStore
        from parameter_profiles.store import ProfileStore

        from runtime_orchestration import (
            ExecutionRunRegistry,
            InstrumentDirectory,
            RuntimeAssembler,
            RuntimeLifecycleController,
        )
        self.specification_registry = specification_registry
        self.executive_registry = executive_registry
        self.definition_store = DefinitionStore()
        self.profile_store = ProfileStore()
        self.selection = ActiveSelectionManager(
            self.definition_store, self.profile_store,
            specification_registry)
        self.instruments = InstrumentDirectory()
        for figi, ticker, instrument_id in INSTRUMENT_BINDINGS:
            self.instruments.bind(figi=figi, ticker=ticker,
                                  instrument_id=instrument_id)
        self.run_registry = ExecutionRunRegistry(
            id_generator=SequentialRunIdGenerator())
        from strategy_runtime import RuntimeManager, SequentialIdGenerator
        self.manager = RuntimeManager(
            id_generator=SequentialIdGenerator())
        self.assembler = RuntimeAssembler(
            definitions=self.definition_store,
            profiles=self.profile_store,
            selection=self.selection,
            specification_registry=specification_registry,
            executive_registry=executive_registry,
            run_registry=self.run_registry,
            instruments=self.instruments,
            runtime_manager=self.manager,
        )
        self.controller = RuntimeLifecycleController()

    def register_demo_artifacts(self):
        return register_demo_artifacts(self.definition_store,
                                       self.profile_store)

    def assemble_active(self, *, figi=FIGI_A, ticker=TICKER_A,
                        execution_run_id=None, **assemble_kwargs):
        return assemble_active(self.assembler, self.controller,
                               figi=figi, ticker=ticker,
                               execution_run_id=execution_run_id,
                               **assemble_kwargs)
