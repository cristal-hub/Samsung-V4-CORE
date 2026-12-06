# virtual_execution/tests/stack.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — тестовый стек полной
# цепочки принятых компонентов (H.2 -> H.3 -> H.5 -> H.6 -> H.7.0 ->
# H.7.1 -> H.7.2.5 -> H.7.3.1) + H7.5 ExecutionEngine/composition root
# на ИСКЛЮЧИТЕЛЬНО публичных API.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ПРАВИЛА (ТЗ §9):
#   * тесты используют РЕАЛЬНЫЕ публичные API upstream-компонентов;
#     VPM/Risk Gate/H5/H3 НЕ мокаются для сквозных гарантий
#     (unit-даблы допускаются ТОЛЬКО для изолированных provider/policy
#     тестов и не подменяют проверяемый контракт);
#   * fixture-блоки — РОВНО принятый каталог H.3
#     runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json
#     (allow_fixtures=True; рабочий каталог НЕ загружается);
#   * детерминированность: фиксированные метки, программные генераторы
#     id, никаких случайных значений/wall-clock/сети;
#   * единственное задокументированное исключение приватности —
#     регистрация slot-identity VPM (`_register_slot_identity`;
#     публичного канала регистрации слотов в H7.3.1 не существует;
#     прецедент принятых тест-фабрик virtual_position/tests/
#     vpm_test_helpers.py:193-204 и GATE-2 harness env.py).
#
# Тестовый модуль НЕ является production-кодом; импорты
# runtime_orchestration/strategy_runtime здесь легальны (запрет ED-19
# действует на пакет virtual_execution/, не на тесты).

from __future__ import annotations

import json
import os
from types import SimpleNamespace
from typing import Any, Dict, Mapping, Sequence, Tuple

# --- H.2 (интегрированная база) ---------------------------------------------
from block_registry.registry import BlockRegistry
from block_registry.catalog import load_catalog_document, \
    load_catalog_into_registry
from strategy_definitions.store import DefinitionStore
from strategy_definitions.model import DefinitionDocument
from parameter_profiles.store import ProfileStore
from parameter_profiles.model import ParameterProfile
from parameter_profiles.validate import validate_profile
from active_selection.manager import ActiveSelectionManager

# --- H.3 (поставка strategy_runtime) ----------------------------------------
from strategy_runtime import (
    ExecutiveBlockRegistry,
    RuntimeManager,
    SequentialIdGenerator,
)
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS
from strategy_runtime.events import RuntimeEvent, make_event

# --- H.5 (runtime_orchestration) --------------------------------------------
from runtime_orchestration import (
    EventDispatcher,
    ExecutionRunRegistry,
    InMemoryBarSource,
    InstrumentDirectory,
    RuntimeAssembler,
    RuntimeLifecycleController,
    SequentialEventLoop,
)
from runtime_orchestration.event_loop import deterministic_stream_merge

# --- H.6 / H.7.0 / H.7.1 / H.7.2.5 / H.7.3.1 --------------------------------
import decision_engine as de
import decision_stream as ds
import risk_gate as rg
import signal_interpretation as si
import virtual_position as vp
from virtual_position.dictionaries import EVENT_TIME_ABSENT_DECLARED

# --- H.7.5 (тестируемый пакет) ----------------------------------------------
import virtual_execution as ve
from virtual_execution.composition import (
    ExecutionCompositionRoot,
    VpmPositionStateSource,
)

# --- канонические fixture-данные --------------------------------------------

PROVIDER_SOURCE = "h75_impl_test_provider"
POLICY_VERSION = "h75_impl_policy_v1"
EXECUTION_POLICY_VERSION = "h75_impl_execution_v1"

RISK_CONSTRAINTS: Mapping[str, Mapping[str, Any]] = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 5},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": False, "limit": 100000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": False, "limit": 1000000.0},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -100000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": False, "limit": 10},
}

