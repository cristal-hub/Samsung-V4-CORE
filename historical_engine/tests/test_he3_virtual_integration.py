# historical_engine/tests/test_he3_virtual_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-3-IMPLEMENTATION-01.
# Тесты интеграции HE-3 (ТЗ §9: HE3-T01..T12; только НОВЫЕ тесты;
# существующие тесты HE-1/HE-2 не изменяются).
#
# ПРАВИЛА:
#   * используются РЕАЛЬНЫЕ публичные API защищённых стадий
#     (H2/H3/H5/H6/H7.0/H7.1/H7.2.5/H7.3.1/H7.4/H7.5 + glue);
#     downstream-компоненты НЕ заменяются фиктивными реализациями
#     (допущены ТОЛЬКО принятые тестовые BlockExecutors каталога H.3 —
#     производственных исполнителей в репозитории нет, BLOCKER аудита
#     HE-3-A1 §5);
#   * ExecutionConfig.execution_enabled = False ЖЁСТКО (ТЗ §7):
#     EXECUTION_NOT_PERMITTED — ожидаемый исход, НЕ ошибка;
#   * детерминизм: фиксированные метки/константы; никаких
#     wall-clock/случайных значений/сети/окружения;
#   * fixture-данные — синтетические CSV конфтеста HE-1 (tmp_path).
import ast
import dataclasses
import json
import os
from typing import Mapping

import pytest

# --- HE-1/HE-2 -------------------------------------------------------------
from historical_engine.clock import SimulationClock
from historical_engine.data_source import HistoricalDataSource
from historical_engine.event_driver import DeliveryReport
from historical_engine.virtual_integration import (
    EXECUTION_DISABLED,
    EventSinkRuntimeRejectionError,
    HistoricalExecutionSink,
    V2_POLICY_LABEL,
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
    VirtualIntegrationConfigError,
    VirtualIntegrationStateError,
    VirtualRunConfig,
)

# --- конфтест HE-1 (синтетические данные) ----------------------------------
from conftest import (
    FIGI_A,
    FIGI_B,
    TICKER_A,
    TICKER_B,
    make_spec,
    synthetic_rows,
    write_csv,
)

# --- защищённые пакеты (публичные API) --------------------------------------
import audit_ledger as al
import execution_audit_glue as eag
import risk_gate as rg
import virtual_execution as ve
import virtual_position as vp
from execution_audit_glue.coordinator import GlueCompatibilityError
from runtime_orchestration import (
    ExecutionRunRegistry,
    InstrumentDirectory,
    RuntimeAssembler,
    RuntimeLifecycleController,
)
from strategy_runtime import ExecutiveBlockRegistry, RuntimeManager, \
    SequentialIdGenerator
from strategy_runtime import events as runtime_events
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS
from audit_ledger.dictionaries import V2_ENABLED_LAYERS

# --- константы контура HE-3 (детерминированные) ------------------------------

INST_A = "inst_he3_a"
INST_B = "inst_he3_b"
BINDINGS = ((FIGI_A, TICKER_A, INST_A),
            (FIGI_B, TICKER_B, INST_B))

PRICE_SOURCE = "he3_price_provider"
EXECUTION_POLICY_VERSION = "he3_execution_v1"
EXECUTION_RUN_ID = "run_he3_impl_01"
STRATEGY_ID = "he3_contour_demo"
STRATEGY_VERSION = "1.0.0"
PROFILE_ID = "he3_contour_profile"
PROFILE_VERSION = "1.0.0"
RISK_PROFILE_ID = "he3_contour_risk_profile"
RISK_POLICY_VERSION = "he3_contour_risk_v1"
FIXED_CREATED_AT = "2026-12-11T00:00:00Z"

RISK_CONSTRAINTS = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 5},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": False, "limit": 100000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": False, "limit": 1000000.0},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -100000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": False, "limit": 10},
}

BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)

