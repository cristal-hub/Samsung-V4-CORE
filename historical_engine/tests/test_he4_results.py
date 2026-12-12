# historical_engine/tests/test_he4_results.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-4-IMPLEMENTATION-01.
# Тесты сборщика результатов исторического прогона (ТЗ HE-4 §8:
# HE4-T01..T15 + дополнительные; только НОВЫЕ тесты; существующие тесты
# HE-1/HE-2/HE-3 не изменяются).
#
# ПРАВИЛА:
#   * используются РЕАЛЬНЫЕ публичные API защищённых стадий
#     (HE-1/HE-2/HE-3 + H2/H3/H5/H6/H7.0/H7.1/H7.2.5/H7.3.1/H7.5/glue);
#     реальные прогоны — штатный контур HE-3 (execution ЖЁСТКО выключен);
#   * collector-специфичные синтетические fixtures (фальш-журналы с
#     публичным контрактом all_records/count, синтетические DeliveryReport/
#     HistoricalDataset/RunIdentity/ExecutionEngineSnapshot через
#     ПУБЛИЧНЫЕ конструкторы) используются ТОЛЬКО для проверки логики
#     сборщика и НЕ демонстрируют доходность или реальную стратегию;
#   * детерминизм: фиксированные метки/константы; никаких
#     wall-clock/случайных значений/сети/окружения/записей файлов.
import ast
import dataclasses
import math
import os
from pathlib import Path

import pytest