FIGI_X = "FIGI_H75_X"
TICKER_X = "TICKER_H75_X"
INSTRUMENT_X = "inst_x"
FIGI_Y = "FIGI_H75_Y"
TICKER_Y = "TICKER_H75_Y"
INSTRUMENT_Y = "inst_y"

INSTRUMENT_BINDINGS: Tuple[Tuple[str, str, str], ...] = (
    (FIGI_X, TICKER_X, INSTRUMENT_X),
    (FIGI_Y, TICKER_Y, INSTRUMENT_Y),
)

STRATEGY_ID = "h75_impl_demo"
STRATEGY_VERSION = "1.0.0"
PROFILE_ID = "h75_impl_profile"
PROFILE_VERSION = "1.0.0"
FIXED_DATA_SOURCE_ID = "h75_impl_fixture_dataset_v1"

BLOCKS: Tuple[Mapping[str, str], ...] = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)

PARAMETERS: Tuple[Mapping[str, Any], ...] = (
    {"name": "entry_value_min", "param_type": "float", "required": True,
     "description": "Порог mandatory-условия"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True, "description": "Порог veto-условия"},
    {"name": "entry_count_min", "param_type": "float", "required": True,
     "description": "Порог scoring-группы"},
    {"name": "weight_counter", "param_type": "float", "minimum": 0.0,
     "required": True, "description": "Вес scoring-группы"},
    {"name": "score_threshold", "param_type": "float", "required": True,
     "description": "Порог scoring"},
)

ENTRY_LOGIC: Mapping[str, Any] = {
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

PARAMS: Mapping[str, Any] = {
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


def make_definition_mapping() -> Dict[str, Any]:
    return {
        "schema_version": "strategy_definition_v1",
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "family": "trend_following",
        "name": "H7.5 Impl Demo",
        "description": ("Технический fixture тестов реализации H7.5 на "
                        "блоках каталога H.3; не является торговой "
                        "стратегией"),
        "blocks": [dict(block) for block in BLOCKS],
        "parameters": [dict(parameter) for parameter in PARAMETERS],
        "entry_logic": ENTRY_LOGIC,
    }


def make_profile_mapping() -> Dict[str, Any]:
    merged = dict(PARAMS)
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
        "profile_id": PROFILE_ID,
        "profile_version": PROFILE_VERSION,
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "param_spec_bindings": bindings,
        "params": {name: merged[name] for name in sorted(merged)},
        "created_at_utc": "2026-12-06T00:00:00Z",
    }


def bar_entry(index: int, *, base: float = 100.0) -> Mapping[str, Any]:
    close = base + index
    return {
        "event_time": f"2026-12-01T10:{index:02d}:00Z",
        "bar": {"open": close, "high": close + 1.0, "low": close - 1.0,
                "close": close, "volume": 10.0 + index},
    }


TEST_BAR = {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
            "volume": 10.0}


def make_bar_event(event_id: str, instrument_id: str,
                   execution_run_id: str, sequence_number: int,
                   event_time: str, stream_epoch: int = 1,
                   bar: "Mapping[str, Any] | None" = None) -> RuntimeEvent:
    return make_event(
        event_id, "BAR_CLOSED", instrument_id, event_time,
        sequence_number,
        {"bar": dict(bar) if bar is not None else dict(TEST_BAR)},
        "h75_impl_fixture_source", execution_run_id, stream_epoch)


def make_tick_event(event_id: str, instrument_id: str,
                    execution_run_id: str, sequence_number: int,
                    event_time: str, price: float = 100.5,
                    stream_epoch: int = 1) -> RuntimeEvent:
    return make_event(
        event_id, "MARKET_DATA_UPDATE", instrument_id, event_time,
        sequence_number, {"price": float(price)},
        "h75_impl_fixture_source", execution_run_id, stream_epoch)


def make_reset_event(event_id: str, instrument_id: str,
                     execution_run_id: str, sequence_number: int,
                     event_time: str, stream_epoch: int = 1) -> RuntimeEvent:
    return make_event(
        event_id, "RESET_REQUESTED", instrument_id, event_time,
        sequence_number, {}, "h75_impl_fixture_source", execution_run_id,
        stream_epoch)


class SequentialRunIds:
    def __init__(self, prefix: str = "run_h75") -> None:
        self._prefix = prefix
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter:04d}"


