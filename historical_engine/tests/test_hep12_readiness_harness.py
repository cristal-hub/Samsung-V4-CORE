# historical_engine/tests/test_hep12_readiness_harness.py
# SAMSUNG V4 CORE — TASK HE-P12: READINESS VALIDATION HARNESS.
#
# НАЗНАЧЕНИЕ (ТЗ HE-P12 §2; проект — HE-P11 v1.1 §15.7, §16):
# ОДИН изолированный тестовый модуль, который превращает документированную
# готовность HE-P11 в ИСПОЛНЯЕМЫЕ доказательства на реальном полном пути
# HE-3 (HistoricalData → Runtime → Production Blocks → DecisionEngine →
# SignalInterpreter → RiskGate → Virtual Execution (disabled) →
# Audit Ledger → HE-4).
#
# ПРАВИЛА (ТЗ HE-P12 §3, §4.2, §22):
#   * ТОЛЬКО существующие публичные API защищённых стадий; production-код,
#     контракты, каталоги, определения, профили, конфигурации и предыдущие
#     отчёты НЕ изменяются; новые файлы — только этот модуль (и отчёт
#     HE-P12);
#   * НЕТ торговой логики: ни порогов, ни BUY/SELL, ни фильтров, ни
#     правил входа/выхода, ни оптимизации. Definition/Profile — ПРИНЯТЫЙ
#     fixture-контур HE-3/HE-4 ("Технический контур-фикстур ... НЕ
#     является торговой стратегией") + экземпляры четырёх production-
#     блоков БЕЗ условий (прецедент test_hep3_bar_range._smoke_config и
#     test_hep9_computation_pack._pack_definition_mapping);
#   * единственные значения параметров A/B — ПРИНЯТЫЕ fixture-значения
#     score_threshold: 1.5 (fixture, test_he4_results.PARAMS) и 2.5
#     (значение принятого unit-теста test_d_scoring.test_D02). Они
#     НЕ являются рекомендованными параметрами стратегии и НЕ имеют
#     торгового смысла:
#           NON-TRADING TEST FIXTURE — NO STRATEGY MEANING;
#   * НЕТ включения исполнения: execution disabled зафиксирован уровнем
#     HE-3 (поле execution_enabled в VirtualRunConfig не существует);
#     НЕТ VirtualOrder/VirtualFill; НЕТ сети/брокера/подпроцессов;
#   * детерминизм: синтетические бары conftest (фиксированная 5-минутная
#     сетка), фиксированные константы; НЕТ системного времени/случайности;
#   * файловые записи — ТОЛЬКО pytest tmp_path (через принятые
#     build_real_dataset/write_csv); репозиторий не изменяется;
#   * изоляция: КАЖДЫЙ полный прогон получает собственные registry,
#     integration, ledger и collector (никакого разделяемого состояния).
#
# КЕЙСЫ (ТЗ HE-P12 §5-§15; классы из HE-P11 §16):
#   P1  production registry wiring + реальное участие всех 4 блоков;
#   P2  реальная audit reconciliation (5 слоёв, RECONCILED);
#   P3  execution disabled / zero orders / zero fills;
#   P4  Profile Identity A/B (два реальных прогона; identity ≠ effect);
#   P5  Parameter-effect A/B полного прогона (score_threshold 1.5→2.5);
#   N1  сборка production-definition БЕЗ явных registry — fail-closed;
#   N2  контракт VirtualRunConfig (поле execution_enabled отсутствует);
#   N3  profitability-метрики остаются UNAVAILABLE (не нули);
#   D1  deterministic replay (два прогона, идентичные digests/результат);
#   D2  prefix invariance (префикс 6 баров vs полный 8; записи до T);
#   S1  AST-безопасность самого модуля;
#   S2  файловая безопасность (записи только в tmp_path);
#   S3  отсутствие системного времени/случайности.
#
# CORRECTION (вторая итерация HE-P12; дефекты независимого аудита):
#   * D2 — сравнение записей ЦЕЛИКОМ: исключается ТОЛЬКО
#     processing_timestamp (V-9=B); record_sha256, payload-хеши и
#     provenance СОХРАНЯЮТСЯ в сравнении (узкий
#     _strip_processing_timestamp; _strip_non_semantic остаётся только
#     в P4); добавлены EXECUTION-слой, проверка RunIdentity и
#     sensitivity-проверка механизма сравнения;
#   * S2 — инвентарь ВЕСЬ repository root (SHA-256 содержимого, не
#     размеры; корень — детерминированно от файла модуля; CORRECTION-2:
#     .git ВКЛЮЧЁН в инвентарь; исключения — ровно точные компоненты
#     __pycache__/.pytest_cache) + sensitivity-проверка инвентаря
#     (11 пунктов, вкл. включение и детекцию изменений внутри .git).
#   Остальные кейсы (P1-P5, N1-N3, D1, S1, S3) без изменений.
import ast
import dataclasses
import hashlib
import json
import math
from pathlib import Path

import pytest

from conftest import FIGI_A

import runtime_test_blocks
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS

from block_registry import (
    BlockRegistry,
    load_catalog_document,
    load_catalog_into_registry,
)
from strategy_runtime import ExecutiveBlockRegistry
from runtime_orchestration.errors import AssemblyError

from test_he4_results import (
    BINDINGS_ONE,
    DECISION_CONDITION_BINDINGS,
    EXECUTION_POLICY_VERSION,
    PRICE_SOURCE,
    RISK_CONSTRAINTS,
    RISK_PROFILE_ID,
    RISK_POLICY_VERSION,
    build_position_policy,
    build_real_dataset,
    make_definition_mapping,
    make_profile_mapping,
)
from test_hep3_bar_range import BAR_RANGE_INSTANCE_ID, bar_range_spec_entry
from test_hep5_candle_body import (
    CANDLE_BODY_INSTANCE_ID,
    candle_body_spec_entry,
)
from test_hep7_volume_value import (
    VOLUME_VALUE_INSTANCE_ID,
    volume_value_spec_entry,
)
from test_hep9_candle_direction import (
    CANDLE_DIRECTION_INSTANCE_ID,
    candle_direction_spec_entry,
)

from historical_engine.data_source import HistoricalDataSource
from historical_engine.production_blocks import register_production_executors
from historical_engine.production_blocks.bar_range import BAR_RANGE_EXECUTOR
from historical_engine.production_blocks.candle_body import (
    CANDLE_BODY_EXECUTOR,
)
from historical_engine.production_blocks.volume_value import (
    VOLUME_VALUE_EXECUTOR,
)
from historical_engine.production_blocks.candle_direction import (
    CANDLE_DIRECTION_EXECUTOR,
)
from historical_engine.results import (
    METRIC_STATE_UNAVAILABLE,
    HistoricalRunResultsCollector,
    HistoricalRunSources,
)
from historical_engine.virtual_integration import (
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
    VirtualRunConfig,
)

# --- детерминированные константы -----------------------------------------------

HARNESS_INSTRUMENT_ID = "inst_hep12_harness"
# ЕДИНЫЙ run_id для всех сравниваемых пар прогонов (P4/P5/D1/D2):
# по контракту RunIdentity (audit_ledger/model.py:200+) execution_run_id
# входит в identity; фиксированный ОДИН id isolирует различия пары
# РОВНО до profile/parameter-полей (протокол HE-P11 §11 «Proving
# runs differ only by profile»).
HARNESS_RUN_ID = "run_hep12_harness_01"
DATASET_ROWS = 8          # полный набор (прецедент test_hep3_30/31)
PREFIX_ROWS = 6           # префикс D2 (bars6 == bars8[:6] по конструктору
#                           synthetic_rows: одинаковые строки 0..5)
BOUNDARY_TIME = "2026-01-05T10:25:00Z"  # метка 6-го бара (последний
#                           бар префикса; сетка conftest 10:00 + 5*i мин)

# Принятые fixture-значения параметра порога scoring (test_he4_results.
# PARAMS + test_d_scoring.test_D01/test_D02). NON-TRADING TEST FIXTURE —
# NO STRATEGY MEANING (порог не является торговым правилом).
SCORE_THRESHOLD_A = 1.5
SCORE_THRESHOLD_B = 2.5
SCORING_WEIGHT = 2.0      # weight_counter принятого fixture-профиля
PROFILE_ID_A = "he3_contour_profile"        # принятый fixture-профиль
PROFILE_VERSION_A = "1.0.0"
PROFILE_ID_B = "hep12_identity_profile_b"   # P4: ТОЛЬКО identity-поля
PROFILE_VERSION_B = "2.0.0"