# --- HE-1/HE-2/HE-4 ---------------------------------------------------------
from historical_engine.clock import SimulationClock
from historical_engine.data_source import (
    DATASET_MANIFEST_SCHEMA_VERSION,
    HistoricalDataSource,
    HistoricalDataset,
    HistoricalDatasetManifest,
    HistoricalInstrumentManifestEntry,
)
from historical_engine.event_driver import DeliveryReport
from historical_engine.results import (
    COMPLETED_TRADES_DETAIL,
    DECISION_NON_DECISION_KINDS,
    DELIVERY_STATUS_VALUES,
    HistoricalRunRecordError,
    HistoricalRunResult,
    HistoricalRunResultsCollector,
    HistoricalRunResultsError,
    HistoricalRunSources,
    HistoricalRunSourcesError,
    METRIC_STATE_MEASURED,
    METRIC_STATE_NOT_APPLICABLE,
    METRIC_STATE_NOT_COLLECTED,
    METRIC_STATE_UNAVAILABLE,
    MetricValue,
    ORDER_CREATION_NOT_PERMITTED,
    ORDER_CREATION_PERMITTED_BY_CONFIG_GATE,
    RUN_RESULT_SCHEMA_VERSION,
)
from historical_engine.virtual_integration import (
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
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
import virtual_execution as ve
import virtual_position as vp
from decision_engine import DecisionKind
from virtual_execution import (
    EXECUTION_REASON_CODES,
    EXECUTION_RECORD_KINDS,
    ExecutionEngineSnapshot,
)
from validators.canonical import canonical_sha256


# --- контур HE-3 (принятые fixture-данные теста HE-3, копия verbatim) --------

INST_A = "inst_he4_a"
INST_B = "inst_he4_b"
BINDINGS_TWO = ((FIGI_A, TICKER_A, INST_A),
                (FIGI_B, TICKER_B, INST_B))
BINDINGS_ONE = ((FIGI_A, TICKER_A, INST_A),)

PRICE_SOURCE = "he3_price_provider"
EXECUTION_POLICY_VERSION = "he3_execution_v1"
EXECUTION_RUN_ID = "run_he4_impl_01"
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


def build_real_dataset(source, data_dir, *, figis, rows=8):
    """Синтетический HistoricalDataset (штатная загрузка HE-1);
    порядок specs может быть любым — манифест каноничен по FIGI."""
    specs = []
    fixtures = {FIGI_A: (TICKER_A, "a.csv"), FIGI_B: (TICKER_B, "b.csv")}
    for figi in figis:
        ticker, filename = fixtures[figi]
        write_csv(data_dir / filename, rows=synthetic_rows(rows))
        specs.append(make_spec(data_dir, figi=figi, ticker=ticker,
                               filename=filename))
    return source.load(specs)


def build_real_config(dataset, bindings):
    """VirtualRunConfig на принятых fixture-данных контура HE-3
    (только публичный конструктор; execution-поле в конфигурации НЕ
    существует — исполнение зафиксировано disabled на уровне HE-3)."""
    return VirtualRunConfig(
        dataset=dataset,
        bindings=bindings,
        definition_mapping=make_definition_mapping(),
        profile_mapping=make_profile_mapping(),
        execution_run_id=EXECUTION_RUN_ID,
        data_source_id="he4_impl_fixture_dataset_v1",
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings=DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
    )


# --- реальный прогон + сбор -----------------------------------------------------

COLLECTOR = HistoricalRunResultsCollector()


def run_and_collect(dataset, bindings):
    """Полный штатный прогон HE-3 (execution disabled) + сбор результата
    через публичную фабрику HistoricalRunSources.from_virtual_integration.
    Возвращает (report, result, integration, runner)."""
    config = build_real_config(dataset, bindings)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"
    result = COLLECTOR.collect(
        HistoricalRunSources.from_virtual_integration(
            dataset=dataset, delivery_report=report,
            integration=integration))
    return report, result, integration, runner


def decision_journal_digest(integration):
    return integration.decision_engine.journal.digest()


def layer_digests(integration):
    return {layer: journal.digest()
            for layer, journal in integration.layer_journals.items()}


# --- синтетические fixtures сборщика (ТЗ §8; collector-specific) ----------------

SYN_RUN_ID = "run_he4_synthetic_01"
SYN_SHA_DATASET = "cd" * 32
SYN_SHA_CONFIG = "ef" * 32
SYN_HEX1, SYN_HEX2, SYN_HEX3 = "11" * 32, "22" * 32, "33" * 32
SYN_HEX4, SYN_HEX5, SYN_HEX6 = "44" * 32, "55" * 32, "66" * 32
SYN_TIME_FIRST = "2026-01-05T10:00:00Z"
SYN_TIME_LAST = "2026-01-05T10:10:00Z"


class _FixtureJournal:
    """Минимальный ПУБЛИЧНЫЙ контракт журнала (all_records/count) для
    collector-специфичных тестов. Записи — копии shapes реальных
    журналов H6/H7; fixture НЕ является журналом защищённой стадии."""

    def __init__(self, records) -> None:
        object.__setattr__(self, "fixture_records",
                           tuple(dict(record) for record in records))

    def all_records(self):
        return self.fixture_records

    def count(self) -> int:
        return len(self.fixture_records)


def syn_run_identity():
    """Реальный публичный RunIdentity (AL-1) с синтетическими
    identity-значениями."""
    return al.RunIdentity(
        execution_run_id=SYN_RUN_ID,
        strategy_id="he4_synth_demo",
        strategy_version="1.0.0",
        definition_sha256=SYN_HEX1,
        profile_id="he4_synth_profile",
        profile_version="1.0.0",
        profile_hash=SYN_HEX2,
        config_hash=SYN_HEX3,
        passport_sha256=SYN_HEX4,
        block_catalog_sha256=SYN_HEX5,
        assembler_version="1.0.0",
        data_source_id="he4_synth_dataset_v1",
    )


def syn_engine_snapshot(*, journal_count, execution_enabled=False,
                        order_count=0, fill_count=0):
    """Реальный публичный ExecutionEngineSnapshot (H7.5) с
    синтетическими значениями (disabled-конфигурация по умолчанию)."""
    return ExecutionEngineSnapshot(
        recovery_status="RECOVERED_EMPTY",
        execution_enabled=execution_enabled,
        config_sha256=SYN_SHA_CONFIG,
        journal_count=journal_count,
        journal_digest="ab" * 32,
        pending_order_count=0,
        blocked_runtime_instances=(),
        instruments_by_rid={"inst_a": "inst_a"},
        state_registry_size=0,
        order_count=order_count,
        fill_count=fill_count,
    )


def syn_empty_dataset():
    """Пустой набор (манифест без инструментов; публичный конструктор
    HE-1)."""
    manifest = HistoricalDatasetManifest(
        schema_version=DATASET_MANIFEST_SCHEMA_VERSION,
        declared_interval=None,
        instruments=(),
        dataset_sha256=SYN_SHA_DATASET,
        completeness_field_status="absent_all",
        first_event_time="",
        last_event_time="",
    )
    return HistoricalDataset(manifest=manifest, _bars_by_figi={})


def syn_dataset(total_bars):
    """Синтетический набор с манифестом без фактических баров
    (provenance-фикстура; collector читает ТОЛЬКО манифест)."""
    entry = HistoricalInstrumentManifestEntry(
        figi=FIGI_A, ticker=TICKER_A, uid="synthetic-uid-1",
        source_name="synthetic_a.csv", file_sha256=SYN_HEX6,
        bar_count=total_bars, first_event_time=SYN_TIME_FIRST,
        last_event_time=SYN_TIME_LAST, is_complete_provided=True)
    manifest = HistoricalDatasetManifest(
        schema_version=DATASET_MANIFEST_SCHEMA_VERSION,
        declared_interval="5m",
        instruments=(entry,),
        dataset_sha256=SYN_SHA_DATASET,
        completeness_field_status="present_all",
        first_event_time=SYN_TIME_FIRST,
        last_event_time=SYN_TIME_LAST,
    )
    return HistoricalDataset(manifest=manifest, _bars_by_figi={})


def syn_delivery_report(*, prepared, delivered, status="DELIVERED",
                        first=None, last=None, rejected_event_id=None,
                        rejected_reason_codes=(), stop_error=None):
    """Синтетический DeliveryReport (публичный frozen-конструктор HE-2;
    only collector-contract fields)."""
    return DeliveryReport(
        status=status,
        dataset_sha256=SYN_SHA_DATASET,
        bindings=("figi|ticker|inst_a",),
        execution_run_id=SYN_RUN_ID,
        stream_epoch=1,
        source_label="he4_synthetic",
        ordering_rule="(parse_event_time(event_time), figi)",
        prepared_event_count=prepared,
        delivered_count=delivered,
        first_event_time=first,
        last_event_time=last,
        clock_final_time=last,
        stop_error=stop_error,
        rejected_event_id=rejected_event_id,
        rejected_reason_codes=rejected_reason_codes,
        events=(),
    )


def syn_sources(*, dataset, report, decision_records=(),
                stream_records=(), signal_records=(), risk_records=(),
                position_records=(), execution_records=(),
                snapshot=None, position_views=None,
                execution_enabled=False):
    """Сборка HistoricalRunSources из синтетических fixtures (публичные
    конструкторы; контракты count() == len(all_records()) соблюдены)."""
    if snapshot is None:
        snapshot = syn_engine_snapshot(
            journal_count=len(execution_records))
    return HistoricalRunSources(
        dataset=dataset,
        delivery_report=report,
        run_identity=syn_run_identity(),
        decision_journal=_FixtureJournal(decision_records),
        decision_stream_journal=_FixtureJournal(stream_records),
        signal_journal=_FixtureJournal(signal_records),
        risk_journal=_FixtureJournal(risk_records),
        position_journal=_FixtureJournal(position_records),
        execution_journal=_FixtureJournal(execution_records),
        engine_snapshot=snapshot,
        execution_enabled=execution_enabled,
        position_views=position_views,
    )


def syn_execution_record(kind, payload):
    """Запись ExecutionJournal (shape принятого журнала H7.5)."""
    return {
        "record_index": 0, "kind": kind, "source": "EXECUTION",
        "runtime_instance_id": "inst_a", "event_time": None,
        "payload": dict(payload), "record_sha256": "0" * 64,
        "processing_timestamp": None,
    }


# --- fixtures реальных прогонов -------------------------------------------------

@pytest.fixture()
def source():
    return HistoricalDataSource()


@pytest.fixture()
def dataset_one(source, data_dir):
    return build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)


@pytest.fixture()
def dataset_two(source, data_dir):
    return build_real_dataset(source, data_dir,
                              figis=(FIGI_B, FIGI_A), rows=8)


# --- HE4-T01: пустой вход ----------------------------------------------------------

