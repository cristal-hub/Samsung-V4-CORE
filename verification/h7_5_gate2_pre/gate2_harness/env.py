# verification/h7_5_gate2_pre/gate2_harness/env.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — детерминированная
# сборка ПОЛНОЙ цепочки принятых компонентов (H.2 -> H.3 -> H.5 -> H.6
# -> H.7.0 -> H.7.1 -> H.7.2.5 -> H.7.3.1) на ИСКЛЮЧИТЕЛЬНО публичных
# API (Pre-implementation proof; EVENT_ORDERING §5.7.1).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# ИНВАРИАНТЫ СБОРКИ (ТЗ GATE-2 PRE §7):
#   * каждое сравниваемое окружение собирается ЗАНОВО из идентичных
#     fixture-данных (никаких повторных прогонов на уже изменённом
#     runtime — ТЗ §7.5);
#   * все генераторы id — программные инъекции с детерминированными
#     последовательностями => идентичные runtime_instance_id /
#     execution_run_id во всех окружениях одной сборки;
#   * никакой торговой логики: fixture-блоки каталога H.3
#     (allow_fixtures=True; рабочий каталог НЕ загружается —
#     прецедент CORRECTION C-4);
#   * НИКАКИХ приватных атрибутов принятых компонентов, КРОМЕ
#     задокументированного исключения: регистрация slot-identity VPM
#     выполняется внутренним `_register_slot_identity` — публичного
#     канала регистрации слотов в H7.3.1 НЕ существует (PUBLIC_API §3;
#     прецедент принятых тест-фабрик virtual_position/tests/
#     vpm_test_helpers.py:193-204 make_manager); identity слота
#     берётся ТОЛЬКО из публичных данных (definition_sha256/profile_hash
#     движка H.6).

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# --- H.2 (интегрированная база) ---------------------------------------------
from block_registry.registry import BlockRegistry
from block_registry.catalog import (
    load_catalog_document,
    load_catalog_into_registry,
)
from strategy_definitions.store import DefinitionStore
from strategy_definitions.model import DefinitionDocument
from parameter_profiles.store import ProfileStore
from parameter_profiles.model import ParameterProfile
from parameter_profiles.validate import validate_profile
from active_selection.manager import ActiveSelectionManager
from strategy_passports.verify import verify_passport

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

# --- H.6 / H.7.0 / H.7.1 / H.7.2.5 / H.7.3.1 (корень репозитория) -----------
import decision_engine as de
import decision_stream as ds
import risk_gate as rg
import signal_interpretation as si
import virtual_position as vp

from . import fixtures_data as fx

# --- константы harness ------------------------------------------------------

HARNESS_PROVIDER = "gate2_tobl_provider"
HARNESS_POLICY_VERSION = "gate2_policy_v1"

# RiskProfile владельца harness: включены РОВНО счётные группы
# PORTFOLIO_POSITIONS (наблюдаемые из публичного position_view);
# остальные группы ЯВНО отключены владельцем (enabled=False ->
# not_applicable_groups вердикта; отсутствие данных ≠ ноль — RQ-3/RQ-6).
RISK_CONSTRAINTS: Mapping[str, Mapping[str, Any]] = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 5},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": False, "limit": 100000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": False, "limit": 1000000.0},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -100000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": False, "limit": 10},
}