# Четыре production-блока (ТЗ HE-P12 §5): точные ПРИНЯТЫЕ записи H.2
# из собственных тестовых модулей блоков (прецедент импорта принятых
# fixture-конструкторов: test_hep9_computation_pack).
PRODUCTION_BLOCKS = (
    ("bar_range", BAR_RANGE_EXECUTOR, bar_range_spec_entry,
     BAR_RANGE_INSTANCE_ID),
    ("candle_body", CANDLE_BODY_EXECUTOR, candle_body_spec_entry,
     CANDLE_BODY_INSTANCE_ID),
    ("volume_value", VOLUME_VALUE_EXECUTOR, volume_value_spec_entry,
     VOLUME_VALUE_INSTANCE_ID),
    ("candle_direction", CANDLE_DIRECTION_EXECUTOR,
     candle_direction_spec_entry, CANDLE_DIRECTION_INSTANCE_ID),
)

# Слои аудита (контракт VirtualIntegration.layer_journals,
# virtual_integration.py:416-424; «пять слоёв» HE-P11 §6.5/§8.8).
EXPECTED_AUDIT_LAYERS = (
    "DECISION_STREAM", "SIGNAL", "RISK", "POSITION", "EXECUTION",
)

# Полезная нагрузка решения: provenance-поля, производные от
# profile_hash/config_hash (decision_config.py:138-170 —
# decision_config_sha256 включает profile_hash и config_hash; от него
# производен decision_sha256, decision_model.py:480-488). Поля
# исключаются ТОЛЬКО из semantic-сравнения P4; все semantic-поля
# (decision, reasons, score, threshold, conditions_trace, ...) сравниваются.
DECISION_PROVENANCE_KEYS = frozenset({
    "decision_sha256", "decision_config_sha256"})
# Хеши записей слой-журналов, производные от содержимого payload
# (включающего provenance решения); processing_timestamp — не-identity
# поле по контракту V-9=B (signal_interpretation/journal.py:17-23,
# risk_gate/journal.py:92-100).
RECORD_NON_SEMANTIC_KEYS = frozenset({
    "record_sha256", "processing_timestamp"})
SIGNAL_PAYLOAD_PROVENANCE_KEYS = frozenset({
    "signal_sha256", "decision_sha256", "decision_config_sha256"})
RISK_PAYLOAD_PROVENANCE_KEYS = frozenset({
    "verdict_sha256", "decision_sha256", "decision_config_sha256",
    # Хеши линии signal/decision, входящие в состав verdict-контекста
    # (risk_context_sha256 покрывает контекст с lineage сигнала и
    # решения; signal_sha256 покрывает signal-запись вместе с
    # decision_sha256 — производные от decision_config_sha256, а тот —
    # от profile_hash/config_hash: decision_config.py:138-170).
    "signal_sha256", "risk_context_sha256"})


# --- helpers: изолированная сборка и полный прогон -----------------------------


def _fixture_plus_production_spec_registry():
    """Спецификации: ПРИНЯТЫЙ fixture-каталог H.3 (3 fixture-блока
    принятого контура) + ТОЧНЫЕ принятые записи H.2 четырёх production-
    блоков (16 ключей каждая; fixture=False). Прецедент:
    test_hep3_bar_range._fixture_plus_bar_range_spec_registry +
    test_hep9_computation_pack._pack_owner_spec_registry."""
    catalog_path = Path(runtime_test_blocks.__file__).parent / "data" / \
        "runtime_test_fixture_catalog_v1.json"
    with catalog_path.open("r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    for _block_id, _executor, entry_factory, _instance_id in \
            PRODUCTION_BLOCKS:
        registry.register(entry_factory())
    return registry


def _owner_executive_registry(spec_registry):
    """Исполнители: RUNTIME_TEST_EXECUTORS + ВСЕ ЧЕТЫРЕ production-
    executors через ПУБЛИЧНУЮ HE-P1 обвязку register_production_executors
    (единая регистрация; прецедент test_hep9_computation_pack)."""
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS)
        + tuple(executor for _b, executor, _f, _i in PRODUCTION_BLOCKS),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return executive_registry


def _definition_mapping_with_production_blocks():
    """Definition: ПРИНЯТЫЙ fixture-контур HE-3/HE-4 (3 fixture-блока,
    их условия/пороги/параметры принадлежат принятому контуру) +
    экземпляры четырёх production-блоков БЕЗ условий и БЕЗ новых
    параметров (role=entry_filter; прецедент
    test_hep9_computation_pack._pack_definition_mapping). НИ ОДНОГО
    нового порога/условия/параметра НЕ изобретается."""
    mapping = make_definition_mapping()
    for block_id, _executor, _factory, instance_id in PRODUCTION_BLOCKS:
        mapping["blocks"].append({
            "instance_id": instance_id,
            "block_id": block_id,
            "block_version": "1.0.0",
            "role": "entry_filter"})
    return mapping


def _make_config(dataset, *, run_id=HARNESS_RUN_ID,
                 profile_mapping=None, with_registries=True):
    """VirtualRunConfig на принятом fixture-контуре (прецедент
    test_hep3_bar_range._smoke_config / test_he4_results.build_real_config;
    поля execution_enabled в конфигурации НЕ существует)."""
    if profile_mapping is None:
        profile_mapping = make_profile_mapping()
    kwargs = dict(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=_definition_mapping_with_production_blocks(),
        profile_mapping=profile_mapping,
        execution_run_id=run_id,
        data_source_id="hep12_harness_dataset_v1",
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings=DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
    )
    if with_registries:
        # СВЕЖИЕ реестры на каждый прогон (изоляция прогонов; ТЗ §16).
        kwargs["specification_registry"] = \
            _fixture_plus_production_spec_registry()
        kwargs["executive_registry"] = _owner_executive_registry(
            kwargs["specification_registry"])
    return VirtualRunConfig(**kwargs)


def _build_and_run(dataset, *, run_id=HARNESS_RUN_ID,
                   profile_mapping=None, with_registries=True):
    """Полный штатный прогон: сборка HE-3 (явные владельческие registry),
    прогон VirtualHistoryRunner, финальная сверка finalize_audit().
    Возвращает (report, integration, runner, statuses). Каждый вызов —
    собственные registry/integration/ledger (изоляция; ТЗ §16)."""
    config = _make_config(dataset, run_id=run_id,
                          profile_mapping=profile_mapping,
                          with_registries=with_registries)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    statuses = runner.finalize_audit()
    return report, integration, runner, statuses


def _collect(dataset, report, integration):
    """Сбор HE-4 через ПУБЛИЧНУЮ фабрику from_virtual_integration +
    collector.collect (прецедент test_he4_results.run_and_collect);
    свежий collector на каждый прогон."""
    return HistoricalRunResultsCollector().collect(
        HistoricalRunSources.from_virtual_integration(
            dataset=dataset, delivery_report=report,
            integration=integration))


def _decision_records(integration):
    """Записи decision-журнала (list копий; append-only источник —
    DecisionJournal.all_records())."""
    return [dict(record) for record in
            integration.decision_engine.journal.all_records()]


def _semantic_decision_payload(record):
    """Semantic-часть payload решения: БЕЗ provenance-хешей
    (DECISION_PROVENANCE_KEYS; контракт см. выше). Все semantic-поля
    (decision, reasons, score, threshold, conditions_trace, ...) и все
    событийные поля (sequence_number, event_id, ...) сохраняются."""
    payload = dict(record["result"])
    for key in DECISION_PROVENANCE_KEYS:
        payload.pop(key, None)
    return payload


def _strip_non_semantic(record, payload_provenance_keys):
    """Копия записи слой-журнала для semantic-сравнения P4: БЕЗ
    processing_timestamp и record_sha256 (контракт V-9=B: не-identity
    поле; record_sha256 покрывает payload вместе с provenance) и БЕЗ
    provenance-хешей внутри payload. В D2 НЕ используется (см.
    _strip_processing_timestamp)."""
    record = dict(record)
    for key in RECORD_NON_SEMANTIC_KEYS:
        record.pop(key, None)
    payload = dict(record.get("payload") or {})
    for key in payload_provenance_keys:
        payload.pop(key, None)
    record["payload"] = payload
    return record


def _strip_processing_timestamp(record):
    """CORRECTION (дефект 1 отчёта HE-P12): узкий механизм сравнения D2 —
    из записи удаляется ТОЛЬКО processing_timestamp (не-identity поле по
    контракту V-9=B: signal_interpretation/journal.py:17-23,
    risk_gate/journal.py:92-100). ВСЕ прочие поля сохраняются в
    сравнении: record_sha256, payload-хеши, sequence numbers, event_time,
    decision/signal/risk/position поля, provenance-поля. Общий
    _strip_non_semantic (удаляющий также record_sha256 и provenance)
    остаётся ТОЛЬКО semantic-сравнением P4 и в D2 не применяется."""
    record = dict(record)
    record.pop("processing_timestamp", None)
    return record