def test_he4_t01_empty_input_represented_truthfully():
    """Пустой вход (пустой манифест, ноль событий, пустые журналы)
    даёт честное all-zero представление; first/last — None; позиции и
    доходность — ЯВНО unavailable; результат детерминирован."""
    dataset = syn_empty_dataset()
    report = syn_delivery_report(prepared=0, delivered=0)
    result = COLLECTOR.collect(syn_sources(dataset=dataset, report=report))
    assert result.schema_version == RUN_RESULT_SCHEMA_VERSION
    assert result.event_processing.events_submitted == 0
    assert result.event_processing.events_processed == 0
    assert result.event_processing.events_not_processed == 0
    assert result.event_processing.events_rejected == 0
    assert result.event_processing.first_processed_event_time is None
    assert result.event_processing.last_processed_event_time is None
    assert result.decision_statistics.decisions_total == 0
    assert result.decision_statistics.journal_records_total == 0
    assert result.signal_statistics.signals_total == 0
    assert result.risk_statistics.verdicts_total == 0
    assert result.execution_statistics.journal_records_total == 0
    assert result.execution_statistics.orders_created == 0
    assert result.execution_statistics.fills_created == 0
    assert result.position_statistics.position_views_supplied is False
    assert result.position_statistics.open_positions.state == \
        METRIC_STATE_UNAVAILABLE
    assert result.position_statistics.open_positions.value is None
    assert result.position_statistics.completed_trades.state == \
        METRIC_STATE_NOT_COLLECTED
    assert result.profitability_metrics.win_rate.state == \
        METRIC_STATE_UNAVAILABLE
    # значимые нули закрытых таксономий (источники присутствуют)
    assert result.decision_statistics.by_kind[
        DecisionKind.ENTRY_CANDIDATE.value] == 0
    assert result.execution_statistics.by_record_kind["order_created"] == 0
    # повторный сбор — бит-в-бит тот же результат
    again = COLLECTOR.collect(syn_sources(dataset=dataset, report=report))
    assert again.canonical_json() == result.canonical_json()


# --- HE4-T02: валидный минимальный прогон --------------------------------------------

def test_he4_t02_valid_minimal_run_collected(dataset_one):
    """Минимальный прогон (один инструмент, 8 баров) собирается через
    публичную фабрику; каждый бар = одно событие = одно решение."""
    report, result, integration, runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    assert report.delivered_count == 8
    assert result.event_processing.events_submitted == 8
    assert result.event_processing.events_processed == 8
    assert result.event_processing.events_not_processed == 0
    assert result.dataset_provenance.instrument_count == 1
    assert result.dataset_provenance.total_input_bar_count == 8
    assert result.decision_statistics.decisions_total == 8
    breakdown = (result.decision_statistics.decisions_permitted
                 + result.decision_statistics.decisions_rejected
                 + result.decision_statistics.decisions_no_decision
                 + result.decision_statistics.decision_errors)
    assert breakdown == result.decision_statistics.decisions_total
    assert result.signal_statistics.signals_total == 8
    # вердикты выдаются РОВНО на маршрутизируемые сигналы
    # (ROUTABLE_SIGNAL_KINDS = ENTRY_SIGNAL/EXIT_SIGNAL — закрытый
    # словарь H7.5); NO_SIGNAL/ERROR_SIGNAL не маршрутизируются
    assert result.risk_statistics.verdicts_total == \
        result.signal_statistics.by_signal_kind["ENTRY_SIGNAL"] + \
        result.signal_statistics.by_signal_kind["EXIT_SIGNAL"]
    assert result.risk_statistics.verdicts_total == \
        (result.risk_statistics.permitted
         + result.risk_statistics.blocked
         + result.risk_statistics.indeterminate
         + result.risk_statistics.errors)
    assert result.execution_statistics.execution_not_permitted_count >= 1
    assert result.position_statistics.open_positions.state == \
        METRIC_STATE_MEASURED
    assert result.position_statistics.open_positions.value == 0
    assert result.dataset_provenance.dataset_schema_version == \
        DATASET_MANIFEST_SCHEMA_VERSION


# --- HE4-T03: несколько инструментов --------------------------------------------------

def test_he4_t03_multiple_instruments(dataset_two):
    """Набор из двух инструментов: provenance содержит оба, счётчики
    покрывают все бары обоих потоков (16)."""
    report, result, integration, _runner = run_and_collect(
        dataset_two, BINDINGS_TWO)
    assert report.delivered_count == 16
    assert result.dataset_provenance.instrument_count == 2
    assert result.dataset_provenance.total_input_bar_count == 16
    figis = [entry.figi for entry in result.dataset_provenance.instruments]
    assert figis == [FIGI_A, FIGI_B]  # канонический порядок манифеста
    assert result.event_processing.events_processed == 16
    # оба экземпляра реально обрабатывали события (реальный DecisionJournal)
    rids = {record["runtime_instance_id"]
            for record in integration.decision_engine.journal.all_records()}
    assert rids == set(integration.instances)


# --- HE4-T04: детерминированный порядок ------------------------------------------------

def test_he4_t04_deterministic_ordering(dataset_two):
    """Порядок provenance — канонический манифест HE-1 (FIGI) независимо
    от порядка подачи файлов; таксономии — в объявленном порядке
    закрытых словарей; правило порядка HE-2 перенесено verbatim."""
    report, result, _integration, _runner = run_and_collect(
        dataset_two, BINDINGS_TWO)
    figis = [entry.figi for entry in result.dataset_provenance.instruments]
    assert figis == sorted(figis) == [FIGI_A, FIGI_B]
    assert list(result.decision_statistics.by_kind) == \
        [kind.value for kind in DecisionKind]
    assert list(result.decision_statistics.non_decision_records) == \
        list(DECISION_NON_DECISION_KINDS)
    assert list(result.signal_statistics.by_signal_kind) == \
        ["ENTRY_SIGNAL", "EXIT_SIGNAL", "NO_SIGNAL", "ERROR_SIGNAL"]
    assert list(result.execution_statistics.by_record_kind) == \
        list(EXECUTION_RECORD_KINDS)
    assert result.dataset_provenance.ordering_rule == report.ordering_rule
    # метки обработанных событий — сетка conftest (порядок по времени)
    assert result.event_processing.first_processed_event_time == \
        "2026-01-05T10:00:00Z"
    assert result.event_processing.last_processed_event_time == \
        "2026-01-05T10:35:00Z"


# --- HE4-T05: повторение входа -> идентичный результат ----------------------------------

def test_he4_t05_repeated_run_identical_result(dataset_one):
    """Два полных прогона одного набора с одинаковой конфигурацией:
    бит-в-бит одинаковые canonical_json и result_sha256."""
    canonicals = []
    for _attempt in (1, 2):
        _report, result, _integration, _runner = run_and_collect(
            dataset_one, BINDINGS_ONE)
        canonicals.append((result.canonical_json(), result.result_sha256))
    assert canonicals[0] == canonicals[1]
    # и результат не зависит от числа повторных сборов на тех же sources
    config = build_real_config(dataset_one, BINDINGS_ONE)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset_one, delivery_report=report,
        integration=integration)
    first = COLLECTOR.collect(sources)
    second = COLLECTOR.collect(sources)
    assert first.canonical_json() == second.canonical_json()