def load_fixture_specification_registry() -> BlockRegistry:
    """Fixture-only реестр спецификаций H.2 (CORRECTION C-4): РОВНО
    каталог H.3 runtime_test_fixture_catalog_v1.json; рабочий каталог
    НЕ загружается."""
    import os

    import runtime_test_blocks

    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(
            __import__("runtime_test_blocks").__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(
            __import__("json").load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    return registry


def build_risk_profile() -> rg.RiskProfile:
    """RiskProfile владельца (данные harness; самоверифицируемый —
    sha по утверждённому контракту; прецедент make_profile
    risk_gate/tests/h72_test_fixtures.py)."""
    import validators.canonical as vc
    from risk_gate.policy import ConstraintSpec

    specs = {
        group: ConstraintSpec(enabled=spec["enabled"],
                              limit=spec["limit"])
        for group, spec in RISK_CONSTRAINTS.items()
    }
    payload = {
        "profile_id": "gate2_risk_profile",
        "risk_policy_version": HARNESS_POLICY_VERSION,
        "constraints": {
            group: spec.as_dict() for group, spec in sorted(specs.items())
        },
    }
    return rg.RiskProfile(
        risk_policy_sha256=vc.canonical_sha256(payload),
        profile_id="gate2_risk_profile",
        risk_policy_version=HARNESS_POLICY_VERSION,
        constraints=specs,
    )


def build_position_policy() -> vp.PositionOperationPolicy:
    """PositionOperationPolicy (VP-2) harness: ENTRY_LONG на все
    инструменты; фиксированное количество; доверенный provider РОВНО
    HARNESS_PROVIDER (NQ-5)."""
    return vp.build_policy(
        position_policy_version=HARNESS_POLICY_VERSION,
        direction_policy={
            "mode": "OWNER_MAPPING",
            "mappings": {
                fx.INSTRUMENT_X: "LONG",
                fx.INSTRUMENT_Y: "LONG",
                fx.INSTRUMENT_Z: "LONG",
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
            "provider_versions": [HARNESS_PROVIDER],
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


class HarnessEnv:
    """Полное fixture-окружение одного сравниваемого режима.

    Все участники — принятые компоненты; сборка идентична для каждого
    из сравниваемых режимов (детерминированные генераторы id дают
    одинаковые идентификаторы). Контракты:
      * instances: list[RuntimeInstance] (ACTIVE после activate);
      * loop: SequentialEventLoop H.5 (run(batch) и run([e]));
      * adapter: DecisionInputAdapter H.6 (align/build_input);
      * engine: DecisionEngine H.6 (decide; append-only журнал);
      * reader: DecisionStreamReader H.7.0 (consume; bindings по
        фактическим экземплярам);
      * interpreter: SignalInterpreter H.7.1 (interpret/apply_reset);
      * gate: RiskGate H.7.2.5 (set_profile/check/apply_reset);
      * vpm: VirtualPositionManager H.7.3.1 (apply/advance/on_reset/
        confirmed_watermark/applied_watermark/position_view);
      * bar_source(instrument_id) -> InMemoryBarSource.
    """

    def __init__(self, *, layout: Sequence[Tuple[str, str]],
                 strategy_id: str = fx.GATE2_STRATEGY_ID,
                 run_ids: "Sequence[str] | None" = None,
                 ambiguous_alt: bool = False) -> None:
        """layout — кортеж (instrument_id, execution_run_id); каждый
        элемент получает СОБСТВЕННЫЙ экземпляр RuntimeInstance (одна
        сборка assemble+activate на элемент layout).

        ambiguous_alt=True (TOBL-H5-5, ветка AMBIGUOUS_TARGET): ДО
        построения диспетчера регистрируется альтернативный
        definition/profile (другой strategy_id, те же fixture-блоки) и
        создаётся ВТОРОЙ ACTIVE-экземпляр на (instrument_id,
        execution_run_id) ПЕРВОГО элемента layout — конфликт
        идентичности адресатов не маскируется (T-2/AmbiguousDispatchError
        [ФАКТ dispatcher.py]). Прецедент сборки — принятый тест
        runtime_orchestration/tests/test_k_ordering_ambiguity.py
        (_assemble_ambiguous_pair: create_instance напрямую — реестр
        прогонов отказывает конфликтный RunSpec под тем же id)."""
        self.specification_registry = load_fixture_specification_registry()
        self.executive_registry = ExecutiveBlockRegistry()
        for executor in RUNTIME_TEST_EXECUTORS:
            self.executive_registry.register(
                executor, specification_registry=self.specification_registry)

        self.definition_mapping = fx.make_definition_mapping(
            strategy_id=strategy_id)
        self.profile_mapping = fx.make_profile_mapping(
            strategy_id=strategy_id)
        # alt-неоднозначность (заполняется при ambiguous_alt=True ДО
        # построения диспетчера)
        self._alt_rid: "str | None" = None
        self.alt_identity = None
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
        for figi, ticker, instrument_id in fx.INSTRUMENT_BINDINGS:
            self.instruments.bind(figi=figi, ticker=ticker,
                                  instrument_id=instrument_id)

        run_generator = fx.SequentialRunIds()
        run_ids = list(run_ids) if run_ids is not None else []
        self.run_registry = ExecutionRunRegistry(
            id_generator=run_generator)
        self.manager = RuntimeManager(
            id_generator=SequentialIdGenerator())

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

        # --- сборка и активация экземпляров по layout ---------------------
        self.instances: Dict[str, Any] = {}
        self.run_spec_by_rid: Dict[str, Any] = {}
        figi_by_instrument = {instrument: (figi, ticker)
                              for figi, ticker, instrument
                              in fx.INSTRUMENT_BINDINGS}
        for index, (instrument_id, run_id) in enumerate(layout):
            if run_ids and index < len(run_ids):
                run_id = run_ids[index]
            figi, ticker = figi_by_instrument[instrument_id]
            assembled = self.assembler.assemble(
                figi=figi, ticker=ticker,
                execution_run_id=run_id,
                strategy_id=strategy_id,
                profile_id=fx.GATE2_PROFILE_ID,
                profile_version=fx.GATE2_PROFILE_VERSION,
                data_source_id=fx.FIXED_DATA_SOURCE_ID,
            )
            instance = assembled.instance
            activation = self.controller.activate(instance)
            if activation.to_status != "ACTIVE":
                raise RuntimeError(
                    "harness env: активация экземпляра не достигла "
                    f"ACTIVE: {activation}")
            self.instances[instance.runtime_instance_id] = instance
            self.run_spec_by_rid[instance.runtime_instance_id] = \
                assembled.run_spec

        self.layout = list(layout)
        self.rids: Tuple[str, ...] = tuple(sorted(self.instances))

        if ambiguous_alt:
            self._add_ambiguous_alt_instance(layout[0])
            self.rids = tuple(sorted(self.instances))

        # --- H.5: диспетчер + цикл ----------------------------------------
        self.dispatcher = EventDispatcher(
            instances=dict(self.instances),
            run_registry=self.run_registry)
        self.loop = SequentialEventLoop(dispatcher=self.dispatcher)

        # --- H.6: движок решений + адаптер входа ---------------------------
        # Явная привязка выхода многовыходного блока counter (P-1/P-2):
        # scoring-условие читает "count".
        self.engine = de.DecisionEngine(
            de.DecisionConfig(
                output_bindings=de.DecisionOutputBinding(
                    condition_bindings={"c_count_enough": "count"}),
                scoring_threshold_param="score_threshold"),
            self.definition, self.profile,
            self.specification_registry)
        self.adapter = de.DecisionInputAdapter(state=self.engine.state)

        # --- H.7.0: reader с привязками по фактическим экземплярам --------
        self.reader = ds.DecisionStreamReader(
            bindings={rid: self.instances[rid] for rid in self.rids})

        # --- H.7.1 / H.7.2.5 ----------------------------------------------
        self.interpreter = si.SignalInterpreter()
        self.gate = rg.RiskGate()
        self.risk_profile = build_risk_profile()
        for rid in self.rids:
            self.gate.set_profile(rid, self.risk_profile)

        # --- H.7.3.1: VPM + slot-identity ---------------------------------
        self.position_policy = build_position_policy()
        self.vpm = vp.VirtualPositionManager(policy=self.position_policy)
        self._register_slots()

        # --- источники баров ----------------------------------------------
        self._bar_sources: Dict[Tuple[str, str], InMemoryBarSource] = {}

    # --- регистрация слотов VPM (задокументированное исключение) -------

    def _register_slots(self) -> None:
        """slot-identity VPM — из ПУБЛИЧНЫХ данных движка H.6
        (definition_sha256/profile_hash). Исключение из правила
        «только публичные атрибуты»: публичного канала регистрации
        slot-identity в H7.3.1 не существует (PUBLIC_API §3);
        прецедент — принятые тест-фабрики VPM (make_manager)."""
        identity = vp.SlotIdentity(
            definition_sha256=self.engine.definition_sha256,
            profile_hash=self.engine.profile_hash)
        for rid in self.rids:
            self.vpm._register_slot_identity(rid, identity)
        if self.alt_identity is not None:
            # alt-экземпляр неоднозначности: своя identity (никогда не
            # получает сигналов — доставка в него невозможна); регистр
            # для полноты slot-карты rid.
            alt_rid = self._alt_rid
            if alt_rid is not None and alt_rid not in self.rids:
                self.vpm._register_slot_identity(alt_rid,
                                                 self.alt_identity)

    def _add_ambiguous_alt_instance(self,
                                    key: Tuple[str, str]) -> None:
        """Второй ACTIVE-экземпляр на ТОМ ЖЕ (instrument, run) с ДРУГИМ
        definition/profile (T-2 AMBIGUOUS_TARGET; прецедент принятого
        теста неоднозначности H.5 — create_instance напрямую, т.к.
        реестр прогонов отказывает конфликтный RunSpec под тем же id
        [ФАКТ run_registry §6.3.2 RunIdentityError])."""
        from strategy_passports.builder import build_passport
        instrument_id, run_id = key
        alt_definition = DefinitionDocument.from_mapping(
            fx.make_definition_mapping(
                strategy_id=fx.GATE2_ALT_STRATEGY_ID,
                blocks=fx.GATE2_ALT_BLOCKS,
                entry_logic=None))
        alt_profile = ParameterProfile.from_mapping(
            fx.make_profile_mapping(
                profile_id=fx.GATE2_ALT_PROFILE_ID,
                params=fx.GATE2_ALT_PARAMS,
                strategy_id=fx.GATE2_ALT_STRATEGY_ID))
        self.definition_store.register(alt_definition)
        self.profile_store.register(alt_profile)
        validated = validate_profile(alt_profile, alt_definition,
                                     self.specification_registry)
        passport = build_passport(alt_definition,
                                  self.specification_registry)
        verify_passport(passport, alt_definition,
                        self.specification_registry)
        alt_instance = self.manager.create_instance(
            definition=alt_definition,
            profile=alt_profile,
            passport=passport,
            specification_registry=self.specification_registry,
            executive_registry=self.executive_registry,
            instrument_id=instrument_id,
            execution_run_id=run_id)
        alt_instance.initialize()
        activation = self.controller.activate(alt_instance)
        if activation.to_status != "ACTIVE":
            raise RuntimeError(
                "harness env: alt-экземпляр не активирован: "
                f"{activation}")
        self.instances[alt_instance.runtime_instance_id] = alt_instance
        self._alt_rid = alt_instance.runtime_instance_id
        self.alt_identity = vp.SlotIdentity(
            definition_sha256=alt_definition.definition_sha256(),
            profile_hash=validated.profile_hash)

    # --- события/источники ---------------------------------------------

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
                        indices: Sequence[int]) -> List[RuntimeEvent]:
        """SESSION_STARTED + BAR_CLOSED по индексам баров +
        SESSION_ENDED (прецедент InMemoryBarSource.events)."""
        source = self.bar_source(instrument_id, execution_run_id)
        source.load_bars([fx.bar_entry(index) for index in indices])
        return list(source.events())


def make_bar_event(event_id: str, instrument_id: str,
                   execution_run_id: str, sequence_number: int,
                   event_time: str, stream_epoch: int = 1,
                   bar: "Mapping[str, Any] | None" = None) -> RuntimeEvent:
    """BAR_CLOSED по строгой схеме H.3 (прецедент make_bar_event H.5)."""
    return make_event(
        event_id, "BAR_CLOSED", instrument_id, event_time,
        sequence_number,
        {"bar": dict(bar) if bar is not None else dict(fx.TEST_BAR)},
        "gate2_fixture_source", execution_run_id, stream_epoch)


def make_tick_event(event_id: str, instrument_id: str,
                    execution_run_id: str, sequence_number: int,
                    event_time: str, price: float = 100.5,
                    stream_epoch: int = 1) -> RuntimeEvent:
    """MARKET_DATA_UPDATE по строгой схеме H.3."""
    return make_event(
        event_id, "MARKET_DATA_UPDATE", instrument_id, event_time,
        sequence_number, {"price": float(price)},
        "gate2_fixture_source", execution_run_id, stream_epoch)


def make_reset_event(event_id: str, instrument_id: str,
                     execution_run_id: str, sequence_number: int,
                     event_time: str, stream_epoch: int = 1) -> RuntimeEvent:
    """RESET_REQUESTED (пустой payload по схеме H.3)."""
    return make_event(
        event_id, "RESET_REQUESTED", instrument_id, event_time,
        sequence_number, {}, "gate2_fixture_source", execution_run_id,
        stream_epoch)