def _signal_records(integration):
    return [dict(record) for record in
            integration.interpreter.journal.all_records()]


def _risk_records(integration):
    return [dict(record) for record in
            integration.gate.journal.all_records()]


def _assert_profile_identity_diff(section_a, section_b, expected_core,
                                  allowed_derived, context):
    """Разница identity-секций A/B ограничена ожидаемыми полями:
    expected_core обязаны различаться; прочие различия — только внутри
    allowed_derived (производные хеши); всё остальное совпадает."""
    dict_a = section_a.as_dict()
    dict_b = section_b.as_dict()
    diff = {key for key in set(dict_a) | set(dict_b)
            if dict_a.get(key) != dict_b.get(key)}
    assert expected_core <= diff, (
        f"{context}: поля {sorted(expected_core - diff)} обязаны "
        f"различаться; фактическая разница: {sorted(diff)}")
    unexpected = diff - expected_core - allowed_derived
    assert not unexpected, (
        f"{context}: неожиданные различия identity-полей: "
        f"{sorted(unexpected)} (разница: {sorted(diff)})")
    return diff


# === P1 — PRODUCTION REGISTRY WIRING + РЕАЛЬНОЕ УЧАСТИЕ БЛОКОВ =================


def test_hep12_p1_production_registry_wiring_and_participation(
        source, data_dir):
    """P1 (ТЗ §5): все четыре production-блока зарегистрированы через
    публичный registration path (register_production_executors) и
    РЕАЛЬНО участвовали в обработке каждого события полного HE-3
    прогона. Доказательство участия: block_outputs каждого события
    execution_trace() содержат все четыре instance_id, и значения
    СОВПАДАЮТ с независимым пересчётом формул из RAW OHLCV баров
    набора (пересчёт в этом тесте не использует код блоков):
    bar_range = high-low; candle_body = |close-open|;
    volume_value = volume; candle_direction = sign(close-open)
    (+1.0/0.0/-1.0 — контракт candle_direction.py:184)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    spec_registry = _fixture_plus_production_spec_registry()
    executive_registry = _owner_executive_registry(spec_registry)
    # Регистрация состоялась: 3 fixture-исполнителя + 4 production.
    assert executive_registry.count() == len(RUNTIME_TEST_EXECUTORS) + 4
    report, integration, _runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED", report.status
    assert report.delivered_count == DATASET_ROWS
    assert set(statuses.values()) == {"RECONCILED"}, dict(statuses)

    bars = list(dataset.all_bars())
    assert len(bars) == DATASET_ROWS
    runtime_instance = integration.instances[
        list(integration.instances)[0]]
    trace = runtime_instance.execution_trace()
    assert len(trace) == DATASET_ROWS
    production_ids = {instance_id for _b, _e, _f, instance_id
                      in PRODUCTION_BLOCKS}
    for record in trace:
        outputs = dict(record["block_outputs"])
        missing = production_ids - set(outputs)
        assert not missing, (
            f"событие seq={record['sequence_number']}: block_outputs не "
            f"содержат production-блоки {sorted(missing)}")
    # Независимый пересчёт из RAW баров и сравнение с output прогона.
    for record in trace:
        sequence = record["sequence_number"]
        bar = bars[sequence - 1]
        assert record["event_time"] == bar.event_time
        outputs = dict(record["block_outputs"])
        # Формулы НЕ из кода блоков — из их принятых спецификаций.
        expected = {
            BAR_RANGE_INSTANCE_ID: {"bar_range":
                                    bar.high - bar.low},
            CANDLE_BODY_INSTANCE_ID: {"candle_body":
                                      abs(bar.close - bar.open)},
            VOLUME_VALUE_INSTANCE_ID: {"volume_value":
                                       float(bar.volume)},
            CANDLE_DIRECTION_INSTANCE_ID: {"candle_direction":
                                           float(
                                               (bar.close > bar.open)
                                               - (bar.close < bar.open))},
        }
        for instance_id, expected_outputs in expected.items():
            actual = dict(outputs[instance_id])
            assert actual == expected_outputs, (
                f"seq={sequence} {instance_id}: outputs {actual} != "
                f"пересчёт из raw OHLCV {expected_outputs}")
        # Fixture-контур тоже исполнялся штатно рядом (прецедент
        # test_hep3_29: полный набор instance_id).
        assert set(outputs.keys()) == production_ids | {
            "const_value", "counter", "price_delta"}


# === P2 — REAL AUDIT RECONCILIATION ============================================


def test_hep12_p2_audit_reconciliation_all_layers(source, data_dir):
    """P2 (ТЗ §6): реальный прогон проходит через реальный Audit Ledger;
    finalize_audit() возвращает РОВНО RECONCILED по каждому из пяти
    слой-журналов (контракт VirtualIntegration.reconcile_layers,
    virtual_integration.py; фактический состав слоёв сверён с
    source: DECISION_STREAM/SIGNAL/RISK/POSITION/EXECUTION).
    Журналы — из настоящего прогона: количества согласованы с
    delivered-событиями и решениями; digest стабилен; сводка аудита
    детерминирована."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report, integration, runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED"
    # РОВНО пять слоёв, РОВНО RECONCILED.
    assert tuple(statuses.keys()) == EXPECTED_AUDIT_LAYERS, \
        dict(statuses)
    assert set(statuses.values()) == {"RECONCILED"}, dict(statuses)
    # Журналы согласованы с реальным прогоном (ничего не добавлено
    # вручную): DECISION_STREAM и SIGNAL — по записи на событие;
    # EXECUTION — по order_not_created на ENTRY_SIGNAL (см. P3);
    # POSITION — advance-подтверждения протокола.
    counts = {layer: integration.layer_journals[layer].count()
              for layer in EXPECTED_AUDIT_LAYERS}
    assert counts["DECISION_STREAM"] == report.delivered_count
    assert counts["SIGNAL"] == report.delivered_count
    assert counts["POSITION"] == report.delivered_count
    decisions = _decision_records(integration)
    candidates = [record for record in decisions
                  if record["kind"] == "ENTRY_CANDIDATE"]
    executions = integration.engine.journal.all_records()
    not_created = [record for record in executions
                   if record["kind"] == "order_not_created"]
    assert counts["RISK"] == len(candidates)
    assert counts["EXECUTION"] == len(not_created)
    assert len(candidates) >= 1 and len(not_created) >= 1
    # Стабильность digest повторным чтением (append-only, deep-frozen).
    for layer in EXPECTED_AUDIT_LAYERS:
        journal = integration.layer_journals[layer]
        assert journal.digest() == journal.digest(), layer
    assert integration.decision_engine.journal.digest() == \
        integration.decision_engine.journal.digest()
    # Детерминированная сводка аудита: recovery из пустого, координатор
    # RECONCILED, chain не меньше наблюдённых записей журналов.
    summary = integration.audit_summary()
    assert summary["ledger_recovery_status"] == "RECOVERED_EMPTY"
    assert summary["coordinator_last_reconcile_status"] == "RECONCILED"
    assert summary["journal_counts"] == counts
    assert summary["ledger_chain_count"] >= sum(counts.values())


# === P3 — EXECUTION DISABLED / ZERO ORDERS / ZERO FILLS ========================