# --- HE4-T06: источники не изменяются ----------------------------------------------------

def test_he4_t06_source_inputs_unchanged(dataset_one):
    """Сбор не мутирует источник: digests всех журналов, манифест и
    DeliveryReport идентичны до и после collect; повторный collect —
    тот же результат."""
    config = build_real_config(dataset_one, BINDINGS_ONE)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset_one, delivery_report=report,
        integration=integration)
    before = {
        "dataset_sha256": dataset_one.manifest.dataset_sha256,
        "manifest_instruments": dataclasses.astuple(
            dataset_one.manifest),
        "decision_digest": decision_journal_digest(integration),
        "layers": layer_digests(integration),
        "report": dataclasses.astuple(report),
    }
    result_first = COLLECTOR.collect(sources)
    result_second = COLLECTOR.collect(sources)
    after = {
        "dataset_sha256": dataset_one.manifest.dataset_sha256,
        "manifest_instruments": dataclasses.astuple(
            dataset_one.manifest),
        "decision_digest": decision_journal_digest(integration),
        "layers": layer_digests(integration),
        "report": dataclasses.astuple(report),
    }
    assert before == after
    assert result_first.canonical_json() == result_second.canonical_json()


# --- HE4-T07: execution-disabled прогон представлен корректно -----------------------------

def test_he4_t07_execution_disabled_representation(dataset_one):
    """Исполнение выключено: order_creation_permission =
    EXECUTION_NOT_PERMITTED; ноль ордеров/fills — значимые нули; это НЕ
    «неудачная сделка» и НЕ убыток (никаких profitability-чисел)."""
    _report, result, integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    execution = result.execution_statistics
    assert execution.execution_enabled is False
    assert execution.execution_disabled is True
    assert execution.order_creation_permission == \
        ORDER_CREATION_NOT_PERMITTED
    assert execution.orders_created == 0
    assert execution.fills_created == 0
    assert execution.pending_orders == 0
    assert execution.blocked_runtime_instances == ()
    not_created_reasons = dict(execution.order_not_created_by_reason)
    assert not_created_reasons["EXECUTION_NOT_PERMITTED"] == \
        execution.execution_not_permitted_count
    assert execution.execution_not_permitted_count >= 1
    # сверка с реальным журналом исполнения
    journal_records = integration.engine.journal.all_records()
    real_count = sum(
        1 for record in journal_records
        if record["kind"] == "order_not_created"
        and record["payload"]["reason"] == "EXECUTION_NOT_PERMITTED")
    assert execution.execution_not_permitted_count == real_count
    # доходность ЯВНО unavailable (никаких нулей и чисел)
    for name in ("realized_pnl", "win_rate", "profit_factor",
                 "max_drawdown", "sharpe_ratio", "average_trade_return"):
        metric = getattr(result.profitability_metrics, name)
        assert metric.state == METRIC_STATE_UNAVAILABLE
        assert metric.value is None


# --- HE4-T08: VirtualOrder/VirtualFill не сфабрикованы ------------------------------------

def test_he4_t08_no_virtual_orders_or_fills_fabricated(dataset_one):
    """Ни одного order_created/fill_created/fill_applied ни в снимке
    движка, ни в журнале, ни в результате; pending-ордеров нет."""
    _report, result, integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    assert integration.engine.snapshot().order_count == 0
    assert integration.engine.snapshot().fill_count == 0
    assert integration.engine.pending_orders() == ()
    assert result.execution_statistics.orders_created == 0
    assert result.execution_statistics.fills_created == 0
    assert result.execution_statistics.fills_applied == 0
    assert result.execution_statistics.by_record_kind["order_created"] == 0
    assert result.execution_statistics.by_record_kind["fill_created"] == 0
    assert result.execution_statistics.by_record_kind["fill_applied"] == 0
    assert result.position_statistics.transitions_by_kind["OPENED"] == 0
    assert result.position_statistics.transitions_by_kind["CLOSED"] == 0


# --- HE4-T09: отсутствующий источник -> unavailable ----------------------------------------

def test_he4_t09_missing_source_is_unavailable_not_zero():
    """Без position_views публичный источник позиций отсутствует:
    open_positions — UNAVAILABLE (value=None), а НЕ ноль."""
    dataset = syn_dataset(total_bars=2)
    report = syn_delivery_report(prepared=2, delivered=2, first=SYN_TIME_FIRST,
                                 last=SYN_TIME_FIRST)
    sources = syn_sources(
        dataset=dataset, report=report,
        execution_records=[syn_execution_record(
            "order_not_created",
            {"reason": "EXECUTION_NOT_PERMITTED"})])
    result = COLLECTOR.collect(sources)
    positions = result.position_statistics
    assert positions.position_views_supplied is False
    assert positions.open_positions.state == METRIC_STATE_UNAVAILABLE
    assert positions.open_positions.value is None
    assert positions.flat_positions.state == METRIC_STATE_UNAVAILABLE
    assert positions.by_view_status == {}
    assert positions.open_positions.detail is not None
    assert "position_view" in positions.open_positions.detail


# --- HE4-T10: ноль отличается от unavailable ------------------------------------------------

def test_he4_t10_zero_distinguished_from_unavailable():
    """Переданные position_views (все FLAT) дают ИЗМЕРЕННЫЙ ноль
    (value=0, state=MEASURED) — в отличие от UNAVAILABLE без источника;
    completed_trades остаётся NOT_COLLECTED в обоих случаях."""
    dataset = syn_dataset(total_bars=2)
    report = syn_delivery_report(prepared=2, delivered=2, first=SYN_TIME_FIRST,
                                 last=SYN_TIME_FIRST)
    with_views = syn_sources(
        dataset=dataset, report=report, position_views={"inst_a": "FLAT"})
    without_views = syn_sources(dataset=dataset, report=report)
    measured = COLLECTOR.collect(with_views).position_statistics
    unavailable = COLLECTOR.collect(without_views).position_statistics
    assert measured.open_positions.state == METRIC_STATE_MEASURED
    assert measured.open_positions.value == 0
    assert unavailable.open_positions.state == METRIC_STATE_UNAVAILABLE
    assert unavailable.open_positions.value is None
    assert measured.open_positions.state != \
        unavailable.open_positions.state
    assert measured.by_view_status == {"FLAT": 1, "OPEN": 0,
                                       "CLOSED": 0, "CLEARED": 0}
    assert measured.completed_trades.state == METRIC_STATE_NOT_COLLECTED
    assert measured.completed_trades.detail == COMPLETED_TRADES_DETAIL
    assert unavailable.completed_trades.state == METRIC_STATE_NOT_COLLECTED