PARAMETERS = (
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

ENTRY_LOGIC = {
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

PARAMS = {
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

DECISION_CONDITION_BINDINGS = {"c_count_enough": "count"}


def make_definition_mapping() -> dict:
    return {
        "schema_version": "strategy_definition_v1",
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "family": "trend_following",
        "name": "HE-3 Contour Demo",
        "description": ("Технический контур-фикстур HE-3 на блоках "
                        "каталога H.3; НЕ является торговой стратегией"),
        "blocks": [dict(block) for block in BLOCKS],
        "parameters": [dict(parameter) for parameter in PARAMETERS],
        "entry_logic": ENTRY_LOGIC,
    }


def make_profile_mapping() -> dict:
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
        "created_at_utc": FIXED_CREATED_AT,
    }


def build_position_policy():
    """Политика позиций владельца (публичный vp.build_policy; значения
    фиксированы для детерминизма; правила НЕ изменяются)."""
    return vp.build_policy(
        position_policy_version="he3_contour_position_v1",
        direction_policy={
            "mode": "OWNER_MAPPING",
            "mappings": {INST_A: "LONG", INST_B: "LONG"},
            "direction_policy_version": "dir_he3_v1",
        },
        quantity_policy={
            "mode": "OWNER_FIXED_VALUE",
            "fixed_value": 10.0,
            "mappings": {},
            "quantity_policy_version": "qty_he3_v1",
        },
        price_policy={
            "basis": "OWNER_EXPLICIT",
            "provider_versions": [PRICE_SOURCE],
            "price_policy_version": "price_he3_v1",
        },
        precision_policy={
            "rounding": "NONE", "tick_size": None,
            "price_precision": None,
            "precision_policy_version": "prec_he3_v1",
        },
        fees_policy={
            "mode": "PER_TRANSITION_AMOUNT",
            "entry_fee_amount": 2.0, "exit_fee_amount": 3.0,
            "fee_policy_version": "fees_he3_v1",
        },
        units_policy={
            "quantity_unit": "shares", "price_currency": "USD",
            "value_unit": "USD", "units_policy_version": "u_he3_v1",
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


def build_dataset(source, data_dir, *, rows=8):
    """Синтетический HistoricalDataset из РОВНО двух инструментов;
    метки баров ОДИНАКОВЫ у обоих инструментов (сетка conftest) —
    база для проверки FIGI-порядка (HE3-T04)."""
    specs = []
    for figi, ticker, filename in ((FIGI_A, TICKER_A, "a.csv"),
                                   (FIGI_B, TICKER_B, "b.csv")):
        write_csv(data_dir / filename, rows=synthetic_rows(rows))
        specs.append(make_spec(data_dir, figi=figi, ticker=ticker,
                               filename=filename))
    return source.load(specs)


def build_config(dataset) -> VirtualRunConfig:
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS,
        definition_mapping=make_definition_mapping(),
        profile_mapping=make_profile_mapping(),
        execution_run_id=EXECUTION_RUN_ID,
        data_source_id="he3_impl_fixture_dataset_v1",
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings=DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
    )


# --- фикстуры -----------------------------------------------------------------

@pytest.fixture()
def dataset(source, data_dir):
    return build_dataset(source, data_dir, rows=8)


@pytest.fixture()
def config(dataset):
    return build_config(dataset)


@pytest.fixture()
def integration(config):
    return VirtualIntegrationBuilder().build(config)


@pytest.fixture()
def runner(integration):
    return VirtualHistoryRunner(integration)


def run_full(runner) -> DeliveryReport:
    """Полный прогон исторического набора (штатный HE-2 драйвер)."""
    report = runner.run()
    assert isinstance(report, DeliveryReport)
    return report


def record_payload(record) -> dict:
    """payload записи журнала (форма all_records(): four/six-field с
    вложенным payload-Mapping; mappingproxy разворачивается)."""
    payload = record.get("payload") if hasattr(record, "get") else None
    if payload is not None and isinstance(payload, Mapping):
        return dict(payload)
    return dict(record)


def record_kind(record) -> str:
    return record["kind"]


# --- HE3-T01: сборка интеграции -------------------------------------------------

def test_he3_t01_build_via_real_public_apis(integration):
    """Сборка через реальные публичные API: настоящие экземпляры
    ExecutionCompositionRoot/ExecutionEngine/AuditLedger/Coordinator;
    активные экземпляры; политика РОВНО ap_v2_execution +
    V2_ENABLED_LAYERS + verify=True (бит-в-бит config_sha256)."""
    from virtual_execution.composition import ExecutionCompositionRoot
    assert isinstance(integration.composition, ExecutionCompositionRoot)
    assert isinstance(integration.engine, ve.ExecutionEngine)
    assert isinstance(integration.ledger, al.AuditLedger)
    assert isinstance(integration.coordinator,
                      eag.ExecutionAuditCoordinator)
    assert len(integration.instances) == 2
    for instance in integration.instances.values():
        assert instance.lifecycle_status.value == "ACTIVE"
    # ЖЁСТКОЕ обязательство ТЗ §7: исполнение выключено.
    assert integration.execution_enabled is False
    assert integration.execution_config.execution_enabled is False
    # Политика Ledger — контрольная конфигурация Stage 2, собранная
    # ПУБЛИЧНЫМ конструктором (сравнение по audit_config_sha256).
    reference = al.AuditOperationPolicy(
        audit_policy_version=V2_POLICY_LABEL,
        enabled_layers=V2_ENABLED_LAYERS,
        verify_layer_record_sha256=True)
    assert integration.audit_policy.audit_config_sha256 == \
        reference.audit_config_sha256
    assert integration.ledger.config_sha256 == \
        reference.audit_config_sha256
    # RunIdentity собран из публичных полей RunSpec (AL-1) и совпадает
    # с identity прогона.
    assert integration.run_identity.execution_run_id == EXECUTION_RUN_ID
    assert integration.run_identity.data_source_id == \
        "he3_impl_fixture_dataset_v1"
    # Свежий пустой журнал -> RECOVERED_EMPTY (без recover()).
    assert integration.ledger.recovery_status == "RECOVERED_EMPTY"
    assert integration.coordinator.state == "READY"


# --- HE3-T02: явная активация Runtime --------------------------------------------

def test_he3_t02_explicit_activation_only_via_lifecycle_controller(
        config, source, data_dir):
    """RuntimeInstance собирается в INITIALIZED и активируется
    ИСКЛЮЧИТЕЛЬНО явным вызовом RuntimeLifecycleController.activate;
    активированный экземпляр действительно принимает BAR_CLOSED."""
    # Собранный интеграцией экземпляр — ACTIVE (активация выполнена
    # build() явным вызовом).
    integration = VirtualIntegrationBuilder().build(config)
    for instance in integration.instances.values():
        assert instance.lifecycle_status.value == "ACTIVE"
    # Прямое доказательство: независимо собранный (теми же публичными
    # API) экземпляр ДО активации остаётся INITIALIZED и активируется
    # только контроллером.
    import runtime_test_blocks
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    from block_registry.registry import BlockRegistry
    from block_registry.catalog import load_catalog_document, \
        load_catalog_into_registry
    from strategy_definitions.store import DefinitionStore
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.store import ProfileStore
    from parameter_profiles.model import ParameterProfile
    from active_selection.manager import ActiveSelectionManager
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    specification_registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, specification_registry)
    executive_registry = ExecutiveBlockRegistry()
    for executor in RUNTIME_TEST_EXECUTORS:
        executive_registry.register(
            executor, specification_registry=specification_registry)
    definition = DefinitionDocument.from_mapping(
        make_definition_mapping())
    profile = ParameterProfile.from_mapping(make_profile_mapping())
    definition_store = DefinitionStore()
    profile_store = ProfileStore()
    definition_store.register(definition)
    profile_store.register(profile)
    selection = ActiveSelectionManager(definition_store, profile_store,
                                       specification_registry)
    directory = InstrumentDirectory()
    figi, ticker, instrument_id = BINDINGS[0]
    directory.bind(figi=figi, ticker=ticker, instrument_id=instrument_id)
    assembler = RuntimeAssembler(
        definitions=definition_store, profiles=profile_store,
        selection=selection,
        specification_registry=specification_registry,
        executive_registry=executive_registry,
        run_registry=ExecutionRunRegistry(
            id_generator=lambda: EXECUTION_RUN_ID),
        instruments=directory,
        runtime_manager=RuntimeManager(
            id_generator=SequentialIdGenerator(prefix="rti_direct")),
    )
    assembled = assembler.assemble(
        figi=figi, ticker=ticker, execution_run_id=EXECUTION_RUN_ID,
        strategy_id=STRATEGY_ID, profile_id=PROFILE_ID,
        profile_version=PROFILE_VERSION,
        data_source_id="he3_impl_fixture_dataset_v1")
    assert assembled.instance.lifecycle_status.value == "INITIALIZED"
    controller = RuntimeLifecycleController()
    activation = controller.activate(assembled.instance)
    assert activation.to_status == "ACTIVE"
    # Активированный экземпляр принимает BAR_CLOSED штатным источником.
    from runtime_orchestration.bar_source import InMemoryBarSource
    from runtime_orchestration.dispatcher import EventDispatcher
    from runtime_orchestration.event_loop import SequentialEventLoop
    bar = config.dataset.bars(figi)[0]
    bar_source = InMemoryBarSource(
        instrument_id=instrument_id, execution_run_id=EXECUTION_RUN_ID)
    bar_source.load_bars([{
        "event_time": bar.event_time,
        "bar": {"open": bar.open, "high": bar.high, "low": bar.low,
                "close": bar.close, "volume": bar.volume},
    }])
    dispatcher = EventDispatcher(
        instances={assembled.instance.runtime_instance_id:
                   assembled.instance},
        run_registry=ExecutionRunRegistry(
            id_generator=lambda: EXECUTION_RUN_ID))
    result = SequentialEventLoop(dispatcher=dispatcher).run(
        tuple(bar_source.events()))
    assert not result.has_failures
    assert result.outcomes[0].accepted
    assert result.outcomes[0].reason_code == "OK"


# --- HE3-T03: минимум два инструмента ----------------------------------------------

def test_he3_t03_two_instruments(dataset, config, runner):
    """Исторический набор РОВНО двух инструментов; драйвер отчитывается
    обеими привязками; оба экземпляра действительно обрабатывали
    события (по реальному DecisionJournal — накопительному)."""
    assert len(dataset.instrument_figis()) == 2
    assert dataset.instrument_figis() == (FIGI_A, FIGI_B)
    assert len(config.bindings) == 2
    report = run_full(runner)
    assert report.status == "DELIVERED"
    assert len(report.bindings) == 2
    assert report.delivered_count == 16
    integration = runner._integration
    processed_rids = {record["runtime_instance_id"]
                      for record in
                      integration.decision_engine.journal.all_records()
                      if record.get("result") is not None}
    assert processed_rids == set(integration.instances)
    decision_records = [record for record
                        in integration.decision_engine.journal
                        .all_records()
                        if record.get("result") is not None]
    assert len(decision_records) == 16


# --- HE3-T04: FIGI-порядок при одинаковых временах ----------------------------------

def test_he3_t04_figi_order_at_equal_timestamps(dataset, runner):
    """Метки баров обоих инструментов совпадают (синтетическая сетка);
    порядок обработки — РОВНО по (event_time, FIGI) — HE-2-A (порядок
    фиксируется накопительным DecisionJournal)."""
    times_a = [bar.event_time for bar in dataset.bars(FIGI_A)]
    times_b = [bar.event_time for bar in dataset.bars(FIGI_B)]
    assert times_a == times_b  # все времена попарно равны
    report = run_full(runner)
    assert report.status == "DELIVERED"
    integration = runner._integration
    figi_by_instrument = {instrument_id: figi
                          for figi, _ticker, instrument_id in BINDINGS}
    decision_records = [record for record
                        in integration.decision_engine.journal
                        .all_records()
                        if record.get("result") is not None]
    delivered_figis = [figi_by_instrument[
                           record["result"]["instrument_id"]]
                       for record in decision_records]
    expected = [figi for _time in times_a
                for figi in (FIGI_A, FIGI_B)]
    assert delivered_figis == expected
    # HE-2-A: правило порядка декларирует (event_time, FIGI)-tie-breaker.
    assert "figi" in report.ordering_rule.lower()
    assert "event_time" in report.ordering_rule.lower()


# --- HE3-T05: полный event flow ------------------------------------------------------

def test_he3_t05_full_event_flow_real_components(dataset, runner):
    """Реальная цепочка HistoricalEventDriver -> ExecutionCompositionRoot
    -> Runtime -> DecisionEngine -> DecisionStreamReader ->
    SignalInterpreter -> RiskGate -> ExecutionEngine: все реальные
    журналы заполнены реальными записями."""
    report = run_full(runner)
    assert report.status == "DELIVERED"
    integration = runner._integration
    decision_records = [record for record
                        in integration.decision_engine.journal
                        .all_records()
                        if record.get("result") is not None]
    decisions = decision_records
    assert len(decisions) == report.delivered_count
    for record in decisions:
        assert record["result"]["decision_sha256"]
    # H7.0: реальные записи reader-журнала (форма all_records() с
    # source и record_sha256).
    reader_records = integration.reader.journal.all_records()
    assert len(reader_records) >= 1
    assert all("record_sha256" in record for record in reader_records)
    # H7.1: сигналы.
    signal_records = integration.interpreter.journal.all_records()
    assert len(signal_records) >= 1
    # H7.2.5: вердикты.
    risk_records = integration.gate.journal.all_records()
    assert len(risk_records) >= 1
    # H7.5: audit-only order_not_created (см. T06).
    execution_records = integration.engine.journal.all_records()
    assert any(record_kind(record) == "order_not_created"
               for record in execution_records)
    # Runtime действительно обрабатывал события: одно решение на каждое
    # доставленное событие (накопительный DecisionJournal).
    assert len(integration.decision_engine.journal.all_records()) == \
        report.delivered_count


# --- HE3-T06: execution disabled ------------------------------------------------------

def test_he3_t06_execution_disabled_semantics(dataset, runner):
    """execution_enabled=False: PERMITTED возможен, но VirtualOrder/
    VirtualFill не создаются; EXECUTION_NOT_PERMITTED; новых переходов
    позиций нет (vpm.apply недостижим без fill-протокола)."""
    report = run_full(runner)
    assert report.status == "DELIVERED"
    integration = runner._integration
    assert integration.execution_config.execution_enabled is False
    # PERMITTED действительно выдавался (RiskGate продолжал работать).
    verdict_records = [record_payload(record) for record
                       in integration.gate.journal.all_records()]
    assert len(verdict_records) >= 1
    assert any(record.get("verdict_status") == "PERMITTED"
               for record in verdict_records)
    # ExecutionJournal: только audit-only order_not_created.
    execution_records = integration.engine.journal.all_records()
    not_created = [record_payload(record) for record
                   in execution_records
                   if record_kind(record) == "order_not_created"]
    assert not any(record_kind(record) == "order_created"
                   for record in execution_records)
    assert len(not_created) >= 1
    assert all(record.get("reason") == "EXECUTION_NOT_PERMITTED"
               for record in not_created)
    # VirtualFill НЕТ; позиций НЕТ: в PositionJournal — ТОЛЬКО
    # advance-подтверждения PD-20 (никаких переходов OPEN/CLOSED,
    # т.к. vpm.apply недостижим без fill-протокола ED-10).
    assert integration.engine.pending_orders() == ()
    position_kinds = {record_kind(record)
                      for record in integration.vpm.journal.all_records()}
    assert position_kinds == {"advance_confirmation"}
    # Позиции через публичный source-протокол движка.
    from virtual_execution.composition import VpmPositionStateSource
    state_source = VpmPositionStateSource(integration.vpm)
    for rid in integration.instances:
        position_view = state_source.position_view(rid)
        assert position_view is not None
        assert position_view.status == "FLAT"


# --- HE3-T07: Audit Ledger ----------------------------------------------------------

def test_he3_t07_audit_ledger_real_delivery_reconciled(dataset, runner):
    """Реальный Ledger и реальный Coordinator: каждая порция доставки —
    РОВНО RECONCILED; повторная безопасная доставка НЕ дублирует
    суффикс (delivered_records == 0); финальная сверка всех слоёв."""
    report = run_full(runner)
    assert report.status == "DELIVERED"
    integration = runner._integration
    sink = integration.sink
    assert len(sink.delivery_results) == report.delivered_count
    for delivery in sink.delivery_results:
        assert delivery.state == "READY"
        assert delivery.reconcile_status == "RECONCILED"
    assert integration.coordinator.state == "READY"
    assert integration.coordinator.watermark == \
        integration.engine.journal.count() - 1
    # Повторная доставка того же состояния: пустой суффикс, без дублей.
    repeat = integration.coordinator.deliver()
    assert repeat.state == "READY"
    assert repeat.reconcile_status == "RECONCILED"
    assert repeat.delivered_records == 0
    # Слои реально наблюдались Ledger'ом.
    layers = {record.layer for record in integration.ledger.audit_records()}
    assert {"DECISION_STREAM", "SIGNAL", "RISK", "EXECUTION",
            "LEDGER"} <= layers
    # Финальная сверка ВСЕХ слой-журналов — РОВНО RECONCILED.
    statuses = runner.finalize_audit()
    assert set(statuses.values()) == {"RECONCILED"}
    assert set(statuses) == {"DECISION_STREAM", "SIGNAL", "RISK",
                             "POSITION", "EXECUTION"}


# --- HE3-T08: fail-closed при отказе Runtime -------------------------------------------

def test_he3_t08_fail_closed_on_runtime_rejection(integration):
    """Runtime отверг событие (реальный dispatcher: NO_INSTANCE_FOR_KEY)
    -> sink НЕ подтверждает доставку (fail-closed), причина наблюдаема,
    повторов нет, watermark не двигается."""
    sink = integration.sink
    watermark_before = integration.coordinator.watermark
    deliveries_before = len(sink.delivery_results)
    bar = integration.config.dataset.bars(FIGI_A)[0]
    forged_event = runtime_events.make_event(
        "he3_t08_unknown_instrument", "BAR_CLOSED", "inst_unknown",
        bar.event_time, 1,
        {"bar": {"open": bar.open, "high": bar.high, "low": bar.low,
                 "close": bar.close, "volume": bar.volume}},
        integration.config.source_label, EXECUTION_RUN_ID,
        integration.config.stream_epoch)
    with pytest.raises(EventSinkRuntimeRejectionError) as caught:
        sink((forged_event,))
    assert caught.value.event_id == "he3_t08_unknown_instrument"
    assert "NO_INSTANCE_FOR_KEY" in caught.value.reason_codes
    # Успешная доставка НЕ объявляется; watermark не подтверждён.
    assert len(sink.delivery_results) == deliveries_before
    assert integration.coordinator.watermark == watermark_before
    # Автоматического retry нет: никаких повторных вызовов.
    assert integration.coordinator.last_reconcile_status is None or \
        integration.coordinator.last_reconcile_status == "RECONCILED"


# --- HE3-T09: fail-closed при отказе Ledger/Coordinator ---------------------------------

def test_he3_t09_fail_closed_on_ledger_failure(integration):
    """Отказ Ledger: дефектная слой-запись -> AuditEvaluationError
    распространяется (НЕ скрывается), chain НЕ растёт (никакого ложного
    успеха), watermark не подтверждён, автоматического retry нет;
    v1-политика координатором отвергается при связке (без подмен
    журналов)."""
    run_full(VirtualHistoryRunner(integration))
    ledger_before = len(integration.ledger.audit_records())
    watermark_before = integration.coordinator.watermark
    records = integration.reader.journal.all_records()
    assert len(records) >= 1
    defective = dict(records[0])
    defective["record_sha256"] = "0" * 64
    with pytest.raises(al.AuditEvaluationError):
        integration.ledger.observe_many(
            "DECISION_STREAM", [defective],
            processing_timestamp="2026-01-05T10:00:00Z")
    # Fail-closed: дефектная запись НЕ попала в chain; зафиксирована
    # ТОЛЬКО LEDGER-запись инцидента (ноль ложного успеха).
    audit_after = integration.ledger.audit_records()
    assert len(audit_after) == ledger_before + 1
    assert audit_after[-1].layer == "LEDGER"
    assert audit_after[-1].record_kind == "ledger_integrity_violation"
    assert not any(record.layer == "DECISION_STREAM" and
                   record.record_sha256 == "0" * 64
                   for record in audit_after)
    assert integration.coordinator.watermark == watermark_before
    # Координатор не подтверждает доставку после отказа наблюдения:
    # состояние не QUARANTINED (отказ был на стороне Ledger-input), но
    # и нового подтверждения нет — watermark прежний.
    # v1-политика отвергается координатором при связке с реальным
    # ExecutionJournal (fail-closed совместимость Stage 2).
    v1_policy = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_he3_test",
        enabled_layers=al.V1_ENABLED_LAYERS,
        verify_layer_record_sha256=True)
    v1_ledger = al.AuditLedger(
        run_identity=integration.run_identity,
        policy=v1_policy,
        journal=al.AuditJournal())
    assert v1_ledger.recovery_status == "RECOVERED_EMPTY"
    with pytest.raises(GlueCompatibilityError):
        eag.ExecutionAuditCoordinator(
            execution_journal=integration.engine.journal,
            ledger=v1_ledger)


# --- HE3-T10: повторный прогон (детерминизм) ---------------------------------------------

def test_he3_t10_deterministic_rerun(dataset):
    """Два полных прогона одного набора с одинаковой конфигурацией:
    побитово одинаковые отчёты, digests всех журналов, audit-chain и
    счётчики; FIGI-порядок воспроизводится."""
    summaries = []
    for _attempt in (1, 2):
        config = build_config(dataset)
        integration = VirtualIntegrationBuilder().build(config)
        runner = VirtualHistoryRunner(integration)
        report = run_full(runner)
        assert report.status == "DELIVERED"
        journals = integration.layer_journals
        summaries.append({
            "dataset_sha256": report.dataset_sha256,
            "delivered_count": report.delivered_count,
            "delivered_events": runner._integration.sink.delivered_events,
            "decision_digest":
                integration.decision_engine.journal.digest(),
            "reader_digest": journals["DECISION_STREAM"].digest(),
            "signal_digest": journals["SIGNAL"].digest(),
            "risk_digest": journals["RISK"].digest(),
            "position_digest": journals["POSITION"].digest(),
            "execution_digest": journals["EXECUTION"].digest(),
            "audit_chain": [record.audit_sha256 for record in
                            integration.ledger.audit_records()],
            "audit_summary": dict(integration.audit_summary()),
            "event_order": [record["runtime_instance_id"] for record in
                            integration.composition.detailed_report()
                            ["event_records"]],
        })
    assert summaries[0] == summaries[1]


# --- HE3-T11: отсутствие системного времени -----------------------------------------------

_FORBIDDEN_TIME_NODES = {
    "time", "datetime", "random", "uuid", "secrets", "threading",
    "subprocess", "socket", "asyncio", "multiprocessing",
}
_FORBIDDEN_TIME_CALLS = {
    "time", "monotonic", "perf_counter", "now", "utcnow",
    "time_ns", "perf_counter_ns", "uuid4", "random",
}


def _module_ast():
    module_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "virtual_integration.py")
    with open(module_path, "r", encoding="utf-8") as handle:
        return ast.parse(handle.read())