def test_hep12_p3_execution_disabled_zero_orders_zero_fills(
        source, data_dir):
    """P3 (ТЗ §7; обязательный safety gate): каждый положительный прогон
    выполняется с ВЫКЛЮЧЕННЫМ исполнением на уровне сборки; ноль
    созданных ордеров; ноль fills; отказы — только штатный контракт
    EXECUTION_NOT_PERMITTED; позиции остаются FLAT. Ноль ордеров здесь
    доказывает безопасность ОТКЛЮЧЁННОГО виртуального контура и
    отсутствие побочных эффектов, а НЕ корректность исполнения."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report, integration, _runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED"
    # Тройной механизм disabled на уровне сборки (HE-P11 §5 шаг 11).
    assert integration.execution_enabled is False
    assert integration.execution_config.execution_enabled is False
    snapshot = integration.engine.snapshot()
    assert snapshot.order_count == 0
    assert snapshot.fill_count == 0
    assert integration.engine.pending_orders() == ()
    # Журналы: НЕТ order_created/fill_created/fill_applied; отказы —
    # только order_not_created с причиной EXECUTION_NOT_PERMITTED
    # (контракт engine.py; прецедент test_he3_t06/test_hep3_30).
    execution_records = integration.engine.journal.all_records()
    kinds = {record["kind"] for record in execution_records}
    assert "order_created" not in kinds
    assert "fill_created" not in kinds
    assert "fill_applied" not in kinds
    not_created = [record for record in execution_records
                   if record["kind"] == "order_not_created"]
    assert len(not_created) >= 1
    assert all(record["payload"]["reason"] == "EXECUTION_NOT_PERMITTED"
               for record in not_created)
    # RiskGate реально работал: PERMITTED по каждому ENTRY_SIGNAL.
    risk = _risk_records(integration)
    assert len(risk) >= 1
    assert all(record["payload"]["verdict_status"] == "PERMITTED"
               for record in risk)
    # Позиции: ТОЛЬКО advance-подтверждения протокола; FLAT через
    # публичный VpmPositionStateSource (прецедент test_he3_t06).
    position_kinds = {record["kind"] for record in
                      integration.vpm.journal.all_records()}
    assert position_kinds == {"advance_confirmation"}
    from virtual_execution.composition import VpmPositionStateSource
    state_source = VpmPositionStateSource(integration.vpm)
    for rid in integration.instances:
        position_view = state_source.position_view(rid)
        assert position_view is not None
        assert position_view.status == "FLAT"


# === P4 — PROFILE IDENTITY A/B (ДВА РЕАЛЬНЫХ ПРОГОНА) ==========================


def test_hep12_p4_profile_identity_ab(source, data_dir):
    """P4 (ТЗ §8; уровень 1 §11.1 HE-P11): два НЕЗАВИСИМЫХ полных HE-3
    прогона, у которых РОВНО одинаковые параметры (accepted fixture) и
    семантические входы, но разные profile_id/profile_version.

    ДОКАЗЫВАЕТ только identity plumbing: profile_id/version/profile_hash
    переносятся в RunIdentity (и результат), вся decision/signal/risk
    SEMANTICS идентична. НЕ доказывает влияние параметров, изменение
    стратегии, финансовую эффективность или качество сигналов.
    ЭТО НЕ parameter-effect test (см. P5)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    profile_a = make_profile_mapping()
    profile_b = make_profile_mapping()
    # РОВНО одинаковые параметры и значения; различаются ТОЛЬКО
    # profile_id/profile_version (ТЗ §8 «Конфигурация»).
    assert profile_b["params"] == profile_a["params"]
    profile_b["profile_id"] = PROFILE_ID_B
    profile_b["profile_version"] = PROFILE_VERSION_B

    report_a, integration_a, _runner_a, statuses_a = _build_and_run(
        dataset, profile_mapping=profile_a)
    report_b, integration_b, _runner_b, statuses_b = _build_and_run(
        dataset, profile_mapping=profile_b)
    assert report_a.status == "DELIVERED" and \
        report_b.status == "DELIVERED"
    assert report_a.delivered_count == DATASET_ROWS
    assert report_b.delivered_count == DATASET_ROWS
    assert set(statuses_a.values()) == {"RECONCILED"}
    assert set(statuses_b.values()) == {"RECONCILED"}

    result_a = _collect(dataset, report_a, integration_a)
    result_b = _collect(dataset, report_b, integration_b)

    # 1) RunIdentity section A: различия ОГРАНИЧЕНЫ identity-полями
    #    профиля (+ производный run_identity_sha256); прочие identity-
    #    поля (strategy, definition, passport, catalog, dataset, run_id)
    #    совпадают. ПРИМЕЧАНИЕ: config_hash НЕ различается — Stage A
    #    config_hash покрывает strategy ids + normalized params, а не
    #    identity профиля (проверено исполнением на этом контуре).
    diff = _assert_profile_identity_diff(
        result_a.run_identity, result_b.run_identity,
        expected_core={"profile_id", "profile_version", "profile_hash"},
        allowed_derived={"run_identity_sha256"},
        context="P4 RunIdentity section A")
    # 2) Decision semantics: для КАЖДОЙ записи — semantic payload
    #    идентичен; различия полного payload — только provenance-хеши,
    #    производные от profile_hash (decision_config_sha256 включает
    #    profile_hash: decision_config.py:138-170; decision_sha256
    #    покрывает его: decision_model.py:480-488).
    decisions_a = _decision_records(integration_a)
    decisions_b = _decision_records(integration_b)
    assert len(decisions_a) == len(decisions_b) == DATASET_ROWS
    payload_diff_keys = set()
    for record_a, record_b in zip(decisions_a, decisions_b):
        assert record_a["sequence_number"] == record_b["sequence_number"]
        assert _semantic_decision_payload(record_a) == \
            _semantic_decision_payload(record_b)
        for key in set(record_a["result"]) | set(record_b["result"]):
            if record_a["result"].get(key) != record_b["result"].get(key):
                payload_diff_keys.add(key)
    assert payload_diff_keys <= DECISION_PROVENANCE_KEYS, \
        f"неожиданные различия decision payload: {sorted(payload_diff_keys)}"
    assert payload_diff_keys, "provenance обязан отражать identity профиля"
    # 3) Signal и Risk semantics идентичны (после исключения
    #    provenance-хешей по контракту V-9=B и производных хешей).
    signals_a = _signal_records(integration_a)
    signals_b = _signal_records(integration_b)
    assert len(signals_a) == len(signals_b) == DATASET_ROWS
    for record_a, record_b in zip(signals_a, signals_b):
        assert _strip_non_semantic(
            record_a, SIGNAL_PAYLOAD_PROVENANCE_KEYS) == \
            _strip_non_semantic(record_b,
                                SIGNAL_PAYLOAD_PROVENANCE_KEYS)
    risks_a = _risk_records(integration_a)
    risks_b = _risk_records(integration_b)
    assert len(risks_a) == len(risks_b)
    for record_a, record_b in zip(risks_a, risks_b):
        assert _strip_non_semantic(
            record_a, RISK_PAYLOAD_PROVENANCE_KEYS) == \
            _strip_non_semantic(record_b, RISK_PAYLOAD_PROVENANCE_KEYS)
    # 4) Итоговая decision-статистика ИДЕНТИЧНА (та же семантика).
    assert result_a.decision_statistics.as_dict() == \
        result_b.decision_statistics.as_dict()
    # 5) result_sha256 РАЗЛИЧАЕТСЯ: RunIdentity входит в payload
    #    результата (results.py:860-886 — «включено: все разделы A-G
    #    verbatim»), поэтому identity профиля меняет хеш результата.
    assert result_a.result_sha256 != result_b.result_sha256


# === P5 — PARAMETER-EFFECT A/B НА УРОВНЕ ПОЛНОГО ПРОГОНА =======================
#
# NON-TRADING TEST FIXTURE — NO STRATEGY MEANING.
# Единственный различающийся параметр — score_threshold ПРИНЯТОГО
# fixture-контура: 1.5 (accepted fixture, test_he4_results.PARAMS) vs
# 2.5 (значение принятого unit-теста test_d_scoring.test_D02). Никаких
# новых торговых порогов/правил не создаётся. Ожидаемая разница решений
# выводится из исходной семантики scoring (score >= threshold, «>=» —
# test_d_scoring.test_D03; scoring_evaluator.py) и уже существующих
# fixture-тестов: score агрегата = weight_counter = 2.0 при сработавшей
# группе (вес принятого fixture-профиля), поэтому 1.5 <= 2.0 < 2.5.