# --- HE4-T11: некорректный вход — fail-closed -----------------------------------------------

def test_he4_t11_invalid_input_fails_closed():
    """Каждое нарушение контракта источников — типизированный отказ с
    reason_code; «починенного» результата не существует."""
    dataset = syn_dataset(total_bars=2)
    report = syn_delivery_report(prepared=2, delivered=2)
    empty_snapshot = syn_engine_snapshot(journal_count=0)
    # 1. sources не HistoricalRunSources
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(None)
    assert caught.value.reason_code == "sources_type"
    # 2. dataset неверного типа
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(dataset=report, report=report))
    assert caught.value.reason_code == "dataset_type"
    # 3. delivery_report неверного типа
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(dataset=dataset, report=dataset))
    assert caught.value.reason_code == "delivery_report_type"
    # 4. неизвестный статус доставки
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset,
            report=DeliveryReport(
                status="STOPPED_SOMETHING_NEW",
                dataset_sha256=SYN_SHA_DATASET, bindings=(),
                execution_run_id=SYN_RUN_ID, stream_epoch=1,
                source_label="he4", ordering_rule="rule",
                prepared_event_count=2, delivered_count=2,
                first_event_time=None, last_event_time=None,
                clock_final_time=None, stop_error=None,
                rejected_event_id=None, rejected_reason_codes=(),
                events=())))
    assert caught.value.reason_code == "delivery_status_unknown"
    # 5. delivered > prepared
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset,
            report=syn_delivery_report(prepared=1, delivered=2)))
    assert caught.value.reason_code == "delivered_exceeds_prepared"
    # 6. dataset_sha256 отчёта расходится с манифестом
    mismatched = syn_delivery_report(prepared=2, delivered=2)
    object.__setattr__(mismatched, "dataset_sha256", "ab" * 32)
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(dataset=dataset, report=mismatched))
    assert caught.value.reason_code == "dataset_sha256_mismatch"
    # 7. execution_run_id расходится
    wrong_id = syn_delivery_report(prepared=2, delivered=2)
    object.__setattr__(wrong_id, "execution_run_id", "run_other")
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(dataset=dataset, report=wrong_id))
    assert caught.value.reason_code == "execution_run_id_mismatch"
    # 8. prepared расходится с total_bar_count
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset,
            report=syn_delivery_report(prepared=3, delivered=3)))
    assert caught.value.reason_code == "prepared_count_mismatch"
    # 9. флаг исполнения расходится со снимком
    enabled_snapshot = syn_engine_snapshot(journal_count=0,
                                           execution_enabled=True)
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=enabled_snapshot))
    assert caught.value.reason_code == "execution_flag_mismatch"
    # 10. snapshot без обязательного поля
    class _BrokenSnapshot:
        execution_enabled = False
        order_count = 0
        # fill_count отсутствует
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=_BrokenSnapshot()))
    assert caught.value.reason_code == "engine_snapshot_contract"
    # 11. журнал: count() расходится с all_records()
    class _BadCountJournal(_FixtureJournal):
        def count(self):
            return 99
    bad_journal_sources = HistoricalRunSources(
        dataset=dataset, delivery_report=report,
        run_identity=syn_run_identity(),
        decision_journal=_BadCountJournal([]),
        decision_stream_journal=_FixtureJournal([]),
        signal_journal=_FixtureJournal([]),
        risk_journal=_FixtureJournal([]),
        position_journal=_FixtureJournal([]),
        execution_journal=_FixtureJournal([]),
        engine_snapshot=empty_snapshot,
        execution_enabled=False)
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(bad_journal_sources)
    assert caught.value.reason_code == "journal_count_mismatch"
    # 12. неизвестный kind записи журнала решений
    with pytest.raises(HistoricalRunRecordError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=empty_snapshot,
            decision_records=[{"kind": "FUTURE_KIND"}]))
    assert caught.value.reason_code == "unknown_record_kind"
    # 13. неизвестный signal_kind в payload
    with pytest.raises(HistoricalRunRecordError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=empty_snapshot,
            signal_records=[{"kind": "signal", "payload":
                             {"signal_kind": "FUTURE_SIGNAL"}}]))
    assert caught.value.reason_code == "unknown_signal_kind"
    # 14. неизвестный verdict_status
    with pytest.raises(HistoricalRunRecordError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=empty_snapshot,
            risk_records=[{"kind": "verdict", "payload":
                           {"verdict_status": "FUTURE_STATUS"}}]))
    assert caught.value.reason_code == "unknown_verdict_status"
    # 15. неизвестная причина order_not_created
    one_record_snapshot = syn_engine_snapshot(journal_count=1)
    with pytest.raises(HistoricalRunRecordError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=one_record_snapshot,
            execution_records=[syn_execution_record(
                "order_not_created", {"reason": "FUTURE_REASON"})]))
    assert caught.value.reason_code == "unknown_order_not_created_reason"
    # 16. неизвестный статус position_views
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(syn_sources(
            dataset=dataset, report=report, snapshot=empty_snapshot,
            position_views={"inst_a": "MARGIN_CALL"}))
    assert caught.value.reason_code == "position_views_invalid"
    # 17. run_identity без обязательного поля
    broken_identity = syn_run_identity()
    object.__setattr__(broken_identity, "strategy_id", "")
    broken_sources = HistoricalRunSources(
        dataset=dataset, delivery_report=report,
        run_identity=broken_identity,
        decision_journal=_FixtureJournal([]),
        decision_stream_journal=_FixtureJournal([]),
        signal_journal=_FixtureJournal([]),
        risk_journal=_FixtureJournal([]),
        position_journal=_FixtureJournal([]),
        execution_journal=_FixtureJournal([]),
        engine_snapshot=empty_snapshot,
        execution_enabled=False)
    with pytest.raises(HistoricalRunSourcesError) as caught:
        COLLECTOR.collect(broken_sources)
    assert caught.value.reason_code == "run_identity_contract"