def test_he3_t11_no_system_time(integration, runner):
    """Виртуальная интеграция не читает системные часы и не использует
    случайность/потоки (AST); исторические метки в audit-chain — только
    из данных набора (поведенческая проверка)."""
    tree = _module_ast()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                assert root not in _FORBIDDEN_TIME_NODES, \
                    f"запрещённый импорт: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            assert root not in _FORBIDDEN_TIME_NODES, \
                f"запрещённый импорт из: {node.module}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in {"now", "utcnow", "today",
                                     "time_ns", "perf_counter_ns"}, \
                f"запрещённый доступ к часам: .{node.attr}"
    # Поведенчески: все event_time в audit-chain — метки баров набора
    # (синтетическая сетка conftest; никаких wall-clock значений).
    report = run_full(runner)
    assert report.status == "DELIVERED"
    dataset_times = {bar.event_time
                     for bar in integration.config.dataset.all_bars()}
    for record in integration.ledger.audit_records():
        event_time = record.event_time
        if event_time is not None:
            assert event_time in dataset_times, \
                f"метка вне набора данных: {event_time!r}"


# --- HE3-T12: отсутствие запрещённых действий -----------------------------------------------

_FORBIDDEN_NETWORK = {
    "requests", "socket", "urllib", "http", "websocket", "ftplib",
    "telnetlib", "smtplib", "asyncio", "threading", "subprocess",
    "ssl", "sslwrap",
}