class SequentialInstanceIds:
    def __init__(self, prefix: str = "rti_h75") -> None:
        self._prefix = prefix
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._prefix}_{self._counter:04d}"


# --- сборка risk profile / position policy -----------------------------------


def build_risk_profile() -> rg.RiskProfile:
    import validators.canonical as vc
    from risk_gate.policy import ConstraintSpec

    specs = {
        group: ConstraintSpec(enabled=spec["enabled"],
                              limit=spec["limit"])
        for group, spec in RISK_CONSTRAINTS.items()
    }
    payload = {
        "profile_id": "h75_impl_risk_profile",
        "risk_policy_version": POLICY_VERSION,
        "constraints": {
            group: spec.as_dict() for group, spec in sorted(specs.items())
        },
    }
    return rg.RiskProfile(
        risk_policy_sha256=vc.canonical_sha256(payload),
        profile_id="h75_impl_risk_profile",
        risk_policy_version=POLICY_VERSION,
        constraints=specs,
    )


def build_position_policy() -> vp.PositionOperationPolicy:
    return vp.build_policy(
        position_policy_version=POLICY_VERSION,
        direction_policy={
            "mode": "OWNER_MAPPING",
            "mappings": {
                INSTRUMENT_X: "LONG",
                INSTRUMENT_Y: "LONG",
            },
            "direction_policy_version": "dir_v1",
        },
        quantity_policy={
            "mode": "OWNER_FIXED_VALUE",
            "fixed_value": 10.0,
            "mappings": {},
            "quantity_policy_version": "qty_v1",
        },
        price_policy={
            "basis": "OWNER_EXPLICIT",
            "provider_versions": [PROVIDER_SOURCE],
            "price_policy_version": "price_v1",
        },
        precision_policy={
            "rounding": "NONE", "tick_size": None,
            "price_precision": None,
            "precision_policy_version": "prec_v1",
        },
        fees_policy={
            "mode": "PER_TRANSITION_AMOUNT",
            "entry_fee_amount": 2.0, "exit_fee_amount": 3.0,
            "fee_policy_version": "fees_v1",
        },
        units_policy={
            "quantity_unit": "shares", "price_currency": "USD",
            "value_unit": "USD", "units_policy_version": "u_v1",
        },
        open_position_policy={"mode": "ENTRY_IGNORED_POSITION_OPEN"},
        reset_clearing_policy={"mode": "WITHOUT_REALIZATION"},
        valuation_policy={
            "exposure_basis": "MARK_PRICE",
            "scope": "RUNTIME_INSTANCE",
            "flat_exposure": "ZERO_WHEN_CONFIRMED",
        },
        period_policy={
            "period": "STREAM_EPOCH",
            "streak_rules": {"LOSS": "INCREMENT", "WIN": "RESET_TO_ZERO",
                             "BREAKEVEN": "UNCHANGED",
                             "RESET_CLEARING": "UNCHANGED"},
        },
    )


def risk_context_factory(fields: Mapping[str, Any]) -> rg.RiskContext:
    """PD-16 glue-адаптер RiskContext (F-1 СТРОГО; раздел
    PORTFOLIO_POSITIONS из публичного position_view; отсутствие данных
    ≠ ноль)."""
    import validators.canonical as vc
    sha = vc.canonical_sha256(dict(fields))
    return rg.RiskContext(risk_context_sha256=sha, **dict(fields))


# --- полная сборка стека -------------------------------------------------------


def load_fixture_specification_registry() -> BlockRegistry:
    import runtime_test_blocks
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    return registry