# --- HE4-T12: без приватных API --------------------------------------------------------------

_RESULT_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "results.py")


def _results_module_source():
    with open(_RESULT_MODULE_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def test_he4_t12_no_private_api_usage():
    """AST: results.py не обращается к приватным атрибутам ЧУЖИХ
    объектов (никакой приватный член защищённых пакетов или внешних
    структур недоступен); собственные внутренние помощники допускаются
    только через self/cls; известные приватные члены отсутствуют в
    тексте."""
    tree = ast.parse(_results_module_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("_"):
                receiver = node.value
                own = (isinstance(receiver, ast.Name)
                       and receiver.id in {"self", "cls"})
                dunder = attr.startswith("__") and attr.endswith("__")
                assert own or dunder, \
                    f"приватный атрибут чужого объекта недопустим: .{attr}"
    source_text = _results_module_source()
    for fragment in ("._records", "._bars_by_figi", "._chain",
                     "._integration", "._journal", "._plan",
                     "._engine", "._config"):
        assert fragment not in source_text, \
            f"приватный член {fragment!r} в тексте модуля"


# --- HE4-T13: без записей файлов --------------------------------------------------------------

def test_he4_t13_no_filesystem_writes(dataset_one):
    """AST: results.py не содержит open()/os./pathlib; поведенчески:
    каталог теста не получает новых файлов от collect (реальный прогон
    + синтетический прогон)."""
    tree = ast.parse(_results_module_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in {
                    "os", "pathlib", "shutil", "tempfile"}, \
                    f"файловый импорт недопустим: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in {
                "os", "pathlib", "shutil", "tempfile"}, \
                f"файловый импорт недопустим: {node.module}"
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id != "open", "open() запрещён в results.py"
            if isinstance(func, ast.Attribute):
                assert func.attr not in {"write", "mkdir", "unlink",
                                         "rename"}, \
                    f"файловая операция недопустима: .{func.attr}"
    # поведенчески: collect ничего не пишет (реальный прогон)
    probe_dir = Path(os.path.dirname(_RESULT_MODULE_PATH))
    listing_before = sorted(p.name for p in probe_dir.iterdir())
    _report, result, _integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    _ = result.canonical_json()
    listing_after = sorted(p.name for p in probe_dir.iterdir())
    assert listing_before == listing_after


# --- HE4-T14: без системного времени -----------------------------------------------------------

_FORBIDDEN_TIME_NODES = {
    "time", "datetime", "random", "uuid", "secrets", "threading",
    "subprocess", "socket", "asyncio", "multiprocessing",
}
_FORBIDDEN_TIME_CALLS = {
    "time", "monotonic", "perf_counter", "now", "utcnow", "today",
    "time_ns", "perf_counter_ns", "uuid4", "random",
}


def test_he4_t14_no_system_time_dependency(dataset_one):
    """AST: results.py не импортирует время/случайность и не обращается
    к часам; поведенчески: все метки результата — из набора данных
    (никаких wall-clock значений)."""
    tree = ast.parse(_results_module_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in _FORBIDDEN_TIME_NODES, \
                    f"запрещённый импорт: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            assert root not in _FORBIDDEN_TIME_NODES, \
                f"запрещённый импорт из: {node.module}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in _FORBIDDEN_TIME_CALLS, \
                f"запрещённый доступ к часам: .{node.attr}"
    _report, result, integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    dataset_times = set()
    for bar in integration.config.dataset.all_bars():
        dataset_times.add(bar.event_time)
        # isoformat-форма HE-2 clock_final_time (datetime.isoformat UTC)
        dataset_times.add(bar.event_time.replace("Z", "+00:00"))
    provenance = result.dataset_provenance
    manifest_times = {provenance.dataset_first_event_time,
                      provenance.dataset_last_event_time}
    for entry in provenance.instruments:
        manifest_times.update({entry.first_event_time,
                               entry.last_event_time})
    events = result.event_processing
    observed = {
        events.first_processed_event_time,
        events.last_processed_event_time,
        events.clock_final_time,
    }
    for stamp in observed:
        assert stamp is None or stamp in dataset_times, \
            f"метка вне набора данных: {stamp!r}"
    assert manifest_times <= (dataset_times | {""})


# --- HE4-T15: без брокера/live-исполнения --------------------------------------------------------

_FORBIDDEN_NETWORK = {
    "requests", "socket", "urllib", "http", "websocket", "ftplib",
    "telnetlib", "smtplib", "asyncio", "threading", "subprocess",
    "ssl", "sslwrap",
}


def test_he4_t15_no_broker_live_execution_dependency(dataset_one):
    """AST: results.py не импортирует сеть/брокеров; исполнение НИКОГДА
    не включается (нет ExecutionConfig/VirtualOrder/VirtualFill
    конструкций); все собранные результаты отражают disabled-прогон."""
    tree = ast.parse(_results_module_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in _FORBIDDEN_NETWORK, \
                    f"запрещён импорт {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in _FORBIDDEN_NETWORK, \
                f"запрещён импорт из {node.module}"
    source_text = _results_module_source()
    assert "ExecutionConfig(" not in source_text
    assert "VirtualOrder(" not in source_text
    assert "VirtualFill(" not in source_text
    assert "execution_enabled=True" not in source_text
    # фактический результат реального прогона — disabled-представление
    _report, result, integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    assert integration.execution_enabled is False
    assert result.execution_statistics.execution_enabled is False


# --- дополнительные проверки -----------------------------------------------------------------------

def test_he4_digest_covers_full_payload(dataset_one):
    """result_sha256 = canonical_sha256(канонический payload БЕЗ
    result_sha256); as_dict() содержит результат и schema_version."""
    _report, result, _integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    payload = result.as_dict()
    assert payload["result_sha256"] == result.result_sha256
    assert payload["schema_version"] == RUN_RESULT_SCHEMA_VERSION
    without_digest = {key: value for key, value in payload.items()
                      if key != "result_sha256"}
    assert result.result_sha256 == canonical_sha256(without_digest)


def test_he4_result_immutability(dataset_one):
    """Результат и разделы frozen: изменение атрибута запрещено;
    отображения таксономий неизменяемы; canonical_json — чистый JSON."""
    _report, result, _integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    with pytest.raises(Exception):
        result.result_sha256 = "tampered"
    with pytest.raises(Exception):
        result.execution_statistics.orders_created = 99
    with pytest.raises(Exception):
        result.decision_statistics.by_kind["NO_DECISION"] = 42
    with pytest.raises(Exception):
        result.execution_statistics.by_record_kind["order_created"] = 5
    payload = result.as_dict()
    assert payload == result.as_dict()
    assert result.canonical_json() == result.canonical_json()


def test_he4_metric_value_validation():
    """MetricValue: MEASURED обязан нести число; не-MEASURED не несёт
    значения; bool/NaN-семантика запрещена; неизвестное состояние —
    отказ."""
    metric = MetricValue.measured(0)
    assert metric.state == METRIC_STATE_MEASURED and metric.value == 0
    assert MetricValue.measured(2.5).value == 2.5
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state=METRIC_STATE_MEASURED, value=None)
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state=METRIC_STATE_MEASURED, value=True)
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state=METRIC_STATE_UNAVAILABLE, value=0)
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state="SOMEDAY", value=1)
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state=METRIC_STATE_NOT_COLLECTED, value=7)