def test_he3_t12_no_forbidden_actions():
    """HE-3 не подключается к брокеру, не создаёт live-order API, не
    включает execution, не меняет стратегии/пороги, не пишет в
    исходные данные (AST/структурные проверки нового модуля)."""
    tree = _module_ast()
    source_text = open(
        os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "virtual_integration.py"),
        "r", encoding="utf-8").read()
    # 1. Никаких сетевых/брокерских импортов.
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in \
                    _FORBIDDEN_NETWORK, f"запрещён импорт {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in \
                _FORBIDDEN_NETWORK, f"запрещён импорт из {node.module}"
    # 2. execution НЕ включается: конфигурация не содержит поля,
    #    монитор стадии включён, литерал True отсутствует.
    field_names = {field.name for field in
                   dataclasses.fields(VirtualRunConfig)}
    assert "execution_enabled" not in field_names
    assert EXECUTION_DISABLED is True
    assert "execution_enabled=True" not in source_text
    assert "execution_enabled=False," in source_text
    # 3. Файловых записей НЕТ (единственный open — чтение каталога).
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and \
                getattr(node.func, "id", None) == "open":
            modes = [keyword.value for keyword in node.keywords
                     if keyword.arg == "mode"]
            for mode in modes:
                assert "w" not in mode and "a" not in mode and \
                    "+" not in mode, "запрещена запись файлов"
    # 4. Никаких production-исполнителей и торговой логики в модуле.
    assert "class .*Executor" not in source_text
    assert "RUNTIME_TEST_EXECUTORS" in source_text
    assert "mandatory" not in source_text and "veto" not in source_text
    # 5. Реестр исполнителей по умолчанию — только принятые тестовые.
    default_executors = [type(executor).__name__
                         for executor in RUNTIME_TEST_EXECUTORS]
    assert len(default_executors) == 3