def test_hep12_p5_parameter_effect_ab_full_run(source, data_dir):
    """P5 (ТЗ §9; недостающее звено §11.1 HE-P11 уровень 4): два полных
    HE-3 прогона ОДНОЙ принятой Definition, различающиеся РОВНО ОДНИМ
    значением параметра score_threshold (1.5 vs 2.5). Проверяется, что
    значение ДОХОДИТ до потребителя (threshold в каждой записи решения и
    сигнала равен значению профиля) и что изменение решения СЛЕДУЕТ из
    исходной семантики evaluator: при score = 2.0 (weight_counter
    принятого профиля) порог 1.5 даёт ENTRY_CANDIDATE, порог 2.5 даёт
    ENTRY_REJECTED/SCORE_BELOW_THRESHOLD; на bar без score (seq 1:
    price_delta ещё None → ENTRY_INDETERMINATE) решения совпадают.
    Значения НЕ являются рекомендованными параметрами стратегии:
    NON-TRADING TEST FIXTURE — NO STRATEGY MEANING."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    profile_a = make_profile_mapping()
    profile_b = make_profile_mapping()
    assert profile_a["params"]["score_threshold"] == SCORE_THRESHOLD_A
    profile_b["params"]["score_threshold"] = SCORE_THRESHOLD_B
    # РОВНО один параметр различается; profile_id/version и все прочие
    # значения совпадают (ТЗ §9.2).
    for key in ("profile_id", "profile_version", "strategy_id",
                "strategy_version"):
        assert profile_b[key] == profile_a[key]
    differing = {name for name in set(profile_a["params"])
                 | set(profile_b["params"])
                 if profile_a["params"].get(name)
                 != profile_b["params"].get(name)}
    assert differing == {"score_threshold"}, sorted(differing)

    report_a, integration_a, _runner_a, statuses_a = _build_and_run(
        dataset, profile_mapping=profile_a)
    report_b, integration_b, _runner_b, statuses_b = _build_and_run(
        dataset, profile_mapping=profile_b)
    assert report_a.status == "DELIVERED" and \
        report_b.status == "DELIVERED"
    assert set(statuses_a.values()) == {"RECONCILED"}
    assert set(statuses_b.values()) == {"RECONCILED"}
    result_a = _collect(dataset, report_a, integration_a)
    result_b = _collect(dataset, report_b, integration_b)

    # 1) Provenance: identity профиля совпадает, различаются ТОЛЬКО
    #    profile_hash/config_hash (+ производный run_identity_sha256).
    assert result_a.run_identity.profile_id == \
        result_b.run_identity.profile_id
    assert result_a.run_identity.profile_version == \
        result_b.run_identity.profile_version
    _assert_profile_identity_diff(
        result_a.run_identity, result_b.run_identity,
        expected_core={"profile_hash", "config_hash"},
        allowed_derived={"run_identity_sha256"},
        context="P5 RunIdentity section A")
    # decision_config_sha256 различается (включает profile_hash и
    # config_hash: decision_config.py:138-170) — provenance позволяет
    # установить конфигурацию каждого прогона.
    decisions_a = _decision_records(integration_a)
    decisions_b = _decision_records(integration_b)
    assert len(decisions_a) == len(decisions_b) == DATASET_ROWS
    assert decisions_a[0]["result"]["decision_config_sha256"] != \
        decisions_b[0]["result"]["decision_config_sha256"]

    # 2) Потребление и эффект: по каждой последовательности.
    differing_sequences = []
    for record_a, record_b in zip(decisions_a, decisions_b):
        seq = record_a["sequence_number"]
        assert seq == record_b["sequence_number"]
        result_payload_a = record_a["result"]
        result_payload_b = record_b["result"]
        score = result_payload_a["score"]
        # Одинаковый вход: score совпадает; условия mandatory/veto/scoring
        # (conditions_trace) совпадают — изменился ТОЛЬКО порог.
        assert score == result_payload_b["score"], seq
        assert result_payload_a["conditions_trace"] == \
            result_payload_b["conditions_trace"], seq
        if score is None:
            # Scoring не выполнялся (seq 1: price_delta ещё None →
            # ENTRY_INDETERMINATE); порог в записи не фиксируется.
            assert result_payload_a["threshold"] is None and \
                result_payload_b["threshold"] is None, seq
            assert result_payload_a["decision"] == \
                result_payload_b["decision"], seq
            continue
        # Параметр ДОШЁЛ до потребителя: threshold записи равен значению
        # профиля соответствующего прогона.
        assert result_payload_a["threshold"] == SCORE_THRESHOLD_A, seq
        assert result_payload_b["threshold"] == SCORE_THRESHOLD_B, seq
        # Ожидаемая разница ИЗ СЕМАНТИКИ score >= threshold (Q-6,
        # test_d_scoring.test_D03): переклассификация решения должна
        # происходить РОВНО там, где (score >= 1.5) != (score >= 2.5).
        expected_a = score >= SCORE_THRESHOLD_A
        expected_b = score >= SCORE_THRESHOLD_B
        decision_a = result_payload_a["decision"]
        decision_b = result_payload_b["decision"]
        if expected_a != expected_b:
            differing_sequences.append(seq)
            assert decision_a == "ENTRY_CANDIDATE" and \
                decision_b == "ENTRY_REJECTED", (seq, decision_a,
                                                 decision_b)
            reason_codes_b = [reason["code"]
                              for reason in result_payload_b["reasons"]]
            assert reason_codes_b == ["SCORE_BELOW_THRESHOLD"], \
                (seq, reason_codes_b)
        else:
            assert decision_a == decision_b, (seq, decision_a, decision_b)
    # Эффект реально наблюдаем: принятый fixture-профиль даёт
    # score = weight_counter = 2.0 на барах со сработавшей scoring-
    # группой (1.5 <= 2.0 < 2.5), поэтому различаются РОВНО эти бары.
    assert len(differing_sequences) >= 1, \
        "параметр не оказал наблюдаемого эффекта — кейс не выполнен"
    assert len(differing_sequences) == DATASET_ROWS - 1, \
        (differing_sequences,)
    # 3) Signal и Risk слои отражают различие решений: A выдаёт
    #    ENTRY_SIGNAL и PERMITTED; B — ни одного ENTRY_SIGNAL.
    signals_a = _signal_records(integration_a)
    signals_b = _signal_records(integration_b)
    entry_a = [record for record in signals_a
               if record["payload"]["signal_kind"] == "ENTRY_SIGNAL"]
    entry_b = [record for record in signals_b
               if record["payload"]["signal_kind"] == "ENTRY_SIGNAL"]
    assert len(entry_a) == len(differing_sequences)
    assert len(entry_b) == 0
    # Порог в signal-записях равен значению профиля (потребление на
    # уровне слоя сигналов).
    for record in entry_a:
        assert record["payload"]["threshold"] == SCORE_THRESHOLD_A
    risks_a = _risk_records(integration_a)
    risks_b = _risk_records(integration_b)
    assert len(risks_a) == len(entry_a) and len(risks_a) >= 1
    assert all(record["payload"]["verdict_status"] == "PERMITTED"
               for record in risks_a)
    assert len(risks_b) == 0
    # 4) Итоговая статистика решений различается РОВНО переклассификацией.
    stats_a = result_a.decision_statistics.as_dict()
    stats_b = result_b.decision_statistics.as_dict()
    assert stats_a["entry_candidates"] == len(differing_sequences)
    assert stats_b["entry_rejected"] == len(differing_sequences)
    assert stats_a["entry_candidates"] > 0 and \
        stats_b["entry_candidates"] == 0
    # 5) result_sha256 различается (payload включает отличающиеся
    #    разделы и identity) — контракт results.py:860-886.
    assert result_a.result_sha256 != result_b.result_sha256


# === N1 — FAIL-CLOSED ПРИ ОТСУТСТВИИ ЯВНЫХ PRODUCTION REGISTRIES ===============


def test_hep12_n1_missing_registries_fail_closed(source, data_dir):
    """N1 (ТЗ §5 Negative; HE-P11 K1): сборка definition с production-
    блоками БЕЗ явных specification/executive registry завершается
    штатной fail-closed ошибкой сборки (AssemblyError): fixture-каталог
    по умолчанию НЕ содержит production-блоков и НЕ подменяет их
    незаметно. Текст ошибки конкретен: неизвестный блок/версия
    'bar_range':'1.0.0', зарегистрированы только fixture-блоки."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    config = _make_config(dataset, run_id="run_hep12_n1",
                          with_registries=False)
    with pytest.raises(AssemblyError) as caught:
        VirtualIntegrationBuilder().build(config)
    message = str(caught.value)
    assert "bar_range" in message, message
    assert "1.0.0" in message, message
    # Подмена незаметно НЕ произошла: в сообщении перечислены РОВНО
    # fixture-блоки принятого каталога (production-ids отсутствуют).
    assert "test_linear_counter" in message, message
    for block_id, _executor, _factory, _instance_id in PRODUCTION_BLOCKS:
        if block_id != "bar_range":
            # Остальные production-блоки не упомянуты как
            # зарегистрированные (fail-closed по первому неизвестному).
            assert "зарегистрированные block_id" in message
    assert "candle_direction_r1" not in message


# === N2 — КОНТРАКТ VirtualRunConfig (execution_enabled НЕ СУЩЕСТВУЕТ) ==========


def test_hep12_n2_virtual_run_config_contract():
    """N2 (ТЗ §7 N2; HE-P11 §5 шаг 11; прецедент test_he3_t12):
    VirtualRunConfig не имеет поля execution_enabled — включить
    исполнение через конфигурацию невозможно (fail-closed TypeError при
    попытке; execution disabled зафиксирован уровнем HE-3)."""
    field_names = {field.name
                   for field in dataclasses.fields(VirtualRunConfig)}
    assert "execution_enabled" not in field_names, sorted(field_names)
    with pytest.raises(TypeError) as caught:
        VirtualRunConfig(
            dataset=None, bindings=(), definition_mapping={},
            profile_mapping={}, execution_run_id="run_hep12_n2",
            data_source_id="hep12_n2", execution_policy_version="v",
            risk_constraints={}, risk_profile_id="r",
            risk_policy_version="v", decision_condition_bindings={},
            decision_scoring_threshold_param="score_threshold",
            position_policy=None, price_source_label="p",
            execution_enabled=True)
    assert "execution_enabled" in str(caught.value)