def test_he4_synthetic_stopped_run_representation():
    """STOPPED_RUNTIME_REJECTION представляется честно: события после
    останова НЕ «обработаны» (events_not_processed), rejected-поля и
    stop_error перенесены verbatim; доставки-обманки нет."""
    dataset = syn_dataset(total_bars=6)
    report = syn_delivery_report(
        prepared=6, delivered=3, status="STOPPED_RUNTIME_REJECTION",
        first=SYN_TIME_FIRST, last=SYN_TIME_LAST,
        rejected_event_id="event_4",
        rejected_reason_codes=("EXECUTION_HALTED:SYNTHETIC",),
        stop_error="synthetic stop at index 3")
    decision_records = [
        {"kind": "ENTRY_CANDIDATE", "decision": "ENTRY_CANDIDATE",
         "runtime_instance_id": "inst_a", "event_id": f"e{i}",
         "result": {"decision": "ENTRY_CANDIDATE"}}
        for i in range(3)]
    stream_records = [
        {"record_index": i, "kind": "decision", "source": "inline",
         "runtime_instance_id": "inst_a", "payload": {},
         "record_sha256": "0" * 64, "processing_timestamp": None}
        for i in range(3)]
    execution_records = [syn_execution_record(
        "order_not_created", {"reason": "EXECUTION_NOT_PERMITTED"})]
    result = COLLECTOR.collect(syn_sources(
        dataset=dataset, report=report,
        decision_records=decision_records,
        stream_records=stream_records,
        execution_records=execution_records))
    events = result.event_processing
    assert events.delivery_status == "STOPPED_RUNTIME_REJECTION"
    assert events.events_submitted == 6
    assert events.events_processed == 3
    assert events.events_not_processed == 3
    assert events.events_rejected == 1
    assert events.rejected_event_id == "event_4"
    assert events.rejected_reason_codes == \
        ("EXECUTION_HALTED:SYNTHETIC",)
    assert events.stop_error == "synthetic stop at index 3"
    assert result.decision_statistics.decisions_total == 3
    assert result.decision_statistics.decisions_permitted == 3
    assert DELIVERY_STATUS_VALUES == (
        "DELIVERED", "STOPPED_CLOCK_ERROR", "STOPPED_DELIVERY_ERROR",
        "STOPPED_RUNTIME_REJECTION")


def test_he4_profitability_not_collected_branch_when_fills_present():
    """Ветка будущих прогонов: при наличии virtual fills доходность
    остаётся НЕ вычисленной (NOT_COLLECTED, определения не
    ратифицированы) — синтетическая проверка ЛОГИКИ сборщика, не
    демонстрация торговли."""
    dataset = syn_dataset(total_bars=2)
    report = syn_delivery_report(prepared=2, delivered=2,
                                 first=SYN_TIME_FIRST,
                                 last=SYN_TIME_FIRST)
    execution_records = [
        syn_execution_record("fill_created", {"fill_sha256": "0" * 64}),
        syn_execution_record("fill_created", {"fill_sha256": "1" * 64}),
        syn_execution_record("fill_created", {"fill_sha256": "2" * 64}),
    ]
    snapshot = syn_engine_snapshot(journal_count=3, fill_count=3,
                                   order_count=0)
    result = COLLECTOR.collect(syn_sources(
        dataset=dataset, report=report, snapshot=snapshot,
        execution_records=execution_records))
    for name in ("realized_pnl", "win_rate", "profit_factor",
                 "max_drawdown", "sharpe_ratio", "average_trade_return"):
        metric = getattr(result.profitability_metrics, name)
        assert metric.state == METRIC_STATE_NOT_COLLECTED
        assert metric.value is None


def test_he4_factory_from_virtual_integration_public_only(dataset_one):
    """Фабрика from_virtual_integration читает ТОЛЬКО публичные
    атрибуты интеграции; собранные источники дают тот же результат, что
    и ручная сборка из тех же публичных объектов."""
    config = build_real_config(dataset_one, BINDINGS_ONE)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    via_factory = HistoricalRunSources.from_virtual_integration(
        dataset=dataset_one, delivery_report=report,
        integration=integration)
    manual = HistoricalRunSources(
        dataset=dataset_one,
        delivery_report=report,
        run_identity=integration.run_identity,
        decision_journal=integration.decision_engine.journal,
        decision_stream_journal=integration.layer_journals[
            "DECISION_STREAM"],
        signal_journal=integration.layer_journals["SIGNAL"],
        risk_journal=integration.layer_journals["RISK"],
        position_journal=integration.layer_journals["POSITION"],
        execution_journal=integration.layer_journals["EXECUTION"],
        engine_snapshot=integration.engine.snapshot(),
        execution_enabled=integration.execution_enabled,
        position_views={
            rid: integration.vpm.position_view(rid).status
            for rid in sorted(integration.instances)},
    )
    result_factory = COLLECTOR.collect(via_factory)
    result_manual = COLLECTOR.collect(manual)
    assert result_factory.canonical_json() == result_manual.canonical_json()
    # фабрика отвергает посторонние объекты
    with pytest.raises(HistoricalRunSourcesError):
        HistoricalRunSources.from_virtual_integration(
            dataset=dataset_one, delivery_report=report,
            integration=None)