class H75Stack:
    """Полное тестовое окружение одного прогона (реальные компоненты +
    H7.5 движок/composition root)."""

    def __init__(self, *, layout: Sequence[Tuple[str, str]],
                 execution_enabled: bool = True,
                 instance_id_prefix: str = "rti",
                 execution_config: "ve.ExecutionConfig | None" = None,
                 price_provider: "ve.PriceEvidenceProvider | None" = None,
                 engine: "ve.ExecutionEngine | None" = None,
                 journal: "ve.ExecutionJournal | None" = None) -> None:
        self.specification_registry = load_fixture_specification_registry()
        self.executive_registry = ExecutiveBlockRegistry()
        for executor in RUNTIME_TEST_EXECUTORS:
            self.executive_registry.register(
                executor, specification_registry=self.specification_registry)

        self.definition_mapping = make_definition_mapping()
        self.profile_mapping = make_profile_mapping()
        self.definition = DefinitionDocument.from_mapping(
            self.definition_mapping)
        self.profile = ParameterProfile.from_mapping(self.profile_mapping)
        self.definition_store = DefinitionStore()
        self.profile_store = ProfileStore()
        self.definition_store.register(self.definition)
        self.profile_store.register(self.profile)
        self.selection = ActiveSelectionManager(
            self.definition_store, self.profile_store,
            self.specification_registry)

        self.instruments = InstrumentDirectory()
        for figi, ticker, instrument_id in INSTRUMENT_BINDINGS:
            self.instruments.bind(figi=figi, ticker=ticker,
                                  instrument_id=instrument_id)

        self.run_registry = ExecutionRunRegistry(
            id_generator=SequentialRunIds())
        self.manager = RuntimeManager(
            id_generator=SequentialIdGenerator(prefix=instance_id_prefix))

        self.assembler = RuntimeAssembler(
            definitions=self.definition_store,
            profiles=self.profile_store,
            selection=self.selection,
            specification_registry=self.specification_registry,
            executive_registry=self.executive_registry,
            run_registry=self.run_registry,
            instruments=self.instruments,
            runtime_manager=self.manager,
        )
        self.controller = RuntimeLifecycleController()

        self.instances: Dict[str, Any] = {}
        figi_by_instrument = {instrument: (figi, ticker)
                              for figi, ticker, instrument
                              in INSTRUMENT_BINDINGS}
        for instrument_id, run_id in layout:
            figi, ticker = figi_by_instrument[instrument_id]
            assembled = self.assembler.assemble(
                figi=figi, ticker=ticker,
                execution_run_id=run_id,
                strategy_id=STRATEGY_ID,
                profile_id=PROFILE_ID,
                profile_version=PROFILE_VERSION,
                data_source_id=FIXED_DATA_SOURCE_ID,
            )
            instance = assembled.instance
            activation = self.controller.activate(instance)
            if activation.to_status != "ACTIVE":
                raise RuntimeError("stack: активация не достигла ACTIVE")
            self.instances[instance.runtime_instance_id] = instance

        self.layout = list(layout)
        self.rids: Tuple[str, ...] = tuple(sorted(self.instances))

        # --- H.5: диспетчер + цикл ----------------------------------------
        self.dispatcher = EventDispatcher(
            instances=dict(self.instances),
            run_registry=self.run_registry)
        self.loop = SequentialEventLoop(dispatcher=self.dispatcher)

        # --- H.6 ------------------------------------------------------------
        self.decision_engine = de.DecisionEngine(
            de.DecisionConfig(
                output_bindings=de.DecisionOutputBinding(
                    condition_bindings={"c_count_enough": "count"}),
                scoring_threshold_param="score_threshold"),
            self.definition, self.profile,
            self.specification_registry)
        self.adapter = de.DecisionInputAdapter(
            state=self.decision_engine.state)

        # --- H.7.0 ------------------------------------------------------------
        self.reader = ds.DecisionStreamReader(
            bindings={rid: self.instances[rid] for rid in self.rids})

        # --- H.7.1 / H.7.2.5 ----------------------------------------------------
        self.interpreter = si.SignalInterpreter()
        self.gate = rg.RiskGate()
        self.risk_profile = build_risk_profile()
        for rid in self.rids:
            self.gate.set_profile(rid, self.risk_profile)

        # --- H.7.3.1: VPM + slot-identity ------------------------------------
        self.position_policy = build_position_policy()
        self.vpm = vp.VirtualPositionManager(policy=self.position_policy)
        self._register_slots()

        # --- H.7.5 ------------------------------------------------------------
        self.execution_config = execution_config or ve.ExecutionConfig(
            execution_policy_version=EXECUTION_POLICY_VERSION,
            execution_enabled=execution_enabled)
        self.price_provider = price_provider or ve.NextBarOpenPriceProvider(
            source=PROVIDER_SOURCE)
        self.engine = engine or ve.ExecutionEngine(
            policy=self.position_policy, config=self.execution_config,
            state_source=VpmPositionStateSource(self.vpm),
            journal=journal)
        self.composition = ExecutionCompositionRoot(
            position_policy=self.position_policy,
            execution_config=self.execution_config,
            position_manager=self.vpm,
            event_loop=self.loop,
            decision_input_adapter=self.adapter,
            decision_engine=self.decision_engine,
            stream_reader=self.reader,
            signal_interpreter=self.interpreter,
            risk_gate=self.gate,
            risk_context_factory=risk_context_factory,
            stream_merge=deterministic_stream_merge,
            instance_reactivator=self._reactivate,
            instance_resolver=lambda rid: self.instances[rid],
            price_provider=self.price_provider,
            engine=self.engine,
        )
        self._bar_sources: Dict[Tuple[str, str], InMemoryBarSource] = {}

    # --- slot-identity (задокументированное исключение) --------------------

    def _register_slots(self) -> None:
        identity = vp.SlotIdentity(
            definition_sha256=self.decision_engine.definition_sha256,
            profile_hash=self.decision_engine.profile_hash)
        for rid in self.rids:
            self.vpm._register_slot_identity(rid, identity)

    def _reactivate(self, rid: str) -> Mapping[str, Any]:
        """R-5 владельческая интервенция: полный публичный цикл
        RuntimeLifecycleController (reinitialize -> activate)."""
        instance = self.instances.get(rid)
        if instance is None:
            return {"runtime_instance_id": rid, "skipped": True}
        from_status = instance.lifecycle_status.value
        self.controller.reinitialize(instance)
        mid_status = instance.lifecycle_status.value
        activation = self.controller.activate(instance)
        return {
            "runtime_instance_id": rid,
            "from_status": from_status,
            "reinitialized_to": mid_status,
            "activated_to": activation.to_status,
        }

    # --- события/источники ----------------------------------------------------

    def bar_source(self, instrument_id: str,
                   execution_run_id: str) -> InMemoryBarSource:
        key = (instrument_id, execution_run_id)
        source = self._bar_sources.get(key)
        if source is None:
            source = InMemoryBarSource(
                instrument_id=instrument_id,
                execution_run_id=execution_run_id)
            self._bar_sources[key] = source
        return source

    def events_for_bars(self, instrument_id: str, execution_run_id: str,
                        indices: Sequence[int]) -> list:
        source = self.bar_source(instrument_id, execution_run_id)
        source.load_bars([bar_entry(index) for index in indices])
        return list(source.events())

    def primary_rid(self) -> str:
        return self.rids[0]

    def primary_instrument(self) -> str:
        return self.layout[0][0]

    def primary_run_id(self) -> str:
        return self.layout[0][1]


__all__ = [
    "PROVIDER_SOURCE",
    "EXECUTION_POLICY_VERSION",
    "INSTRUMENT_X",
    "INSTRUMENT_Y",
    "H75Stack",
    "build_risk_profile",
    "build_position_policy",
    "risk_context_factory",
    "make_bar_event",
    "make_tick_event",
    "make_reset_event",
    "bar_entry",
    "TEST_BAR",
]