# === N3 — PROFITABILITY METRICS ОСТАЮТСЯ UNAVAILABLE ===========================


def test_hep12_n3_profitability_unavailable(source, data_dir):
    """N3 (ТЗ §12; HE-P11 §10): при нулевом числе virtual fills HE-4
    возвращает profitability-метрики ЯВНО UNAVAILABLE (не нули): ноль и
    «нет данных» структурно различимы (results.py:291-299 MetricValue).
    Никакие PnL/win rate/profit factor/drawdown/Sharpe не вычисляются
    из сигналов."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report, integration, _runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED"
    assert set(statuses.values()) == {"RECONCILED"}
    result = _collect(dataset, report, integration)
    # Ноль fills — предпосылка кейса (см. P3).
    assert integration.engine.snapshot().fill_count == 0
    metrics = result.profitability_metrics.as_dict()
    assert set(metrics.keys()) == {
        "realized_pnl", "win_rate", "profit_factor", "max_drawdown",
        "sharpe_ratio", "average_trade_return"}, sorted(metrics.keys())
    for name, value in metrics.items():
        assert value["state"] == METRIC_STATE_UNAVAILABLE, (name, value)
        assert value["value"] is None, (name, value)


# === D1 — DETERMINISTIC REPLAY =================================================


def test_hep12_d1_deterministic_replay(source, data_dir):
    """D1 (ТЗ §10; прецеденты test_hep3_31 pack_10/test_he4_t05): два
    НЕЗАВИСИМЫХ build+run цикла с идентичными входами (dataset,
    definition, профиль, свежие registry, ОДИН run_id) дают идентичные
    digests decision-журнала и всех пяти слой-журналов, идентичный
    payload HE-4 (включая result_sha256) и идентичную сводку аудита.
    Исключения полей НЕ вводятся этим тестом: journal digest по
    контракту исключает только processing_timestamp (V-9=B —
    signal_interpretation/journal.py:17-23, risk_gate/journal.py:92-100),
    а result_sha256 по контракту исключает wall-clock/пути
    (results.py:860-866)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report_a, integration_a, _runner_a, statuses_a = _build_and_run(
        dataset)
    report_b, integration_b, _runner_b, statuses_b = _build_and_run(
        dataset)
    assert report_a.status == "DELIVERED" and \
        report_b.status == "DELIVERED"
    assert set(statuses_a.values()) == {"RECONCILED"}
    assert set(statuses_b.values()) == {"RECONCILED"}
    result_a = _collect(dataset, report_a, integration_a)
    result_b = _collect(dataset, report_b, integration_b)
    assert integration_a.decision_engine.journal.digest() == \
        integration_b.decision_engine.journal.digest()
    for layer in EXPECTED_AUDIT_LAYERS:
        assert integration_a.layer_journals[layer].digest() == \
            integration_b.layer_journals[layer].digest(), layer
    assert result_a.as_dict() == result_b.as_dict()
    assert result_a.result_sha256 == result_b.result_sha256
    assert integration_a.audit_summary() == integration_b.audit_summary()


# === D2 — PREFIX INVARIANCE ====================================================


def test_hep12_d2_prefix_invariance(source, data_dir):
    """D2 (ТЗ §11; протокол HE-P11 §9.6; CORRECTION дефект 1):
    Dataset A — префикс 6 баров; Dataset B — тот же префикс плюс 2
    будущих бара (первые 6 баров ПОБАРОВО идентичны A: метки+OHLCV
    проверяются ниже). Одинаковые definition/profile/config/run identity
    (RunIdentity прогонов равен целиком); изолированные прогоны.
    Записи ДО границы T (метка 6-го бара) сравниваются
    ПОСЛЕДОВАТЕЛЬНОСТЯМИ (не агрегатами) по ШЕСТИ слоям: DECISION_STREAM,
    decision journal, SIGNAL, RISK, POSITION, EXECUTION. Сравнение —
    ЗАПИСИ ЦЕЛИКОМ (record_sha256, payload-хеши, provenance,
    sequence/event_time/decision/signal/risk/position поля) после
    исключения ТОЛЬКО processing_timestamp (контракт V-9=B; узкий
    _strip_processing_timestamp — record_sha256 сохраняется).
    Добавление баров 7-8 НЕ меняет ни одной записи префикса."""
    assert isinstance(source, HistoricalDataSource)
    prefix_dir = data_dir / "hep12_prefix6"
    full_dir = data_dir / "hep12_full8"
    prefix_dir.mkdir()
    full_dir.mkdir()
    dataset_a = build_real_dataset(source, prefix_dir, figis=(FIGI_A,),
                                   rows=PREFIX_ROWS)
    dataset_b = build_real_dataset(source, full_dir, figis=(FIGI_A,),
                                   rows=DATASET_ROWS)
    # 1) Исторические входы префикса идентичны побарово (OHLCV+метки).
    bars_a = list(dataset_a.all_bars())
    bars_b = list(dataset_b.all_bars())
    assert len(bars_a) == PREFIX_ROWS and len(bars_b) == DATASET_ROWS
    for bar_a, bar_b in zip(bars_a, bars_b):
        assert (bar_a.event_time, bar_a.open, bar_a.high, bar_a.low,
                bar_a.close, bar_a.volume) == \
            (bar_b.event_time, bar_b.open, bar_b.high, bar_b.low,
             bar_b.close, bar_b.volume)
    boundary = bars_a[-1].event_time
    assert boundary == BOUNDARY_TIME, boundary

    # 2) Два независимых полных прогона; одинаковые definition/profile/
    #    config/run identity: RunIdentity равен целиком (dataset в него
    #    не входит); различие наборов подтверждается количеством событий.
    report_a, integration_a, _runner_a, statuses_a = _build_and_run(
        dataset_a)
    report_b, integration_b, _runner_b, statuses_b = _build_and_run(
        dataset_b)
    assert report_a.status == "DELIVERED"
    assert report_a.delivered_count == PREFIX_ROWS
    assert report_b.status == "DELIVERED"
    assert report_b.delivered_count == DATASET_ROWS
    assert report_a.delivered_count < report_b.delivered_count
    assert integration_a.run_identity == integration_b.run_identity
    assert set(statuses_a.values()) == {"RECONCILED"}
    assert set(statuses_b.values()) == {"RECONCILED"}

    # 3) DECISION_STREAM: записи с event_time <= T идентичны ЦЕЛИКОМ
    #    ПОСЛЕДОВАТЕЛЬНО (B содержит и записи после T).
    stream_a = [dict(record) for record in
                integration_a.reader.journal.all_records()]
    stream_b = [dict(record) for record in
                integration_b.reader.journal.all_records()]
    assert len(stream_a) == PREFIX_ROWS
    assert len(stream_b) == DATASET_ROWS
    stream_b_prefix = [record for record in stream_b
                       if record["event_time"] <= boundary]
    assert len(stream_b_prefix) == PREFIX_ROWS
    for record_a, record_b in zip(stream_a, stream_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b), \
            record_a["event_time"]

    # 4) Decision journal: sequence_number <= 6 идентичны ЦЕЛИКОМ.
    decisions_a = _decision_records(integration_a)
    decisions_b = _decision_records(integration_b)
    assert len(decisions_a) == PREFIX_ROWS
    assert len(decisions_b) == DATASET_ROWS > PREFIX_ROWS
    decisions_b_prefix = [record for record in decisions_b
                          if record["sequence_number"] <= PREFIX_ROWS]
    assert len(decisions_b_prefix) == PREFIX_ROWS
    for record_a, record_b in zip(decisions_a, decisions_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b), \
            record_a["sequence_number"]

    # 5) SIGNAL: payload sequence_number <= 6 идентичны ЦЕЛИКОМ
    #    (включая signal_sha256/decision_sha256/provenance).
    signals_a = _signal_records(integration_a)
    signals_b = _signal_records(integration_b)
    signals_b_prefix = [record for record in signals_b
                        if record["payload"]["sequence_number"]
                        <= PREFIX_ROWS]
    assert len(signals_a) == PREFIX_ROWS
    assert len(signals_b_prefix) == PREFIX_ROWS
    for record_a, record_b in zip(signals_a, signals_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b)

    # 6) RISK: payload sequence_number <= 6 идентичны ЦЕЛИКОМ
    #    (включая verdict_sha256/risk_context_sha256).
    risks_a = _risk_records(integration_a)
    risks_b = _risk_records(integration_b)
    risks_b_prefix = [record for record in risks_b
                      if record["payload"]["sequence_number"]
                      <= PREFIX_ROWS]
    assert len(risks_a) == len(risks_b_prefix) >= 1
    for record_a, record_b in zip(risks_a, risks_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b)

    # 7) POSITION: advance-подтверждения префикса (payload state_version
    #    соответствует событиям 1..PREFIX_ROWS) идентичны ЦЕЛИКОМ.
    positions_a = [dict(record) for record in
                   integration_a.vpm.journal.all_records()]
    positions_b = [dict(record) for record in
                   integration_b.vpm.journal.all_records()]
    assert len(positions_a) == PREFIX_ROWS
    assert len(positions_b) == DATASET_ROWS
    positions_b_prefix = [
        record for record in positions_b
        if record["payload"]["state_version"] <= PREFIX_ROWS + 1]
    assert len(positions_b_prefix) == PREFIX_ROWS
    for record_a, record_b in zip(positions_a, positions_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b)

    # 8) EXECUTION: audit-only order_not_created префикса
    #    (payload sequence_number <= PREFIX_ROWS) идентичны ЦЕЛИКОМ.
    executions_a = [dict(record) for record in
                    integration_a.engine.journal.all_records()]
    executions_b = [dict(record) for record in
                    integration_b.engine.journal.all_records()]
    assert len(executions_a) >= 1
    executions_a_prefix = [record for record in executions_a
                           if record["payload"]["sequence_number"]
                           <= PREFIX_ROWS]
    executions_b_prefix = [record for record in executions_b
                           if record["payload"]["sequence_number"]
                           <= PREFIX_ROWS]
    assert len(executions_a_prefix) == len(executions_b_prefix) >= 1
    for record_a, record_b in zip(executions_a_prefix,
                                  executions_b_prefix):
        assert _strip_processing_timestamp(record_a) == \
            _strip_processing_timestamp(record_b)