def test_he4_full_payload_json_safe_and_canonical(dataset_one):
    """Канонический payload JSON-совместим и стабилен: canonical_json
    дважды даёт байт-в-байт тот же текст; все разделы присутствуют."""
    _report, result, _integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    text = result.canonical_json()
    assert text == result.canonical_json()
    assert len(text) > 0
    import json
    parsed = json.loads(text)
    for section in ("run_identity", "dataset_provenance",
                    "event_processing", "decision_statistics",
                    "signal_statistics", "risk_statistics",
                    "execution_statistics", "position_statistics",
                    "profitability_metrics"):
        assert section in parsed
    assert parsed["schema_version"] == RUN_RESULT_SCHEMA_VERSION


# --- HE-4-A: Коррекция A — КОНЕЧНЫЕ значения MetricValue ------------------

def test_he4_a_measured_rejects_nan_and_infinities():
    """Коррекция A: MEASURED принимает только конечные числа; NaN,
    +inf и -inf — типизированный отказ HistoricalRunResultsError с
    reason_code="metric_value_not_finite" (через конструктор и через
    фабрику MetricValue.measured)."""
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(HistoricalRunResultsError) as exc:
            MetricValue(state=METRIC_STATE_MEASURED, value=bad)
        assert exc.value.reason_code == "metric_value_not_finite"
        with pytest.raises(HistoricalRunResultsError) as exc_factory:
            MetricValue.measured(bad)
        assert exc_factory.value.reason_code == "metric_value_not_finite"


def test_he4_a_measured_rejects_bool():
    """Коррекция A: bool (True и False) запрещён в MEASURED —
    типизированный отказ; семантика остальных состояний MetricValue
    не изменена: не-MEASURED состояния значение НЕ несут."""
    for bad in (True, False):
        with pytest.raises(HistoricalRunResultsError) as exc:
            MetricValue(state=METRIC_STATE_MEASURED, value=bad)
        assert exc.value.reason_code == "metric_value_missing"
    with pytest.raises(HistoricalRunResultsError) as exc_unavailable:
        MetricValue(state=METRIC_STATE_UNAVAILABLE, value=0)
    assert exc_unavailable.value.reason_code == "metric_value_forbidden"
    with pytest.raises(HistoricalRunResultsError) as exc_not_applicable:
        MetricValue(state=METRIC_STATE_NOT_APPLICABLE, value=1)
    assert exc_not_applicable.value.reason_code == "metric_value_forbidden"
    with pytest.raises(HistoricalRunResultsError):
        MetricValue(state=METRIC_STATE_NOT_COLLECTED, value=7)


def test_he4_a_measured_accepts_finite_values():
    """Коррекция A: обычные конечные числа, включая 0, разрешены —
    конечные положительные и отрицательные int/float принимаются как
    есть; значение остаётся числом (не bool)."""
    for good in (0, 3, -7, 0.0, 2.5, -1.25):
        metric = MetricValue(state=METRIC_STATE_MEASURED, value=good)
        assert metric.state == METRIC_STATE_MEASURED
        assert metric.value == good
        assert isinstance(metric.value, (int, float))
        assert not isinstance(metric.value, bool)
        assert math.isfinite(metric.value)
    assert MetricValue.measured(0).value == 0
    assert MetricValue.measured(-4.5).value == -4.5
    assert MetricValue.measured(10 ** 6).value == 10 ** 6


# --- HE-4-A: Коррекция B — семантика гейта исполнения ---------------------

def test_he4_a_execution_gate_false_reflects_not_permitted(dataset_one):
    """Коррекция B (execution_enabled=False): реальный прогон HE-3
    честно отражается как EXECUTION_NOT_PERMITTED; семантика False
    коррекцией НЕ изменена, нового значения конфигурационного гейта
    здесь нет."""
    _report, result, integration, _runner = run_and_collect(
        dataset_one, BINDINGS_ONE)
    execution = result.execution_statistics
    assert integration.execution_enabled is False
    assert execution.execution_enabled is False
    assert execution.execution_disabled is True
    assert execution.order_creation_permission == \
        ORDER_CREATION_NOT_PERMITTED
    assert execution.order_creation_permission != \
        ORDER_CREATION_PERMITTED_BY_CONFIG_GATE
    assert execution.order_creation_permission == "EXECUTION_NOT_PERMITTED"


def test_he4_a_execution_gate_true_describes_config_gate_only():
    """Коррекция B (execution_enabled=True): включённый
    конфигурационный гейт отражается значением
    PERMITTED_BY_CONFIG_GATE, которое описывает ТОЛЬКО состояние
    конфигурационного гейта ExecutionEngine — оно НЕ обозначает
    фактическое разрешение конкретного ордера: ноль созданных ордеров
    и ноль fills остаются значимыми нулями, а не «разрешённой сделкой»
    (синтетические fixtures — проверка логики сборщика; ордера/fills
    НЕ создаются и доходность НЕ демонстрируется)."""
    dataset = syn_dataset(total_bars=2)
    report = syn_delivery_report(prepared=2, delivered=2,
                                 first=SYN_TIME_FIRST,
                                 last=SYN_TIME_FIRST)
    snapshot = syn_engine_snapshot(journal_count=0,
                                   execution_enabled=True)
    result = COLLECTOR.collect(syn_sources(
        dataset=dataset, report=report, snapshot=snapshot,
        execution_enabled=True))
    execution = result.execution_statistics
    assert execution.execution_enabled is True
    assert execution.execution_disabled is False
    # значение однозначно описывает конфигурационный гейт, а не сделку
    assert ORDER_CREATION_PERMITTED_BY_CONFIG_GATE == \
        "PERMITTED_BY_CONFIG_GATE"
    assert execution.order_creation_permission == \
        ORDER_CREATION_PERMITTED_BY_CONFIG_GATE
    assert execution.order_creation_permission != "PERMITTED"
    assert execution.order_creation_permission != \
        ORDER_CREATION_NOT_PERMITTED
    # включённый гейт НЕ изобретает фактических исходов сделки
    assert execution.orders_created == 0
    assert execution.fills_created == 0
    assert execution.fills_applied == 0
    assert execution.pending_orders == 0
    assert execution.execution_not_permitted_count == 0
    assert execution.blocked_runtime_instances == ()
    # доходность по-прежнему НЕ вычисляется (нет fills — unavailable)
    for name in ("realized_pnl", "win_rate", "profit_factor",
                 "max_drawdown", "sharpe_ratio", "average_trade_return"):
        metric = getattr(result.profitability_metrics, name)
        assert metric.state == METRIC_STATE_UNAVAILABLE
        assert metric.value is None