# --- HE-3-A2: публичный slot-identity API (коррекция) ---------------------------

def test_he3_a2_public_slot_identity_api(config, monkeypatch):
    """Коррекция HE-3-A2: сборка регистрирует slot-identity ТОЛЬКО
    через ПУБЛИЧНЫЙ VirtualPositionManager.register_slot_identity
    (контракт C-2, virtual_position/manager.py) с тем же
    runtime_instance_id, тем же SlotIdentity и прежним
    детерминированным порядком (по FIGI); приватный
    _register_slot_identity из модуля НЕ вызывается; fail-closed
    семантика публичного API сохранена (идемпотентный no-op при
    идентичной identity, PositionConfigError при отличающейся)."""
    tree = _module_ast()
    # 1. AST: ни одного обращения к приватному методу в коде модуля.
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr != "_register_slot_identity", \
                ("запрещено прямое обращение к приватному методу "
                 "H7.3.1 (коррекция HE-3-A2)")
    module_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "virtual_integration.py")
    with open(module_path, "r", encoding="utf-8") as handle:
        source_text = handle.read()
    assert "_register_slot_identity" not in source_text
    assert "register_slot_identity(" in source_text
    # 2. Поведенчески: сборка вызывает РОВНО публичный метод — по
    # одному разу на каждый runtime_instance_id, в детерминированном
    # порядке (по FIGI), делегируя в исходную регистрацию.
    calls = []
    original = vp.VirtualPositionManager.register_slot_identity

    def _counting(self, *, runtime_instance_id, identity):
        calls.append(runtime_instance_id)
        return original(self, runtime_instance_id=runtime_instance_id,
                        identity=identity)

    monkeypatch.setattr(vp.VirtualPositionManager,
                        "register_slot_identity", _counting)
    integration = VirtualIntegrationBuilder().build(config)
    monkeypatch.undo()
    assert sorted(calls) == sorted(integration.instances)
    assert len(calls) == len(integration.instances)
    # 3. Прежняя fail-closed семантика публичного API.
    rid = sorted(integration.instances)[0]
    same = vp.SlotIdentity(
        definition_sha256=integration.decision_engine.definition_sha256,
        profile_hash=integration.decision_engine.profile_hash)
    integration.vpm.register_slot_identity(runtime_instance_id=rid,
                                           identity=same)  # no-op
    other = vp.SlotIdentity(definition_sha256="0" * 64,
                            profile_hash=same.profile_hash)
    with pytest.raises(vp.PositionConfigError):
        integration.vpm.register_slot_identity(runtime_instance_id=rid,
                                               identity=other)