def test_hep12_d2_comparison_helper_sensitivity():
    """CORRECTION §3.4: проверка чувствительности узкого D2-механизма
    сравнения (helper-level; production-контракты и реальные прогоны
    не затрагиваются, никакие подмены в прогонах не выполняются):
    (а) искусственное различие ТОЛЬКО processing_timestamp НЕ ломает
    сравнение; (б) различие record_sha256 ЛОМАЕТ сравнение (поле
    сохраняется в сравнении); (в) различие любого другого значимого
    поля ломает сравнение; (г) record_sha256 присутствует в сравниваемых
    представлениях."""
    base = {"record_index": 0, "kind": "verdict",
            "runtime_instance_id": "rti_x", "record_sha256": "HASH",
            "processing_timestamp": None,
            "payload": {"sequence_number": 3,
                        "verdict_status": "PERMITTED"}}
    # (а) только processing_timestamp различается — сравнение проходит.
    diff_ts = dict(base, processing_timestamp="2026-01-01T00:00:00Z")
    assert _strip_processing_timestamp(base) == \
        _strip_processing_timestamp(diff_ts)
    # (б) record_sha256 различается — сравнение ЛОМАЕТСЯ (сохранён).
    diff_hash = dict(base, record_sha256="OTHER")
    assert _strip_processing_timestamp(base) != \
        _strip_processing_timestamp(diff_hash)
    # (в) любое другое значимое поле — сравнение ломается.
    diff_payload = dict(base, payload={"sequence_number": 3,
                                       "verdict_status": "REJECTED"})
    assert _strip_processing_timestamp(base) != \
        _strip_processing_timestamp(diff_payload)
    diff_kind = dict(base, kind="other")
    assert _strip_processing_timestamp(base) != \
        _strip_processing_timestamp(diff_kind)
    diff_seq = dict(base, payload={"sequence_number": 4,
                                   "verdict_status": "PERMITTED"})
    assert _strip_processing_timestamp(base) != \
        _strip_processing_timestamp(diff_seq)
    # (г) record_sha256 присутствует в представлении сравнения.
    assert _strip_processing_timestamp(base)["record_sha256"] == "HASH"


# === S1 — AST SAFETY МОДУЛЯ ====================================================

_FORBIDDEN_IMPORT_ROOTS = {
    # сеть/брокер/исполнение внешних команд/процессы/аккаунты
    "socket", "ssl", "subprocess", "requests", "urllib", "http",
    "ftplib", "telnetlib", "smtplib", "websocket", "asyncio",
    "threading", "multiprocessing", "ctypes", "signal", "resource",
    "secrets", "uuid", "pickle", "marshal", "getpass", "pty",
}
_FORBIDDEN_CALL_NAMES = {
    "eval", "exec", "compile", "__import__", "input", "open",
}
_FORBIDDEN_ATTRIBUTE_CALLS = {
    "system", "popen", "urlopen", "urandom", "getenv", "environ",
    "kill", "terminate", "setuid", "setgid", "putenv",
}


def _harness_module_source():
    """Исходник самого модуля (только чтение; прецедент
    test_hep3_bar_range._bar_range_module_source)."""
    return Path(__file__).with_suffix(".py").read_text(encoding="utf-8")


