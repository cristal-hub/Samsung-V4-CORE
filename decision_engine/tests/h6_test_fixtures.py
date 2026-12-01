# decision_engine/tests/h6_test_fixtures.py
# SAMSUNG V4 — STAGE H.6.1. Тестовые фабрики Decision Engine.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Fixture-политика (наследуется от H.3/H.5, [ПРИНЯТО]): E2E/интеграционные
# тесты — ТОЛЬКО каталог H.3 runtime_test_fixture_catalog_v1.json с
# BlockRegistry(allow_fixtures=True) и RUNTIME_TEST_EXECUTORS; никакой
# торговой логики; NOT_A_PROFITABLE_STRATEGY. Унитарные тесты
# вычислителей — чистые входы без Runtime. Рабочий каталог 31 блока
# (SPECIFIED ONLY) в тестовой среде не загружается (прецедент
# CORRECTION C-4 H.5).

from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace
from typing import Any, Dict, Mapping, Optional

import decision_engine as de

# --- пути базы ---------------------------------------------------------------

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_H6_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_H6_ROOT)
_H2_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(
    _REPO_ROOT, "Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

for path in (_H2_ROOT, _H3_ROOT, _REPO_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

RUNTIME_FIXTURE_CATALOG_PATH = os.path.join(
    _H3_ROOT, "runtime_test_blocks", "data",
    "runtime_test_fixture_catalog_v1.json")

FIXED_CREATED_AT_UTC = "2026-11-30T00:00:00Z"

FIGI_A = "FIGI_TEST_A"
TICKER_A = "TICKER_A"
INSTRUMENT_ID_A = "sber"
FIGI_B = "FIGI_TEST_B"
TICKER_B = "TICKER_B"
INSTRUMENT_ID_B = "gazp"

EXECUTION_RUN_A = "run_h6_a"
EXECUTION_RUN_B = "run_h6_b"


def load_fixture_catalog() -> Mapping[str, Any]:
    """Каталог H.3 загружается как ДАННЫЕ (файл не изменяется)."""
    with open(RUNTIME_FIXTURE_CATALOG_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


# --- определение и параметры демо-стратегии (fixture-блоки) -------------------

H6_DEMO_STRATEGY_ID = "h6_decision_demo"

DEMO_BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)

DEMO_PARAMETERS = (
    # ТОЛЬКО параметры уровня definition: dot-имена параметров экземпляров
    # приходят из param_specs блоков каталога (union-набор собирается
    # принятым validate_references — второй механизм запрещён)
    {"name": "entry_value_min", "param_type": "float",
     "required": True,
     "description": "Порог условия mandatory (operand)"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True,
     "description": "Порог veto-условия (operand)"},
    {"name": "entry_count_min", "param_type": "float",
     "required": True,
     "description": "Порог условия scoring-группы (operand)"},
    {"name": "weight_counter", "param_type": "float",
     "minimum": 0.0, "required": True,
     "description": "Вес scoring-группы"},
    {"name": "score_threshold", "param_type": "float",
     "required": True,
     "description": "Порог scoring (имя задаётся в конфигурации H.6)"},
)

DEMO_PARAMS = {
    "const_value.value": 5.0,
    "counter.slope": 2.0,
    "counter.intercept": 1.0,
    "price_delta.scale": 1.0,
    "entry_value_min": 4.0,
    "entry_delta_veto_min": -1.0,
    "entry_count_min": 2.0,
    "weight_counter": 2.0,
    "score_threshold": 1.5,
}


def make_definition_mapping(
    *, strategy_id: str = H6_DEMO_STRATEGY_ID,
    strategy_version: str = "1.0.0",
    blocks=DEMO_BLOCKS,
    parameters=DEMO_PARAMETERS,
    entry_logic: Optional[Mapping[str, Any]] = "DEFAULT",
    exit_logic: Optional[Mapping[str, Any]] = None,
    constraints: Optional[Mapping[str, Any]] = None,
    data_requirements: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Гибкий строитель mapping-definition на fixture-блоках.

    entry_logic="DEFAULT" — каноническая логика демо-стратегии;
    None/dict — кастомное значение."""
    document: Dict[str, Any] = {
        "schema_version": "strategy_definition_v1",
        "strategy_id": strategy_id,
        "strategy_version": strategy_version,
        "family": "trend_following",
        "name": "H.6 Decision Demo",
        "description": ("Техническая инфраструктура решений H.6 на "
                        "fixture-блоках; не является торговой стратегией"),
        "blocks": [dict(block) for block in blocks],
        "parameters": [dict(parameter) for parameter in parameters],
    }
    if entry_logic == "DEFAULT":
        entry_logic = {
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
    if entry_logic is not None:
        document["entry_logic"] = entry_logic
    if exit_logic is not None:
        document["exit_logic"] = exit_logic
    if constraints is not None:
        document["constraints"] = constraints
    if data_requirements is not None:
        document["data_requirements"] = data_requirements
    return document


DEMO_EXIT_LOGIC = {
    "rules": [
        {"rule_id": "r_counter_exit", "instance_id": "counter",
         "priority": 10},
    ],
}


def make_profile_mapping(
    *, profile_id: str = "h6_demo_profile",
    profile_version: str = "1.0.0",
    params: Optional[Mapping[str, Any]] = None,
    strategy_id: str = H6_DEMO_STRATEGY_ID,
    strategy_version: str = "1.0.0",
    created_at_utc: str = FIXED_CREATED_AT_UTC,
) -> Dict[str, Any]:
    """Профиль с привязками 1:1 (dot-имена → block_instance, остальные
    → definition) — по образцу принятых фабрик H.3/H.5.

    params — ТОЧНЫЙ набор параметров профиля (union-набор определения);
    подмешивание DEMO_PARAMS не выполняется (1:1 в обе стороны)."""
    merged = dict(params) if params is not None else dict(DEMO_PARAMS)
    used = set(merged)
    bindings = []
    for name in sorted(merged):
        if "." in name:
            instance_id = name.split(".", 1)[0]
            bindings.append({
                "param_name": name,
                "source": {"kind": "block_instance",
                           "instance_id": instance_id},
            })
        else:
            bindings.append({
                "param_name": name,
                "source": {"kind": "definition"},
            })
    return {
        "schema_version": "parameter_profile_v1",
        "profile_id": profile_id,
        "profile_version": profile_version,
        "strategy_id": strategy_id,
        "strategy_version": strategy_version,
        "param_spec_bindings": bindings,
        "params": {name: merged[name] for name in sorted(merged)},
        "created_at_utc": created_at_utc,
        "notes": None,
    }


# --- реестры (fixture-only, C-4) ------------------------------------------------


def build_specification_registry(*, with_initial_catalog: bool = False):
    """Fixture-only реестр (C-4); опция with_initial_catalog подключает
    ПРИНЯТЫЙ начальный каталог 31 блока (только чтение принятых данных,
    без изменений) — необходима исключительно группе F: exit-правила
    требуют блоков семейства position_management_exit [ФАКТ контракта
    H.2 validate_references], а все блоки начального каталога имеют
    статус SPECIFIED и в Runtime НЕ исполняются (в E2E не участвуют)."""
    from block_registry.registry import BlockRegistry
    from block_registry.catalog import (load_catalog_into_registry,
                                        register_initial_catalog)
    registry = BlockRegistry(allow_fixtures=True)
    if with_initial_catalog:
        register_initial_catalog(registry)
    load_catalog_into_registry(load_fixture_catalog(), registry)
    return registry


def build_executive_registry(specification_registry):
    from strategy_runtime.blocks import ExecutiveBlockRegistry
    from runtime_test_blocks.technical import RUNTIME_TEST_EXECUTORS
    executive = ExecutiveBlockRegistry()
    for executor in RUNTIME_TEST_EXECUTORS:
        executive.register(executor,
                           specification_registry=specification_registry)
    return executive


# --- сборка движка ----------------------------------------------------------------


def build_engine(
    definition_mapping: Mapping[str, Any],
    params: Optional[Mapping[str, Any]] = None,
    *, profile_id: str = "h6_demo_profile",
    condition_bindings: Optional[Mapping[str, str]] = None,
    rule_bindings: Optional[Mapping[str, str]] = None,
    scoring_threshold_param: Optional[str] = "score_threshold",
    cadence_mode: Optional[str] = None,
    policy_version: Optional[str] = None,
    instance=None,
    state=None,
    journal=None,
    specification_registry=None,
) -> Any:
    """DecisionEngine из mapping + параметров профиля (fixture-среда)."""
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile

    registry = (specification_registry if specification_registry
                is not None else build_specification_registry())
    document = DefinitionDocument.from_mapping(definition_mapping)
    # Профиль обязан покрывать union-набор параметров определения ТОЧНО
    # (bindings 1:1 в обе стороны — принятый контракт validate_profile).
    # Желаемые параметры фильтруются по union-набору; отсутствие
    # обязательного параметра — ошибка сборки теста (fail-closed).
    from strategy_definitions.validate import collect_param_universe
    universe = collect_param_universe(document, registry)
    desired = params if params is not None else DEMO_PARAMS
    missing = sorted(name for name in universe if name not in desired)
    if missing:
        raise ValueError(
            "параметры теста не покрывают union-набор определения: "
            f"отсутствуют {missing}")
    effective_params = {name: desired[name] for name in sorted(universe)}
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        profile_id=profile_id, params=effective_params,
        strategy_id=document.strategy_id,
        strategy_version=document.strategy_version))
    effective_condition_bindings: Dict[str, str] = dict(
        DEMO_CONDITION_BINDINGS)
    if condition_bindings:
        effective_condition_bindings.update(condition_bindings)
    config = DecisionConfigFactory(
        condition_bindings=effective_condition_bindings,
        rule_bindings=rule_bindings,
        scoring_threshold_param=scoring_threshold_param,
        cadence_mode=cadence_mode,
        policy_version=policy_version)
    return de.DecisionEngine(config, document, profile, registry,
                             instance=instance, state=state,
                             journal=journal)


def DecisionConfigFactory(
    *, condition_bindings=None, rule_bindings=None,
    scoring_threshold_param=None, cadence_mode=None,
    policy_version=None) -> de.DecisionConfig:
    kwargs: Dict[str, Any] = {
        "output_bindings": de.DecisionOutputBinding(
            condition_bindings=condition_bindings or {},
            rule_bindings=rule_bindings or {}),
        "scoring_threshold_param": scoring_threshold_param,
    }
    if cadence_mode is not None:
        kwargs["cadence_mode"] = cadence_mode
    if policy_version is not None:
        kwargs["policy_version"] = policy_version
    return de.DecisionConfig(**kwargs)


# ЯВНЫЕ привязки выходов тестов для МНОГОВЫХОДНОГО fixture-блока
# test_linear_counter (count/linear_value): P-1/P-2 — владелец
# (тесты) обязан объявить привязку; выбор фиксируется здесь,
# движок валидирует fail-closed. Одновыходные блоки
# (test_const_output → value, test_last_price_delta → delta)
# привязок не требуют (P-2).
DEMO_CONDITION_BINDINGS: Dict[str, str] = {
    "c_count_enough": "count",       # DEFAULT-логика демо-стратегии
    "c_count": "count",
    "c_cross": "linear_value",
    "c_cross_10": "linear_value",
    "c_cross_20": "linear_value",
    "c_alpha": "linear_value",
    "c_beta": "linear_value",
    "c_linear": "linear_value",
    "c_count_missing": "count",
}


# --- объект-экземпляр для унитарных тестов --------------------------------------


class FakeInstance:
    """Duck-typed RuntimeInstance (только публичные свойства, которые
    читает DecisionEngine/DecisionInput). Используется в унитарных
    тестах без Runtime; identity-хеши согласуются с движком."""

    def __init__(self, *, runtime_instance_id: str = "rti_h6_unit",
                 instrument_id: str = INSTRUMENT_ID_A,
                 execution_run_id: str = EXECUTION_RUN_A,
                 profile_hash: str = "",
                 config_hash: str = "",
                 definition_hash: str = "") -> None:
        self.runtime_instance_id = runtime_instance_id
        self.instrument_id = instrument_id
        self.execution_run_id = execution_run_id
        self.profile_hash = profile_hash
        self.config_hash = config_hash
        self.definition_hash = definition_hash


def instance_for(engine, *, runtime_instance_id: str = "rti_h6_unit",
                 instrument_id: str = INSTRUMENT_ID_A,
                 execution_run_id: str = EXECUTION_RUN_A) -> FakeInstance:
    """FakeInstance, согласованный с identity движка (P-17)."""
    return FakeInstance(
        runtime_instance_id=runtime_instance_id,
        instrument_id=instrument_id,
        execution_run_id=execution_run_id,
        profile_hash=engine.profile_hash,
        config_hash=engine.config_hash,
        definition_hash=engine.definition_sha256,
    )


# --- события и исходы доставки ----------------------------------------------------


def make_bar_event(event_id: str, *, instrument_id: str = INSTRUMENT_ID_A,
                   execution_run_id: str = EXECUTION_RUN_A,
                   sequence_number: int = 1, stream_epoch: int = 1,
                   open_: float = 100.0, high: float = 101.0,
                   low: float = 99.0, close: float = 100.5,
                   volume: float = 10.0,
                   event_time: str = "2026-11-30T10:00:00Z",
                   source: str = "h6_test"):
    from strategy_runtime.events import make_event, RuntimeEventType
    return make_event(
        event_id=event_id, event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=instrument_id, event_time=event_time,
        sequence_number=sequence_number,
        payload={"bar": {"open": open_, "high": high, "low": low,
                         "close": close, "volume": volume}},
        source=source, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch)


def make_price_event(event_id: str, *, price: float = 100.0,
                     instrument_id: str = INSTRUMENT_ID_A,
                     execution_run_id: str = EXECUTION_RUN_A,
                     sequence_number: int = 1, stream_epoch: int = 1,
                     event_time: str = "2026-11-30T10:00:00Z",
                     source: str = "h6_test"):
    from strategy_runtime.events import make_event, RuntimeEventType
    return make_event(
        event_id=event_id, event_type=RuntimeEventType.MARKET_DATA_UPDATE,
        instrument_id=instrument_id, event_time=event_time,
        sequence_number=sequence_number, payload={"price": price},
        source=source, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch)


def make_session_event(event_id: str, *, started: bool = True,
                       instrument_id: str = INSTRUMENT_ID_A,
                       execution_run_id: str = EXECUTION_RUN_A,
                       sequence_number: int = 1, stream_epoch: int = 1,
                       event_time: str = "2026-11-30T10:00:00Z",
                       source: str = "h6_test"):
    from strategy_runtime.events import make_event, RuntimeEventType
    return make_event(
        event_id=event_id,
        event_type=(RuntimeEventType.SESSION_STARTED if started
                    else RuntimeEventType.SESSION_ENDED),
        instrument_id=instrument_id, event_time=event_time,
        sequence_number=sequence_number, payload={},
        source=source, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch)


def make_reset_event(event_id: str, *, instrument_id: str = INSTRUMENT_ID_A,
                     execution_run_id: str = EXECUTION_RUN_A,
                     sequence_number: int = 1, stream_epoch: int = 1,
                     event_time: str = "2026-11-30T10:00:00Z",
                     source: str = "h6_test"):
    from strategy_runtime.events import make_event, RuntimeEventType
    return make_event(
        event_id=event_id, event_type=RuntimeEventType.RESET_REQUESTED,
        instrument_id=instrument_id, event_time=event_time,
        sequence_number=sequence_number, payload={},
        source=source, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch)


def accepted_outcome(runtime_instance_id: str, *, kind: str = "event",
                     state_version_after: int = 1,
                     stream_epoch_after: int = 1,
                     reason_code: str = "OK"):
    from runtime_orchestration.dispatcher import DispatchOutcome
    return DispatchOutcome(
        runtime_instance_id=runtime_instance_id, accepted=True, kind=kind,
        state_version_after=state_version_after,
        stream_epoch_after=stream_epoch_after, reason_code=reason_code,
        error=None)


def rejected_outcome(reason_code: str = "H3_REJECTED", *,
                     runtime_instance_id: Optional[str] = "rti_h6_unit",
                     error: Optional[str] = None):
    from runtime_orchestration.dispatcher import DispatchOutcome
    return DispatchOutcome(
        runtime_instance_id=runtime_instance_id, accepted=False,
        kind=None, state_version_after=None, stream_epoch_after=None,
        reason_code=reason_code, error=error)


def unit_input(engine, event, block_outputs, *, instance=None,
               state_version_after: int = 1, kind: str = "event",
               runtime_instance_id: str = "rti_h6_unit",
               instrument_id: str = INSTRUMENT_ID_A,
               execution_run_id: str = EXECUTION_RUN_A):
    """DecisionInput для унитарных вызовов decide() без Runtime.

    Экземпляр (FakeInstance) согласуется с identity движка (P-17);
    outcome — accepted DispatchOutcome с согласованными epoch."""
    if instance is None:
        instance = instance_for(
            engine, runtime_instance_id=runtime_instance_id,
            instrument_id=instrument_id, execution_run_id=execution_run_id)
    if kind == "reset":
        outcome = accepted_outcome(
            instance.runtime_instance_id, kind="reset",
            state_version_after=state_version_after,
            stream_epoch_after=event.stream_epoch + 1)
        stream_epoch = event.stream_epoch + 1
    else:
        outcome = accepted_outcome(
            instance.runtime_instance_id,
            state_version_after=state_version_after,
            stream_epoch_after=event.stream_epoch)
        stream_epoch = event.stream_epoch
    return de.DecisionInput(
        kind=kind, instance=instance, event=event, outcome=outcome,
        block_outputs=block_outputs,
        runtime_instance_id=instance.runtime_instance_id,
        instrument_id=instance.instrument_id,
        execution_run_id=instance.execution_run_id,
        state_version_after=state_version_after,
        stream_epoch=stream_epoch)


# --- сквозная среда H.2 → H.3 → H.5 → H.6 (L-группа) -------------------------------


def build_e2e(*, params: Optional[Mapping[str, Any]] = None,
              definition_mapping: Optional[Mapping[str, Any]] = None,
              figi: str = FIGI_A, ticker: str = TICKER_A,
              instrument_id: str = INSTRUMENT_ID_A,
              execution_run_id: Optional[str] = None,
              condition_bindings: Optional[Mapping[str, str]] = None,
              rule_bindings: Optional[Mapping[str, str]] = None,
              scoring_threshold_param: Optional[str] = "score_threshold",
              cadence_mode: Optional[str] = None,
              profile_id: str = "h6_demo_profile") -> SimpleNamespace:
    """Полная цепочка: stores → assembler → activate → engine.

    Возвращает namespace со всеми участниками цепочки. H.3/H.5 не
    изменяются; fixture-only среда (C-4)."""
    from strategy_definitions.store import DefinitionStore
    from parameter_profiles.store import ProfileStore
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from active_selection.manager import ActiveSelectionManager
    from runtime_orchestration import (
        InstrumentDirectory,
        ExecutionRunRegistry,
        RuntimeAssembler,
        RuntimeLifecycleController,
        EventDispatcher,
        SequentialEventLoop,
    )
    from strategy_runtime.identity import SequentialIdGenerator
    from strategy_runtime.manager import RuntimeManager

    class SequentialRunIds:
        def __init__(self, prefix: str = "run_h6") -> None:
            self._prefix = prefix
            self._counter = 0

        def __call__(self) -> str:
            self._counter += 1
            return f"{self._prefix}_{self._counter:04d}"

    specification_registry = build_specification_registry()
    executive_registry = build_executive_registry(specification_registry)
    definition_store = DefinitionStore()
    profile_store = ProfileStore()
    document = DefinitionDocument.from_mapping(
        definition_mapping or make_definition_mapping())
    profile = ParameterProfile.from_mapping(make_profile_mapping(
        profile_id=profile_id, params=params,
        strategy_id=document.strategy_id,
        strategy_version=document.strategy_version))
    definition_store.register(document)
    profile_store.register(profile)
    selection = ActiveSelectionManager(definition_store, profile_store,
                                       specification_registry)
    instruments = InstrumentDirectory()
    instruments.bind(figi=figi, ticker=ticker, instrument_id=instrument_id)
    run_registry = ExecutionRunRegistry(id_generator=SequentialRunIds())
    manager = RuntimeManager(id_generator=SequentialIdGenerator())
    assembler = RuntimeAssembler(
        definitions=definition_store, profiles=profile_store,
        selection=selection, specification_registry=specification_registry,
        executive_registry=executive_registry, run_registry=run_registry,
        instruments=instruments, runtime_manager=manager)
    controller = RuntimeLifecycleController()

    assemble_kwargs: Dict[str, Any] = {"figi": figi, "ticker": ticker}
    if execution_run_id is not None:
        assemble_kwargs["execution_run_id"] = execution_run_id
    assembled = assembler.assemble(
        strategy_id=document.strategy_id,
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
        data_source_id="h6_fixture_source",
        **assemble_kwargs)
    instance = assembled.instance
    activation = controller.activate(instance)
    assert activation.to_status == "ACTIVE"

    engine = build_engine(
        definition_mapping or make_definition_mapping(),
        params=params, profile_id=profile.profile_id,
        condition_bindings=condition_bindings,
        rule_bindings=rule_bindings,
        scoring_threshold_param=scoring_threshold_param,
        cadence_mode=cadence_mode, instance=instance)
    adapter = de.DecisionInputAdapter(state=engine.state)
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance},
        run_registry=run_registry)
    loop = SequentialEventLoop(dispatcher=dispatcher)

    from runtime_orchestration import InMemoryBarSource
    bar_source = InMemoryBarSource(
        instrument_id=instrument_id,
        execution_run_id=assembled.run_spec.execution_run_id)

    return SimpleNamespace(
        specification_registry=specification_registry,
        executive_registry=executive_registry,
        definition=document, profile=profile,
        definition_store=definition_store, profile_store=profile_store,
        selection=selection, instruments=instruments,
        run_registry=run_registry, manager=manager, assembler=assembler,
        controller=controller, instance=instance,
        assembled=assembled, run_spec=assembled.run_spec,
        engine=engine, adapter=adapter, dispatcher=dispatcher,
        loop=loop, bar_source=bar_source,
    )


def run_batch_through_engine(env, batch) -> Any:
    """Канонический glue-сценарий ТЗ §6: loop → align → decide/journal."""
    result = env.loop.run(batch)
    pairs = env.adapter.align(batch, result)
    decisions = []
    for event, outcome in pairs:
        if outcome.accepted:
            decision_input = env.adapter.build_input(
                instance=env.instance, event=event, outcome=outcome)
            decision = env.engine.decide(decision_input)
            decisions.append((event, outcome, decision))
        elif outcome.kind == "reset":
            decision_input = env.adapter.build_input(
                instance=env.instance, event=event, outcome=outcome)
            decision = env.engine.decide(decision_input)
            decisions.append((event, outcome, decision))
        else:
            env.engine.journal.append_delivery_failure(
                event, outcome,
                runtime_instance_id=outcome.runtime_instance_id)
            decisions.append((event, outcome, None))
    return SimpleNamespace(result=result, pairs=pairs, decisions=decisions)


def canonical_bars(*, count: int = 5, base: float = 100.0,
                   step: float = 1.0, start_hour: int = 10) -> list:
    """Детерминированный набор баров для InMemoryBarSource."""
    bars = []
    for index in range(count):
        close = base + step * index
        minute = index % 60
        hour = start_hour + index // 60
        bars.append({
            "event_time": f"2026-11-30T{hour:02d}:{minute:02d}:00Z",
            "bar": {"open": close, "high": close + 1.0,
                    "low": close - 1.0, "close": close,
                    "volume": 10 + index},
        })
    return bars