def _iter_import_roots(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                yield None
            else:
                yield (node.module or "").split(".")[0]


def test_hep12_s1_ast_safety_of_harness_module():
    """S1 (ТЗ §13; конвенции test_hep3_32/test_he3_t12): AST нового
    модуля не содержит запрещённых импортов (брокерские SDK, live
    trading, сетевые клиенты, subprocess/shell, доступ к аккаунтам) и
    опасных call-паттернов. Чтение собственных fixture-файлов — только
    через Path.open/read_text (S2 доказывает отсутствие записей)."""
    tree = ast.parse(_harness_module_source())
    roots = set(_iter_import_roots(tree))
    assert not (roots & _FORBIDDEN_IMPORT_ROOTS), \
        f"запрещённые импорты: {sorted(roots & _FORBIDDEN_IMPORT_ROOTS)}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in _FORBIDDEN_CALL_NAMES, func.id
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTRIBUTE_CALLS, \
                    func.attr


# === S2 — FILESYSTEM SAFETY (CORRECTION: ВЕСЬ REPOSITORY ROOT) =================


def _repository_root():
    """CORRECTION §4.2: детерминированное определение корня репозитория —
    подъём от файла модуля (НЕ от текущей рабочей директории) до
    каталога с задокументированной раскладкой (конвенция conftest HE-1):
    каталог содержит поставку historical_engine/ и обязательные
    fail-closed маркеры принятых баз H.2 (validators/canonical.py) и
    H.3 (strategy_runtime/events.py). Без маркеров — явная ошибка."""
    current = Path(__file__).resolve().parent
    for _ in range(8):
        if (current / "historical_engine").is_dir() and \
                (current / "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED" /
                 "validators" / "canonical.py").is_file() and \
                (current / "Samsung_V4_STAGE_H3" /
                 "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME" /
                 "strategy_runtime" / "events.py").is_file():
            return current
        if current.parent == current:
            break
        current = current.parent
    raise AssertionError(
        "корень репозитория не найден по документированной раскладке "
        "(historical_engine + маркеры H.2/H.3); тест запущен вне "
        "ожидаемого дерева проекта")


# Технические исключения инвентаря — РОВНО ДВА точных компонента пути
# (CORRECTION-2 §2; CORRECTION §4.3):
#   "__pycache__"      — кеш интерпретатора Python;
#   ".pytest_cache"    — кеш pytest-раннера.
# КАТАЛОГ .git В ИНВЕНТАРЬ ВХОДИТ (CORRECTION-2: .git/HEAD, .git/config,
# .git/index, .git/refs/**, .git/objects/** и прочие файлы VCS — часть
# проверяемого дерева repository root; никаких иных исключений нет).
# Исключение действует ТОЛЬКО на полные компоненты пути: файл
# "my__pycache__data.txt" в корне ПОПАДАЕТ в инвентарь (проверяется
# sensitivity-тестом). Production-код, тесты, документация,
# конфигурации, manifests, отчёты и .git НЕ исключаются.
INVENTORY_EXCLUDED_COMPONENTS = frozenset(
    {"__pycache__", ".pytest_cache"})


def _sha256_inventory(root):
    """CORRECTION §4.2: инвентарь {относительный путь: SHA-256
    содержимого} для ВСЕХ файлов дерева root (кроме точных
    компонентов-исключений). Обнаруживает: новый файл (ключ появился),
    исчезнувший (ключ пропал), изменённый (hash отличается) — в т.ч.
    изменение содержимого при сохранении размера (размер не
    используется вовсе)."""
    inventory = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if set(relative.parts) & INVENTORY_EXCLUDED_COMPONENTS:
            continue
        inventory[relative.as_posix()] = hashlib.sha256(
            path.read_bytes()).hexdigest()
    return inventory


def test_hep12_s2_inventory_sensitivity(tmp_path):
    """CORRECTION-2 §3 (расширенный §4.4): unit-проверка чувствительности
    SHA-256 инвентаря на временной мини-реплике (исключительно pytest
    tmp_path; реальные файлы и реальный .git проекта не изменяются):
    (1) изменение содержимого при прежнем РАЗМЕРЕ обнаруживается;
    (2) новый файл обнаруживается; (3) удалённый файл обнаруживается;
    (4) неизменённый файл остаётся идентичным; (5) изменение в другом
    каталоге обнаруживается; (6) файл 'my__pycache__data.txt' включается
    (исключения — только полные компоненты пути); (7) содержимое точного
    каталога __pycache__ исключается; (8) содержимое точного каталога
    .pytest_cache исключается; (9) содержимое каталога .git ВКЛЮЧАЕТСЯ
    (искусственная структура .git — только внутри tmp_path); (10)
    изменение содержимого файла внутри .git обнаруживается; (11)
    '.git' отсутствует в INVENTORY_EXCLUDED_COMPONENTS."""
    base = tmp_path / "repo_like"
    (base / "historical_engine" / "tests").mkdir(parents=True)
    (base / "docs").mkdir()
    (base / "__pycache__").mkdir()
    (base / ".pytest_cache").mkdir()
    (base / ".git" / "refs" / "heads").mkdir(parents=True)
    (base / ".git" / "objects" / "ab").mkdir(parents=True)
    (base / ".git" / "HEAD").write_text("ref: refs/heads/main")
    (base / ".git" / "config").write_text("[core]\n")
    (base / ".git" / "refs" / "heads" / "main").write_text("abcd1234")
    (base / ".git" / "objects" / "ab" / "cdef").write_text("obj")
    (base / "historical_engine" / "module.py").write_text("aaaa")
    (base / "historical_engine" / "tests" / "t.py").write_text("bbbb")
    (base / "docs" / "note.md").write_text("cccc")
    (base / "my__pycache__data.txt").write_text("dddd")
    (base / "__pycache__" / "cache.bin").write_text("ignored")
    (base / ".pytest_cache" / "lastfailed").write_text("ignored")
    before = _sha256_inventory(base)
    # (6)(7)(8)(9) точные компоненты-исключения: __pycache__ и
    # .pytest_cache исключены; граничные имена и .git НЕ исключаются.
    assert set(before) == {
        "historical_engine/module.py",
        "historical_engine/tests/t.py",
        "docs/note.md",
        "my__pycache__data.txt",
        ".git/HEAD",
        ".git/config",
        ".git/refs/heads/main",
        ".git/objects/ab/cdef"}, sorted(before)
    # (11) .git не является компонентом-исключением.
    assert ".git" not in INVENTORY_EXCLUDED_COMPONENTS
    assert INVENTORY_EXCLUDED_COMPONENTS == frozenset(
        {"__pycache__", ".pytest_cache"})
    # (1) изменение содержимого при прежнем размере: 'aaaa' -> 'bbbb'.
    (base / "historical_engine" / "module.py").write_text("bbbb")
    after_size = _sha256_inventory(base)
    assert after_size["historical_engine/module.py"] != \
        before["historical_engine/module.py"]
    assert "historical_engine/module.py" in after_size
    # (2) новый файл обнаруживается.
    (base / "docs" / "new.txt").write_text("eeee")
    assert "docs/new.txt" in _sha256_inventory(base)
    # (3) удалённый файл обнаруживается.
    (base / "docs" / "note.md").unlink()
    assert "docs/note.md" not in _sha256_inventory(base)
    # (4) неизменённый файл остаётся идентичным.
    snapshot = _sha256_inventory(base)
    assert snapshot["historical_engine/tests/t.py"] == \
        before["historical_engine/tests/t.py"]
    # (5) изменение в другом каталоге (корень мини-реплики) обнаруживается.
    (base / "my__pycache__data.txt").write_text("ffff")
    assert _sha256_inventory(base)["my__pycache__data.txt"] != \
        before["my__pycache__data.txt"]
    # (10) изменение содержимого файла внутри .git (при прежнем
    # размере) обнаруживается: 'abcd1234' -> 'wxyz1234'.
    (base / ".git" / "refs" / "heads" / "main").write_text("wxyz1234")
    after_git = _sha256_inventory(base)
    assert after_git[".git/refs/heads/main"] != \
        before[".git/refs/heads/main"]


def test_hep12_s2_filesystem_safety(source, data_dir):
    """S2 (CORRECTION-2 §4; CORRECTION §4.5; прецедент test_he4_t13):
    полный HE-3 цикл (сборка integration + полный исторический прогон +
    finalize_audit + сбор результата HE-4) НЕ изменяет repository root:
    полный SHA-256 инвентарь (все файлы репозитория, ВКЛЮЧАЯ .git —
    HEAD/config/index/refs/objects и прочие; не только
    historical_engine/) до/после ИДЕНТИЧЕН — ни нового, ни исчезнувшего,
    ни изменённого файла (включая изменения вне historical_engine/,
    изменения внутри .git и изменения содержимого при сохранении
    размера). Корень — детерминированно от файла модуля. Все
    создаваемые датасеты — внутри pytest tmp_path."""
    assert isinstance(source, HistoricalDataSource)
    repo_root = _repository_root()
    # Корень — ровно три уровня вверх от файла модуля (tests ->
    # historical_engine -> корень), что совпадает с документированной
    # раскладкой; инвентарь покрывает весь репозиторий, а не поддерево.
    assert repo_root == Path(__file__).resolve().parent.parent.parent
    inventory_before = _sha256_inventory(repo_root)
    # Сани-проверка полноты: 1012 tracked-файлов репозитория + файлы
    # .git (HEAD/config/index/refs/objects) — поддерево
    # historical_engine/ (~80 файлов) не могло бы дать такой объём.
    assert len(inventory_before) > 900, len(inventory_before)
    # CORRECTION-2: .git действительно входит в инвентарь.
    assert any(path.startswith(".git/") for path in inventory_before), \
        ".git отсутствует в инвентаре repository root"
    assert ".git/HEAD" in inventory_before
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report, integration, _runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED"
    assert set(statuses.values()) == {"RECONCILED"}
    result = _collect(dataset, report, integration)
    assert result.result_sha256
    inventory_after = _sha256_inventory(repo_root)
    added = sorted(set(inventory_after) - set(inventory_before))
    removed = sorted(set(inventory_before) - set(inventory_after))
    changed = sorted(path for path in set(inventory_before)
                     & set(inventory_after)
                     if inventory_before[path] != inventory_after[path])
    assert not added and not removed and not changed, (
        f"repository root изменён вне разрешённой tmp_path: "
        f"added={added} removed={removed} changed={changed}")
    # Датасет-файлы созданы ТОЛЬКО внутри pytest tmp_path (data_dir),
    # вне корня репозитория.
    assert data_dir.is_dir() and repo_root not in data_dir.resolve().parents
    csv_files = [path for path in data_dir.iterdir() if path.is_file()]
    assert csv_files
    for csv_path in csv_files:
        assert repo_root not in csv_path.resolve().parents


# === S3 — TIME AND RANDOMNESS SAFETY ===========================================

_FORBIDDEN_TIME_ROOTS = {"time", "datetime", "random", "secrets", "uuid"}
_FORBIDDEN_TIME_ATTRIBUTE_CALLS = {
    "now", "utcnow", "today", "time", "time_ns", "perf_counter",
    "perf_counter_ns", "monotonic", "random", "urandom", "uuid4",
    "seed",
}


def test_hep12_s3_no_system_time_or_randomness(source, data_dir):
    """S3 (ТЗ §15; прецедент test_he3_t11): harness не зависит от
    системного времени и случайности (AST) и поведенчески: все метки
    event_time в audit-chain реального прогона — метки баров набора
    (никаких wall-clock значений). Timestamp'ы владельца
    (processing_timestamp) передаются как None/фиксированные значениями
    принятого контура; created_at профиля — фиксированная константа
    принятого fixture (FIXED_CREATED_AT)."""
    tree = ast.parse(_harness_module_source())
    roots = set(_iter_import_roots(tree))
    assert not (roots & _FORBIDDEN_TIME_ROOTS), \
        sorted(roots & _FORBIDDEN_TIME_ROOTS)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr not in _FORBIDDEN_TIME_ATTRIBUTE_CALLS, \
                node.attr
    # Поведенчески: реальный полный прогон.
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,),
                                 rows=DATASET_ROWS)
    report, integration, _runner, statuses = _build_and_run(dataset)
    assert report.status == "DELIVERED"
    assert set(statuses.values()) == {"RECONCILED"}
    dataset_times = {bar.event_time for bar in dataset.all_bars()}
    audit_records = integration.ledger.audit_records()
    assert len(audit_records) >= 1
    for record in audit_records:
        event_time = record.event_time
        if event_time is not None:
            assert event_time in dataset_times, \
                f"метка вне набора данных: {event_time!r}"

